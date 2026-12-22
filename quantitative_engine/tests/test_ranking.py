"""Cross-sectional ranking portfolios: schedule, selection, hand-checked accounting, causality,
membership enforcement, delisting conversion and the labelled synthetic sample."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import membership, synthetic
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.schemas import CostConfig
from autopsy_engine.strategies import RANKING_STRATEGIES, STRATEGIES, portfolio, ranking, resolve_params

ZERO = CostConfig(commission_bps=0, slippage_bps=0, fixed_per_trade=0)


def _panel(closes: dict[str, np.ndarray], start: str = "2020-01-01", opens: dict[str, np.ndarray] | None = None,
           delisting: dict[str, float] | None = None) -> portfolio.Panel:
    """Daily (calendar-day) bars; open = previous close unless given."""
    frames = []
    for s, c in closes.items():
        idx = pd.date_range(start, periods=len(c), freq="D", tz="UTC")
        o = opens[s] if opens and s in opens else np.r_[c[0], c[:-1]]
        f = pd.DataFrame({"symbol": s, "open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "volume": 1e6}, index=idx)
        if delisting and s in delisting:
            f["delisting_return"] = np.nan
            f.iloc[-1, f.columns.get_loc("delisting_return")] = delisting[s]
        frames.append(f)
    return portfolio.split_panel(pd.concat(frames).sort_index(kind="stable"))


def _growth(n: int, g: float, p0: float = 100.0) -> np.ndarray:
    return p0 * (1.0 + g) ** np.arange(n)


def test_decision_dates_monthly_and_quarterly():
    cal = pd.date_range("2021-01-01", "2021-12-31", freq="D", tz="UTC")
    m = ranking.decision_dates(cal, 1)
    assert [str(cal[i].date()) for i in m[:3]] == ["2021-01-31", "2021-02-28", "2021-03-31"]
    assert cal[m[-1]].month == 11  # Dec 31 is the final bar: nothing can fill after it
    q = ranking.decision_dates(cal, 3)
    assert [cal[i].month for i in q] == [3, 6, 9]
    assert ranking.decision_dates(cal, 12).size == 0


def test_params_validation():
    with pytest.raises(ValueError, match="skip must be smaller"):
        resolve_params("xs_momentum", {"lookback": 20, "skip": 20})
    with pytest.raises(ValueError, match="at most 12"):
        resolve_params("xs_reversal", {"rebalance_months": 13})
    with pytest.raises(ValueError, match="positive integer"):
        resolve_params("xs_low_volatility", {"top_n": 0})
    assert resolve_params("xs_momentum", {"skip": 0})["skip"] == 0
    assert set(RANKING_STRATEGIES) == {"xs_momentum", "xs_low_volatility", "xs_reversal"}


def test_hand_checked_single_holding_zero_cost():
    """A rises 1%/day, B flat, C falls: top-1 momentum holds A from the first fill to the end."""
    n = 70
    p = _panel({"A": _growth(n, 0.01), "B": _growth(n, 0.0), "C": _growth(n, -0.01)})
    prm = resolve_params("xs_momentum", {"top_n": 1, "lookback": 5, "skip": 0})
    pl = ranking.plan(p, "xs_momentum", prm, False, 1.0)
    assert np.all(pl.weights[:, 0] == 1.0) and np.all(pl.weights[:, 1:] == 0.0)
    rs = ranking.simulate_ranking(p, pl, ZERO, 100_000.0, 365.0)
    d = int(pl.decisions[0])  # Jan 31 = index 30; fill at Feb 1 open = close of Jan 31
    assert d == 30
    a = p.bars["A"]
    units = 100_000.0 / a["open"].iloc[d + 1]
    assert rs.sim.equity.iloc[: d + 1].eq(100_000.0).all()
    assert rs.sim.equity.iloc[-1] == pytest.approx(units * a["close"].iloc[-1], rel=1e-12)
    assert rs.sim.n_fills == 1 and len(rs.sim.trades) == 0  # 100% in A already: later rebalances need no trade
    assert [c["open_at_end"] for c in rs.contributions] == [True, False, False]


def test_hand_checked_switch_with_costs():
    """A leads in January, B afterwards: the A episode closes at the Feb 28 rebalance fill."""
    n = 90
    ca = np.r_[_growth(31, 0.02), _growth(n - 31, -0.01, 100 * 1.02 ** 30)]
    cb = np.r_[_growth(31, 0.0), _growth(n - 31, 0.02)]
    p = _panel({"A": ca, "B": cb, "C": _growth(n, 0.0, 50.0)})
    prm = resolve_params("xs_momentum", {"top_n": 1, "lookback": 5, "skip": 0})
    pl = ranking.plan(p, "xs_momentum", prm, False, 1.0)
    cc = CostConfig(commission_bps=10, slippage_bps=10, fixed_per_trade=1.0)
    rs = ranking.simulate_ranking(p, pl, cc, 100_000.0, 365.0)
    t = rs.sim.trades
    assert list(t["symbol"]) == ["A"]
    d0, d1 = int(pl.decisions[0]), int(pl.decisions[1])
    o_a = p.bars["A"]["open"]
    u = 100_000.0 / (o_a.iloc[d0 + 1] * 1.001 * 1.001)
    # the buy is sized so that price, slippage and commission use the equity exactly (the fixed fee comes on top)
    row = t.iloc[0]
    assert row["entry_time"] == o_a.index[d0 + 1] and row["exit_time"] == o_a.index[d1 + 1]
    assert row["quantity"] == pytest.approx(u, rel=1e-12)
    gross = u * (o_a.iloc[d1 + 1] - o_a.iloc[d0 + 1])
    slip = u * (o_a.iloc[d0 + 1] + o_a.iloc[d1 + 1]) * 0.001
    comm = u * o_a.iloc[d0 + 1] * 1.001 * 0.001 + u * o_a.iloc[d1 + 1] * 0.999 * 0.001 + 2.0
    assert row["gross_pnl"] == pytest.approx(gross, rel=1e-10)
    assert row["slippage"] == pytest.approx(slip, rel=1e-10)
    assert row["commission"] == pytest.approx(comm, rel=1e-10)
    assert row["net_pnl"] == pytest.approx(gross - slip - comm, rel=1e-10)
    assert row["entry_price"] == pytest.approx(o_a.iloc[d0 + 1] * 1.001)
    assert row["exit_price"] == pytest.approx(o_a.iloc[d1 + 1] * 0.999)


def _random_panel(seed: int, n_sym: int = 12, n: int = 400, ends: dict[int, int] | None = None, dl: dict[int, float] | None = None) -> portfolio.Panel:
    rng = np.random.default_rng(seed)
    closes, opens, delist = {}, {}, {}
    for k in range(n_sym):
        m = (ends or {}).get(k, n)
        c = 50 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, m)))
        closes[f"S{k:02d}"] = c
        opens[f"S{k:02d}"] = np.r_[c[0], c[:-1]] * np.exp(rng.normal(0, 0.003, m))
        if dl and k in dl:
            delist[f"S{k:02d}"] = dl[k]
    return _panel(closes, opens=opens, delisting=delist)


@pytest.mark.parametrize("short", [False, True])
@pytest.mark.parametrize("name", list(RANKING_STRATEGIES))
def test_accounting_identity_contributions_sum_to_pnl(name, short):
    p = _random_panel(3, ends={2: 250, 7: 300}, dl={2: -0.4})
    prm = resolve_params(name, {"top_n": 3, "lookback": 20, **({"skip": 5} if name == "xs_momentum" else {})})
    pl = ranking.plan(p, name, prm, short, 0.9)
    rs = ranking.simulate_ranking(p, pl, CostConfig(commission_bps=4, slippage_bps=3, fixed_per_trade=0.5), 50_000.0, 365.0)
    pnl = rs.sim.equity.iloc[-1] - 50_000.0
    assert sum(c["net_pnl"] for c in rs.contributions) == pytest.approx(pnl, abs=1e-6)
    t = rs.sim.trades
    if len(t):
        np.testing.assert_allclose(t["net_pnl"], t["gross_pnl"] - t["commission"] - t["slippage"], atol=1e-9)
        assert (t["exit_time"] > t["entry_time"]).all()
    row_gross = np.abs(pl.weights).sum(axis=1)
    assert np.all((row_gross == 0) | np.isclose(row_gross, 0.9))
    if short:
        assert np.allclose(pl.weights.sum(axis=1), 0.0)


@pytest.mark.parametrize("name", list(RANKING_STRATEGIES))
def test_no_lookahead_future_prices_do_not_change_past_decisions_or_equity(name):
    p = _random_panel(5)
    prm = resolve_params(name, {"top_n": 3, "lookback": 20, **({"skip": 5} if name == "xs_momentum" else {})})
    cut = 250
    shocked = {s: b.copy() for s, b in p.bars.items()}
    for b in shocked.values():
        b.iloc[cut + 1:, b.columns.get_indexer(["open", "high", "low", "close"])] *= np.linspace(0.3, 3.0, len(b) - cut - 1)[:, None]
    p2 = portfolio.Panel(p.symbols, shocked, p.calendar)
    a, b2 = ranking.plan(p, name, prm, True, 1.0), ranking.plan(p2, name, prm, True, 1.0)
    past = a.decisions <= cut
    np.testing.assert_array_equal(a.weights[past], b2.weights[past])
    ea = ranking.simulate_ranking(p, a, ZERO, 1e5, 365.0).sim.equity
    eb = ranking.simulate_ranking(p2, b2, ZERO, 1e5, 365.0).sim.equity
    np.testing.assert_allclose(ea.iloc[: cut + 1], eb.iloc[: cut + 1])
    assert STRATEGIES[name].kind == "ranking"


def test_extra_delay_fills_one_bar_later():
    p = _random_panel(8)
    prm = resolve_params("xs_reversal", {"top_n": 2, "lookback": 10})
    pl = ranking.plan(p, "xs_reversal", prm, False, 1.0)
    r0 = ranking.simulate_ranking(p, pl, ZERO, 1e5, 365.0)
    r1 = ranking.simulate_ranking(p, pl, ZERO, 1e5, 365.0, extra_delay=1)
    f0 = pd.DatetimeIndex([r["fill_date"] for r in r0.rebalances])
    f1 = pd.DatetimeIndex([r["fill_date"] for r in r1.rebalances])
    assert ((f1[: len(f0)] - f0[: len(f1)]) == pd.Timedelta(days=1)).all()


def test_fewer_eligible_than_needed_holds_cash():
    p = _random_panel(9, n_sym=4)
    prm = resolve_params("xs_momentum", {"top_n": 3, "lookback": 20, "skip": 0})
    pl = ranking.plan(p, "xs_momentum", prm, True, 1.0)  # long-short needs 6 > 4
    assert pl.needed == 6 and not pl.weights.any()
    rs = ranking.simulate_ranking(p, pl, ZERO, 1e5, 365.0)
    assert rs.sim.n_fills == 0 and rs.sim.equity.eq(1e5).all()


def test_delisting_converts_held_position_at_last_close_times_one_plus_r():
    n = 80
    # D is the best performer until its data ends on day 45 with a -50% delisting return
    p = _panel({"D": _growth(46, 0.02), "B": _growth(n, 0.0), "C": _growth(n, -0.01)}, delisting={"D": -0.5})
    prm = resolve_params("xs_momentum", {"top_n": 1, "lookback": 5, "skip": 0})
    pl = ranking.plan(p, "xs_momentum", prm, False, 1.0)
    rs = ranking.simulate_ranking(p, pl, ZERO, 1e5, 365.0)
    row = rs.sim.trades[rs.sim.trades["symbol"] == "D"].iloc[0]
    last = p.bars["D"]["close"].iloc[-1]
    assert row["exit_time"] == p.calendar[46] and row["exit_price"] == pytest.approx(last * 0.5)
    c = next(x for x in rs.contributions if x["symbol"] == "D")
    assert c["delisting_pnl"] == pytest.approx(-0.5 * row["quantity"] * last)
    assert rs.delisting_conversions == 1
    # no delisting return supplied: converted at the last close and the stress test applies
    p0 = _panel({"D": _growth(46, 0.02), "B": _growth(n, 0.0), "C": _growth(n, -0.01)})
    pl0 = ranking.plan(p0, "xs_momentum", prm, False, 1.0)
    r0 = ranking.simulate_ranking(p0, pl0, ZERO, 1e5, 365.0)
    st = ranking.delisting_stress(p0, pl0, r0, ZERO, 1e5, 365.0, 0.2)
    assert st["available"] and st["affected_symbols"] == ["D"]
    rets = [s["total_return"] for s in st["scenarios"]]
    assert rets[0] > rets[1] > rets[2] > rets[3]


def test_membership_restricts_eligibility():
    p = _random_panel(11, n_sym=8)
    cal = p.calendar
    rows = [{"symbol": s, "date_added": str(cal[0].date()), "date_removed": ""} for s in p.symbols if s != "S03"]
    rows.append({"symbol": "S03", "date_added": str(cal[200].date()), "date_removed": ""})
    m = membership.parse_membership(pd.DataFrame(rows).to_csv(index=False).encode())
    prm = resolve_params("xs_reversal", {"top_n": 2, "lookback": 10})
    pl = ranking.plan(p, "xs_reversal", prm, False, 1.0, m)
    j = p.symbols.index("S03")
    before = cal[pl.decisions] < cal[200]
    assert not pl.eligible[before, j].any() and pl.membership_enforced
    assert pl.eligible[~before, j].any()


def test_score_ic_perfect_signal():
    """Score = trailing 1-bar return on a panel where each symbol has a constant growth rate:
    the ranking of growth rates is the same every period, so the IC is 1."""
    n = 300
    p = _panel({f"S{k}": _growth(n, 0.001 * k) for k in range(8)})
    prm = resolve_params("xs_momentum", {"top_n": 2, "lookback": 1, "skip": 0})
    pl = ranking.plan(p, "xs_momentum", prm, False, 1.0)
    ic = ranking.score_ic(p, pl)
    assert ic["available"] and ic["mean_ic"] == pytest.approx(1.0)


def test_single_symbol_file_rejected():
    df = synthetic.random_walk(n=300)
    cfg = {"strategy": {"name": "xs_momentum"}}
    with pytest.raises(ValueError, match="multi-symbol"):
        run_pipeline(df.to_csv(index=False).encode(), "ohlcv", None, cfg)


def test_ranking_sample_with_membership_tells_its_story():
    s = synthetic.SAMPLES["ranking-momentum"]
    out = run_pipeline(synthetic.sample_csv(s.id), s.kind, None, s.config, membership_raw=synthetic.sample_membership_csv(s.id))
    json.dumps(out)
    sev = {f["check_id"]: f["severity"] for f in out["findings"]}
    rk = out["ranking"]
    assert out["scores"]["outcome_label"] == "High Integrity Concerns"
    assert rk["n_symbols"] == 40 and rk["membership_enforced"] and rk["positions_per_rebalance"] == 8
    assert sev["universe_lookahead"] == "none_detected"  # enforced: only members are ever selected
    assert sev["universe_membership"] == "none_detected"  # every leaver is in the price file
    assert sev["ranking_signal"] == "low" and sev["ranking_breadth"] == "none_detected"
    eff = rk["membership_effect"]
    assert eff["file_universe"]["total_return"] > eff["members_only"]["total_return"] + 0.2
    assert sev["universe_history"] == "none_detected"  # every stock that stops has a delisting return
    assert out["robustness"]["parameter_grid"]["n_variants"] == 9 and out["overfitting"]["pbo"] is not None
    assert "portfolio" not in out and out["strategy"]["kind"] == "ranking"


# ------------------------------------------------------------------------------------ weighting
def _alternating(n: int, a: float, p0: float = 100.0) -> np.ndarray:
    """Closes whose daily log returns alternate +a, -a (so their sample std is a known multiple of a)."""
    lr = np.where(np.arange(1, n) % 2, a, -a)
    return p0 * np.exp(np.r_[0.0, np.cumsum(lr)])


def test_leg_weights_hand_checked():
    np.testing.assert_allclose(ranking.leg_weights(4, "equal"), [0.25] * 4)
    np.testing.assert_allclose(ranking.leg_weights(3, "rank"), [3 / 6, 2 / 6, 1 / 6])
    np.testing.assert_allclose(ranking.leg_weights(2, "inverse_volatility", np.array([1 / 0.01, 1 / 0.02])), [2 / 3, 1 / 3])
    with pytest.raises(ValueError):
        ranking.leg_weights(2, "inverse_volatility")


def test_inverse_volatility_weights_hand_checked():
    """A, B, C have alternating log returns of 1%, 2% and 4%: equal sample stds up to that factor, so
    low-volatility top-2 holds A and B with weights (1/s) : (1/2s) = 2/3 : 1/3."""
    n = 70
    p = _panel({"A": _alternating(n, 0.01), "B": _alternating(n, 0.02), "C": _alternating(n, 0.04)})
    prm = resolve_params("xs_low_volatility", {"top_n": 2, "lookback": 10})
    pl = ranking.plan(p, "xs_low_volatility", prm, False, 1.0, weighting="inverse_volatility", vol_lookback=10)
    np.testing.assert_allclose(pl.weights[0], [2 / 3, 1 / 3, 0.0], rtol=1e-12)
    vol = ranking.trailing_volatility(p, 10)
    d = int(pl.decisions[0])
    lr = np.diff(np.log(p.bars["A"]["close"].to_numpy()))[d - 10: d]
    assert vol[d, 0] == pytest.approx(np.std(lr, ddof=1), rel=1e-12)  # window ends at the decision close
    assert vol[d, 1] == pytest.approx(2 * vol[d, 0], rel=1e-12)
    # Equal weighting on the same panel picks the same names, half each.
    np.testing.assert_allclose(ranking.plan(p, "xs_low_volatility", prm, False, 1.0).weights[0], [0.5, 0.5, 0.0])


def test_rank_weights_long_short_hand_checked():
    """Five symbols with distinct trends; top-2 long-short with rank weights: longs get 1/2 x (2/3, 1/3),
    and the worst-scored symbol takes the larger short, -1/2 x 2/3."""
    n = 70
    p = _panel({s: _growth(n, g) for s, g in zip("ABCDE", (0.02, 0.01, 0.0, -0.01, -0.02))})
    prm = resolve_params("xs_momentum", {"top_n": 2, "lookback": 5, "skip": 0})
    pl = ranking.plan(p, "xs_momentum", prm, True, 1.0, weighting="rank")
    np.testing.assert_allclose(pl.weights[0], [1 / 3, 1 / 6, 0.0, -1 / 6, -1 / 3])
    assert pl.weights[0, pl.weights[0] > 0].sum() == pytest.approx(0.5)
    assert pl.weights[0, pl.weights[0] < 0].sum() == pytest.approx(-0.5)


def test_inverse_volatility_needs_a_finite_positive_volatility():
    """A flat price has zero volatility: it cannot be inverse-volatility weighted, so it is not eligible."""
    n = 70
    p = _panel({"A": _alternating(n, 0.01), "B": _growth(n, 0.0), "C": _alternating(n, 0.04)})
    prm = resolve_params("xs_reversal", {"top_n": 2, "lookback": 5})
    eq = ranking.plan(p, "xs_reversal", prm, False, 1.0)
    iv = ranking.plan(p, "xs_reversal", prm, False, 1.0, weighting="inverse_volatility", vol_lookback=10)
    assert eq.n_eligible[0] == 3 and iv.n_eligible[0] == 2
    assert iv.weights[0, 1] == 0.0 and iv.weights[0].sum() == pytest.approx(1.0)


@pytest.mark.parametrize("weighting", ["inverse_volatility", "rank"])
def test_weighted_plans_do_not_look_ahead(weighting):
    p = _random_panel(5)
    prm = resolve_params("xs_momentum", {"top_n": 3, "lookback": 20, "skip": 5})
    cut = 250
    shocked = {s: b.copy() for s, b in p.bars.items()}
    for b in shocked.values():
        b.iloc[cut + 1:, b.columns.get_indexer(["open", "high", "low", "close"])] *= np.linspace(0.3, 3.0, len(b) - cut - 1)[:, None]
    p2 = portfolio.Panel(p.symbols, shocked, p.calendar)
    a = ranking.plan(p, "xs_momentum", prm, True, 1.0, weighting=weighting, vol_lookback=20)
    b2 = ranking.plan(p2, "xs_momentum", prm, True, 1.0, weighting=weighting, vol_lookback=20)
    past = a.decisions <= cut
    np.testing.assert_array_equal(a.weights[past], b2.weights[past])
    assert np.allclose(np.abs(a.weights).sum(axis=1)[a.weights.any(axis=1)], 1.0)


def test_weighting_is_rejected_for_per_symbol_strategies():
    from autopsy_engine.schemas import StrategyConfig

    with pytest.raises(ValueError, match="ranking strategies only"):
        StrategyConfig(name="sma_crossover", weighting="rank")
    assert StrategyConfig(name="xs_momentum", weighting="rank").weighting == "rank"


def test_weighted_ranking_sample_runs_and_discloses_its_construction():
    s = synthetic.SAMPLES["ranking-momentum"]
    cfg = json.loads(json.dumps(s.config))
    cfg["strategy"]["weighting"] = "inverse_volatility"
    out = run_pipeline(synthetic.sample_csv(s.id), s.kind, None, cfg, membership_raw=synthetic.sample_membership_csv(s.id))
    json.dumps(out)
    rk = out["ranking"]
    assert rk["weighting"] == "inverse_volatility" and "inverse volatility" in rk["construction"]
    assert out["meta"]["config"]["strategy"]["weighting"] == "inverse_volatility"
