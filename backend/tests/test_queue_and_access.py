"""Shared job queue, database rate limiter and cross-device access keys."""

from __future__ import annotations

import threading
import time
from datetime import timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backtest_autopsy.db import Analysis, Database, Dataset, utcnow
from backtest_autopsy.jobs import JobRunner
from backtest_autopsy.security import DatabaseRateLimiter, hash_token


@pytest.fixture()
def db(db_url):
    d = Database(db_url)
    d.migrate()
    yield d
    d.engine.dispose()


def _queued(db: Database, n: int, owner: str = "o" * 64) -> list[str]:
    ids = []
    with db.Session() as s:
        ds = Dataset(owner_hash=owner, display_name="x.csv", kind="returns", sha256="0" * 64, size_bytes=1, n_rows=1, n_columns=1,
                     storage_path=None, expires_at=utcnow() + timedelta(days=1))
        s.add(ds)
        s.flush()
        for i in range(n):
            a = Analysis(owner_hash=owner, dataset_id=ds.id, name=f"a{i}", workflow="returns_audit", request_json={}, created_at=utcnow() + timedelta(milliseconds=i))
            s.add(a)
            s.flush()
            ids.append(a.id)
        s.commit()
    return ids


def test_each_job_is_claimed_by_exactly_one_worker(db):
    ids = _queued(db, 40)
    runners = [JobRunner(db, 1, storage=None, start=False) for _ in range(6)]  # type: ignore[arg-type]
    claims: list[tuple[str, str]] = []
    lock = threading.Lock()

    errors: list[str] = []

    def grab(r: JobRunner) -> None:
        try:
            while (aid := r.claim_next()) is not None:
                with lock:
                    claims.append((r.worker_id, aid))
        except Exception as exc:  # noqa: BLE001 - surfaced by the assertion below, not swallowed
            with lock:
                errors.append(f"{type(exc).__name__}: {exc}")

    ts = [threading.Thread(target=grab, args=(r,)) for r in runners]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors  # a worker thread crashed (previously this showed up only as a missing claim)
    claimed = [aid for _, aid in claims]
    with db.Session() as s:
        assert s.query(Analysis).filter(Analysis.status == "queued").count() == 0
    assert sorted(claimed) == sorted(ids)  # every job once, none twice
    with db.Session() as s:
        rows = {a.id: a for a in s.query(Analysis).all()}
    for wid, aid in claims:
        assert rows[aid].status == "running" and rows[aid].worker_id == wid and rows[aid].attempts == 1


def test_claim_order_is_oldest_first(db):
    ids = _queued(db, 3)
    r = JobRunner(db, 1, storage=None, start=False)  # type: ignore[arg-type]
    assert [r.claim_next(), r.claim_next(), r.claim_next(), r.claim_next()] == [*ids, None]


def test_stale_job_is_retried_once_then_failed(db):
    (aid,) = _queued(db, 1)
    dead = JobRunner(db, 1, storage=None, start=False)  # type: ignore[arg-type]
    other = JobRunner(db, 1, storage=None, stale_seconds=60, start=False)  # type: ignore[arg-type]
    assert dead.claim_next() == aid

    def age(seconds: int) -> None:
        with db.Session() as s:
            s.get(Analysis, aid).heartbeat_at = utcnow() - timedelta(seconds=seconds)
            s.commit()

    age(30)
    assert other.reap_stale() == {"requeued": 0, "failed": 0}  # heartbeat still fresh
    age(300)
    assert other.reap_stale() == {"requeued": 1, "failed": 0}
    assert other.claim_next() == aid
    with db.Session() as s:
        assert s.get(Analysis, aid).attempts == 2
    age(300)
    assert dead.reap_stale() == {"requeued": 0, "failed": 1}
    with db.Session() as s:
        a = s.get(Analysis, aid)
        assert a.status == "failed" and "Interrupted twice" in a.error


def test_reaper_never_touches_a_live_job_of_its_own(db):
    (aid,) = _queued(db, 1)
    r = JobRunner(db, 1, storage=None, stale_seconds=60, start=False)  # type: ignore[arg-type]
    assert r.claim_next() == aid
    r._mine.add(aid)
    with db.Session() as s:
        s.get(Analysis, aid).heartbeat_at = utcnow() - timedelta(seconds=600)
        s.commit()
    assert r.reap_stale() == {"requeued": 0, "failed": 0}


