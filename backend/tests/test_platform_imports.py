"""Uploading platform exports end to end (hand-built fixtures in each platform's documented layout)."""

import numpy as np

from test_api import client, wait  # noqa: F401  (fixture reuse)


def _tv_csv(n: int = 40) -> bytes:
    """A TradingView-style List of trades: n alternating long/short trades, newest first, exit row first."""
    rng = np.random.default_rng(7)
    lines = ["Trade #,Type,Signal,Date/Time,Price USD,Contracts,Profit USD,Profit %,Cum. Profit USD"]
    out = []
    for i in range(1, n + 1):
        side = "long" if i % 2 else "short"
        entry = 100 + rng.normal(0, 2)
        exit_ = entry + rng.normal(0.3, 2)
        qty = 10
        gross = (exit_ - entry) * qty * (1 if side == "long" else -1)
        day = 1 + i // 2
        out.append(f"{i},Exit {side},X,2024-{1 + day // 28:02d}-{1 + day % 28:02d} 15:00,{exit_:.4f},{qty},{gross:.4f},0.0,0.0")
        out.append(f"{i},Entry {side},E,2024-{1 + day // 28:02d}-{1 + day % 28:02d} 09:30,{entry:.4f},{qty},{gross:.4f},0.0,0.0")
    blocks = [out[k:k + 2] for k in range(0, len(out), 2)][::-1]  # newest trade first, exit row before entry
    return ("\n".join(lines + [row for b in blocks for row in b]) + "\n").encode()


MT5_HTML = (
    "<html><body><table>"
    "<tr><th colspan=13><b>Deals</b></th></tr>"
    "<tr><td>Time</td><td>Deal</td><td>Symbol</td><td>Type</td><td>Direction</td><td>Volume</td><td>Price</td><td>Order</td>"
    "<td>Commission</td><td>Swap</td><td>Profit</td><td>Balance</td><td>Comment</td></tr>"
    "<tr><td>2024.01.02 00:00:00</td><td>1</td><td></td><td>balance</td><td></td><td></td><td></td><td></td><td>0</td><td>0</td><td>10000</td><td>10000</td><td></td></tr>"
    "<tr><td>2024.01.02 10:00:00</td><td>2</td><td>EURUSD</td><td>buy</td><td>in</td><td>1.00</td><td>1.10000</td><td>2</td><td>-7.00</td><td>0</td><td>0</td><td>9993</td><td></td></tr>"
    "<tr><td>2024.01.03 10:00:00</td><td>3</td><td>EURUSD</td><td>sell</td><td>out</td><td>1.00</td><td>1.10500</td><td>3</td><td>-7.00</td><td>0</td><td>500.00</td><td>10486</td><td></td></tr>"
    "</table></body></html>"
)


def test_tradingview_upload_is_recognised_and_audited(client):  # noqa: F811
    r = client.post("/api/v1/datasets", files={"file": ("tv.csv", _tv_csv(), "text/csv")}, data={"kind": "trades"})
    assert r.status_code == 201, r.text
    pv = r.json()["preview"]
    assert pv["source_format"] == "tradingview" and pv["n_rows"] == 40
    assert pv["mapping"]["net_pnl"] == "net_pnl" and pv["mapping"]["direction"] == "direction"
    a = client.post("/api/v1/analyses", json={"dataset_id": r.json()["dataset"]["id"], "kind": "trades", "name": "TV", "config": {"n_simulations": 200}})
    res = wait(client, a.json()["id"])
    assert res["status"] == "completed", res.get("error")
    ing = res["result"]["meta"]["ingestion"]
    assert ing["source_format"] == "tradingview" and ing["source_rows"] == 80
    assert any("80 source rows became 40 trades" in w for w in ing["warnings"])
    assert res["result"]["performance"]["trades"]["n_trades"] == 40
    pdf = client.get(f"/api/v1/analyses/{res['id']}/report.pdf")
    assert pdf.status_code == 200


def test_mt5_utf16_html_report_is_accepted(client):  # noqa: F811
    r = client.post("/api/v1/datasets", files={"file": ("ReportTester.htm", MT5_HTML.encode("utf-16"), "text/html")})
    assert r.status_code == 201, r.text
    pv = r.json()["preview"]
    assert pv["source_format"] == "metatrader5" and pv["n_rows"] == 1 and pv["delimiter"] == "html"
    # 500 profit - 7 - 7 commission = 486 net, matching the balance change.
    assert float(pv["rows"][0]["net_pnl"]) == 486.0


