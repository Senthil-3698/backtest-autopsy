"""How much the evidence supports: sufficiency, annualisation, scope of a clean result, sizing definitions.

Cases follow an independent evaluation of engine 0.14.1 (synthetic data, January 2027). Every
expected value is calculated by hand in the comments.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import bias, openloss, overfitting, robustness
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.schemas import Dimension, Finding, Severity
from autopsy_engine.scoring import score


def _csv(pnls: list[float], sizes: list[float] | None = None, step: int = 1) -> bytes:
    days = pd.bdate_range("2024-01-01", periods=len(pnls) * step)
    rows = ["entry_time,exit_time,direction,quantity,entry_price,exit_price,net_pnl"]
    for i, p in enumerate(pnls):
        q = sizes[i] if sizes else 10
        d = days[i * step].date()
        rows.append(f"{d} 10:00,{d} 15:00,long,{q},100,{100 + p / q},{p}")
    return "\n".join(rows).encode()


def _run(raw: bytes, **cfg: Any) -> dict[str, Any]:
    return run_pipeline(raw, None, None, {"n_simulations": 100, **cfg})


def _finding(out: dict[str, Any], check_id: str) -> dict[str, Any]:
    return next(f for f in out["findings"] if f["check_id"] == check_id)


def _f(check_id: str, severity: Severity, dim: Dimension = Dimension.RISK_QUALITY, **ev: Any) -> Finding:
    return Finding(check_id=check_id, title=check_id, category="x", dimension=dim, severity=severity, technical="", plain_english="", evidence=ev)


# ------------------------------------------------------------------ evidence sufficiency

def test_five_trades_are_insufficient_evidence_whatever_the_other_checks_say() -> None:
    out = _run(_csv([100, 100, -100, 100, 100], step=4))
    sc = out["scores"]
    assert sc["evidence"]["sufficient"] is False
    assert "from 5 closed trades" in sc["evidence"]["reasons"][0]
    assert sc["composite"] == 50 and "too few observations" in sc["outcome_reason"]
    assert sc["outcome_label"] == "High Integrity Concerns"


def test_low_coverage_is_stated_but_does_not_change_the_score() -> None:
    sc = score([_f("drawdown", Severity.NONE_DETECTED), _f("tail_risk", Severity.UNABLE), _f("pbo", Severity.UNABLE)])
    assert sc["composite"] == 100 and sc["evidence"]["sufficient"] is False
    assert sc["evidence"]["reasons"] == ["Only 33% of the applicable checks could run on the supplied data."]


def test_enough_evidence_has_no_headline_and_the_lowest_cap_wins() -> None:
    assert score([_f("drawdown", Severity.NONE_DETECTED)])["evidence"] == {"sufficient": True, "headline": None, "reasons": []}
    passed = [_f(f"ok{i}", Severity.NONE_DETECTED) for i in range(9)]
    both = score(passed + [_f("sample_size", Severity.CRITICAL, observations=5), _f("loss_sizing", Severity.CRITICAL)])
    assert both["composite"] == 30 and "understate the risk" in both["outcome_reason"]


# ------------------------------------------------------------------ annualised figures

def test_annualised_figures_are_marked_on_short_records() -> None:
    short = ts.annualisation_caveat(20, 0.08, 5)
    assert not short["stable"] and len(short["reasons"]) == 3 and "1.0 months" in short["note"]
    assert ts.annualisation_caveat(252, 1.0, 30) == {"stable": True, "reasons": [], "note": None}
    assert not ts.annualisation_caveat(252, 1.0, 29)["stable"]
    assert ts.annualisation_caveat(252, 1.0)["stable"]  # no closed trades in this workflow


def test_strategy_and_trade_audits_carry_the_mark() -> None:
    assert _run(_csv([5.0, -3.0] * 20))["performance"]["annualisation"]["stable"] is False  # two months
    assert _run(_csv([5.0, -3.0] * 150))["performance"]["annualisation"]["stable"] is True  # 300 business days


# ------------------------------------------------------------------ open losses

OVERLAP = b"""entry_time,exit_time,direction,quantity,entry_price,exit_price,net_pnl
2024-01-01 10:00,2024-01-04 10:00,long,100,100,106,600
2024-01-02 10:00,2024-01-05 10:00,long,100,96,102,600
"""


def test_clean_result_from_fills_only_says_so() -> None:
    out = _run(OVERLAP)
    ol, f = out["risk"]["open_loss"], _finding(out, "open_loss")
    # At the second fill (96) the first position is (96 - 100) * 100 = -400 on 100,000.
    assert ol["drawdown_including_open"] == pytest.approx(-0.004)
    assert ol["observed_by"] == {"label": "fill-observed lower-bound estimate", "scope": "at observed fills only"}
    assert f["severity"] == "none_detected" and f["severity_label"] == "No issue detected at observed fills only"
    assert "does not show that there were none" in f["plain_english"] and "-0.0%" not in f["plain_english"] + f["technical"]


def test_adverse_excursion_is_named_and_partial_use_is_disclosed() -> None:
    one = b"entry_time,exit_time,direction,quantity,entry_price,exit_price,net_pnl,mae\n2024-01-01 10:00,2024-01-04 10:00,long,100,100,104,400,4000\n"
    out = _run(one)
    # 4,000 of 100,000 while the closed result is a 400 profit.
    assert out["risk"]["open_loss"]["drawdown_including_open"] == pytest.approx(-0.04)
    assert out["risk"]["open_loss"]["observed_by"] == {"label": "individual adverse excursion", "scope": ""}
    partial = openloss._observed_by({"x": 1}, {"max_drawdown": -0.1, "trades_used": 3}, None, 10)
    assert partial["scope"] == "in the 3 of 10 trades whose worst point could be used and at observed fills"
    assert openloss._observed_by({"x": 1}, None, 0.2, 10)["scope"] == ""  # the platform saw the whole path


# ------------------------------------------------------------------ position sizing

def test_sizing_ratios_name_their_denominators() -> None:
    # Six runs of: loss at 1, loss at 4, loss at 16, win at 64, win at 1, win at 1.
    pnls, sizes = [-50.0, -60, -70, 150, 90, 120] * 6, [1.0, 4, 16, 64, 1, 1] * 6
    ev = _finding(_run(_csv(pnls, sizes)), "loss_sizing")
    # After a loss: 4, 16, 64 (median 16). After a win: 1 (median 1). Each step is 4 times the loser.
    e = ev["evidence"]
    assert (e["size_ratio"], e["largest_multiple"], e["largest_step"], e["steps_up"]) == (16.0, 64.0, 4.0, 18)
    assert "64.0 times the median after a win" in ev["technical"] and "4.0 times the losing position" in ev["technical"]


def test_no_median_escalation_still_reports_the_larger_entries() -> None:
    # Runs of: loss at 4, loss at 1, win at 4, win at 4. After a loss: 1 and 4; after a win: 4 and 4.
    f = _finding(_run(_csv([-50.0, -60, 150, 90] * 6, [4.0, 1, 4, 4] * 6)), "loss_sizing")
    # Median after a loss = 2.5, after a win = 4: 0.625. Only 1 -> 4 is a step up: 6 of 12.
    assert f["severity"] == "none_detected" and f["evidence"]["size_ratio"] == pytest.approx(0.625)
    assert "No systematic increase" in f["plain_english"] and "6 of 12 entries" in f["plain_english"]


def test_no_comparable_entries_is_unassessable_even_with_one_size() -> None:
    f = _finding(_run(_csv([400.0])), "loss_sizing")
    assert f["severity"] == "unable_to_assess" and "0 after a loss, 0 after a win" in f["technical"]


# ------------------------------------------------------------------ small numbers

def test_small_percentages_are_not_printed_as_zero() -> None:
    assert [bias._pct(x) for x in (0.0, -0.0, 0.000021, -0.0000910, 0.1234)] == ["0.0%", "0.0%", "0.0021%", "-0.0091%", "12.3%"]
    assert bias._pct(1e-12) == "0.0000000%"  # below any meaningful precision


def test_best_five_percent_reports_what_was_removed() -> None:
    f = _finding(_run(_csv([7.2, -9.1, 4.0])), "trade_concentration")
    # ceil(0.05 * 3) = 1 of 3 trades; 2.1 - 7.2 = -5.1.
    assert (f["evidence"]["trades_removed"], f["evidence"]["trades_total"]) == (1, 3)
    assert f["evidence"]["net_without_top5pct"] == pytest.approx(-5.1) and "1 of 3 removed, 33.3%" in f["technical"]


# ------------------------------------------------------------------ minimum track record

def test_near_zero_sharpe_makes_min_track_record_uninformative() -> None:
    # 75% wins then 25% wins: zero net, so the Sharpe ratio is almost exactly zero.
    out = _run(_csv([100.0, 100, 100, -100] * 15 + [-100.0, -100, -100, 100] * 15))
    assert out["overfitting"]["min_track_record_length"] > 1e6
    assert out["overfitting"]["min_track_record_context"]["informative"] is False
    assert "not practically informative" in _finding(out, "sample_size")["technical"]
    assert overfitting.min_track_record_context(1000.0, 100)["informative"] is True
    assert overfitting.min_track_record_context(None, 100) == {"informative": None, "note": None}


# ------------------------------------------------------------------ stability

def test_split_is_configurable_and_other_splits_are_shown() -> None:
    out = _run(_csv([100.0, 100, 100, -100] * 15 + [-100.0, -100, -100, 100] * 15), split_fraction=0.5)
    ss = out["robustness"]["split_sample"]
    assert ss["fraction"] == 0.5 and [r["fraction"] for r in ss["sensitivity"]] == [0.5, 0.6, 0.7, 0.8]
    assert [r["observations_early"] for r in ss["sensitivity"]] == [60, 72, 84, 96]
    assert [r["selected"] for r in ss["sensitivity"]] == [True, False, False, False]
    assert "first 50%" in _finding(out, "stability_split")["technical"]


def test_change_point_matches_a_hand_calculation() -> None:
    x = pd.Series([1.0] * 30 + [-1.0] * 30, index=pd.date_range("2024-01-01", periods=60))
    cp = robustness.change_point(x)
    # Mean 0, largest partial sum 30. Lag = floor(4 * 0.6^(2/9)) = 3; autocovariances 1, 57/60, 54/60, 51/60
    # with weights 3/4, 1/2, 1/4 give 1 + 2 * 1.375 = 3.75. Statistic 30 / sqrt(3.75 * 60) = 2.
    assert cp["lag"] == 3 and cp["statistic"] == pytest.approx(2.0)
    assert cp["p_value"] == pytest.approx(2 * (math.exp(-8) - math.exp(-32)), rel=1e-6)  # Kolmogorov tail
    assert cp["last_before"] == "2024-01-30" and (cp["mean_before"], cp["mean_after"]) == (1.0, -1.0)
    assert not robustness.change_point(x * 0)["available"] and not robustness.change_point(x[:59])["available"]


def test_change_point_rarely_fires_on_noise() -> None:
    rng = np.random.default_rng(7)
    idx = pd.date_range("2024-01-01", periods=250)
    hits = sum(robustness.change_point(pd.Series(rng.normal(size=250), index=idx))["p_value"] < 0.05 for _ in range(400))
    assert hits / 400 <= 0.07  # nominal 5%


def test_rolling_trades_hand_calculation() -> None:
    t = pd.DataFrame({"exit_time": pd.date_range("2024-01-01", periods=60), "net_pnl": [2.0] * 30 + [-1.1] * 30})
    r = robustness.rolling_trades(t)
    # A window with k losers has mean 2 - 3.1k/30, positive for k = 0..19: 20 of 31 windows.
    assert r["n_windows"] == 31 and r["share_positive_expectancy"] == pytest.approx(20 / 31)
    assert (r["expectancy_max"], r["expectancy_last"]) == (pytest.approx(2.0), pytest.approx(-1.1))
    assert r["windows_without_losses"] == 1 and r["profit_factor_last"] == pytest.approx(0.0, abs=1e-9)
    assert not robustness.rolling_trades(t[:59])["available"]
