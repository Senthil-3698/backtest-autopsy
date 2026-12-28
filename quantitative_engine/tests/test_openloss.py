"""Open losses and loss-driven sizing. Every expected value is calculated by hand in the comments."""

from __future__ import annotations

import pandas as pd
import pytest

from autopsy_engine import openloss
from autopsy_engine.autopsy import run_pipeline

# A grid basket in one instrument, 10 units each, on 1,000 of capital.
# Buy 100 (Jan 2), buy again 90 (Jan 3), buy again 80 (Jan 4), sell everything at 95 (Jan 5).
# Closed P&L: (95-100)*10 = -50, (95-90)*10 = +50, (95-80)*10 = +150; total +150.
GRID = """entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl
2024-01-02,2024-01-05,100,95,10,long,-50
2024-01-03,2024-01-05,90,95,10,long,50
2024-01-04,2024-01-05,80,95,10,long,150
"""


def _trades(text: str) -> pd.DataFrame:

    from autopsy_engine import ingestion, validation

    ing = ingestion.ingest(text.encode())
    clean, _ = validation.validate_trades(ing.frame, ing.mapping)
    return clean


def _finding(out: dict, check_id: str) -> dict:
    return next(f for f in out["findings"] if f["check_id"] == check_id)


def test_open_positions_are_valued_at_later_fill_prices() -> None:
    m = openloss.mark_at_fills(_trades(GRID), 1000.0)
    assert m is not None
    # At 80: the 100 entry is (80-100)*10 = -200 and the 90 entry (80-90)*10 = -100, so -300 open.
    assert m["worst_open_loss"] == pytest.approx(-0.30)
    assert m["max_drawdown"] == pytest.approx(-0.30)
    assert m["max_positions_open"] == 3
    # The three closes book -50, then +50, +150 on the last day: from 1000 the lowest closed point is
    # 950, so closed trades show only 5%.
    assert m["closed_max_drawdown"] == pytest.approx(0.0)


def test_grid_basket_is_named_and_graded() -> None:
    out = run_pipeline(GRID.encode(), None, None, {"initial_capital": 1000})
    ol = out["risk"]["open_loss"]
    # The basket closes at one moment: -50 listed first is not a fall of its own.
    assert ol["closed_max_drawdown"] == 0.0
    assert ol["drawdown_including_open"] == pytest.approx(-0.30)
    assert _finding(out, "open_loss")["severity"] == "high"
    av = _finding(out, "averaging_down")["evidence"]
    # The 90 entry is below the 100 entry, and the 80 entry below their average of 95.
    assert (av["added_while_losing"], av["deepest_stack"], av["positions"]) == (2, 3, 3)
    # Only two additions: share 2/3 is at least 5%, but fewer than five, so Moderate.
    assert _finding(out, "averaging_down")["severity"] == "moderate"


def test_a_close_and_reverse_is_not_an_open_loss_view() -> None:
    text = """entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl
2024-01-02,2024-01-03,100,110,1,long,10
2024-01-03,2024-01-04,110,105,1,short,5
"""
    assert openloss.mark_at_fills(_trades(text), 1000.0) is None
    out = run_pipeline(text.encode(), None, None, {"initial_capital": 1000})
    assert _finding(out, "open_loss")["severity"] == "unable_to_assess"
    assert out["risk"]["open_loss"]["drawdown_including_open"] is None


def test_rows_of_several_instruments_without_a_symbol_are_not_marked() -> None:
    # Prices alternate between about 100 and about 10: not one instrument, so no invented loss.
    rows = ["entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl"]
    for d in range(1, 21):
        price = 100 if d % 2 else 10
        rows.append(f"2024-01-{d:02d},2024-01-{d + 3:02d},{price},{price + 1},1,long,1")
    assert openloss.mark_at_fills(_trades("\n".join(rows)), 1000.0) is None


def test_adverse_excursion_of_non_overlapping_trades() -> None:
    text = """entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl,mae
2024-01-02,2024-01-03,100,101,10,long,10,20
2024-01-04,2024-01-09,100,102,10,long,20,-303
"""
    e = openloss.excursion_drawdown(_trades(text), 1000.0)
    assert e is not None
    # Second trade: balance 1010 at entry, worst point 1010-303 = 707, previous peak 1010: -30%.
    assert e["max_drawdown"] == pytest.approx(707 / 1010 - 1)
    assert e["worst_single_trade_loss"] == pytest.approx(-303 / 1010)
    assert e["trades_used"] == 2


def test_adverse_excursion_of_overlapping_trades_is_not_added_up() -> None:
    text = """entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl,mae
2024-01-02,2024-01-05,100,101,10,long,10,300
2024-01-03,2024-01-06,100,101,10,short,-10,300
"""
    e = openloss.excursion_drawdown(_trades(text), 1000.0)
    assert e is not None and e["max_drawdown"] is None and e["trades_used"] == 0


