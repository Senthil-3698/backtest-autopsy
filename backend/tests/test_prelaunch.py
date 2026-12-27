"""Regression tests for the pre-launch audit fixes (2026-12-23): sample runs under load, limits,
rate-limiter memory, purge of orphaned rows and input checks."""

from __future__ import annotations

import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("BA_MAX_UPLOAD_MB", "1")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def _wait(c: TestClient, aid: str) -> dict:
    t0 = time.time()
    while time.time() - t0 < 90:
        r = c.get(f"/api/v1/analyses/{aid}").json()
        if r["status"] in ("completed", "failed"):
            return r
        time.sleep(0.2)
    raise AssertionError("timed out")


def test_sample_runs_share_one_stored_file_and_survive_another_visitors_deletion(client, tmp_path):
    from backtest_autopsy.api import app

    first = client.post("/api/v1/samples/robust-trend/run").json()
    assert _wait(client, first["id"])["status"] == "completed"
    with TestClient(app) as other:
        second = other.post("/api/v1/samples/robust-trend/run").json()
        assert second["status"] == "completed"  # reused, no queueing
        ds_ids = [d["id"] for d in other.get("/api/v1/datasets").json()]
        files = sorted(p.name for p in (tmp_path / "uploads").iterdir())
        assert len(files) == 1 and files[0].startswith("sample-robust-trend-")  # one copy, not one per visitor
        assert other.delete(f"/api/v1/datasets/{ds_ids[0]}").status_code == 204
        assert other.delete("/api/v1/me").status_code == 204
    assert (tmp_path / "uploads" / files[0]).exists()  # still there for everyone else
    third = client.post("/api/v1/samples/robust-trend/run").json()
    assert third["status"] == "completed"
    assert client.get(f"/api/v1/analyses/{first['id']}/report.pdf").status_code == 200


def test_membership_sample_uses_shared_files(client, tmp_path):
    a = client.post("/api/v1/samples/multi-asset-universe/run").json()
    assert _wait(client, a["id"])["status"] == "completed"
    names = sorted(p.name for p in (tmp_path / "uploads").iterdir())
    assert len(names) == 2 and any("-membership-" in n for n in names)
    kinds = sorted(d["kind"] for d in client.get("/api/v1/datasets").json())
    assert kinds == ["membership", "ohlcv"]


def test_meta_issues_the_owner_cookie_before_the_first_post(client):
    from backtest_autopsy.api import app

    with TestClient(app) as fresh:
        r = fresh.get("/api/v1/meta")
        assert r.status_code == 200 and "ba_owner" in r.cookies
        assert fresh.get("/api/v1/meta").cookies.get("ba_owner") is None  # not reissued once held


def test_header_only_file_is_refused(client):
    r = client.post("/api/v1/datasets", files={"file": ("t.csv", b"date,return\n", "text/csv")})
    assert r.status_code == 422 and "no data rows" in r.json()["detail"]


def test_oversized_body_is_refused_before_it_is_read(client):
    body = b"date,return\n" + b"2020-01-01,0.01\n" * 90_000  # about 1.4 MB against a 1 MB limit
    r = client.post("/api/v1/datasets", files={"file": ("t.csv", body, "text/csv")})
    assert r.status_code == 413


def test_queue_cap_returns_503_with_retry_after(client, monkeypatch):
    from backtest_autopsy.api import state

    monkeypatch.setattr(state.settings, "max_queued_jobs", 0)
    csv = b"date,return\n" + b"".join(f"2020-01-{d:02d},{0.001 * (d % 5 - 2)}\n".encode() for d in range(1, 29))
    ds = client.post("/api/v1/datasets", files={"file": ("r.csv", csv, "text/csv")}).json()["dataset"]["id"]
    r = client.post("/api/v1/analyses", json={"dataset_id": ds, "kind": "returns"})
    assert r.status_code == 503 and r.headers.get("retry-after") == "120"


def test_benchmark_must_be_a_return_series(client):
    grid = b"date,a,b\n" + b"".join(f"2020-01-{d:02d},{0.001 * d},{-0.001 * d}\n".encode() for d in range(1, 29))
    g = client.post("/api/v1/trial-grids", files={"file": ("g.csv", grid, "text/csv")})
    assert g.status_code == 201
    csv = b"date,return\n" + b"".join(f"2020-01-{d:02d},{0.001 * (d % 5 - 2)}\n".encode() for d in range(1, 29))
    ds = client.post("/api/v1/datasets", files={"file": ("r.csv", csv, "text/csv")}).json()["dataset"]["id"]
    r = client.post("/api/v1/analyses", json={"dataset_id": ds, "kind": "returns", "benchmark_dataset_id": g.json()["dataset"]["id"]})
    assert r.status_code == 422 and "return series" in r.json()["detail"]


