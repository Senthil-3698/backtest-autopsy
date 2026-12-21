import itertools
import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from autopsy_engine import costs, overfitting as of, risk, robustness as rb


def test_historical_var_es_hand_values():
    r = np.arange(-50, 50) / 1000.0  # -0.050 .. 0.049
    q = np.quantile(r, 0.05)
    assert risk.historical_var(r, 0.95) == pytest.approx(-q)
    assert risk.historical_es(r, 0.95) == pytest.approx(-r[r <= q].mean())
    assert risk.historical_es(r, 0.95) >= risk.historical_var(r, 0.95)


def test_gaussian_var_es_formula():
    rng = np.random.default_rng(0)
    r = rng.normal(0.001, 0.02, 1000)
    mu, sd = r.mean(), r.std(ddof=1)
    assert risk.gaussian_var(r, 0.99) == pytest.approx(-(mu + stats.norm.ppf(0.01) * sd))
    assert risk.gaussian_es(r, 0.99) == pytest.approx(-(mu - sd * stats.norm.pdf(stats.norm.ppf(0.01)) / 0.01))


def test_cornish_fisher_reduces_to_gaussian_when_symmetric_mesokurtic():
    # Sample with skew ~0 and excess kurtosis ~0 -> CF close to Gaussian
    r = stats.norm.ppf(np.linspace(0.001, 0.999, 999)) * 0.01
    assert risk.cornish_fisher_var(r, 0.95) == pytest.approx(risk.gaussian_var(r, 0.95), rel=0.05)


def test_benchmark_beta_exact():
    idx = pd.bdate_range("2020-01-01", periods=300)
    b = pd.Series(np.random.default_rng(2).normal(0, 0.01, 300), index=idx)
    s = 2 * b + 0.0001
    rel = risk.benchmark_relation(s, b, 252)
    assert rel["beta"] == pytest.approx(2.0)
    assert rel["correlation"] == pytest.approx(1.0)
    assert rel["alpha_annualized"] == pytest.approx(0.0001 * 252)


def test_reprice_and_break_even_linear():
    t = pd.DataFrame({"net_pnl": [30.0, 30.0], "gross_pnl": [30.0, 30.0], "entry_notional": [10_000.0, 10_000.0], "exit_notional": [10_000.0, 10_000.0]})
    # 10 bps per side on 20k notional per trade = 20 per trade
    assert costs.reprice_trades(t, 10.0).tolist() == pytest.approx([10.0, 10.0])
    # break-even: 60 total / 40k notional = 15 bps
    be = costs.bisect_break_even(lambda x: float(costs.reprice_trades(t, x).sum()))
    assert be == pytest.approx(15.0, abs=0.02)
    assert costs.bisect_break_even(lambda x: -1.0) == 0.0
    assert costs.bisect_break_even(lambda x: 1.0) is None


def test_psr_matches_formula_and_dsr_le_psr():
    sr, n = 0.1, 253
    expected = stats.norm.cdf(sr * math.sqrt(n - 1) / math.sqrt(1 + 0.5 * sr**2))  # skew 0, kurt 3
    assert of.psr_from_stats(sr, 0.0, n, 0.0, 3.0) == pytest.approx(expected)
    rng = np.random.default_rng(3)
    r = rng.normal(0.0008, 0.01, 1000)
    psr = of.probabilistic_sharpe_ratio(r)
    dsr = of.deflated_sharpe_ratio(r, 50, 0.002)["dsr"]
    assert 0 <= dsr <= psr <= 1


def test_expected_max_sharpe_properties():
    assert of.expected_max_sharpe(1, 0.01) == 0.0
    vals = [of.expected_max_sharpe(n, 0.01) for n in (2, 10, 100, 1000)]
    assert all(a < b for a, b in zip(vals, vals[1:]))
    # Bailey & López de Prado example scale: N=100, V=1 -> ~2.5
    assert of.expected_max_sharpe(100, 1.0) == pytest.approx(2.53, abs=0.03)