def test_late_result_from_a_replaced_worker_is_discarded(db):
    (aid,) = _queued(db, 1)
    old = JobRunner(db, 1, storage=None, start=False)  # type: ignore[arg-type]
    new = JobRunner(db, 1, storage=None, start=False)  # type: ignore[arg-type]
    assert old.claim_next() == aid
    with db.Session() as s:
        a = s.get(Analysis, aid)
        a.status, a.worker_id = "queued", None
        s.commit()
    assert new.claim_next() == aid
    old._fail(aid, "stale worker")  # must not overwrite the new worker's job
    with db.Session() as s:
        a = s.get(Analysis, aid)
        assert a.status == "running" and a.worker_id == new.worker_id and a.error is None


def test_database_rate_limiter_is_shared_between_instances(db):
    a, b = DatabaseRateLimiter(5, db), DatabaseRateLimiter(5, db)
    for i in range(5):
        (a if i % 2 else b).check("ip:1.2.3.4")
    with pytest.raises(HTTPException) as e:
        a.check("ip:1.2.3.4")
    assert e.value.status_code == 429
    b.check("ip:5.6.7.8")  # other keys are unaffected


@pytest.fixture()
def client(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("BA_RATE_LIMIT_BACKEND", "database")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def _wait(c: TestClient, aid: str) -> dict:
    t0 = time.time()
    while time.time() - t0 < 60:
        r = c.get(f"/api/v1/analyses/{aid}").json()
        if r["status"] in ("completed", "failed"):
            return r
        time.sleep(0.2)
    raise AssertionError("timed out")


def test_access_key_moves_audits_between_devices_and_rotation_revokes(client):
    from backtest_autopsy.api import app

    a = client.post("/api/v1/samples/robust-trend/run").json()
    assert _wait(client, a["id"])["status"] == "completed"
    key = client.post("/api/v1/access-key/reveal").json()
    assert key["analyses"] == 1 and len(key["key"]) >= 40
    assert client.post("/api/v1/access-key/reveal").headers["Cache-Control"] == "no-store"

    with TestClient(app) as phone:  # a second device with its own cookie
        assert phone.get("/api/v1/analyses").json() == []
        bad = phone.post("/api/v1/access-key/use", json={"key": "x" * 43})
        assert bad.status_code == 404  # unknown key: not switched
        assert phone.post("/api/v1/access-key/use", json={"key": "bad key!" * 6}).status_code == 422
        ok = phone.post("/api/v1/access-key/use", json={"key": key["key"]})
        assert ok.status_code == 200 and ok.json()["analyses"] == 1
        assert [x["id"] for x in phone.get("/api/v1/analyses").json()] == [a["id"]]

        rot = client.post("/api/v1/access-key/rotate").json()
        assert rot["key"] != key["key"] and rot["analyses"] == 1
        assert phone.get("/api/v1/analyses").json() == []  # old key revoked everywhere
        assert phone.post("/api/v1/access-key/use", json={"key": key["key"]}).status_code == 404
    assert [x["id"] for x in client.get("/api/v1/analyses").json()] == [a["id"]]
    assert hash_token(rot["key"]) != hash_token(key["key"])


def test_cross_site_writes_are_refused(client):
    from backtest_autopsy.security import same_origin_request

    assert same_origin_request("same-origin", "http://localhost:3000", set())
    assert same_origin_request(None, "http://localhost:3000", {"http://localhost:3000"})
    assert not same_origin_request("cross-site", "https://evil.example", {"http://localhost:3000"})
    assert not same_origin_request(None, "https://evil.example", {"http://localhost:3000"})
    assert not same_origin_request(None, "null", {"http://localhost:3000"})
    assert same_origin_request(None, None, set())

    before = client.post("/api/v1/access-key/reveal").json()["key"]
    for path in ("/api/v1/access-key/rotate", "/api/v1/samples/robust-trend/run", "/api/v1/access-key/reveal"):
        r = client.post(path, headers={"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"})
        assert r.status_code == 403 and "set-cookie" not in r.headers
    r = client.delete("/api/v1/me", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert client.post("/api/v1/access-key/reveal", headers={"Sec-Fetch-Site": "same-origin"}).json()["key"] == before


def test_server_caps_the_ml_probe_rows(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_ML_PROBE_MAX_ROWS", "6000")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        a = c.post("/api/v1/samples/ml-factor-panel/run").json()
        r = _wait(c, a["id"])
    get_settings.cache_clear()
    assert r["status"] == "completed"
    assert r["result"]["meta"]["config"]["ml_probe_max_rows"] == 6000


def test_sample_result_is_reused_for_an_identical_run(client):  # noqa: F811
    from test_api import wait

    first = client.post("/api/v1/samples/robust-trend/run")
    assert first.status_code == 202
    r1 = wait(client, first.json()["id"])
    assert r1["status"] == "completed"
    assert "result_reused" not in r1["result"]["meta"]

    other = TestClient(client.app)  # a different visitor
    second = other.post("/api/v1/samples/robust-trend/run", headers={"Sec-Fetch-Site": "same-origin"})
    assert second.status_code == 202
    s2 = second.json()
    assert s2["status"] == "completed" and s2["id"] != r1["id"]  # instant, and the visitor's own record
    r2 = other.get(f"/api/v1/analyses/{s2['id']}").json()
    m1, m2 = r1["result"]["meta"], r2["result"]["meta"]
    assert m2["analysis_id"] == s2["id"] and m2["result_reused"]["original_generated_at"] == m1["generated_at"]
    assert m2["config_hash_sha256"] == m1["config_hash_sha256"] and m2["dataset_fingerprint_sha256"] == m1["dataset_fingerprint_sha256"]
    assert r2["result"]["scores"] == r1["result"]["scores"] and r2["result"]["findings"] == r1["result"]["findings"]
    assert other.get(f"/api/v1/analyses/{s2['id']}/report.pdf").status_code == 200
    # The first visitor's record is untouched and still private.
    assert other.get(f"/api/v1/analyses/{r1['id']}").status_code == 404


def test_own_audit_of_a_sample_file_is_never_reused(client):  # noqa: F811
    from test_api import wait

    r1 = wait(client, client.post("/api/v1/samples/robust-trend/run").json()["id"])
    ds_id = r1["dataset_id"]
    body = {"dataset_id": ds_id, "kind": "ohlcv", "name": "custom", "config": r1["result"]["meta"]["config"]}
    a = client.post("/api/v1/analyses", json=body)
    assert a.status_code == 202 and a.json()["status"] == "queued"  # computed, not copied


def _counting_runner(db, monkeypatch, **kw):
    r = JobRunner(db, 1, storage=None, stale_seconds=0, poll_seconds=0.01, idle_after_seconds=0.1, start=False, **kw)  # type: ignore[arg-type]
    seen = {"claims": 0}
    ran: list[str] = []
    real = r.claim_next

    def claim():
        seen["claims"] += 1
        return real()

    def run(aid: str) -> None:
        ran.append(aid)
        with db.Session() as s:
            s.get(Analysis, aid).status = "completed"
            s.commit()

    monkeypatch.setattr(r, "claim_next", claim)
    monkeypatch.setattr(r, "_run", run)
    return r, seen, ran


def _until(cond, seconds: float = 5.0) -> bool:
    end = time.monotonic() + seconds
    while not cond() and time.monotonic() < end:
        time.sleep(0.01)
    return bool(cond())


def test_idle_runner_leaves_the_database_alone_but_starts_new_jobs_at_once(db, monkeypatch):
    r, seen, ran = _counting_runner(db, monkeypatch, idle_poll_seconds=60)
    r.start()
    try:
        time.sleep(0.6)
        settled = seen["claims"]
        time.sleep(0.5)
        assert seen["claims"] == settled  # idle: no more queries
        (aid,) = _queued(db, 1)
        r.submit(aid)
        assert _until(lambda: ran == [aid])  # far sooner than the 60 s idle interval
    finally:
        r.stop()


def test_runner_does_not_go_idle_while_another_workers_job_is_unfinished(db, monkeypatch):
    (aid,) = _queued(db, 1)
    with db.Session() as s:  # running elsewhere, heartbeat in the future so it is never stale here
        a = s.get(Analysis, aid)
        a.status, a.worker_id, a.heartbeat_at = "running", "other", utcnow() + timedelta(hours=1)
        s.commit()
    r, seen, _ = _counting_runner(db, monkeypatch, idle_poll_seconds=60)
    r.start()
    try:
        time.sleep(0.4)
        before = seen["claims"]
        assert _until(lambda: seen["claims"] > before + 3)
    finally:
        r.stop()


def test_runner_keeps_polling_by_default(db, monkeypatch):
    r, seen, _ = _counting_runner(db, monkeypatch)
    r.start()
    try:
        time.sleep(0.3)
        before = seen["claims"]
        assert _until(lambda: seen["claims"] > before + 3)
    finally:
        r.stop()