def test_purge_removes_orphaned_dataset_rows_but_keeps_used_ones(client):
    from backtest_autopsy.api import state
    from backtest_autopsy.db import Dataset, utcnow
    from backtest_autopsy.jobs import purge_expired

    csv = b"date,return\n" + b"".join(f"2020-01-{d:02d},{0.001 * (d % 5 - 2)}\n".encode() for d in range(1, 29))
    old = client.post("/api/v1/datasets", files={"file": ("old.csv", csv, "text/csv")}).json()["dataset"]["id"]
    kept = client.post("/api/v1/datasets", files={"file": ("kept.csv", csv, "text/csv")}).json()["dataset"]["id"]
    with state.db.Session() as s:
        for i in (old, kept):
            d = s.get(Dataset, i)
            d.created_at = utcnow() - timedelta(days=400)
            d.expires_at = utcnow() - timedelta(days=399)
        s.commit()
    out = purge_expired(state.db, 180, state.storage)
    assert out["files_purged"] == 2 and out["datasets_purged"] == 2
    assert client.get("/api/v1/datasets").json() == []
    # A fresh dataset whose file has expired but is younger than the result period stays listed.
    fresh = client.post("/api/v1/datasets", files={"file": ("f.csv", csv, "text/csv")}).json()["dataset"]["id"]
    with state.db.Session() as s:
        s.get(Dataset, fresh).expires_at = utcnow() - timedelta(days=1)
        s.commit()
    out = purge_expired(state.db, 180, state.storage)
    assert out["files_purged"] == 1 and out["datasets_purged"] == 0
    assert [d["id"] for d in client.get("/api/v1/datasets").json()] == [fresh]


def test_rate_limiter_forgets_idle_keys():
    from backtest_autopsy.security import RateLimiter

    rl = RateLimiter(5)
    rl.PRUNE_EVERY = 10**9  # sweep by hand below
    for i in range(500):
        rl.check(f"owner:{i}")
    assert len(rl.hits) == 500
    rl._prune(time.monotonic() + 61)
    assert len(rl.hits) == 0
    for _ in range(5):
        rl.check("owner:x")
    with pytest.raises(Exception):
        rl.check("owner:x")


def test_ml_probe_rows_are_capped_by_default():
    from backtest_autopsy.config import Settings

    assert Settings().ml_probe_max_rows == 20_000


def test_shared_sample_file_is_rebuilt_if_the_disk_was_cleared(client, tmp_path):
    # Free hosts clear local disk on restart while the database survives. A sample is synthetic and
    # deterministic, so its file is rebuilt (and its SHA-256 still matches the stored one).
    a = client.post("/api/v1/samples/severe-drawdown/run").json()
    assert _wait(client, a["id"])["status"] == "completed"
    ds = client.get("/api/v1/datasets").json()[0]
    for p in (tmp_path / "uploads").iterdir():
        p.unlink()
    r = client.post("/api/v1/analyses", json={"dataset_id": ds["id"], "kind": ds["kind"], "name": "after restart", "mapping": {}, "config": {"seed": 7}})
    assert r.status_code == 202, r.text
    assert _wait(client, r.json()["id"])["status"] == "completed"
    assert any(p.name.startswith("sample-severe-drawdown-") for p in (tmp_path / "uploads").iterdir())


def test_cleared_upload_fails_with_a_plain_message(client, tmp_path):
    rows = ["date,return"] + [f"2024-01-{d:02d},{0.001 * ((d % 5) - 2):.4f}" for d in range(1, 29)]
    up = client.post("/api/v1/datasets", files={"file": ("r.csv", "\n".join(rows).encode(), "text/csv")}, data={"kind": "returns"})
    assert up.status_code == 201, up.text
    for p in (tmp_path / "uploads").iterdir():
        p.unlink()
    r = client.post("/api/v1/analyses", json={"dataset_id": up.json()["dataset"]["id"], "kind": "returns", "name": "gone", "mapping": {}, "config": {}})
    assert r.status_code == 202, r.text
    done = _wait(client, r.json()["id"])
    assert done["status"] == "failed" and "no longer stored on the server" in done["error"] and "upload it again" in done["error"]
    v = client.post(f"/api/v1/datasets/{up.json()['dataset']['id']}/validate", json={"kind": "returns", "mapping": {}})
    assert v.status_code == 410 and "upload it again" in v.json()["detail"]


