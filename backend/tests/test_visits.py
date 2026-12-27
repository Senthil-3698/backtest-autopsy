"""Anonymous visit totals: fixed labels only, hourly writes, nothing about the visitor."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from backtest_autopsy.db import Database, RateHit, VisitCount
from backtest_autopsy.visits import VisitCounter, classify_source


@pytest.fixture()
def db(db_url):
    d = Database(db_url)
    d.migrate()
    yield d
    d.engine.dispose()


def _rows(db: Database) -> dict[tuple[str, str], int]:
    with db.Session() as s:
        return {(v.page, v.source): v.count for v in s.query(VisitCount)}


@pytest.mark.parametrize(("host", "tag", "expected"), [
    ("", "", "direct"), ("www.linkedin.com", "", "linkedin"), ("com.linkedin.android", "", "linkedin"), ("t.co", "", "x"),
    ("www.google.co.in", "", "search"), ("mail.google.com", "", "email"), ("netflix.com", "", "other"), ("notlinkedin.com", "", "other"),
    ("", "WhatsApp", "whatsapp"), ("", "someone@example.com", "direct"),
])
def test_source_names(host, tag, expected):
    assert classify_source(host, tag) == expected


def test_totals_add_up_across_writes_and_unknown_pages_are_not_stored(db):
    a, b = VisitCounter(db), VisitCounter(db)  # two instances sharing a database
    a.add("home", "whatsapp")
    a.add("home", "whatsapp")
    a.add("s3cret-token", "direct")
    assert _rows(db) == {}  # nothing is written per visit
    assert a.flush() == 3 and a.flush() == 0
    b.add("home", "whatsapp")
    b.flush()
    assert _rows(db) == {("home", "whatsapp"): 3, ("other", "direct"): 1}


def test_counts_survive_a_failed_write(db, monkeypatch):
    c = VisitCounter(db)
    c.add("docs", "direct")
    with monkeypatch.context() as m:
        m.setattr(c, "_write", lambda batch: (_ for _ in ()).throw(RuntimeError("database asleep")))
        with pytest.raises(RuntimeError):
            c.flush()
    assert c.flush() == 1 and _rows(db) == {("docs", "direct"): 1}


def test_endpoint_stores_only_day_page_source_and_count(db_url, tmp_path, monkeypatch):
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_RATE_LIMIT_BACKEND", "database")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        r = c.post("/api/v1/visits", json={"page": "home", "referrer": "www.reddit.com"})
        assert r.status_code == 204 and "set-cookie" not in r.headers
        assert c.post("/api/v1/visits", json={"page": "docs", "internal": True, "referrer": "x.com"}).status_code == 204
        assert c.post("/api/v1/visits", json={"page": "home"}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert c.post("/api/v1/visits", json={"page": "x" * 500}).status_code == 422
    get_settings.cache_clear()
    db = Database(db_url)  # stopping the app writes the pending counts
    assert _rows(db) == {("home", "reddit"): 1, ("docs", "internal"): 1}
    assert {c["name"] for c in inspect(db.engine).get_columns("visit_counts")} == {"day", "page", "source", "count"}
    with db.Session() as s:
        assert s.query(RateHit).count() == 0
    db.engine.dispose()
