"""Scoring rules for checks that could not run."""

from autopsy_engine.schemas import Dimension, Finding, Severity
from autopsy_engine.scoring import OPEN_LOSS_NOTICE, score


def _f(check_id: str, severity: Severity, dim: Dimension = Dimension.RISK_QUALITY) -> Finding:
    return Finding(check_id=check_id, title=check_id, category="x", dimension=dim, severity=severity,
                   technical="", plain_english="", evidence={})


def test_unchecked_open_losses_block_strong_without_changing_the_score() -> None:
    base = [_f("walk_forward", Severity.NONE_DETECTED)]
    checked = score(base + [_f("open_loss", Severity.NONE_DETECTED)])
    unchecked = score(base + [_f("open_loss", Severity.UNABLE)])
    assert checked["outcome_label"] == "Strong Evidence" and checked["notice"] is None
    assert unchecked["composite"] == checked["composite"] == 100
    assert unchecked["outcome_label"] == "Conditional Evidence"
    assert "not rated Strong" in unchecked["outcome_reason"]
    assert unchecked["notice"] == OPEN_LOSS_NOTICE


def test_notice_keeps_other_labels_and_is_absent_without_the_check() -> None:
    bad = score([_f("drawdown", Severity.CRITICAL), _f("open_loss", Severity.UNABLE)])
    assert bad["outcome_label"] == "High Integrity Concerns" and bad["notice"] == OPEN_LOSS_NOTICE
    returns_only = score([_f("walk_forward", Severity.NONE_DETECTED)])
    assert returns_only["outcome_label"] == "Strong Evidence" and returns_only["notice"] is None
