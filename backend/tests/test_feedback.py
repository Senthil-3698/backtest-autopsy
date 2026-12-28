"""Report feedback: one answer per audit, never linked to the visitor or the audit."""

from __future__ import annotations

import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from backtest_autopsy.db import AuditLog, Database, Feedback, utcnow
from backtest_autopsy.jobs import purge_expired
from backtest_autopsy.storage import make_storage


@pytest.fixture()
def client(db_url, tmp_path, monkeypatch):
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def _audit(c: TestClient) -> str:
    a_id = c.post("/api/v1/samples/severe-drawdown/run").json()["id"]
    for _ in range(300):
        status = c.get(f"/api/v1/analyses/{a_id}").json()["status"]
        if status in ("completed", "failed"):
            break
        time.sleep(0.1)
    assert status == "completed"
    return a_id


def _rows():
    from backtest_autopsy.api import state

    with state.db.Session() as s:
        return [(f.useful, f.message, f.workflow, f.sample) for f in s.query(Feedback)]


def test_feedback_is_stored_once_and_survives_deleting_the_audit(client):
    a_id = _audit(client)
    url = f"/api/v1/analyses/{a_id}/feedback"
    assert client.get(f"/api/v1/analyses/{a_id}").json()["feedback_sent"] is False
    assert client.post(url, json={"useful": False, "message": "  Explain PBO\x00 more  "}).status_code == 204
    assert client.get(f"/api/v1/analyses/{a_id}").json()["feedback_sent"] is True
    assert client.post(url, json={"useful": True}).status_code == 409
    assert client.delete("/api/v1/me").status_code == 204
    assert _rows() == [(False, "Explain PBO more", "returns_audit", True)]


def test_feedback_holds_nothing_that_identifies_the_visitor_or_audit(client):
    from backtest_autopsy.api import state

    a_id = _audit(client)
    client.post(f"/api/v1/analyses/{a_id}/feedback", json={"useful": True, "message": "   "})
    assert _rows()[0][:2] == (True, None)
    assert {c["name"] for c in inspect(state.db.engine).get_columns("feedback")} == {"id", "day", "useful", "message", "workflow", "sample"}
    with state.db.Session() as s:  # the activity log would otherwise tie an owner to a time
        assert not [x for x in s.query(AuditLog) if "feedback" in x.action]


def test_feedback_is_refused_for_others_long_text_and_cross_site(client, monkeypatch):
    import backtest_autopsy.api as api

    a_id = _audit(client)
    url = f"/api/v1/analyses/{a_id}/feedback"
    assert client.post(url, json={"useful": True, "message": "x" * 1001}).status_code == 422
    assert client.post(url, json={"useful": True}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert TestClient(api.app).post(url, json={"useful": True}).status_code == 404  # another browser
    with monkeypatch.context() as m:
        m.setattr(api, "MAX_FEEDBACK_PER_DAY", 0)
        assert client.post(url, json={"useful": True}).status_code == 503
    with monkeypatch.context() as m:
        m.setattr(api.state.settings, "demo_mode", True)
        assert client.post(url, json={"useful": True}).status_code == 403
    assert _rows() == []
    assert client.post(url, json={"useful": True}).status_code == 204  # a refusal does not use up the one answer


def test_feedback_is_removed_after_a_year(client):
    from backtest_autopsy.api import state

    with state.db.Session() as s:
        for days in (364, 367):
            s.add(Feedback(day=(utcnow() - timedelta(days=days)).date().isoformat(), useful=True, message=str(days), workflow="x", sample=False))
        s.commit()
    purge_expired(state.db, 7, make_storage(state.settings))
    assert [r[1] for r in _rows()] == ["364"]
