"""Explainable integrity scoring.

Severity -> points: Critical 0, High 25, Moderate 55, Low 80, No issue detected 100.
"Unable to assess" contributes NO points and lowers evidence coverage instead.

Dimension score = mean points of its assessed checks, rounded to the nearest 5.
Dimension coverage = assessed checks / all checks in that dimension.
Composite = coverage-weighted mean of dimension scores, rounded to the nearest 5.
It is then capped at 50 when a check for hidden risk (losses in open trades, adding to losers,
raising size after losses) is High, and at 30 when one is Critical: passing checks on a record that
understates its own risk must not average that away. It is also capped at 50 when the sample-size
check is Critical (fewer than 30 return observations): passing checks on a handful of observations
say little. The caps are judgement.

Evidence sufficiency is stated separately from the score and the label. It is "insufficient" when the
sample-size check is Critical or coverage is below 50%; the report then puts that statement before the
score. Low coverage alone never changes the score.

When the open-loss check is "Unable to assess" (the file gives nothing to measure losses on open trades),
the report carries a notice beside the score and rule 4 cannot apply. The score itself is unchanged,
because missing evidence is not evidence of a fault.

Outcome label (applied in order):
1. any Critical finding                                   -> High Integrity Concerns
2. two or more High findings                              -> High Integrity Concerns
3. overall coverage < 50%                                 -> Insufficient Evidence
4. composite >= 80, no High, and an assessed out-of-sample
   test (walk-forward or PBO) scoring >= 75, and the open-loss
   check not "Unable to assess"                            -> Strong Evidence
5. composite >= 65                                        -> Conditional Evidence
6. otherwise                                              -> Weak Evidence

These labels describe the quality of the supplied backtest evidence, NOT expected returns.
"""

from __future__ import annotations

from typing import Any

from autopsy_engine.schemas import DIMENSION_LABELS, Dimension, Finding, OutcomeLabel, Severity

POINTS = {Severity.CRITICAL: 0, Severity.HIGH: 25, Severity.MODERATE: 55, Severity.LOW: 80, Severity.NONE_DETECTED: 100}
OOS_CHECKS = {"walk_forward", "pbo", "ml_oos_decay"}
HIDDEN_RISK_CHECKS = {"open_loss", "averaging_down", "loss_sizing"}
HIDDEN_RISK_CAPS = {Severity.CRITICAL: 30, Severity.HIGH: 50}
SMALL_SAMPLE_CAP = 50
MIN_COVERAGE = 0.5
OPEN_LOSS_NOTICE = ("Losses on open trades were not checked: this file does not show how far trades went against you "
                    "before they closed. The score does not cover that risk.")


def _r5(x: float) -> int:
    return int(5 * round(x / 5))


def evidence_status(findings: list[Finding], coverage: float) -> dict[str, Any]:
    """Whether the supplied evidence can support any conclusion, apart from how the checks came out."""
    reasons: list[str] = []
    for f in findings:
        if f.check_id == "sample_size" and f.severity == Severity.CRITICAL:
            n, trades = f.evidence.get("observations"), f.evidence.get("trades")
            reasons.append(f"The record is too short for reliable statistics: {n} return observations"
                           + (f" from {trades} closed trade{'' if trades == 1 else 's'}" if trades is not None else "") + " (at least 30 observations are needed).")
    if coverage < MIN_COVERAGE:
        reasons.append(f"Only {coverage:.0%} of the applicable checks could run on the supplied data.")
    return {"sufficient": not reasons, "headline": "Insufficient evidence to qualify this backtest" if reasons else None, "reasons": reasons}


def score(findings: list[Finding]) -> dict[str, Any]:
    dims: list[dict[str, Any]] = []
    for d in Dimension:
        fs = [f for f in findings if f.dimension == d]
        assessed = [f for f in fs if f.severity != Severity.UNABLE]
        sc = _r5(sum(POINTS[f.severity] for f in assessed) / len(assessed)) if assessed else None
        dims.append({
            "dimension": d.value,
            "label": DIMENSION_LABELS[d],
            "score": sc,
            "checks": len(fs),
            "assessed": len(assessed),
            "coverage": (len(assessed) / len(fs)) if fs else 0.0,
            "worst": min((f.severity for f in assessed), key=lambda s: POINTS[s]).value if assessed else None,
        })
    total = sum(x["checks"] for x in dims)
    assessed_n = sum(x["assessed"] for x in dims)
    coverage = assessed_n / total if total else 0.0
    w = [(x["score"], x["coverage"]) for x in dims if x["score"] is not None]
    composite = _r5(sum(s * c for s, c in w) / sum(c for _, c in w)) if w else None
    caps = [(HIDDEN_RISK_CAPS[f.severity], "the closed trades understate the risk") for f in findings if f.check_id in HIDDEN_RISK_CHECKS and f.severity in HIDDEN_RISK_CAPS]
    caps += [(SMALL_SAMPLE_CAP, "there are too few observations for the passed checks to mean much") for f in findings if f.check_id == "sample_size" and f.severity == Severity.CRITICAL]
    cap, cap_reason = min(caps, key=lambda c: c[0], default=(None, ""))
    capped = composite is not None and cap is not None and composite > cap
    if capped:
        composite = cap
    n_crit = sum(f.severity == Severity.CRITICAL for f in findings)
    n_high = sum(f.severity == Severity.HIGH for f in findings)
    oos = [f for f in findings if f.check_id in OOS_CHECKS and f.severity != Severity.UNABLE]
    oos_ok = any(POINTS[f.severity] >= 75 for f in oos)
    unchecked = any(f.check_id == "open_loss" and f.severity == Severity.UNABLE for f in findings)
    strong_evidence = composite is not None and composite >= 80 and n_high == 0 and oos_ok
    if n_crit:
        label, why = OutcomeLabel.HIGH_CONCERNS, f"{n_crit} critical finding(s)."
    elif n_high >= 2:
        label, why = OutcomeLabel.HIGH_CONCERNS, f"{n_high} high-concern findings."
    elif coverage < MIN_COVERAGE:
        label, why = OutcomeLabel.INSUFFICIENT, f"Only {coverage:.0%} of applicable checks could be performed with the supplied data." + (f" {n_high} high concern(s) were found among the checks that could run." if n_high else "")
    elif strong_evidence and not unchecked:
        label, why = OutcomeLabel.STRONG, "High composite score, no high concerns, and a passed out-of-sample test."
    elif composite is not None and composite >= 65:
        label = OutcomeLabel.CONDITIONAL
        why = "Reasonable evidence overall" + ("" if oos_ok else ", but no passed out-of-sample test (walk-forward or PBO) is available") + (f"; {n_high} high concern" if n_high else "") + "."
    else:
        label, why = OutcomeLabel.WEAK, "Several moderate or high concerns lower the evidence quality."
    if strong_evidence and unchecked and label == OutcomeLabel.CONDITIONAL:
        why = "High composite score and a passed out-of-sample test, but not rated Strong: losses on open trades could not be checked."
    if capped:
        why += f" The score is capped at {cap} because {cap_reason}."
    return {
        "dimensions": dims,
        "composite": composite,
        "coverage": coverage,
        "outcome_label": label.value,
        "outcome_reason": why,
        "evidence": evidence_status(findings, coverage),
        "notice": OPEN_LOSS_NOTICE if unchecked else None,
        "counts": {s.value: sum(f.severity == s for f in findings) for s in Severity},
        "methodology": __doc__,
    }
