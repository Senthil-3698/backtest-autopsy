"""ML-signal audit: hand-checked toy cases, probe sensitivity and validation (methodology section 13)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import bias, ml
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.ingestion import detect_kind
from autopsy_engine.schemas import Severity
from autopsy_engine.validation import ValidationError, validate_signals


def _idx(n: int) -> pd.DatetimeIndex:
    return pd.date_range("2020-01-01", periods=n, freq="D")


# ------------------------------------------------------------------ label overlap


def test_label_spans_from_horizon_and_label_end():
    idx = _idx(5)
    assert ml.label_spans(idx, None, 3).tolist() == [3, 3, 3, 2, 1]  # truncated at the last row
    ends = pd.Series([idx[2], pd.NaT, idx[0], idx[4], idx[4]])
    # row 0 covers rows 0..2; row 1 falls back to the horizon; row 2 ends before itself -> span 1
    assert ml.label_spans(idx, ends, 2).tolist() == [3, 2, 1, 2, 1]


def test_average_uniqueness_hand_calculation():
    # labels: 0 covers rows {0,1}; 1 covers {1,2}; 2 covers {2}. Concurrency = [1, 2, 2].
    # uniqueness = [(1 + 1/2)/2, (1/2 + 1/2)/2, 1/2] = [0.75, 0.5, 0.5]
    out = ml.average_uniqueness(np.array([2, 2, 1]))
    assert out["average_uniqueness"] == pytest.approx((0.75 + 0.5 + 0.5) / 3)
    assert out["effective_n"] == pytest.approx(1.75)
    assert out["mean_concurrency"] == pytest.approx(5 / 3)
    assert out["max_span"] == 2


def test_non_overlapping_labels_are_fully_unique():
    out = ml.average_uniqueness(np.ones(50, dtype=np.int64))
    assert out["average_uniqueness"] == 1.0 and out["effective_n"] == 50.0


def test_constant_horizon_uniqueness_is_about_one_over_h():
    out = ml.average_uniqueness(ml.label_spans(_idx(2000), None, 10))
    assert out["average_uniqueness"] == pytest.approx(0.1, rel=0.02)


# ------------------------------------------------------------------ skill


def test_spearman_and_significance():
    a = np.arange(10.0)
    assert ml.spearman(a, a**3) == pytest.approx(1.0)
    assert ml.spearman(a, -a) == pytest.approx(-1.0)
    assert ml.spearman(a, np.ones(10)) is None  # constant
    assert ml.spearman(np.array([1.0, np.nan]), np.array([1.0, 2.0])) is None  # too few finite pairs
    # t = rho * sqrt((n-2)/(1-rho^2)); rho = 0.3, n = 102 -> t = 0.3 * sqrt(100 / 0.91)
    s = ml.ic_significance(0.3, 102)
    assert s["t_stat"] == pytest.approx(0.3 * np.sqrt(100 / 0.91))
    assert 0.001 < s["p_value"] < 0.005
    # The same IC on a tenth of the effective sample is much less significant
    assert ml.ic_significance(0.3, 10.2)["p_value"] > 0.3


def _signals(n: int = 400, seed: int = 0, skill: float = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    y = rng.normal(size=n)
    pred = skill * y + rng.normal(size=n)
    split = np.where(np.arange(n) < int(0.7 * n), "train", "test")
    return pd.DataFrame({"prediction": pred, "label": y, "split": split}, index=_idx(n))


def test_prediction_skill_uses_test_rows_when_split_supplied():
    df = _signals()
    df.loc[df["split"] == "train", "prediction"] = df.loc[df["split"] == "train", "label"]  # memorised training rows
    sk = ml.prediction_skill(df, float(len(df)), 1, 200, 1)
    assert sk["out_of_sample"] and sk["scope"] == "test rows only" and sk["n"] == 120
    no_split = ml.prediction_skill(df.drop(columns="split"), float(len(df)), 1, 200, 1)
    assert not no_split["out_of_sample"] and no_split["rank_ic"] > 0.5
    assert sk["rank_ic"] < no_split["rank_ic"] - 0.3  # memorised training rows no longer inflate the IC
    # without held-out rows a strong IC is never rated better than Low
    assert bias.check_ml_skill(no_split).severity == Severity.LOW


def test_genuine_skill_is_not_flagged():
    sk = ml.prediction_skill(_signals(skill=0.6, seed=3), 400.0, 1, 300, 2)
    assert sk["rank_ic"] > 0.3 and sk["p_value"] < 0.01 and sk["bootstrap"]["lower"] > 0
    assert bias.check_ml_skill(sk).severity == Severity.NONE_DETECTED


def test_split_decay_retention():
    df = _signals(skill=0.6, seed=5)
    sp = ml.split_decay(df)
    assert sp["available"] and sp["n_train"] == 280 and sp["n_test"] == 120 and sp["test_after_train"]
    assert sp["retention"] == pytest.approx(sp["test_ic"] / sp["train_ic"])
    assert ml.split_decay(df.drop(columns="split"))["available"] is False
    # test rows interleaved with training rows: decay can never be rated better than Low
    mixed = df.copy()
    mixed["split"] = np.where(np.arange(len(df)) % 3 == 0, "test", "train")
    m = ml.split_decay(mixed)
    assert not m["test_after_train"]
    assert bias.check_ml_split(m).severity != Severity.NONE_DETECTED


# ------------------------------------------------------------------ leakage probes


def _overlap_case(h: int, persistent: bool, n: int = 1200, seed: int = 11) -> tuple[np.ndarray, np.ndarray]:
    """Label = sum of the next h iid shocks (no genuine predictability). Persistent features make
    neighbouring rows look alike, which is what lets shuffled folds leak overlapping labels."""
    rng = np.random.default_rng(seed)
    e = rng.normal(size=n + h)
    y = np.convolve(e[1:], np.ones(h), mode="valid")[:n]
    X = np.cumsum(rng.normal(size=(n, 3)), axis=0) if persistent else rng.normal(size=(n, 3))
    return X, y


def test_cv_probe_detects_overlap_leakage():
    X, y = _overlap_case(10, persistent=True)
    cv = ml.cv_leakage_probe(X, y, 10, 5, 7)
    assert cv["available"] and cv["embargo"] == 12  # max(span, ceil(1% of 1200))
    sc = cv["schemes"]
    assert sc["shuffled"]["rank_ic"] > 0.25 and sc["purged"]["rank_ic"] < 0.1
    assert cv["inflation"] > 0.2
    assert bias.check_ml_cv_leakage(cv).severity == Severity.HIGH


@pytest.mark.parametrize("h,persistent", [(10, False), (1, True)])
def test_cv_probe_quiet_without_overlap_or_persistence(h, persistent):
    X, y = _overlap_case(h, persistent)
    cv = ml.cv_leakage_probe(X, y, h, 5, 7)
    assert abs(cv["inflation"]) < 0.05


def test_cv_probe_unavailable_cases():
    assert not ml.cv_leakage_probe(np.empty((500, 0)), np.zeros(500), 1, 5, 0)["available"]
    assert not ml.cv_leakage_probe(np.zeros((50, 2)), np.zeros(50), 1, 5, 0)["available"]
    assert bias.check_ml_cv_leakage({"available": False, "reason": "x"}).severity == Severity.UNABLE


def test_cv_finding_takes_worse_of_full_and_screened_probe():
    X, y = _overlap_case(10, persistent=True)
    cv = ml.cv_leakage_probe(X[:, :1] * 0 + y[:, None], y, 10, 5, 7)  # a feature equal to the label masks leakage
    assert cv["inflation"] < 0.05
    cv["excluding_flagged"] = ml.cv_leakage_probe(X, y, 10, 5, 7) | {"excluded": ["copy_of_label"]}
    f = bias.check_ml_cv_leakage(cv)
    assert f.severity == Severity.HIGH and "copy_of_label" in f.technical


def test_feature_screen_ranks_mirrors_first():
    rng = np.random.default_rng(2)
    y = rng.normal(size=500)
    X = np.column_stack([rng.normal(size=500), y + 0.05 * rng.normal(size=500), 0.5 * y + rng.normal(size=500)])
    screen = ml.feature_screen(X, y, ["noise", "mirror", "weak"])
    assert [d["feature"] for d in screen] == ["mirror", "weak", "noise"]
    assert bias.check_ml_feature_leakage(screen).severity == Severity.HIGH
    assert bias.check_ml_feature_leakage(screen[1:]).severity == Severity.NONE_DETECTED
    assert bias.check_ml_feature_leakage([]).severity == Severity.UNABLE


# ------------------------------------------------------------------ ingestion and validation


def test_signals_kind_detected():
    assert detect_kind(["date", "label", "prediction", "mom_20"])[0] == "signals"
    assert detect_kind(["date", "return"])[0] == "returns"


def test_validate_signals_reports_every_problem():
    raw = pd.DataFrame({
        "date": ["2021-01-01", "2021-01-02", "2021-01-02", "bad", "2021-01-05", "2021-01-06"],
        "fwd_ret": [0.01, 0.02, 0.03, 0.04, "x", 0.06],
        "pred": [0.1, None, 0.3, 0.4, 0.5, 0.6],
        "end": ["2021-01-03", "2020-12-01", "2021-01-04", "2021-01-05", "2021-01-06", "2021-01-07"],
        "fold": ["train", "TRAIN", "test", "oos", "holdout", "validation?"],
        "mom": [1, 2, 3, 4, 5, 6],
        "ticker": ["A"] * 6,
    })
    mapping = {"timestamp": "date", "label": "fwd_ret", "prediction": "pred", "label_end": "end", "split": "fold"}
    clean, rep = validate_signals(raw, mapping)
    codes = {i.code for i in rep.issues}
    assert {"invalid_timestamp", "missing_value", "duplicate_timestamp", "missing_optional", "label_end_before_timestamp", "unknown_split"} <= codes
    # bad timestamp, non-numeric label and the duplicate are excluded and counted; nothing silently dropped
    assert rep.rows_excluded == 3 and rep.rows_usable == 3 == len(clean)
    assert list(clean.columns).count("feature::mom") == 1 and "feature::ticker" not in clean.columns
    assert any("ticker" in a for a in rep.assumptions)
    assert clean["split"].iloc[:2].tolist() == ["train", "train"] and pd.isna(clean["split"].iloc[2])
    with pytest.raises(ValidationError):
        validate_signals(raw, {"timestamp": "date"})


# ------------------------------------------------------------------ pipeline


def _csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode()


def test_ml_pipeline_without_predictions_or_features_is_honest():
    rng = np.random.default_rng(4)
    df = pd.DataFrame({"date": _idx(200).strftime("%Y-%m-%d"), "label": rng.normal(size=200)})
    out = run_pipeline(_csv(df), "signals", None, {})
    json.dumps(out)
    sev = {f["check_id"]: f["severity"] for f in out["findings"]}
    assert sev["ml_predictive_skill"] == "unable_to_assess" and sev["ml_cv_leakage"] == "unable_to_assess"
    assert sev["ml_feature_leakage"] == "unable_to_assess" and sev["look_ahead"] == "unable_to_assess"
    assert out["meta"]["workflow"] == "ml_signal_audit"
    assert out["scores"]["outcome_label"] != "Strong Evidence"


def test_ml_pipeline_uses_label_horizon_config():
    rng = np.random.default_rng(6)
    df = pd.DataFrame({"date": _idx(300).strftime("%Y-%m-%d"), "label": rng.normal(size=300), "prediction": rng.normal(size=300)})
    one = run_pipeline(_csv(df), "signals", None, {"label_horizon": 1})["ml"]["label_overlap"]
    five = run_pipeline(_csv(df), "signals", None, {"label_horizon": 5})["ml"]["label_overlap"]
    assert one["average_uniqueness"] == 1.0 and five["average_uniqueness"] == pytest.approx(0.2, rel=0.05)


def test_trial_grid_for_signals_is_reported_not_silently_used():
    rng = np.random.default_rng(6)
    df = pd.DataFrame({"date": _idx(100).strftime("%Y-%m-%d"), "label": rng.normal(size=100)})
    out = run_pipeline(_csv(df), "signals", None, {}, trials_raw=b"date,a\n2020-01-01,0.1\n")
    assert any("trial-grid" in w for w in out["meta"]["ingestion"]["warnings"])


# ------------------------------------------------------------------ CPCV


def test_cpcv_paths_count_and_coverage():
    X, y = _overlap_case(1, persistent=False, n=600)
    cp = ml.cpcv_paths(X, y, y.size, None, 1, 6)
    # C(6, 2) = 15 splits; phi = 2 * 15 / 6 = 5 paths, each predicting every row exactly once
    assert cp["available"] and cp["n_splits"] == 15 and cp["n_paths"] == 5 and len(cp["path_rank_ic"]) == 5
    assert cp["path_coverage"] == 1.0
    assert cp["min"] <= cp["mean"] <= cp["max"]
    assert not ml.cpcv_paths(X[:10], y[:10], 10, None, 1, 0)["available"]


def test_cpcv_in_probe_separates_leakage_from_noise():
    X, y = _overlap_case(10, persistent=True)
    cv = ml.cv_leakage_probe(X, y, 10, 5, 7)
    assert cv["cpcv"]["shuffled_above_every_path"] and cv["cpcv"]["max"] < 0.15
    X2, y2 = _overlap_case(1, persistent=False)
    cv2 = ml.cv_leakage_probe(X2, y2, 1, 5, 7)
    assert cv2["cpcv"]["available"] and abs(cv2["cpcv"]["mean"]) < 0.1


def test_cv_rating_lowered_when_shuffled_within_cpcv_paths():
    base = {"available": True, "k": 5, "label_span": 10, "embargo": 12, "n_features": 3, "unit": "rows",
            "schemes": {k: {"rank_ic": v, "fold_rank_ic": [], "folds": 5} for k, v in (("shuffled", 0.15), ("contiguous", 0.03), ("purged", 0.03))},
            "inflation": 0.12}
    cp = {"available": True, "n_groups": 6, "n_test_groups": 2, "n_splits": 15, "n_paths": 5, "min": 0.0, "max": 0.1, "mean": 0.05}
    above = bias.check_ml_cv_leakage(base | {"cpcv": cp | {"shuffled_above_every_path": True}})
    within = bias.check_ml_cv_leakage(base | {"cpcv": cp | {"max": 0.2, "shuffled_above_every_path": False}})
    assert above.severity == Severity.HIGH and within.severity == Severity.MODERATE
    assert "lowered one level" in within.technical
    assert bias.check_ml_cv_leakage(base).severity == Severity.HIGH  # no CPCV: thresholds alone