def test_other_html_and_binary_are_still_rejected(client):  # noqa: F811
    r = client.post("/api/v1/datasets", files={"file": ("page.html", b"<html><body><p>hi</p></body></html>", "text/html")})
    assert r.status_code == 422 and "not a recognised report" in r.json()["detail"]
    r = client.post("/api/v1/datasets", files={"file": ("x.csv", b"a\x00b,c\n", "text/csv")})
    assert r.status_code == 415


def test_weighting_is_rejected_for_per_symbol_strategies_at_the_api(client):  # noqa: F811
    ds = client.post("/api/v1/samples/robust-trend/run").json()["dataset_id"]
    body = {"dataset_id": ds, "kind": "ohlcv", "name": "x", "config": {"strategy": {"name": "sma_crossover", "weighting": "rank"}}}
    r = client.post("/api/v1/analyses", json=body)
    assert r.status_code == 422 and "ranking strategies only" in r.text


def test_mt5_report_figures_reach_the_stored_audit(client):  # noqa: F811
    """The server runs the pipeline its own way, so the report's own figures are checked end to end."""
    html = MT5_HTML.replace("<table>", "<table><tr><td>Equity Drawdown Relative:</td><td>14.10% (1 410.00)</td></tr>", 1)
    r = client.post("/api/v1/datasets", files={"file": ("ReportTester.htm", html.encode("utf-16"), "text/html")})
    assert r.status_code == 201, r.text
    a = client.post("/api/v1/analyses", json={"dataset_id": r.json()["dataset"]["id"], "kind": "trades", "name": "MT5", "config": {"n_simulations": 200}})
    res = wait(client, a.json()["id"])
    assert res["status"] == "completed", res.get("error")
    ol = res["result"]["risk"]["open_loss"]
    assert ol["capital_used"] == 10000.0 and ol["drawdown_including_open"] == -0.141
    assert res["result"]["performance"]["initial_capital"] == 10000.0
    finding = next(f for f in res["result"]["findings"] if f["check_id"] == "open_loss")
    assert finding["severity"] == "high" and res["result"]["scores"]["composite"] <= 50
    assert client.get(f"/api/v1/analyses/{res['id']}/report.pdf").status_code == 200


def test_last_changed_date_is_compared_and_printed(client):  # noqa: F811
    r = client.post("/api/v1/datasets", files={"file": ("tv.csv", _tv_csv(80), "text/csv")}, data={"kind": "trades"})
    body = {"dataset_id": r.json()["dataset"]["id"], "kind": "trades", "name": "TV", "config": {"n_simulations": 200, "last_changed": "2024-01-21"}}
    res = wait(client, client.post("/api/v1/analyses", json=body).json()["id"])
    assert res["status"] == "completed", res.get("error")
    sc = res["result"]["robustness"]["since_change"]
    assert sc["available"] and sc["last_changed"] == "2024-01-21" and sc["trades_before"] + sc["trades_after"] == 80
    assert client.get(f"/api/v1/analyses/{res['id']}/report.pdf").status_code == 200
    body["config"]["last_changed"] = "not a date"
    assert client.post("/api/v1/analyses", json=body).status_code == 422


def test_live_account_file_is_compared_with_the_backtest(client):  # noqa: F811
    upload = lambda name, raw: client.post("/api/v1/datasets", files={"file": (name, raw, "text/csv")}, data={"kind": "trades"}).json()["dataset"]["id"]  # noqa: E731
    bt, live = upload("bt.csv", _tv_csv(60)), upload("live.csv", _tv_csv(50))
    body = {"dataset_id": bt, "live_dataset_id": live, "kind": "trades", "name": "Live", "config": {"n_simulations": 200}}
    res = wait(client, client.post("/api/v1/analyses", json=body).json()["id"])
    assert res["status"] == "completed", res.get("error")
    lc = res["result"]["live_check"]
    assert lc["available"] and lc["file"]["rows_usable"] == 50
    assert abs(lc["live_net"] - lc["expected_net"] - sum(lc["gap"].values())) < 1e-6
    assert client.get(f"/api/v1/analyses/{res['id']}/report.pdf").status_code == 200
    body["live_dataset_id"] = "missing"
    assert client.post("/api/v1/analyses", json=body).status_code == 404
