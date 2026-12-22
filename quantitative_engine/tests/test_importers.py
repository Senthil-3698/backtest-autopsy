"""Platform importers. Fixtures are hand-built in each platform's documented layout (not real user
exports); every expected value below is calculated by hand in the comments."""

from __future__ import annotations

import pandas as pd
import pytest

from autopsy_engine import importers, ingestion, validation

TV_NEW = """Trade number,Type,Date and time,Signal,Price USD,Size (qty),Size (value),Net PnL USD,Net PnL %,Commission USD
3,Exit long,Open,Open,105.00,10,1050,50.00,4.76,0.50
3,Entry long,2024-01-10 09:30,Long,100.00,10,1000,50.00,4.76,0.50
2,Exit short,2024-01-08 15:00,Cover,95.00,5,475,24.00,4.80,1.00
2,Entry short,2024-01-05 09:30,Short,100.00,5,500,24.00,4.80,1.00
1,Exit long,2024-01-04 15:00,Sell,102.00,10,1020,19.00,1.90,1.00
1,Entry long,2024-01-02 09:30,Long,100.00,10,1000,19.00,1.90,1.00
"""

TV_OLD = """Trade #,Type,Signal,Date/Time,Price USD,Contracts,Profit USD,Profit %,Cum. Profit USD,Cum. Profit %,Run-up USD,Run-up %,Drawdown USD,Drawdown %
1,Entry long,Long,2024-01-02 09:30,100.00,10,20.00,2.00,20.00,0.02,25.00,2.5,-5.00,-0.5
1,Exit long,Sell,2024-01-04 15:00,102.00,10,20.00,2.00,20.00,0.02,25.00,2.5,-5.00,-0.5
2,Entry short,Short,2024-01-05 09:30,100.00,5,"−10.00",−2.00,10.00,0.01,3.00,0.6,-12.00,-2.4
2,Exit short,Cover,2024-01-08 15:00,102.00,5,"−10.00",−2.00,10.00,0.01,3.00,0.6,-12.00,-2.4
"""

QC = """Entry Time,Symbols,Exit Time,Direction,Entry Price,Exit Price,Quantity,P&L,Fees,MAE,MFE,Drawdown,IsWin,Order Ids
2024-01-02T14:30:00Z,SPY,2024-01-05T21:00:00Z,Long,470.0,475.0,10,50.0,2.0,-10,60,-10,1,"1,2"
2024-01-08T14:30:00Z,SPY,2024-01-09T21:00:00Z,Short,476.0,478.0,10,-20.0,2.0,-30,5,-30,0,"3,4"
"""

MT5_HEADER = ["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price", "Order", "Commission", "Swap", "Profit", "Balance", "Comment"]
MT5_DEALS = [
    ["2024.01.02 00:00:00", "1", "", "balance", "", "", "", "", "0.00", "0.00", "10 000.00", "10 000.00", ""],
    ["2024.01.02 10:00:00", "2", "EURUSD", "buy", "in", "1.00", "1.10000", "2", "-7.00", "0.00", "0.00", "9 993.00", ""],
    ["2024.01.03 10:00:00", "3", "EURUSD", "sell", "out", "0.40", "1.10500", "3", "-2.80", "-1.00", "200.00", "10 189.20", ""],
    ["2024.01.04 10:00:00", "4", "EURUSD", "sell", "in/out", "1.60", "1.11000", "4", "-11.20", "0.00", "600.00", "10 778.00", ""],
    ["2024.01.05 10:00:00", "5", "EURUSD", "buy", "out", "1.00", "1.10800", "5", "-7.00", "-0.50", "200.00", "10 970.50", ""],
    ["2024.01.05 11:00:00", "6", "GBPUSD", "buy", "in", "0.50", "1.27000", "6", "-3.50", "0.00", "0.00", "10 967.00", ""],
]


