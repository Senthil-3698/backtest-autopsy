import json

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import ingestion, scoring, validation
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.schemas import CostConfig, Dimension, Finding, Severity
from autopsy_engine.strategies import STRATEGIES, generate_targets, simulate
from autopsy_engine.synthetic import SAMPLES, ohlcv_from_returns, sample_csv


def _bars(n=600, seed=0):
    rng = np.random.default_rng(seed)
    df = ohlcv_from_returns(rng.normal(0.0003, 0.012, n), rng)
    ing = ingestion.ingest(df.to_csv(index=False).encode(), "ohlcv")
    b, _ = validation.validate_ohlcv(ing.frame, ing.mapping)
    return b


@pytest.mark.parametrize("name", [k for k, v in STRATEGIES.items() if v.kind == "per_symbol"])
def test_no_lookahead_future_changes_do_not_alter_past_signals(name):
    bars = _bars()
    params = STRATEGIES[name].defaults
    base = generate_targets(name, bars, params, True)
    cut = 400
    shocked = bars.copy()
    shocked.iloc[cut + 1 :, :4] *= 3.0  # rewrite the future
    after = generate_targets(name, shocked, params, True)
    np.testing.assert_array_equal(base[: cut + 1], after[: cut + 1])


def test_simulator_next_bar_execution_and_accounting():
    bars = _bars(300, 1)
    target = np.zeros(len(bars))
    target[10:50] = 1.0  # decided at close of bar 10 -> filled at open of bar 11
    target[100:150] = -1.0
    sim = simulate(bars, target, CostConfig(commission_bps=3, slippage_bps=2, fixed_per_trade=1.0), 100_000)
    t = sim.trades
    assert len(t) == 2
    assert t.loc[0, "entry_time"] == bars.index[11]
    assert t.loc[0, "entry_price"] == pytest.approx(bars["open"].iloc[11] * 1.0002)
    assert t.loc[0, "exit_time"] == bars.index[51]
    assert t.loc[1, "direction"] == "short"
    # Accounting identity: flat at end -> final equity = capital + sum of net P&L
    assert sim.equity.iloc[-1] == pytest.approx(100_000 + t["net_pnl"].sum(), rel=1e-10)
    assert sim.total_commission == pytest.approx(t["commission"].sum(), rel=1e-10)


def test_simulator_buy_and_hold_zero_cost():
    bars = _bars(200, 2)
    sim = simulate(bars, np.ones(len(bars)), CostConfig(), 1000.0)
    expected = 1000.0 * bars["close"].iloc[-1] / bars["open"].iloc[1]
    assert sim.equity.iloc[-1] == pytest.approx(expected, rel=1e-10)
    assert sim.open_position is not None and len(sim.trades) == 0


DIRTY = b"""Trade ID;Ticker;Entry Date;Exit Date;Side;Qty;Entry Price;Exit Price;Net P&L
1;AAA;2024-01-02;2024-01-05;BUY;100;10.00;11.00;100.00
2;AAA;2024-01-08;2024-01-03;BUY;100;10.00;11.00;100.00
3;BBB;not a date;2024-01-10;SELL;50;20.00;19.00;50.00
4;BBB;2024-01-11;2024-01-12;SELL;50;20.00;21.00;(50.00)
5;CCC;2024-01-15;2024-01-16;sideways;10;5;6;10
6;CCC;2024-01-17;2024-01-18;LONG;10;5;6;999
"""


def test_validation_never_silently_drops_rows():
    ing = ingestion.ingest(DIRTY)
    assert ing.kind == "trades" and ing.delimiter == ";"
    clean, rep = validation.validate_trades(ing.frame, ing.mapping)
    d = rep.to_dict()
    assert d["rows_received"] == 6
    assert d["rows_usable"] + d["rows_excluded"] == 6
    assert d["issue_counts"]["exit_before_entry"] == 1
    assert d["issue_counts"]["invalid_timestamp"] == 1
    assert d["issue_counts"]["unknown_direction"] == 1
    assert d["issue_counts"]["price_pnl_mismatch"] == 1  # row 6 reports 999 instead of 10
    row4 = clean[clean["trade_id"] == "4"].iloc[0]
    assert row4["net_pnl"] == -50.0 and row4["direction"] == "short"  # accounting negative parsed


def test_column_mapping_detects_common_headers():
    cols = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]
    kind, _ = ingestion.detect_kind(cols)
    m, _ = ingestion.suggest_mapping(cols, "ohlcv")
    assert kind == "ohlcv" and m["adj_close"] == "Adj Close" and m["close"] == "Close"


def test_percent_returns_detected():
    raw = "date,ret\n" + "\n".join(f"2024-01-{d:02d},{x}%" for d, x in zip(range(1, 11), [1, -2, 0.5, 1, 0, 2, -1, 1, 0.3, 0.2]))
    ing = ingestion.ingest(raw.encode(), "returns")
    df, rep = validation.validate_returns(ing.frame, ing.mapping)
    assert df["return"].iloc[0] == pytest.approx(0.01)
    assert rep.assumptions


def test_binary_and_empty_files_rejected():
    with pytest.raises(ingestion.IngestionError):
        ingestion.ingest(b"\x00\x01\x02binary")
    with pytest.raises(ingestion.IngestionError):
        ingestion.ingest(b"   ")


