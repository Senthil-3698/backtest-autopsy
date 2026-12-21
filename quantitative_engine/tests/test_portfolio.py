"""Multi-asset OHLCV portfolio audits: equal-capital sleeves on a union calendar."""

import json

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import bias, validation
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.schemas import CostConfig, Severity
from autopsy_engine.strategies import generate_targets, portfolio
from autopsy_engine.strategies.simulator import simulate
from autopsy_engine.synthetic import multi_asset_universe, ohlcv_from_returns

ZERO = CostConfig(commission_bps=0, slippage_bps=0, fixed_per_trade=0)


def _bars(close, idx, sym):
    c = np.asarray(close, float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "symbol": sym}, index=pd.DatetimeIndex(idx, name="timestamp"))


def test_hand_checked_two_sleeves_with_late_start_and_early_end():
    days = pd.bdate_range("2021-01-04", periods=30)
    a = _bars(100 + np.arange(30), days, "A")  # trades on every day
    b = _bars(50 * 1.01 ** np.arange(20), days[5:25], "B")  # starts on day 5, ends on day 24
    panel = portfolio.split_panel(pd.concat([a, b]))
    assert panel.symbols == ["A", "B"] and len(panel.calendar) == 30
    long = {s: np.ones(len(panel.bars[s])) for s in panel.symbols}
    ps = portfolio.simulate_portfolio(panel, long, ZERO, 1000.0, 1.0, 252.0)
    eq = ps.sim.equity
    # Sleeve A: 500 invested at the open of day 1 (= 101); marked at each close.
    va = 500.0 / 101 * (100 + np.arange(30.0))
    va[0] = 500.0
    # Sleeve B: cash 500 until its first bar (day 5), long from the open of its second bar (day 6),
    # frozen at its last close (day 24) afterwards.
    pb = 50 * 1.01 ** np.arange(20)
    vb = np.full(30, 500.0)
    vb[6:25] = 500.0 / pb[1] * pb[1:]
    vb[25:] = vb[24]
    np.testing.assert_allclose(eq.to_numpy(), va + vb, rtol=1e-12)
    sb = {x["symbol"]: x for x in ps.sleeves}["B"]
    assert sb["starts_late"] and sb["ends_early"] and sb["bars_after_end"] == 5 and sb["open_at_end"]
    assert sb["contribution"] == pytest.approx((vb[-1] - 500) / 1000)
    assert ps.sim.open_position is None and any("frozen at the last close" in n for n in ps.sim.notes)
    # exposure = mean share of sleeves holding a position over bars 1..29
    held = np.ones(29) + ((np.arange(1, 30) >= 6) & (np.arange(1, 30) <= 24))
    assert ps.sim.exposure == pytest.approx(np.mean(held / 2))


def test_portfolio_equals_sum_of_independent_simulations_with_costs():
    rng = np.random.default_rng(4)
    frames = []
    for k, n in enumerate((300, 260)):
        f = ohlcv_from_returns(rng.normal(0, 0.01, n), rng, idx=pd.bdate_range("2020-01-01", periods=n))
        frames.append(f.assign(symbol=f"S{k}").assign(date=pd.to_datetime(f["date"])).set_index("date"))
    bars = pd.concat(frames)
    panel = portfolio.split_panel(bars)
    costs = CostConfig(commission_bps=3, slippage_bps=4, fixed_per_trade=1)
    tg = {s: np.sign(np.sin(np.arange(len(panel.bars[s])) / 7.0)) for s in panel.symbols}
    ps = portfolio.simulate_portfolio(panel, tg, costs, 2e5, 0.8, 252.0)
    ref = sum(portfolio.sleeve_on_calendar(simulate(panel.bars[s], tg[s], costs, 1e5, 0.8, 252.0).equity, panel.calendar, 1e5) for s in panel.symbols)
    np.testing.assert_allclose(ps.sim.equity.to_numpy(), ref, rtol=1e-12)
    assert set(ps.sim.trades["symbol"]) == {"S0", "S1"} and ps.sim.trades["trade_id"].is_unique
    assert ps.sim.total_commission == pytest.approx(sum(simulate(panel.bars[s], tg[s], costs, 1e5, 0.8, 252.0).total_commission for s in panel.symbols))


def _panel_from(df):
    b = df.assign(date=pd.to_datetime(df["date"])).set_index("date")
    return portfolio.split_panel(b)


