import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "1000")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def wait(client, a_id, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = client.get(f"/api/v1/analyses/{a_id}").json()
        if r["status"] in ("completed", "failed"):
            return r
        time.sleep(0.2)
    raise AssertionError("analysis timed out")


def test_health_endpoints(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/ready").json()["status"] == "ready"
    r = client.get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_metrics_endpoint_backwards_compatible(client):
    r = client.post("/api/v1/metrics", json={"returns": [0.10, -0.10], "periods_per_year": 2})
    assert r.status_code == 200
    assert r.json()["total_return"] == pytest.approx(-0.01)
    assert r.json()["max_drawdown"] == pytest.approx(-0.1)
    assert client.post("/api/v1/metrics", json={"returns": [-1.01]}).status_code == 422


TRADES = b"""Trade ID,Symbol,Entry Time,Exit Time,Side,Quantity,Entry Price,Exit Price,Commission,Net P&L
""" + b"\n".join(
    f"{i},XYZ,2023-{1 + i // 28:02d}-{1 + i % 28:02d} 10:00,2023-{1 + i // 28:02d}-{1 + i % 28:02d} 15:00,long,100,{100 + i % 7:.2f},{100 + i % 7 + (1 if i % 3 else -1.5):.2f},1.00,{(100 * (1 if i % 3 else -1.5)) - 1:.2f}".encode()
    for i in range(300)
)


def test_upload_validate_analyse_report_delete(client):
    r = client.post("/api/v1/datasets", files={"file": ("my trades.csv", TRADES, "text/csv")})
    assert r.status_code == 201, r.text
    body = r.json()
    ds = body["dataset"]
    assert body["preview"]["detected_kind"] == "trades"
    assert body["preview"]["mapping"]["entry_time"] == "Entry Time"
    assert ds["name"] == "my trades.csv" and len(ds["sha256"]) == 64

    v = client.post(f"/api/v1/datasets/{ds['id']}/validate", json={"kind": "trades", "mapping": {}})
    assert v.status_code == 200
    assert v.json()["report"]["rows_usable"] == 300

    a = client.post("/api/v1/analyses", json={"dataset_id": ds["id"], "kind": "trades", "name": "Test", "config": {"n_simulations": 200}})
    assert a.status_code == 202, a.text
    res = wait(client, a.json()["id"])
    assert res["status"] == "completed", res.get("error")
    result = res["result"]
    assert result["performance"]["trades"]["n_trades"] == 300
    assert result["scores"]["outcome_label"]
    assert result["meta"]["dataset_fingerprint_sha256"] == ds["sha256"]
    assert all(f["threshold_basis"]["rule"] for f in result["findings"])

    pdf = client.get(f"/api/v1/analyses/{res['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and len(pdf.content) > 20_000

    stats = client.get("/api/v1/stats").json()
    assert stats["completed_audits"] == 1

    # share link exposes results without raw data
    sh = client.post(f"/api/v1/analyses/{res['id']}/share").json()
    other = TestClient(client.app)  # no cookie: a different visitor
    shared = other.get(f"/api/v1/shared/{sh['token']}")
    assert shared.status_code == 200
    assert "dataset_name" not in shared.json()["result"]["meta"]
    assert other.get(f"/api/v1/analyses/{res['id']}").status_code == 404  # owner scoping
    client.delete(f"/api/v1/analyses/{res['id']}/share")
    assert other.get(f"/api/v1/shared/{sh['token']}").status_code == 404  # revoked

    assert client.delete(f"/api/v1/datasets/{ds['id']}").status_code == 204
    assert client.get(f"/api/v1/analyses/{res['id']}").status_code == 404  # cascaded


@pytest.mark.parametrize("name,ctype,data,code", [
    ("evil.exe", "application/octet-stream", b"MZ\x90\x00", 415),
    ("data.csv", "text/csv", b"PK\x03\x04zip", 415),
    ("data.csv", "image/png", b"a,b\n1,2", 415),
    ("data.csv", "text/csv", b"", 422),
    ("data.csv", "text/csv", b"a\x00b,c\n", 415),
])
def test_upload_rejections(client, name, ctype, data, code):
    assert client.post("/api/v1/datasets", files={"file": (name, data, ctype)}).status_code == code


def test_path_traversal_filename_is_sanitised(client):
    r = client.post("/api/v1/datasets", files={"file": ("../../etc/passwd.csv", b"date,return\n2024-01-01,0.01\n2024-01-02,0.02\n", "text/csv")})
    assert r.status_code == 201
    assert r.json()["dataset"]["name"] == "passwd.csv"


def test_invalid_mapping_rejected(client):
    ds = client.post("/api/v1/datasets", files={"file": ("t.csv", TRADES, "text/csv")}).json()["dataset"]
    r = client.post(f"/api/v1/datasets/{ds['id']}/validate", json={"kind": "trades", "mapping": {"entry_time": "nope"}})
    assert r.status_code == 422


def test_sample_run_and_strategy_requires_config(client):
    samples = client.get("/api/v1/samples").json()
    assert {s["id"] for s in samples} >= {"robust-trend", "overfit-random-walk", "high-turnover", "severe-drawdown", "regime-dependent"}
    assert all(s["synthetic"] for s in samples)
    a = client.post("/api/v1/samples/regime-dependent/run").json()
    res = wait(client, a["id"])
    assert res["status"] == "completed"
    assert res["result"]["meta"]["synthetic"] is True
    ds_id = res["dataset_id"]
    r = client.post("/api/v1/analyses", json={"dataset_id": ds_id, "kind": "ohlcv", "config": {}})
    assert r.status_code == 422


def test_rate_limit(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "3")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        codes = [c.post("/api/v1/metrics", json={"returns": [0.01, 0.02]}).status_code for _ in range(5)]
    get_settings.cache_clear()
    assert codes[:3] == [200, 200, 200] and codes[3] == 429


def test_delete_everything(client):
    client.post("/api/v1/datasets", files={"file": ("t.csv", TRADES, "text/csv")})
    assert client.get("/api/v1/datasets").json()
    assert client.delete("/api/v1/me").status_code == 204
    assert client.get("/api/v1/datasets").json() == []


def test_client_ip_ignores_spoofed_forwarded_for():
    from backtest_autopsy.security import client_ip

    assert client_ip("10.0.0.5", None, 0) == "10.0.0.5"
    # Without trusted proxies the header is ignored entirely.
    assert client_ip("10.0.0.5", "1.2.3.4", 0) == "10.0.0.5"
    # One trusted proxy: take the last entry, ignore anything the client prepended.
    assert client_ip("10.0.0.5", "6.6.6.6, 203.0.113.9", 1) == "203.0.113.9"
    # Header shorter than the hop count: fall back to the peer.
    assert client_ip("10.0.0.5", "203.0.113.9", 2) == "10.0.0.5"


def test_rate_limit_is_per_forwarded_client(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.setenv("BA_TRUSTED_PROXY_HOPS", "1")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    body = {"returns": [0.01, 0.02]}
    with TestClient(app) as c:
        a = [c.post("/api/v1/metrics", json=body, headers={"x-forwarded-for": "198.51.100.1"}).status_code for _ in range(3)]
        b = c.post("/api/v1/metrics", json=body, headers={"x-forwarded-for": "198.51.100.2"}).status_code
    get_settings.cache_clear()
    assert a == [200, 200, 429]
    assert b == 200


def test_rate_limit_is_per_owner_cookie(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "2")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    body = {"returns": [0.01, 0.02]}
    with TestClient(app) as c1, TestClient(app) as c2:
        c1.cookies.set("ba_owner", "a" * 43)
        c2.cookies.set("ba_owner", "b" * 43)
        a = [c1.post("/api/v1/metrics", json=body).status_code for _ in range(3)]
        b = c2.post("/api/v1/metrics", json=body).status_code
    get_settings.cache_clear()
    assert a == [200, 200, 429]
    assert b == 200  # same IP, different owner: separate bucket


def test_migrations_create_schema_and_stamp_legacy_db(db_url):
    from sqlalchemy import inspect

    from backtest_autopsy.db import Base, Database

    from importlib.resources import files

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    db = Database(db_url)
    # A database created by the pre-migration create_all code (the 0001 schema, no
    # alembic_version table) is adopted and upgraded, not recreated.
    cfg = Config()
    cfg.set_main_option("script_location", str(files("backtest_autopsy") / "migrations"))
    with db.engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0001")
        conn.execute(text("DROP TABLE alembic_version"))
    assert "alembic_version" not in set(inspect(db.engine).get_table_names())
    assert db.migrate() == "0003"  # the newest revision
    assert db.migrate() == "0003"  # idempotent
    tables = set(inspect(db.engine).get_table_names())
    assert {"datasets", "analyses", "share_links", "audit_log", "rate_hits", "result_blobs", "alembic_version"} <= tables
    assert {"worker_id", "heartbeat_at", "attempts", "result_blob_id"} <= {c["name"] for c in inspect(db.engine).get_columns("analyses")}
    db.engine.dispose()


def test_migration_matches_models(db_url):
    """The migrated schema has no drift from the ORM models."""
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext

    from backtest_autopsy.db import Base, Database

    db = Database(db_url)
    db.migrate()
    with db.engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    db.engine.dispose()
    assert diff == []


def _grid_and_returns():
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2019-01-01", periods=400)
    g = pd.DataFrame({f"p{i}": rng.normal(0.0002, 0.01, 400) for i in range(12)}, index=idx)
    best = g.columns[int(np.argmax(g.mean() / g.std()))]
    grid = g.reset_index().rename(columns={"index": "date"}).to_csv(index=False).encode()
    rets = pd.DataFrame({"date": idx.strftime("%Y-%m-%d"), "return": g[best].to_numpy()}).to_csv(index=False).encode()
    return grid, rets, best


def test_trial_grid_upload_and_audit(client):
    grid, rets, best = _grid_and_returns()
    up = client.post("/api/v1/trial-grids", files={"file": ("grid.csv", grid, "text/csv")})
    assert up.status_code == 201, up.text
    body = up.json()
    assert body["dataset"]["kind"] == "trials" and body["summary"]["n_variants"] == 12
    g_id = body["dataset"]["id"]
    r_id = client.post("/api/v1/datasets", files={"file": ("r.csv", rets, "text/csv")}).json()["dataset"]["id"]
    # a grid cannot be validated or audited on its own, nor attached to an OHLCV audit
    assert client.post(f"/api/v1/datasets/{g_id}/validate", json={"kind": "returns"}).status_code == 422
    assert client.post("/api/v1/analyses", json={"dataset_id": g_id, "kind": "returns"}).status_code == 422
    # a normal dataset cannot pose as a grid
    assert client.post("/api/v1/analyses", json={"dataset_id": r_id, "kind": "returns", "trial_dataset_id": r_id}).status_code == 422
    a = client.post("/api/v1/analyses", json={"dataset_id": r_id, "kind": "returns", "trial_dataset_id": g_id, "config": {"selected_trial": best}})
    assert a.status_code == 202, a.text
    res = wait(client, a.json()["id"])
    assert res["status"] == "completed", res.get("error")
    ov = res["result"]["overfitting"]
    assert ov["pbo"] is not None and ov["trial_grid"]["selected"]["found"]
    ids = {f["check_id"] for f in res["result"]["findings"]}
    assert "grid_selection" in ids
    assert client.get(f"/api/v1/analyses/{a.json()['id']}/report.pdf").status_code == 200


def test_trial_grid_owner_scoped_and_rejects_bad_files(client):
    grid, _, _ = _grid_and_returns()
    g_id = client.post("/api/v1/trial-grids", files={"file": ("grid.csv", grid, "text/csv")}).json()["dataset"]["id"]
    r = client.post("/api/v1/trial-grids", files={"file": ("bad.csv", b"date,a\n2020-01-01,1\n", "text/csv")})
    assert r.status_code == 422
    client.cookies.clear()
    r_id = client.post("/api/v1/datasets", files={"file": ("t.csv", TRADES, "text/csv")}).json()["dataset"]["id"]
    resp = client.post("/api/v1/analyses", json={"dataset_id": r_id, "kind": "trades", "trial_dataset_id": g_id})
    assert resp.status_code == 404  # another owner's grid is invisible


def test_compare_audits(client):
    ids = []
    for sid in ("robust-trend", "overfit-random-walk"):
        r = client.post(f"/api/v1/samples/{sid}/run")
        assert r.status_code == 202, r.text
        ids.append(r.json()["id"])
    results = [wait(client, i, timeout=120) for i in ids]
    assert all(x["status"] == "completed" for x in results)
    cmp = client.get("/api/v1/compare", params={"ids": ",".join(ids)}).json()
    a, b = cmp["analyses"]
    # numbers are copied verbatim from each audit, never recomputed
    assert a["metrics"]["sharpe"] == results[0]["result"]["performance"]["timeseries"]["sharpe"]
    assert b["composite"] == results[1]["result"]["scores"]["composite"]
    assert a["outcome_label"] == "Strong Evidence" and b["outcome_label"] == "High Integrity Concerns"
    assert abs(a["growth"][0]["v"] - 1.0) < 1e-12
    assert any("different datasets" in n for n in cmp["notes"]) and any("SYNTHETIC" in n for n in cmp["notes"])
    pbo_row = next(c for c in cmp["checks"] if c["check_id"] == "pbo")
    assert set(pbo_row["severity"]) == set(ids)
    # validation and owner scoping
    assert client.get("/api/v1/compare", params={"ids": ids[0]}).status_code == 422
    client.cookies.clear()
    assert client.get("/api/v1/compare", params={"ids": ",".join(ids)}).status_code == 404


def test_demo_mode_allows_samples_only(tmp_path, monkeypatch, db_url):
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("BA_DEMO_MODE", "true")
    from backtest_autopsy.config import get_settings

    get_settings.cache_clear()
    from backtest_autopsy.api import app

    with TestClient(app) as c:
        assert c.get("/api/v1/meta").json()["demo_mode"] is True
        r = c.post("/api/v1/datasets", files={"file": ("t.csv", TRADES, "text/csv")})
        assert r.status_code == 403 and "demo" in r.json()["detail"]
        assert c.post("/api/v1/trial-grids", files={"file": ("g.csv", b"date,a,b\n", "text/csv")}).status_code == 403
        s = c.post("/api/v1/samples/severe-drawdown/run")
        assert s.status_code == 202
        assert wait(c, s.json()["id"], timeout=120)["status"] == "completed"
    get_settings.cache_clear()


def test_database_url_scheme_normalised(monkeypatch):
    from backtest_autopsy.config import Settings

    for raw in ("postgres://u:p@h:5432/d", "postgresql://u:p@h:5432/d"):
        assert Settings(database_url=raw).database_url == "postgresql+psycopg://u:p@h:5432/d"
    assert Settings(database_url="sqlite:///x.db").database_url == "sqlite:///x.db"


def test_multi_symbol_ohlcv_portfolio_audit(client):
    from autopsy_engine.synthetic import multi_asset_universe

    csv = multi_asset_universe(n=400, n_symbols=4).to_csv(index=False).encode()
    up = client.post("/api/v1/datasets", files={"file": ("synthetic_panel.csv", csv, "text/csv")})
    assert up.status_code == 201, up.text
    ds = up.json()["dataset"]
    v = client.post(f"/api/v1/datasets/{ds['id']}/validate", json={"kind": "ohlcv", "mapping": {}})
    assert v.status_code == 200, v.text
    assert any("equal-capital portfolio" in a for a in v.json()["report"]["assumptions"])
    a = client.post("/api/v1/analyses", json={"dataset_id": ds["id"], "kind": "ohlcv",
                                               "config": {"strategy": {"name": "sma_crossover", "params": {"fast": 10, "slow": 40}}, "n_simulations": 200}})
    assert a.status_code == 202, a.text
    res = wait(client, a.json()["id"], timeout=120)
    assert res["status"] == "completed", res.get("error")
    pf = res["result"]["portfolio"]
    assert pf["n_symbols"] == 4 and [x["symbol"] for x in pf["sleeves"] if x["ends_early"]] == ["SYN-04"]
    assert up.json()["preview"]["mapping"]["delisting_return"] == "delisting_return"
    assert {x["symbol"]: x["delisting_return"] for x in pf["sleeves"]}["SYN-04"] == -0.35
    assert "universe_history" in {f["check_id"] for f in res["result"]["findings"]}
    pdf = client.get(f"/api/v1/analyses/{res['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def _signals_csv(n: int = 260) -> bytes:
    import numpy as np

    rng = np.random.default_rng(3)
    y = rng.normal(size=n)
    rows = ["date,fwd_return,prediction,split,mom"]
    for i in range(n):
        day = (np.datetime64("2021-01-01") + np.timedelta64(i, "D")).astype(str)
        rows.append(f"{day},{y[i]:.6f},{0.5 * y[i] + rng.normal():.6f},{'train' if i < 180 else 'test'},{rng.normal():.6f}")
    return "\n".join(rows).encode()


def test_ml_signal_upload_audit_pdf_and_rules(client):
    r = client.post("/api/v1/datasets", files={"file": ("signals.csv", _signals_csv(), "text/csv")})
    assert r.status_code == 201, r.text
    ds = r.json()["dataset"]
    assert r.json()["preview"]["detected_kind"] == "signals"
    v = client.post(f"/api/v1/datasets/{ds['id']}/validate", json={"kind": "signals", "mapping": {"label": "fwd_return"}})
    assert v.status_code == 200, v.text
    assert v.json()["report"]["rows_usable"] == 260
    # benchmarks and trial grids do not apply to ML-signal audits
    assert client.post("/api/v1/analyses", json={"dataset_id": ds["id"], "kind": "signals", "benchmark_dataset_id": ds["id"]}).status_code == 422
    a = client.post("/api/v1/analyses", json={"dataset_id": ds["id"], "kind": "signals", "mapping": {"label": "fwd_return"}, "config": {"label_horizon": 1, "cv_folds": 5}})
    assert a.status_code == 202, a.text
    res = wait(client, a.json()["id"], timeout=120)
    assert res["status"] == "completed", res
    out = res["result"]
    assert out["meta"]["workflow"] == "ml_signal_audit" and out["ml"]["skill"]["scope"] == "test rows only"
    assert out["ml"]["skill"]["rank_ic"] > 0.2  # genuine skill built into the fixture
    pdf = client.get(f"/api/v1/analyses/{a.json()['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_ml_sample_runs(client):
    r = client.post("/api/v1/samples/leaky-ml-signal/run")
    assert r.status_code == 202, r.text
    res = wait(client, r.json()["id"], timeout=120)
    assert res["status"] == "completed" and res["result"]["meta"]["synthetic"] is True
    assert res["result"]["scores"]["outcome_label"] == "High Integrity Concerns"
    assert client.get(f"/api/v1/analyses/{r.json()['id']}/report.pdf").status_code == 200


def test_ml_panel_sample_runs_with_pdf(client):
    r = client.post("/api/v1/samples/ml-factor-panel/run")
    assert r.status_code == 202, r.text
    res = wait(client, r.json()["id"], timeout=180)
    assert res["status"] == "completed", res
    ml = res["result"]["ml"]
    assert ml["panel"] and ml["n_symbols"] == 60 and res["result"]["meta"]["synthetic"] is True
    pdf = client.get(f"/api/v1/analyses/{r.json()['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_membership_upload_attach_rules_and_sample(client):
    bad = client.post("/api/v1/membership-files", files={"file": ("m.csv", b"name,value\nA,1\n", "text/csv")})
    assert bad.status_code == 422
    good = client.post("/api/v1/membership-files", files={"file": ("m.csv", b"ticker,added,removed\nAAA,2020-01-01,\nBBB,2020-01-01,2021-01-01\n", "text/csv")})
    assert good.status_code == 201, good.text
    mid = good.json()["dataset"]["id"]
    assert good.json()["report"]["n_symbols"] == 2
    # a membership file cannot be audited alone, and does not apply to trade audits
    assert client.post("/api/v1/analyses", json={"dataset_id": mid, "kind": "signals"}).status_code == 422
    t_id = client.post("/api/v1/datasets", files={"file": ("t.csv", TRADES, "text/csv")}).json()["dataset"]["id"]
    assert client.post("/api/v1/analyses", json={"dataset_id": t_id, "kind": "trades", "membership_dataset_id": mid}).status_code == 422
    # the multi-asset sample ships with a synthetic membership file
    samples = {s["id"]: s for s in client.get("/api/v1/samples").json()}
    assert samples["multi-asset-universe"]["has_membership"] is True
    assert client.get("/api/v1/samples/multi-asset-universe/membership.csv").status_code == 200
    r = client.post("/api/v1/samples/multi-asset-universe/run")
    res = wait(client, r.json()["id"], timeout=180)
    assert res["status"] == "completed", res
    sev = {f["check_id"]: f["severity"] for f in res["result"]["findings"]}
    assert sev["universe_membership"] == "high" and "universe_lookahead" in sev
    assert client.get(f"/api/v1/analyses/{r.json()['id']}/report.pdf").status_code == 200
    client.cookies.clear()
    assert client.post("/api/v1/analyses", json={"dataset_id": t_id, "kind": "signals", "membership_dataset_id": mid}).status_code == 404  # another owner's files are invisible


def test_ranking_strategies_listed_and_sample_runs_with_pdf(client):
    st = {s["name"]: s for s in client.get("/api/v1/strategies").json()}
    assert st["xs_momentum"]["kind"] == "ranking" and st["sma_crossover"]["kind"] == "per_symbol"
    assert st["xs_momentum"]["defaults"]["top_n"] == 10
    r = client.post("/api/v1/samples/ranking-momentum/run")
    assert r.status_code == 202, r.text
    res = wait(client, r.json()["id"], timeout=180)
    assert res["status"] == "completed", res
    rk = res["result"]["ranking"]
    assert rk["n_symbols"] == 40 and rk["membership_enforced"] and "membership_effect" in rk
    pdf = client.get(f"/api/v1/analyses/{r.json()['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_ranking_strategy_on_single_symbol_fails_with_reason(client):
    rows = ["date,open,high,low,close,volume"] + [f"2020-{1 + i // 28:02d}-{1 + i % 28:02d},10,11,9,10.{i % 9},1000" for i in range(300)]
    d = client.post("/api/v1/datasets", files={"file": ("one.csv", "\n".join(rows).encode(), "text/csv")}).json()["dataset"]["id"]
    a = client.post("/api/v1/analyses", json={"dataset_id": d, "kind": "ohlcv", "config": {"strategy": {"name": "xs_momentum"}}})
    assert a.status_code == 202, a.text
    res = wait(client, a.json()["id"])
    assert res["status"] == "failed" and "multi-symbol" in (res.get("error") or res.get("error_message") or str(res))


def test_calibration_registry(client):
    r = client.get("/api/v1/calibration")
    assert r.status_code == 200
    body = r.json()
    assert body["version"] == client.get("/api/v1/meta").json()["calibration_version"]
    assert {t["basis"] for t in body["thresholds"]} <= {"published", "informed", "judgement"}
    assert all(c["reproduced"] is True for c in body["cases"])
    dsr = next(c for c in body["cases"] if c["id"] == "dsr_worked_example")
    assert abs(dsr["engine"]["dsr"] - 0.9004) < 1e-4