def _finding(sev, cid="x", dim=Dimension.DATA_INTEGRITY):
    return Finding(check_id=cid, title="t", category="c", dimension=dim, severity=sev, technical="", plain_english="")


def test_scoring_rules():
    assert scoring.score([_finding(Severity.CRITICAL), _finding(Severity.NONE_DETECTED)])["outcome_label"] == "High Integrity Concerns"
    assert scoring.score([_finding(Severity.UNABLE)] * 3 + [_finding(Severity.NONE_DETECTED)])["outcome_label"] == "Insufficient Evidence"
    no_oos = scoring.score([_finding(Severity.NONE_DETECTED)] * 5)
    assert no_oos["outcome_label"] == "Conditional Evidence"  # strong requires a passed OOS test
    strong = scoring.score([_finding(Severity.NONE_DETECTED)] * 5 + [_finding(Severity.NONE_DETECTED, "walk_forward", Dimension.OOS_ROBUSTNESS)])
    assert strong["outcome_label"] == "Strong Evidence"
    # Unable-to-assess lowers coverage, never the score
    s = scoring.score([_finding(Severity.NONE_DETECTED), _finding(Severity.UNABLE)])
    assert s["composite"] == 100 and s["coverage"] == 0.5


EXPECTED = {
    "robust-trend": "Strong Evidence",
    "overfit-random-walk": "High Integrity Concerns",
    "high-turnover": "High Integrity Concerns",
    "severe-drawdown": "High Integrity Concerns",
    "regime-dependent": "Insufficient Evidence",
    "multi-asset-universe": "High Integrity Concerns",  # tail risk + trade concentration (delisting jumps)
    "leaky-ml-signal": "High Integrity Concerns",  # no held-out skill, OOS collapse, shuffled-CV inflation
    "ml-factor-panel": "Strong Evidence",  # genuine held-out cross-sectional edge; data still exposed to shuffled-CV leakage
    "ranking-momentum": "Conditional Evidence",  # without its membership file; with it (as the app runs it) High Integrity Concerns, see test_ranking.py
}


@pytest.mark.parametrize("sid", list(SAMPLES))
def test_sample_audits_tell_their_story(sid):
    s = SAMPLES[sid]
    out = run_pipeline(sample_csv(sid), s.kind, None, s.config)
    json.dumps(out)  # fully serialisable
    assert out["scores"]["outcome_label"] == EXPECTED[sid]
    sev = {f["check_id"]: f["severity"] for f in out["findings"]}
    if sid == "overfit-random-walk":
        assert sev["pbo"] in ("high", "critical")
    if sid == "high-turnover":
        assert sev["cost_sensitivity"] in ("high", "critical") and sev["costs_declared"] == "high"
    if sid == "severe-drawdown":
        assert sev["drawdown"] in ("high", "critical") and sev["claimed_metrics"] in ("high", "critical")
    if sid == "regime-dependent":
        assert sev["regime_dependence"] == "high"
    if sid == "multi-asset-universe":
        assert out["portfolio"]["n_symbols"] == 10 and sev["universe_history"] == "none_detected"  # every dropped stock has a delisting return
        assert sev["trade_concentration"] == "high" and sev["tail_risk"] == "high"
        assert sorted(x["symbol"] for x in out["portfolio"]["sleeves"] if x["ends_early"]) == ["SYN-04", "SYN-08"]
    if sid == "leaky-ml-signal":
        assert out["meta"]["workflow"] == "ml_signal_audit"
        assert sev["ml_predictive_skill"] == "high" and sev["ml_oos_decay"] == "high"
        assert sev["ml_cv_leakage"] == "high" and sev["ml_feature_leakage"] in ("moderate", "high")
        assert sev["ml_label_overlap"] in ("low", "moderate") and sev["look_ahead"] == "unable_to_assess"
        assert out["ml"]["feature_screen"][0]["feature"] == "price_change_8d"
        assert out["ml"]["cv_probe"]["excluding_flagged"]["excluded"] == ["price_change_8d"]
    if sid == "ml-factor-panel":
        m = out["ml"]
        assert m["panel"] and m["n_symbols"] == 60 and m["skill"]["out_of_sample"] and m["skill"]["rank_ic"] > 0.02
        assert sev["ml_predictive_skill"] == "none_detected" and sev["ml_oos_decay"] == "none_detected"
        assert sev["ml_cv_leakage"] in ("moderate", "high") and sev["ml_label_overlap"] == "moderate"
        assert sev["ml_feature_leakage"] == "none_detected" and "sampling" in m["cv_probe"]
        assert m["skill"]["naive"]["p_value"] < m["skill"]["p_value"]  # overlap-aware inference is more conservative
    if sid == "robust-trend":
        assert sev["walk_forward"] == "none_detected" and sev["look_ahead"] == "none_detected"


def test_analysis_is_deterministic():
    s = SAMPLES["high-turnover"]
    a = run_pipeline(sample_csv(s.id), s.kind, None, s.config)
    b = run_pipeline(sample_csv(s.id), s.kind, None, s.config)
    a["meta"].pop("generated_at"), b["meta"].pop("generated_at")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
