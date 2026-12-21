"""Hand-calculated checks for time-series and trade-level metrics."""

import math

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.metrics import trades as tm


def test_total_return_and_cagr_hand_values():
    r = np.array([0.10, -0.10])
    assert ts.total_return(r) == pytest.approx(-0.01)  # 1.1 * 0.9 - 1
    # growth 0.99 over 2 years -> 0.99 ** 0.5 - 1
    assert ts.cagr(r, 2.0) == pytest.approx(math.sqrt(0.99) - 1)
    assert ts.cagr(np.array([-1.0]), 1.0) == -1.0
    assert ts.cagr(r, 0.0) is None


def test_sharpe_hand_value_with_risk_free():
    r = np.array([0.01, 0.02, 0.03, 0.00])
    P, rf = 12.0, 0.05
    rf_p = (1.05) ** (1 / 12) - 1
    ex = r - rf_p
    expected = ex.mean() / ex.std(ddof=1) * math.sqrt(12)
    assert ts.sharpe_ratio(r, P, rf) == pytest.approx(expected, rel=1e-12)
    # manual: mean 0.015, sample sd of [0.01,0.02,0.03,0] = 0.0129099...
    assert ts.sharpe_ratio(r, 12.0, 0.0) == pytest.approx(0.015 / 0.012909944487358056 * math.sqrt(12))


def test_sharpe_undefined_for_constant_and_short_series():
    assert ts.sharpe_ratio(np.array([0.01, 0.01, 0.01]), 252) is None
    assert ts.sharpe_ratio(np.array([0.01]), 252) is None


def test_sortino_hand_value():
    r = np.array([0.02, -0.01, 0.03, -0.02])
    dd = math.sqrt((0.01**2 + 0.02**2) / 4)  # downside over ALL observations
    assert ts.downside_deviation(r) == pytest.approx(dd)
    assert ts.sortino_ratio(r, 252) == pytest.approx(r.mean() / dd * math.sqrt(252))
    assert ts.sortino_ratio(np.array([0.01, 0.02]), 252) is None  # no downside


def test_max_drawdown_includes_initial_peak():
    assert ts.max_drawdown(np.array([-0.5, 0.2])) == pytest.approx(-0.5)
    # 1 -> 1.2 -> 0.6 -> 0.9 : MDD = 0.6/1.2 - 1 = -0.5
    assert ts.max_drawdown(np.array([0.2, -0.5, 0.5])) == pytest.approx(-0.5)
    assert ts.max_drawdown(np.array([0.01, 0.02])) == 0.0


def test_drawdown_episodes_and_durations():
    # equity: 1, 1.1, 0.99, 1.1 (recover), 1.21, 1.089 (open)
    r = np.array([0.1, -0.1, 1.1 / 0.99 - 1, 0.1, -0.1])
    d = ts.drawdown_stats(r)
    assert d.n_episodes == 2
    assert d.max_drawdown == pytest.approx(-0.1)
    first = d.episodes[0]
    assert first["peak_index"] == 1 and first["trough_index"] == 2 and first["recovery_index"] == 3
    assert first["duration_periods"] == 2 and first["recovery_periods"] == 1
    assert d.currently_in_drawdown is True
    assert d.episodes[1]["recovered"] is False


def test_calmar_and_moments_match_scipy():
    rng = np.random.default_rng(1)
    r = rng.normal(0.001, 0.01, 500)
    assert ts.skewness(r) == pytest.approx(stats.skew(r, bias=False))
    assert ts.excess_kurtosis(r) == pytest.approx(stats.kurtosis(r, bias=False))
    assert ts.calmar_ratio(0.1, -0.2) == pytest.approx(0.5)
    assert ts.calmar_ratio(0.1, 0.0) is None


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError):
        ts.total_return(np.array([np.nan]))
    with pytest.raises(ValueError):
        ts.total_return(np.array([-1.5]))


@pytest.mark.parametrize("freq,expected", [("B", 252.0), ("D", 365.0), ("W-FRI", 52.0), ("ME", 12.0)])
def test_infer_frequency(freq, expected):
    idx = pd.date_range("2020-01-01", periods=300, freq=freq)
    assert ts.infer_periods_per_year(idx)[0] == expected


@settings(max_examples=60, deadline=None)
@given(st.lists(st.floats(-0.5, 0.5, allow_nan=False), min_size=2, max_size=60))
def test_property_total_return_equals_equity_ratio(xs):
    r = np.array(xs)
    eq = ts.equity_curve(r)
    assert ts.total_return(r) == pytest.approx(eq[-1] / eq[0] - 1, rel=1e-9, abs=1e-12)
    assert -1.0 <= ts.max_drawdown(r) <= 0.0


@settings(max_examples=40, deadline=None)
@given(st.lists(st.floats(-0.2, 0.2, allow_nan=False), min_size=3, max_size=50), st.floats(0.1, 10))
def test_property_sharpe_scale_invariant(xs, k):
    r = np.array(xs)
    a, b = ts.sharpe_ratio(r, 252), ts.sharpe_ratio(r * k / 10, 252)
    if a is None or b is None:
        return
    assert a == pytest.approx(b, rel=1e-6)


def _trades(pnls):
    t0 = pd.Timestamp("2024-01-01")
    return pd.DataFrame({
        "entry_time": [t0 + pd.Timedelta(days=2 * i) for i in range(len(pnls))],
        "exit_time": [t0 + pd.Timedelta(days=2 * i + 1) for i in range(len(pnls))],
        "net_pnl": pnls,
        "direction": ["long", "short"] * (len(pnls) // 2) + ["long"] * (len(pnls) % 2),
    })


def test_trade_statistics_hand_values():
    s = tm.trade_statistics(_trades([100.0, -50.0, 200.0, -50.0, 0.0]))
    assert s["n_trades"] == 5 and s["winning_trades"] == 2 and s["losing_trades"] == 2 and s["breakeven_trades"] == 1
    assert s["win_rate"] == pytest.approx(0.4)
    assert s["profit_factor"] == pytest.approx(3.0)
    assert s["expectancy"] == pytest.approx(40.0)
    assert s["payoff_ratio"] == pytest.approx(150.0 / 50.0)
    assert s["max_consecutive_wins"] == 1 and s["max_consecutive_losses"] == 1
    assert s["average_holding_days"] == pytest.approx(1.0)
    assert s["long_net_profit"] == pytest.approx(300.0) and s["short_net_profit"] == pytest.approx(-100.0)


def test_trade_statistics_no_losers_profit_factor_undefined():
    s = tm.trade_statistics(_trades([10.0, 20.0, 30.0]))
    assert s["profit_factor"] is None and s["payoff_ratio"] is None and s["max_consecutive_wins"] == 3


def test_exposure_and_concurrency():
    t0 = pd.Timestamp("2024-01-01")
    df = pd.DataFrame({"entry_time": [t0, t0 + pd.Timedelta(days=1), t0 + pd.Timedelta(days=5)],
                       "exit_time": [t0 + pd.Timedelta(days=2), t0 + pd.Timedelta(days=3), t0 + pd.Timedelta(days=6)]})
    assert tm.max_concurrent_positions(df) == 2
    # union covered: [0,3] + [5,6] = 4 days of 6
    assert tm.exposure_fraction(df, t0, t0 + pd.Timedelta(days=6)) == pytest.approx(4 / 6)