def test_future_bars_of_one_symbol_never_change_earlier_portfolio_values():
    df = multi_asset_universe(n=400, n_symbols=3)
    cut = pd.bdate_range("2012-01-02", periods=400)[300]
    df2 = df.copy()
    late = (df2["symbol"] == "SYN-02") & (pd.to_datetime(df2["date"]) > cut)
    for c in ("open", "high", "low", "close"):
        df2.loc[late, c] = df2.loc[late, c] * 3.0  # wild changes strictly after `cut`
    eqs = []
    for d in (df, df2):
        panel = _panel_from(d)
        tg = {s: generate_targets("sma_crossover", panel.bars[s], {"fast": 10, "slow": 40}, True) for s in panel.symbols}
        eqs.append(portfolio.simulate_portfolio(panel, tg, CostConfig(commission_bps=1, slippage_bps=1), 1e5, 1.0, 252.0).sim.equity)
    before = eqs[0].index <= cut
    np.testing.assert_allclose(eqs[0][before].to_numpy(), eqs[1][before].to_numpy(), rtol=1e-12)
    assert not np.allclose(eqs[0].to_numpy(), eqs[1].to_numpy())  # the change does matter afterwards


def test_validation_checks_each_symbol_separately():
    days = pd.bdate_range("2021-01-04", periods=25).strftime("%Y-%m-%d")
    rows = []
    for sym, px in (("AAA", 10.0), ("BBB", 500.0)):  # very different price levels: no false "extreme move"
        rows += [{"date": d, "symbol": sym, "open": px, "high": px, "low": px, "close": px} for d in days]
    df = pd.DataFrame(rows)
    df = pd.concat([df, df.iloc[[3]], pd.DataFrame([{**rows[0], "symbol": ""}])], ignore_index=True)
    m = {"timestamp": "date", "symbol": "symbol", "open": "open", "high": "high", "low": "low", "close": "close"}
    clean, rep = validation.validate_ohlcv(df, m)
    c = rep.issue_counts
    assert c["duplicate_timestamp"] == 1 and c["missing_symbol"] == 1 and "extreme_move" not in c
    assert rep.rows_excluded == 2 and len(clean) == 50 and clean["symbol"].value_counts().to_dict() == {"AAA": 25, "BBB": 25}
    assert any("equal-capital portfolio" in a for a in rep.assumptions)
    too_many = pd.DataFrame([{"date": days[0], "symbol": f"S{i}", "open": 1, "high": 1, "low": 1, "close": 1} for i in range(validation.MAX_OHLCV_SYMBOLS + 1)])
    with pytest.raises(validation.ValidationError, match="limit"):
        validation.validate_ohlcv(too_many, m)


def test_per_symbol_strategy_limited_to_portfolio_symbols():
    """Files may hold up to MAX_OHLCV_SYMBOLS for ranking strategies; sleeve portfolios stay at MAX_PORTFOLIO_SYMBOLS."""
    from autopsy_engine.autopsy import run_strategy_audit
    from autopsy_engine.schemas import AnalysisConfig

    days = pd.bdate_range("2021-01-04", periods=60)
    bars = pd.concat([_bars(np.linspace(10, 20, 60), days, f"S{i:02d}") for i in range(validation.MAX_PORTFOLIO_SYMBOLS + 1)])
    cfg = AnalysisConfig.model_validate({"strategy": {"name": "sma_crossover", "params": {"fast": 5, "slow": 20}}})
    with pytest.raises(ValueError, match="one simulation per symbol"):
        run_strategy_audit(bars, {"rows_received": 0, "rows_usable": 0, "rows_excluded": 0}, cfg)


def test_short_histories_are_excluded_and_reported():
    days = pd.bdate_range("2021-01-04", periods=60)
    bars = pd.concat([_bars(np.linspace(10, 20, 60), days, "A"), _bars(np.linspace(5, 6, 60), days, "B"), _bars(np.ones(5), days[:5], "C")])
    panel = portfolio.split_panel(bars)
    assert panel.symbols == ["A", "B"] and "C" in panel.excluded
    with pytest.raises(ValueError, match="at least two symbols"):
        portfolio.split_panel(bars[bars["symbol"] != "B"])