def _mt5_html() -> str:
    def tr(cells: list[str], tag: str = "td") -> str:
        return "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>\n"
    return ("<!DOCTYPE html><html><head><title>Strategy Tester Report</title></head><body><table>\n"
            + tr(["Orders"], "th") + tr(["Open Time", "Order", "Symbol"]) + tr(["2024.01.02 10:00:00", "2", "EURUSD"])
            + "<tr><th colspan=13><div><b>Deals</b></div></th></tr>\n" + tr(MT5_HEADER)
            + "".join(tr(r) for r in MT5_DEALS)
            + "<tr><td colspan=8></td><td>-31.50</td><td>-1.50</td><td>1 000.00</td><td>10 967.00</td></tr>\n"
            + "</table></body></html>")


def _validated(raw: bytes) -> tuple[ingestion.IngestionResult, pd.DataFrame, dict]:
    ing = ingestion.ingest(raw)
    clean, rep = validation.validate_trades(ing.frame, ing.mapping)
    return ing, clean, rep.to_dict()


def test_tradingview_new_format_pairs_rows_and_reports_open_trade():
    ing, clean, rep = _validated(TV_NEW.encode())
    assert ing.source_format == "tradingview" and ing.kind == "trades"
    assert len(clean) == 2 and rep["rows_excluded"] == 0
    assert any("1 trade(s) still open" in w for w in ing.warnings)
    assert any("6 source rows became 2 trades" in w for w in ing.warnings)
    # Trade 1: long 100 -> 102 x 10 = +20 gross, 1.00 commission -> 19 net.
    # Trade 2: short 100 -> 95 x 5 = +25 gross, 1.00 commission -> 24 net. Sorted by entry time.
    assert clean["direction"].tolist() == ["long", "short"]
    assert clean["net_pnl"].tolist() == pytest.approx([19.0, 24.0])
    assert clean["gross_pnl"].tolist() == pytest.approx([20.0, 25.0])
    assert "price_pnl_mismatch" not in rep["issue_counts"] and "pnl_mismatch" not in rep["issue_counts"]


def test_tradingview_old_format_ignores_percent_columns_and_unicode_minus():
    ing, clean, rep = _validated(TV_OLD.encode())
    assert ing.source_format == "tradingview"
    assert ing.mapping["net_pnl"] == "net_pnl"
    # Profit USD, not Profit % (2.00) or Cum. Profit: +20 and -10 (Unicode minus in the file).
    assert clean["net_pnl"].tolist() == pytest.approx([20.0, -10.0])
    # Short 100 -> 102 x 5 = -10 gross: consistent with prices.
    assert "price_pnl_mismatch" not in rep["issue_counts"]


def test_quantconnect_pnl_is_gross_and_fees_are_costs():
    ing, clean, rep = _validated(QC.encode())
    assert ing.source_format == "quantconnect"
    assert clean["symbol"].tolist() == ["SPY", "SPY"]
    # Long (475 - 470) x 10 = 50 gross - 2 fees = 48 net; short (476 - 478) x 10 = -20 gross - 2 = -22 net.
    assert clean["gross_pnl"].tolist() == pytest.approx([50.0, -20.0])
    assert clean["net_pnl"].tolist() == pytest.approx([48.0, -22.0])
    assert rep["rows_excluded"] == 0 and "price_pnl_mismatch" not in rep["issue_counts"]


