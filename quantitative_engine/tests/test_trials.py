"""Uploaded trial grids (optimisation results from external backtesters)."""

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import bias, trials
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.schemas import Severity
from autopsy_engine.validation import ValidationError


def _csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode()


def _noise_grid(n_var=40, t=600, seed=3, drift=0.0, noise=0.01, common=0.0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=t)
    shared = rng.normal(0, noise, t)
    data = {f"v{i:02d}": drift + common * shared + rng.normal(0, noise, t) for i in range(n_var)}
    return pd.DataFrame(data, index=idx)


def test_wide_parse_counts_every_exclusion():
    g = _noise_grid(5, 60)
    df = g.reset_index().rename(columns={"index": "date"})
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["flat"] = 0.0  # constant variant: Sharpe undefined
    df["v01"] = df["v01"].astype(object)
    df.loc[3, "v01"] = ""  # incomplete row
    df.loc[7, "date"] = "not a date"
    df = pd.concat([df, df.iloc[[10]]])  # duplicate date
    tm = trials.parse_trial_matrix(_csv(df))
    assert tm.layout == "wide"
    assert tm.excluded_variants == {"flat": "constant returns (Sharpe undefined)"}
    c = tm.report.issue_counts
    assert c["invalid_timestamp"] == 1 and c["duplicate_timestamp"] == 1 and c["incomplete_row"] == 1
    # 60 dates + 1 duplicated row = 61 received; 1 invalid date, 1 duplicate, 1 incomplete excluded
    assert tm.returns.shape == (58, 5)
    assert tm.report.rows_received == 61 and tm.report.rows_excluded == 3


def test_percent_detection_and_long_layout_match_wide():
    g = _noise_grid(3, 40)
    wide = (g * 100).reset_index().rename(columns={"index": "date"})
    tm_w = trials.parse_trial_matrix(_csv(wide))
    assert tm_w.percent
    np.testing.assert_allclose(tm_w.returns.to_numpy(), g.to_numpy(), rtol=1e-12)
    long = g.reset_index().rename(columns={"index": "date"}).melt(id_vars="date", var_name="variant", value_name="return")
    tm_l = trials.parse_trial_matrix(_csv(long))
    assert tm_l.layout == "long" and not tm_l.percent
    pd.testing.assert_frame_equal(tm_l.returns[sorted(tm_l.returns.columns)], g[sorted(g.columns)], check_names=False, check_freq=False)


def test_rejects_unusable_grids():
    with pytest.raises(ValidationError):
        trials.parse_trial_matrix(b"date,a\n2020-01-01,0.01\n")
    with pytest.raises(ValidationError):
        trials.parse_trial_matrix(_csv(_noise_grid(3, 10).reset_index()))  # < 20 observations


def test_trial_sharpe_variance_matches_hand_calculation():
    m = pd.DataFrame({"a": [0.01, 0.02, -0.01, 0.0], "b": [0.03, -0.02, 0.01, 0.0], "c": [0.0, 0.01, 0.01, 0.02]})
    hand = []
    for col in m:
        x = m[col].to_numpy()
        hand.append(x.mean() / x.std(ddof=1))
    np.testing.assert_allclose(trials.trial_sharpes(m), hand)
    assert np.isclose(np.var(trials.trial_sharpes(m), ddof=1), np.var(hand, ddof=1))


def test_pure_noise_grid_shows_selection_risk():
    g = _noise_grid(40, 600)
    best = g.columns[int(np.argmax(g.mean() / g.std()))]
    out = trials.grid_overfitting(g, g[best], 10, seed=1, selected=best, audited_ppy=252.0)
    assert 0.3 <= out["pbo"]["pbo"] <= 0.8  # theory: about 0.5 for exchangeable noise
    assert out["selected"] == {"name": best, "found": True, "rank_percentile": pytest.approx(39 / 40), "is_best": True}
    assert out["dsr_comparable"] and out["closest_variant"]["name"] == best
    assert bias.check_pbo(out["pbo"]).severity in (Severity.MODERATE, Severity.HIGH, Severity.CRITICAL)


def test_near_equivalent_profitable_grid_is_downgraded():
    # every variant shares a strong common edge: rankings are noise, but OOS losses are rare
    g = _noise_grid(20, 1500, drift=0.002, noise=0.002, common=3.0)
    out = trials.grid_overfitting(g, g["v00"], 10, seed=1, selected="v00", audited_ppy=252.0)
    assert out["pbo"]["prob_oos_loss"] < 0.05
    assert bias.check_pbo(out["pbo"]).severity == Severity.LOW


def test_frequency_mismatch_blocks_dsr_from_grid():
    weekly = _noise_grid(10, 200)
    weekly.index = pd.date_range("2015-01-02", periods=200, freq="W-FRI")
    daily = pd.Series(np.random.default_rng(0).normal(0, 0.01, 500), index=pd.bdate_range("2015-01-01", periods=500))
    out = trials.grid_overfitting(weekly, daily, 10, seed=1, audited_ppy=252.0)
    assert not out["dsr_comparable"] and "not comparable" in out["dsr_reason"]


def _returns_csv(s: pd.Series) -> bytes:
    return _csv(pd.DataFrame({"date": s.index.strftime("%Y-%m-%d"), "return": s.to_numpy()}))


def test_pipeline_returns_audit_with_grid_and_declared_n():
    g = _noise_grid(30, 700, seed=11)
    best = g.columns[int(np.argmax(g.mean() / g.std()))]
    grid_csv = _csv(g.reset_index().rename(columns={"index": "date"}))
    cfg = {"selected_trial": best, "n_trials_tested": 100}
    out = run_pipeline(_returns_csv(g[best]), "returns", None, cfg, trials_raw=grid_csv)
    ov = out["overfitting"]
    assert ov["pbo"] is not None and ov["trial_grid"]["n_variants"] == 30
    ids = {f["check_id"]: f for f in out["findings"]}
    assert "grid_selection" in ids and ids["pbo"]["severity"] != "unable_to_assess"
    dsr = ids["deflated_sharpe"]
    assert dsr["evidence"]["n_trials"] == 100  # declared count exceeds the grid: the larger N is used
    assert "uploaded trial grid" in dsr["technical"]
    # without a grid the same audit cannot assess PBO
    plain = run_pipeline(_returns_csv(g[best]), "returns", None, {}, trials_raw=None)
    assert {f["check_id"]: f for f in plain["findings"]}["pbo"]["severity"] == "unable_to_assess"


def test_grid_selection_flags_unknown_variant_name():
    g = _noise_grid(5, 100)
    out = trials.grid_overfitting(g, g["v00"], 10, seed=1, selected="nope", audited_ppy=252.0)
    assert bias.check_grid_selection(out).severity == Severity.MODERATE