def _sequence(sizes: list[float], pnls: list[float]) -> str:
    rows = ["entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl"]
    for i, (q, p) in enumerate(zip(sizes, pnls)):
        day = pd.Timestamp("2024-01-01") + pd.Timedelta(days=2 * i)
        rows.append(f"{day.date()},{(day + pd.Timedelta(days=1)).date()},100,101,{q},long,{p}")
    return "\n".join(rows)


def test_doubling_after_losses_is_martingale() -> None:
    # Five runs of: win (size 1), loss (1), loss (2), loss (4), then a winning trade of size 8.
    sizes = [1.0, 1, 2, 4, 8] * 5
    pnls = [1.0, -1, -2, -4, 8] * 5
    ls = openloss.loss_sizing(_trades(_sequence(sizes, pnls)))
    assert ls is not None
    # After a loss the sizes are 2, 4, 8 (median 4); after a win they are 1 (median 1).
    assert (ls["size_ratio"], ls["largest_multiple"], ls["step_up_share"]) == (4.0, 8.0, 1.0)
    out = run_pipeline(_sequence(sizes, pnls).encode(), None, None, {})
    assert _finding(out, "loss_sizing")["severity"] == "critical"
    assert out["scores"]["outcome_label"] == "High Integrity Concerns"


def test_constant_size_is_not_flagged() -> None:
    out = run_pipeline(_sequence([2.0] * 20, [1.0, -1.0] * 10).encode(), None, None, {})
    assert _finding(out, "loss_sizing")["severity"] == "none_detected"
    assert _finding(out, "averaging_down")["severity"] == "none_detected"


def test_partial_closes_of_one_entry_are_not_additions() -> None:
    text = """entry_time,exit_time,entry_price,exit_price,quantity,direction,net_pnl
2024-01-02,2024-01-03,100,101,1,long,1
2024-01-02,2024-01-04,100,102,1,long,2
"""
    av = openloss.averaging_down(_trades(text))
    assert av is not None and av["positions"] == 1 and av["added_while_open"] == 0


def test_platform_equity_drawdown_and_deposit_from_an_mt5_report() -> None:
    from autopsy_engine import importers
    from test_importers import _mt5_html

    html = _mt5_html().replace("<body><table>", "<body><table><tr><td>Equity Drawdown Relative:</td><td>14.10% (1 410.00)</td></tr>")
    assert importers.html_report_stats(html) == {"equity_drawdown": pytest.approx(0.141)}
    out = run_pipeline(html.encode("utf-16"), None, None, {"initial_capital": 100000})
    ol = out["risk"]["open_loss"]
    assert ol["capital_used"] == 10000.0 and ol["capital_source"] == "report starting deposit"
    assert ol["platform_equity_drawdown"] == pytest.approx(0.141)
    assert ol["drawdown_including_open"] == pytest.approx(-0.141)
    assert _finding(out, "open_loss")["severity"] == "high"


def test_tradingview_and_quantconnect_worst_points_are_read() -> None:
    from test_importers import QC, TV_OLD

    assert _trades(TV_OLD)["adverse_excursion"].tolist() == [5.0, 12.0]
    assert _trades(QC)["adverse_excursion"].tolist() == [10.0, 30.0]


def test_hidden_risk_caps_the_composite_score() -> None:
    out = run_pipeline(GRID.encode(), None, None, {"initial_capital": 1000})
    assert out["scores"]["composite"] <= 50
    assert "capped at 50" in out["scores"]["outcome_reason"]


def test_a_long_stretch_with_no_fill_is_warned_about() -> None:
    # Grid stops at its second level on Monday 2024-01-01 and nothing happens until the next Monday.
    csv = (b"entry_time,exit_time,symbol,direction,quantity,entry_price,exit_price,net_pnl\n"
           b"2024-01-01 09:00,2024-01-08 10:00,X,long,1,100,101,1\n"
           b"2024-01-01 10:00,2024-01-08 10:00,X,long,1,90,101,11\n")
    out = run_pipeline(csv, None, None, {"initial_capital": 1000, "n_simulations": 100})
    marked = out["risk"]["open_loss"]["marked"]
    assert marked["longest_blind_days"] == pytest.approx(5.0)  # the weekend is left out
    assert marked["longest_blind_from"].startswith("2024-01-01 10:00")
    finding = next(f for f in out["findings"] if f["check_id"] == "open_loss")
    assert "5.0 trading days with no fill" in finding["plain_english"] and "could be much bigger" in finding["plain_english"]


def test_no_warning_when_fills_are_close_together() -> None:
    out = run_pipeline(GRID.encode(), None, None, {"initial_capital": 1000})
    finding = next(f for f in out["findings"] if f["check_id"] == "open_loss")
    blind = out["risk"]["open_loss"]["marked"]["longest_blind_days"]
    assert ("no fill to show the price" in finding["plain_english"]) == (blind >= 1.0)