def test_grid_budget_is_enforced():
    df = multi_asset_universe(n=300, n_symbols=40)
    cfg = {"strategy": {"name": "sma_crossover", "params": {"fast": 10, "slow": 50},
                        "param_grid": {"fast": list(range(5, 47, 2)), "slow": list(range(50, 250, 20))}}}
    with pytest.raises(ValueError, match="simulations"):
        run_pipeline(df.to_csv(index=False).encode(), "ohlcv", None, cfg)


@pytest.mark.parametrize("early, declared, expected", [
    (True, None, Severity.LOW), (False, None, Severity.MODERATE), (False, True, Severity.LOW), (False, False, Severity.MODERATE),
])
def test_universe_history_severity(early, declared, expected):
    sleeves = [{"symbol": "A", "ends_early": early, "starts_late": False}, {"symbol": "B", "ends_early": False, "starts_late": False}]
    f = bias.check_universe_history(sleeves, declared)
    assert f.severity == expected  # never "none detected": delisting returns are not in the data


def test_single_symbol_audit_has_no_portfolio_block():
    df = multi_asset_universe(n=300, n_symbols=2)
    one = df[df["symbol"] == "SYN-01"]
    out = run_pipeline(one.to_csv(index=False).encode(), "ohlcv", None, {"strategy": {"name": "sma_crossover", "params": {"fast": 10, "slow": 50}}})
    assert "portfolio" not in out and "universe_history" not in {f["check_id"] for f in out["findings"]}
    json.dumps(out)


# ---------------------------------------------------------------- delisting returns


def test_delisting_return_hits_the_open_long_position_after_the_last_bar():
    days = pd.bdate_range("2021-01-04", periods=30)
    a = _bars(100 + np.arange(30), days, "A")
    b = _bars(50 * 1.01 ** np.arange(20), days[5:25], "B").assign(delisting_return=np.nan)
    b.loc[b.index[-1], "delisting_return"] = -0.5
    panel = portfolio.split_panel(pd.concat([a.assign(delisting_return=np.nan), b]))
    assert panel.delisting == {"B": -0.5}
    long = {s: np.ones(len(panel.bars[s])) for s in panel.symbols}
    ps = portfolio.simulate_portfolio(panel, long, ZERO, 1000.0, 1.0, 252.0)
    pb = 50 * 1.01 ** np.arange(20)
    last = 500.0 / pb[1] * pb[19]  # fully invested, no costs: sleeve value = position value
    vb = {x["symbol"]: x for x in ps.sleeves}["B"]
    assert vb["delisting_pnl"] == pytest.approx(-0.5 * last)
    eq = ps.sim.equity.to_numpy()
    va = 500.0 / 101 * (100 + np.arange(30.0))
    np.testing.assert_allclose(eq[24], va[24] + last)  # last bar: before the delisting
    np.testing.assert_allclose(eq[25:], va[25:] + 0.5 * last)  # next calendar date onwards
    assert vb["net_pnl"] == pytest.approx(0.5 * last - 500.0)


def test_delisting_return_is_signed_for_shorts_and_booked_on_final_bar_for_single_symbol():
    days = pd.bdate_range("2021-01-04", periods=30)
    bars = _bars(np.linspace(100, 70, 30), days, "X")
    s = simulate(bars, -np.ones(30), ZERO, 1000.0, 1.0, 252.0)
    adj = portfolio.delisting_pnl(s, 70.0, -0.4)
    assert adj == pytest.approx(s.open_position["quantity"] * 70.0 * 0.4)  # a short gains when the stock falls
    s2 = portfolio.with_delisting(s, 70.0, -0.4)
    assert s2.equity.iloc[-1] == pytest.approx(s.equity.iloc[-1] + adj) and s2.equity.iloc[:-1].equals(s.equity.iloc[:-1])
    assert s2.returns.iloc[-1] == pytest.approx(s2.equity.iloc[-1] / s2.equity.iloc[-2] - 1)
    assert portfolio.with_delisting(s, 70.0, None) is s


def test_delisting_column_validation_reports_misplaced_and_invalid_values():
    days = pd.bdate_range("2021-01-04", periods=25).strftime("%Y-%m-%d")
    rows = [{"date": d, "symbol": sym, "open": 10, "high": 10, "low": 10, "close": 10, "dlret": ""} for sym in ("AAA", "BBB") for d in days]
    df = pd.DataFrame(rows)
    df.loc[24, "dlret"] = "-30%"  # AAA last bar
    df.loc[10, "dlret"] = "-0.2"  # AAA mid-history: ignored and reported
    df.loc[49, "dlret"] = "-1.5"  # BBB last bar but below -100%
    m = {"timestamp": "date", "symbol": "symbol", "open": "open", "high": "high", "low": "low", "close": "close", "delisting_return": "dlret"}
    clean, rep = validation.validate_ohlcv(df, m)
    c = rep.issue_counts
    assert c["delisting_return_not_last_bar"] == 1 and c["invalid_delisting_return"] == 1 and rep.rows_excluded == 0
    d = clean.groupby("symbol")["delisting_return"].last()
    assert d["AAA"] == pytest.approx(-0.3) and np.isnan(d["BBB"]) and clean["delisting_return"].notna().sum() == 1


