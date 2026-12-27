"""Threshold provenance registry and reproduction of published worked examples."""

from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from autopsy_engine import bias, calibration
from autopsy_engine.calibration import HLZ_P_HURDLE, REFERENCES, THRESHOLDS
from autopsy_engine.overfitting import expected_max_sharpe, psr_from_stats
from autopsy_engine.synthetic import SAMPLES, sample_csv

ENGINE = Path(bias.__file__).parent


def _emitted_check_ids() -> set[str]:
    ids: set[str] = set()
    for p in ENGINE.glob("*.py"):
        ids |= set(re.findall(r'_f\(\s*"([a-z_]+)"', p.read_text(encoding="utf-8")))
    return ids


def test_every_check_has_a_documented_basis():
    emitted = _emitted_check_ids()
    assert emitted, "no checks found"
    assert emitted == set(THRESHOLDS), (emitted - set(THRESHOLDS), set(THRESHOLDS) - emitted)


def test_references_resolve_and_published_entries_cite_something():
    for t in THRESHOLDS.values():
        assert all(r in REFERENCES for r in t.references), t.check_id
        if t.basis in ("published", "informed"):
            assert t.references, f"{t.check_id} is {t.basis} but cites nothing"
    for r in REFERENCES.values():
        assert r.url.startswith("https://") and r.finding


def test_dsr_reproduces_bailey_lopez_de_prado_example():
    # Hand check: SR0 = sqrt(0.5) * ((1-g) z(0.99) + g z(1 - 1/(100e))) = 1.789 annualised.
    ppy = 250
    sr0 = expected_max_sharpe(100, 0.5 / ppy)
    assert sr0 * math.sqrt(ppy) == pytest.approx(1.789, abs=1e-3)
    dsr = psr_from_stats(2.5 / math.sqrt(ppy), sr0, 1250, -3.0, 10.0)
    assert dsr == pytest.approx(0.9004, abs=1e-4)


def test_all_published_cases_reproduce():
    cases = calibration.published_cases()
    assert len(cases) >= 7
    bad = [c["id"] for c in cases if c["reproduced"] is not True]
    assert not bad, bad
    by = {c["id"]: c for c in cases}
    assert by["dsr_worked_example"]["severity"] == "low"  # fails 95%: never "no issue detected"
    assert by["suhonen_median"]["severity"] == "moderate"


def test_hlz_p_hurdle_value():
    assert HLZ_P_HURDLE == pytest.approx(0.0027, abs=1e-4)


@pytest.mark.parametrize("t,expected", [(1.5, "low"), (2.5, "low"), (2.99, "low"), (3.0, "none_detected"), (4.0, "none_detected")])
def test_ranking_signal_uses_t3_hurdle(t, expected):
    f = bias.check_ranking_signal({"available": True, "mean_ic": 0.02, "t_stat": t, "n_periods": 60, "share_positive": 0.6}, 0.2)
    assert f.severity.value == expected
    if 2 <= t < 3:
        assert "t = 3" in f.plain_english


def _skill(p: float) -> dict:
    return {"available": True, "rank_ic": 0.05, "p_value": p, "bootstrap": {"available": True, "lower": 0.01, "upper": 0.09},
            "n": 500, "effective_n": 400.0, "scope": "test rows", "out_of_sample": True}


@pytest.mark.parametrize("p,expected", [(0.2, "moderate"), (0.03, "low"), (0.005, "low"), (0.0026, "none_detected")])
def test_ml_skill_uses_t3_hurdle(p, expected):
    assert bias.check_ml_skill(_skill(p)).severity.value == expected


def test_findings_carry_threshold_basis():
    from autopsy_engine.autopsy import run_pipeline

    s = SAMPLES["robust-trend"]
    out = run_pipeline(sample_csv("robust-trend"), s.kind, None, s.config)
    assert out["calibration_version"] == calibration.CALIBRATION_VERSION
    for f in out["findings"]:
        b = f["threshold_basis"]
        assert b is not None and b["basis"] in ("published", "informed", "judgement") and b["rule"], f["check_id"]
    dsr = next(f for f in out["findings"] if f["check_id"] == "deflated_sharpe")
    assert dsr["threshold_basis"]["basis"] == "published"


def test_registry_is_json_serialisable():
    import json

    reg = calibration.registry()
    json.dumps(reg)
    assert sum(reg["counts"].values()) == len(THRESHOLDS)


@pytest.mark.parametrize("mdd,expected", [(-0.149, "none_detected"), (-0.15, "low"), (-0.199, "low"), (-0.20, "moderate"),
                                          (-0.399, "moderate"), (-0.40, "high"), (-0.599, "high"), (-0.60, "critical")])
def test_drawdown_levels_follow_managed_account_practice(mdd, expected):
    assert bias.check_drawdown(mdd, None, False, 0.1).severity.value == expected


def test_each_upgraded_check_says_what_remains_judgement():
    upgraded = ("bootstrap_sharpe", "tail_risk", "drawdown", "benchmark", "ml_feature_leakage", "universe_membership",
                "universe_lookahead", "ranking_breadth")
    for c in upgraded:
        assert THRESHOLDS[c].basis != "judgement" and "judgement" in THRESHOLDS[c].rationale, c


def test_every_reference_is_used():
    used = {r for t in THRESHOLDS.values() for r in t.references}
    assert used == set(REFERENCES)
