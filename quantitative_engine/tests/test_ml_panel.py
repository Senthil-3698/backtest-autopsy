"""Cross-sectional ML panels: hand-checked toy cases, inference, leakage probe and validation."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import ml, ml_panel
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.validation import validate_signals


def test_newey_west_hand_calculation():
    x = np.array([1.0, 2.0, 3.0, 4.0])
    # e = [-1.5, -0.5, 0.5, 1.5]; gamma0 = 5/4; gamma1 = (0.75 - 0.25 + 0.75)/4 = 0.3125
    r0 = ml_panel.newey_west_mean(x, 0)
    assert r0["se"] == pytest.approx(np.sqrt(1.25 / 4))
    r1 = ml_panel.newey_west_mean(x, 1)  # S = 1.25 + 2 * (1 - 1/2) * 0.3125 = 1.5625
    assert r1["se"] == pytest.approx(np.sqrt(1.5625 / 4))
    assert r1["t_stat"] == pytest.approx(2.5 / 0.625)
    assert ml_panel.newey_west_mean(np.ones(10), 2)["t_stat"] is None  # zero variance


def test_newey_west_widens_for_overlapping_series():
    rng = np.random.default_rng(0)
    e = rng.normal(size=3005)
    x = np.convolve(e, np.ones(5), mode="valid")[:3000] / 5  # MA(4): positively autocorrelated
    assert ml_panel.newey_west_mean(x, 4)["se"] > 1.8 * ml_panel.newey_west_mean(x, 0)["se"]


def test_cross_sectional_ic_per_date():
    codes = np.repeat([0, 1, 2], [6, 6, 3])
    a = np.r_[np.arange(6.0), np.arange(6.0), np.arange(3.0)]
    b = np.r_[np.arange(6.0) ** 3, -np.arange(6.0), np.arange(3.0)]
    cs = ml.cross_sectional_ic(a, b, codes)
    assert cs.index.tolist() == [0, 1]  # date 2 has only 3 assets
    assert cs["ic"].tolist() == pytest.approx([1.0, -1.0])
    const = ml.cross_sectional_ic(np.ones(6), np.arange(6.0), np.zeros(6, dtype=int))
    assert const.empty


def _panel(n_dates: int = 200, n_sym: int = 20, skill: float = 0.0, seed: int = 1, horizon: int = 1, persistent: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=n_dates + horizon, tz="UTC")
    shocks = rng.normal(size=(n_dates + horizon, n_sym))
    y = np.stack([shocks[t + 1: t + 1 + horizon].sum(axis=0) if horizon > 1 else shocks[t] for t in range(n_dates)])
    feat = np.cumsum(rng.normal(size=(n_dates, n_sym)), axis=0) if persistent else rng.normal(size=(n_dates, n_sym))
    pred = skill * y + rng.normal(size=(n_dates, n_sym))
    df = pd.DataFrame({
        "timestamp": np.repeat(dates[:n_dates], n_sym), "symbol": np.tile([f"S{j}" for j in range(n_sym)], n_dates),
        "label": y.ravel(), "prediction": pred.ravel(), "feature::f": feat.ravel(),
        "split": np.where(np.repeat(np.arange(n_dates), n_sym) < int(0.6 * n_dates), "train", "test"),
    })
    return df.set_index("timestamp")


def test_panel_skill_null_and_signal():
    null = ml_panel.panel_skill(_panel(seed=2), 1.0, 1, 300, 3)
    assert null["available"] and null["panel"] and null["scope"] == "test rows only" and null["n"] == 80
    assert abs(null["t_stat"]) < 3 and null["mean_assets_per_date"] == 20
    sig = ml_panel.panel_skill(_panel(skill=0.5, seed=2), 1.0, 1, 300, 3)
    assert sig["rank_ic"] > 0.3 and sig["p_value"] < 1e-6 and sig["bootstrap"]["lower"] > 0.25
    qs = sig["quantile_spread"]
    assert qs["available"] and qs["mean_spread"] > 0 and qs["mean_label_by_quantile"] == sorted(qs["mean_label_by_quantile"])


def test_quantile_spread_toy():
    # one date, 10 assets, label = prediction: quintiles of 2; top mean = 8.5, bottom mean = 0.5
    d = pd.DataFrame({"prediction": np.arange(10.0), "label": np.arange(10.0)})
    codes = np.zeros(10, dtype=int)
    # need 30 dates for availability: repeat the toy date
    big = pd.concat([d] * 30, ignore_index=True)
    out = ml_panel.quantile_spread(big, np.repeat(np.arange(30), 10), 0)
    assert out["mean_spread"] == pytest.approx(8.0)
    assert out["mean_label_by_quantile"] == pytest.approx([0.5, 2.5, 4.5, 6.5, 8.5])
    assert not ml_panel.quantile_spread(d, codes, 0)["available"]


def test_panel_split_decay():
    sp = ml_panel.panel_split_decay(_panel(skill=0.5, seed=4))
    assert sp["available"] and sp["n_train"] == 120 and sp["n_test"] == 80 and sp["test_after_train"]
    assert sp["retention"] == pytest.approx(sp["test_ic"] / sp["train_ic"])


def test_panel_probe_detects_overlap_leakage_and_stays_quiet_otherwise():
    leaky = _panel(n_dates=300, n_sym=12, horizon=10, persistent=True, seed=5)
    dates, codes = ml_panel.date_codes(leaky)
    X = leaky[["feature::f"]].to_numpy(float)
    cv = ml.cv_leakage_probe(X, leaky["label"].to_numpy(float), 11, 5, 7, codes=codes)
    assert cv["unit"] == "dates" and cv["n_dates"] == 300
    assert cv["inflation"] > 0.1
    clean = _panel(n_dates=300, n_sym=12, horizon=1, persistent=False, seed=5)
    _, c2 = ml_panel.date_codes(clean)
    cv2 = ml.cv_leakage_probe(clean[["feature::f"]].to_numpy(float), clean["label"].to_numpy(float), 1, 5, 7, codes=c2)
    assert abs(cv2["inflation"]) < 0.05


def test_probe_sample_keeps_whole_symbols():
    syms = np.repeat([f"S{i}" for i in range(50)], 600)  # 30,000 rows
    mask, kept = ml_panel.probe_sample(syms, 1)
    assert mask.sum() <= ml_panel.MAX_PROBE_ROWS and mask.sum() == kept * 600
    for s in np.unique(syms[mask]):
        assert mask[syms == s].all()
    m2, k2 = ml_panel.probe_sample(syms[:6000], 1)
    assert m2.all() and k2 == 10


def test_validate_signals_panel():
    raw = pd.DataFrame({
        "date": ["2021-01-04", "2021-01-04", "2021-01-04", "2021-01-05", "2021-01-05"],
        "ticker": ["AAA", "BBB", "AAA", "AAA", ""],
        "fwd_ret": [0.01, 0.02, 0.03, 0.04, 0.05],
        "x1": [1, 2, 3, 4, 5],
    })
    clean, rep = validate_signals(raw, {"timestamp": "date", "label": "fwd_ret", "symbol": "ticker"})
    codes = {i.code for i in rep.issues}
    assert {"duplicate_timestamp", "missing_symbol"} <= codes
    assert rep.rows_excluded == 2 and len(clean) == 3
    assert clean["symbol"].tolist() == ["AAA", "BBB", "AAA"] and "feature::ticker" not in clean.columns
    assert any("Cross-sectional panel: 2 symbols" in a for a in rep.assumptions)


def test_panel_pipeline_without_predictions_is_honest():
    df = _panel(n_dates=60, n_sym=8).reset_index().rename(columns={"timestamp": "date", "feature::f": "f"}).drop(columns=["prediction", "split"])
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    out = run_pipeline(df.to_csv(index=False).encode(), "signals", {"symbol": "symbol"}, {})
    json.dumps(out)
    sev = {f["check_id"]: f["severity"] for f in out["findings"]}
    assert out["ml"]["panel"] and out["ml"]["n_symbols"] == 8 and out["ml"]["n_dates"] == 60
    assert sev["ml_predictive_skill"] == "unable_to_assess" and sev["ml_oos_decay"] == "unable_to_assess"
    assert out["ml"]["label_overlap"]["average_uniqueness"] == 1.0


def test_probe_row_cap_is_configurable_and_disclosed():
    from autopsy_engine.autopsy import run_pipeline
    from autopsy_engine.synthetic import SAMPLES, sample_csv

    s = SAMPLES["ml-factor-panel"]
    out = run_pipeline(sample_csv("ml-factor-panel"), s.kind, None, {**s.config, "ml_probe_max_rows": 6000})
    assert out["meta"]["config"]["ml_probe_max_rows"] == 6000
    assert "6,000 rows" in json.dumps(out)