def test_universe_history_clean_only_when_every_dropped_symbol_has_a_delisting_return():
    sl = [{"symbol": "A", "ends_early": True, "starts_late": False, "delisting_return": -0.3},
          {"symbol": "B", "ends_early": False, "starts_late": False, "delisting_return": None}]
    assert bias.check_universe_history(sl, None).severity == Severity.NONE_DETECTED
    sl[0]["delisting_return"] = None
    assert bias.check_universe_history(sl, None).severity == Severity.LOW


def test_delisting_stress_hand_check_and_severity():
    days = pd.bdate_range("2021-01-04", periods=30)
    a = _bars(np.full(30, 100.0), days, "A")  # flat: sleeve A stays at 500
    b = _bars(50 * 1.01 ** np.arange(20), days[:20], "B")  # rises, then stops trading with a long open
    panel = portfolio.split_panel(pd.concat([a, b]))
    long = {s: np.ones(len(panel.bars[s])) for s in panel.symbols}
    st = portfolio.delisting_stress(panel, long, ZERO, 1000.0, 1.0, 252.0, years=30 / 252)
    assert st["available"] and st["affected_symbols"] == ["B"]
    pb = 50 * 1.01 ** np.arange(20)
    vb = 500.0 / pb[1] * pb[19]  # fully invested long, no costs
    tr = {r["assumed_return"]: r["total_return"] for r in st["scenarios"]}
    assert tr[None] == pytest.approx((500 + vb) / 1000 - 1)
    assert tr[-0.30] == pytest.approx((500 + 0.7 * vb) / 1000 - 1)
    assert tr[-1.0] == pytest.approx(-0.5)
    sleeves = portfolio.simulate_portfolio(panel, long, ZERO, 1000.0, 1.0, 252.0).sleeves
    f = bias.check_universe_history(sleeves, None, st)
    # base gain ~ +8.7%; at -30% the portfolio loses money -> material -> Moderate
    assert tr[None] > 0 >= tr[-0.30] and f.severity == Severity.MODERATE and "falls from" in f.technical
    # a supplied delisting return removes the symbol from the stress
    b2 = b.assign(delisting_return=np.nan)
    b2.loc[b2.index[-1], "delisting_return"] = -0.1
    p2 = portfolio.split_panel(pd.concat([a.assign(delisting_return=np.nan), b2]))
    assert not portfolio.delisting_stress(p2, long, ZERO, 1000.0, 1.0, 252.0, years=30 / 252)["available"]


def test_buy_and_hold_benchmark_and_sleeve_metrics_include_delisting():
    days = pd.bdate_range("2021-01-04", periods=30)
    a = _bars(np.full(30, 100.0), days, "A").assign(delisting_return=np.nan)
    b = _bars(np.linspace(50, 60, 20), days[:20], "B").assign(delisting_return=np.nan)
    b.loc[b.index[-1], "delisting_return"] = -0.4
    panel = portfolio.split_panel(pd.concat([a, b]))
    bh = portfolio.buy_and_hold(panel, 1000.0).to_numpy()
    assert bh[19] == pytest.approx(500 + 500 * 60 / 50)  # last bar of B: before the delisting
    assert bh[20:] == pytest.approx(np.full(10, 500 + 0.6 * 500 * 60 / 50))  # buy-and-hold bears the -40%
    long = {s: np.ones(len(panel.bars[s])) for s in panel.symbols}
    sb = {x["symbol"]: x for x in portfolio.simulate_portfolio(panel, long, ZERO, 1000.0, 1.0, 252.0).sleeves}["B"]
    # sleeve total return includes the delisting step and matches its net P&L
    assert sb["total_return"] == pytest.approx(sb["net_pnl"] / 500.0)
    assert sb["max_drawdown"] == pytest.approx(-0.4)