def test_min_trl_inverts_psr():
    rng = np.random.default_rng(4)
    r = rng.normal(0.001, 0.01, 2000)
    m = of.min_track_record_length(r, 0.0, 0.95)
    sr, g3, g4, _ = of._moments(r)
    assert of.psr_from_stats(sr, 0.0, int(round(m)), g3, g4) == pytest.approx(0.95, abs=0.01)


def test_pbo_low_when_one_variant_truly_dominates():
    rng = np.random.default_rng(5)
    m = rng.normal(0, 0.01, (1000, 10))
    m[:, 3] += 0.003
    out = of.pbo_cscv(m, 8)
    assert out["pbo"] < 0.05
    assert out["n_combinations"] == math.comb(8, 4)


def test_pbo_near_half_for_pure_noise():
    rng = np.random.default_rng(6)
    vals = [of.pbo_cscv(rng.normal(0, 0.01, (600, 20)), 8)["pbo"] for _ in range(6)]
    assert 0.25 < np.mean(vals) < 0.75


def test_pbo_input_validation():
    with pytest.raises(ValueError):
        of.pbo_cscv(np.zeros((100, 1)), 8)
    with pytest.raises(ValueError):
        of.pbo_cscv(np.zeros((100, 5)), 7)


def test_purged_kfold_no_overlap_and_embargo():
    for train, test in of.purged_kfold_splits(100, 5, label_span=3, embargo=2):
        t0, t1 = test[0], test[-1]
        assert not np.intersect1d(train, test).size
        # no training label window [i, i+2] touches test label windows [t0, t1+2]
        assert not np.any((train + 2 >= t0) & (train <= t1 + 2))
        assert not np.any((train > t1) & (train <= t1 + 2))


def test_cpcv_count_and_disjoint():
    splits = list(of.cpcv_splits(120, 6, 2, label_span=1, embargo=1))
    assert len(splits) == math.comb(6, 2)
    for train, test, _ in splits:
        assert not np.intersect1d(train, test).size


def test_bootstrap_reproducible_and_block_length():
    rng = np.random.default_rng(7)
    iid = rng.normal(0, 1, 2000)
    ar = np.zeros(2000)
    e = rng.normal(0, 1, 2000)
    for t in range(1, 2000):
        ar[t] = 0.9 * ar[t - 1] + e[t]
    assert rb.politis_white_block_length(iid) < 5
    assert rb.politis_white_block_length(ar) > 10
    f = lambda x: float(x.mean())  # noqa: E731
    a = rb.bootstrap_ci(iid, f, 200, seed=1)
    b = rb.bootstrap_ci(iid, f, 200, seed=1)
    assert a == b and a["lower"] < 0 < a["upper"]


def test_monte_carlo_permutation_preserves_total():
    rng = np.random.default_rng(8)
    pnl = rng.normal(10, 100, 200)
    out = rb.monte_carlo_trades(pnl, 10_000, 300, seed=3)
    assert out["available"]
    q = out["permutation_mdd_quantiles"]
    assert q["0.05"] <= q["0.5"] <= q["0.95"] <= 0


def test_walk_forward_uses_only_past_data():
    idx = pd.bdate_range("2015-01-01", periods=1200)
    rng = np.random.default_rng(9)
    a = rng.normal(0, 0.01, 1200)
    b = rng.normal(0, 0.01, 1200)
    a[:600] += 0.004  # A good early, B good late
    b[600:] += 0.004
    g = pd.DataFrame({"A": a, "B": b}, index=idx)
    wf = rb.walk_forward(g, 5, 252, anchored=False)
    sel = [f["selected_variant"] for f in wf["folds"]]
    assert sel[0] == "A"  # first fold can only know the early period
    assert sel[-1] == "B"  # rolling window adapts after the switch


def test_parameter_stability_neighbours():
    rows = [{"x": x, "y": y, "sharpe": 1.0 if (x, y) == (2, 2) else 0.1} for x, y in itertools.product([1, 2, 3], [1, 2, 3])]
    ps = rb.parameter_stability(rows, ["x", "y"], {"x": 2, "y": 2})
    assert ps["neighbour_retention"] == pytest.approx(0.1)
    assert ps["chosen_rank_percentile"] == pytest.approx(8 / 9)