def test_reused_sample_runs_share_one_stored_result(client):
    from backtest_autopsy.api import app, state
    from backtest_autopsy.db import Analysis, ResultBlob
    from backtest_autopsy.jobs import purge_expired

    first = client.post("/api/v1/samples/severe-drawdown/run").json()
    assert _wait(client, first["id"])["status"] == "completed"
    copies = []
    for _ in range(2):
        with TestClient(app) as other:
            r = other.post("/api/v1/samples/severe-drawdown/run").json()
            assert r["status"] == "completed"
            d = other.get(f"/api/v1/analyses/{r['id']}").json()
            assert d["result"]["meta"]["analysis_id"] == r["id"]  # per-run fields applied on read
            assert d["result"]["meta"]["result_reused"]["original_generated_at"]
            assert other.get(f"/api/v1/analyses/{r['id']}/report.pdf").status_code == 200
            copies.append((other.cookies.get("ba_owner"), r["id"]))
    with state.db.Session() as s:
        rows = [s.get(Analysis, i) for _, i in copies]
        assert all(a.result_text is None and a.result_blob_id for a in rows)
        assert len({a.result_blob_id for a in rows}) == 1 and s.query(ResultBlob).count() == 1
    # The run that was copied can be deleted by its owner without breaking the copies.
    assert client.delete("/api/v1/me").status_code == 204
    with TestClient(app) as other:
        other.cookies.set("ba_owner", copies[0][0])
        assert other.get(f"/api/v1/analyses/{copies[0][1]}").json()["result"]["meta"]["analysis_id"] == copies[0][1]
    # Once nothing refers to the shared copy, the purge removes it.
    with state.db.Session() as s:
        for _, i in copies:
            s.delete(s.get(Analysis, i))
        s.commit()
    purge_expired(state.db, 7, state.storage)
    with state.db.Session() as s:
        assert s.query(ResultBlob).count() == 0


def test_an_audit_past_the_time_limit_is_stopped_with_a_message(client, monkeypatch):
    import backtest_autopsy.jobs as jobs
    from backtest_autopsy.api import state

    real = jobs.ingestion.ingest

    def slow(*a, **k):  # noqa: ANN002, ANN003
        time.sleep(1.2)
        return real(*a, **k)

    monkeypatch.setattr(jobs.ingestion, "ingest", slow)
    monkeypatch.setattr(state.jobs, "timeout_seconds", 1)
    rows = ["date,return"] + [f"2024-01-{d:02d},{0.001 * ((d % 5) - 2):.4f}" for d in range(1, 29)]
    up = client.post("/api/v1/datasets", files={"file": ("r.csv", "\n".join(rows).encode(), "text/csv")}, data={"kind": "returns"})
    r = client.post("/api/v1/analyses", json={"dataset_id": up.json()["dataset"]["id"], "kind": "returns", "name": "slow", "mapping": {}, "config": {}})
    done = _wait(client, r.json()["id"])
    assert done["status"] == "failed" and "was stopped" in done["error"]


def test_pdfs_are_rendered_once_and_cached(client, monkeypatch):
    import backtest_autopsy.api as api

    calls = []
    real = api.render_pdf
    monkeypatch.setattr(api, "render_pdf", lambda *a, **k: calls.append(1) or real(*a, **k))
    a = client.post("/api/v1/samples/severe-drawdown/run").json()
    assert _wait(client, a["id"])["status"] == "completed"
    p1 = client.get(f"/api/v1/analyses/{a['id']}/report.pdf")
    p2 = client.get(f"/api/v1/analyses/{a['id']}/report.pdf")
    assert p1.status_code == p2.status_code == 200 and p1.content == p2.content and len(calls) == 1
    tok = client.post(f"/api/v1/analyses/{a['id']}/share").json()["token"]
    assert client.get(f"/api/v1/shared/{tok}/report.pdf").status_code == 200 and len(calls) == 2  # redacted copy is separate
    assert client.delete(f"/api/v1/analyses/{a['id']}").status_code == 204
    assert not any(k[0] == a["id"] for k in api._pdf_cache)


def test_results_leave_the_database_only_when_opened(client):
    """A hosted database bills every byte it sends, and a stored result is hundreds of KB."""
    from sqlalchemy import event

    from backtest_autopsy import db as db_module
    from backtest_autopsy.api import app, state

    first = client.post("/api/v1/samples/severe-drawdown/run").json()
    assert _wait(client, first["id"])["status"] == "completed"
    db_module._blob_cache.clear()
    seen: list[str] = []

    def record(conn, cursor, statement, *args):  # noqa: ANN001, ANN002, ARG001
        seen.append(statement.split("FROM")[0] if statement.startswith("SELECT") else "")

    def reads() -> int:
        n = sum("result_text" in q or "result_blobs.text" in q for q in seen)
        seen.clear()
        return n

    with TestClient(app) as other:
        event.listen(state.db.engine, "before_cursor_execute", record)
        try:
            copy = other.post("/api/v1/samples/severe-drawdown/run").json()
            seen.clear()
            assert len(client.get("/api/v1/analyses").json()) == 1
            assert len(other.get("/api/v1/analyses").json()) == 1
            assert reads() == 0
            assert client.get(f"/api/v1/analyses/{first['id']}").json()["result"]["scores"]
            assert reads() == 1  # a visitor's own run is never cached
            one = other.get(f"/api/v1/analyses/{copy['id']}").json()["result"]
            assert reads() == 1
            two = other.get(f"/api/v1/analyses/{copy['id']}").json()["result"]
            assert reads() == 0 and one == two  # the shared synthetic copy is served from memory
        finally:
            event.remove(state.db.engine, "before_cursor_execute", record)