def test_mt5_html_report_utf16_pairs_deals_fifo_with_partial_close_and_reversal():
    raw = _mt5_html().encode("utf-16")  # MT5 writes UTF-16 LE with a BOM
    ing, clean, rep = _validated(raw)
    assert ing.source_format == "metatrader5" and ing.encoding == "utf-16" and ing.delimiter == "html"
    assert len(clean) == 3 and rep["rows_excluded"] == 0
    # Deal 3 closes 0.4 of the 1.0 long: gross 200 + swap -1 = 199; commission 7 x 0.4 + 2.80 = 5.60; net 193.40.
    # Deal 4 (in/out 1.6) closes the remaining 0.6 long: gross 600; commission 7 x 0.6 + 11.20 x 0.6/1.6 = 8.40; net 591.60,
    #   then opens a 1.0 short at 1.11 carrying 11.20 / 1.6 = 7.00 per lot.
    # Deal 5 closes that short: gross 200 - 0.50 = 199.50; commission 7.00 + 7.00 = 14.00; net 185.50.
    assert clean["direction"].tolist() == ["long", "long", "short"]
    assert clean["gross_pnl"].tolist() == pytest.approx([199.0, 600.0, 199.5])
    assert clean["commission"].tolist() == pytest.approx([5.6, 8.4, 14.0])
    assert clean["net_pnl"].tolist() == pytest.approx([193.4, 591.6, 185.5])
    assert clean["entry_price"].tolist() == pytest.approx([1.1, 1.1, 1.11])
    # Reconciles with the report: balance after deal 5 (10 970.50) minus the 10 000 deposit; deal 6 is still open.
    assert clean["net_pnl"].sum() == pytest.approx(970.5)
    assert any("1 non-trade row" in w for w in ing.warnings)
    assert any("1 position lot(s) still open" in w for w in ing.warnings)
    assert ing.mapping["quantity"] is None and "volume_lots" in ing.frame.columns


def test_mt5_deals_saved_as_tab_separated_csv():
    text = "\t".join(MT5_HEADER) + "\n" + "\n".join("\t".join(r) for r in MT5_DEALS) + "\n"
    ing, clean, _ = _validated(text.encode())
    assert ing.source_format == "metatrader5"
    assert clean["net_pnl"].tolist() == pytest.approx([193.4, 591.6, 185.5])


def test_mt5_exit_without_entry_is_reported_not_dropped_silently():
    rows = [MT5_DEALS[0], ["2024.01.03 10:00:00", "9", "EURUSD", "sell", "out", "0.40", "1.10500", "9", "0", "0", "10", "1", ""]] + MT5_DEALS[1:3]
    text = "\t".join(MT5_HEADER) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n"
    ing = ingestion.ingest(text.encode())
    assert any("1 exit deal(s) totalling 0.4 lots had no matching open entry" in w for w in ing.warnings)
    assert len(ing.frame) == 1


def test_generic_csv_is_not_hijacked_by_importers():
    raw = b"entry_time,exit_time,symbol,net_pnl\n2024-01-02,2024-01-03,AAPL,10\n"
    ing = ingestion.ingest(raw)
    assert ing.source_format is None and ing.mapping["net_pnl"] == "net_pnl"


def test_explicit_non_trade_kind_skips_importers():
    ing = ingestion.ingest(QC.encode(), "returns")
    assert ing.source_format is None


def test_unrecognised_html_is_rejected_with_a_clear_message():
    with pytest.raises(ingestion.IngestionError, match="not a recognised report"):
        ingestion.ingest(b"<html><body><table><tr><td>a</td></tr></table></body></html>")


def test_tradingview_with_only_open_trade_is_an_error_not_an_empty_audit():
    raw = b"Trade #,Type,Signal,Date/Time,Price USD,Contracts,Profit USD\n1,Entry long,Long,2024-01-02 09:30,100,1,0\n1,Exit long,Open,Open,101,1,1\n"
    imp = importers.recognise(ingestion.read_table(raw)[0])
    assert imp is not None and len(imp.frame) == 0
    with pytest.raises(ingestion.IngestionError, match="no closed trades. 1 trade\\(s\\) still open"):
        ingestion.ingest(raw)


def test_number_parser():
    assert importers._num("1 000.50") == 1000.5
    assert importers._num("−3.2") == -3.2
    assert importers._num("(4.0)") == -4.0
    assert importers._num("$1,234") == 1234.0
    assert importers._num("Open") is None and importers._num("") is None
