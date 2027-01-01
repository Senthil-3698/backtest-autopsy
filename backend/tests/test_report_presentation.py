"""The PDF puts insufficient evidence first, marks unstable figures, and still renders older results."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from autopsy_engine.autopsy import run_pipeline
from backtest_autopsy.reports import pdf

TRADES = (b"entry_time,exit_time,direction,quantity,entry_price,exit_price,net_pnl\n"
          b"2024-01-01 10:00,2024-01-04 10:00,long,100,100,106,600\n2024-01-02 10:00,2024-01-05 10:00,long,100,96,102,600\n")


@pytest.fixture()
def texts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []
    original = pdf.Paragraph
    # isinstance checks in the module need a class, so record through a subclass.
    monkeypatch.setattr(pdf, "Paragraph", type("P", (original,), {"__init__": lambda self, text, *a, **k: (seen.append(text), original.__init__(self, text, *a, **k))[1]}))
    return seen


def test_pct_keeps_small_values_visible() -> None:
    assert [pdf.pct(x) for x in (None, 0.0, 0.000021, -0.000021, 0.1)] == ["n/a", "0.00%", "0.0021%", "-0.0021%", "10.00%"]


def test_insufficient_evidence_comes_before_label_and_score(texts: list[str]) -> None:
    r = run_pipeline(TRADES, None, None, {"n_simulations": 100, "declared_synthetic": True})
    assert pdf.render_pdf(r, "Two trades").startswith(b"%PDF")
    joined = "\n".join(texts)
    assert joined.index("Insufficient evidence to qualify") < joined.index("High Integrity Concerns") < joined.index("Composite of the checks that could run")
    for expected in ("CAGR (unstable)", "fill-observed lower-bound estimate", "[No issue detected at observed fills only]", "Max realised drawdown (closed trades)",
                     "Data origin declared by the user", "(1 of 2 removed, 50.0%), net P&amp;L moves", "Historical VaR 95% (loss size)"):
        assert expected in joined, expected


def test_results_stored_by_older_engines_still_render() -> None:
    r = copy.deepcopy(run_pipeline(TRADES, None, None, {"n_simulations": 100}))
    r["scores"].pop("evidence")
    r["performance"].pop("annualisation")
    r["overfitting"].pop("min_track_record_context")
    r["risk"]["open_loss"].pop("observed_by")
    for k in ("top5pct_trades_count", "n_trades"):
        r["risk"]["trade_concentration"].pop(k)
    for k in ("change_point", "rolling_trades"):
        r["robustness"].pop(k)
    for f in r["findings"]:
        f.pop("scope")
    for k in ("declared_synthetic", "split_fraction"):
        r["meta"]["config"].pop(k)
    assert pdf.render_pdf(r, "Old").startswith(b"%PDF")
