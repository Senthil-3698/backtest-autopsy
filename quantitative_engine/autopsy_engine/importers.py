"""Recognise trade exports from popular backtesting platforms and convert them to canonical trades.

Supported formats (each checked against the platform's documentation or source; see
TECHNICAL_METHODOLOGY.md §17 for the references):

* **TradingView** Strategy Tester "List of trades" CSV. Two rows per trade (an "Entry long/short"
  and an "Exit long/short" row sharing a trade number); both the older (``Trade #``, ``Date/Time``,
  ``Price USD``, ``Contracts``, ``Profit USD``) and newer (``Trade number``, ``Date and time``,
  ``Size (qty)``, ``Net PnL USD``, ``Commission USD``) headers. Trade totals sit on both rows and are
  read from the exit row. A still-open trade (exit date ``Open``) is excluded and reported.
* **QuantConnect** "Download Trades" CSV (``Entry Time, Symbols, Exit Time, Direction, Entry Price,
  Exit Price, Quantity, P&L, Fees, MAE, MFE, Drawdown, IsWin, Order Ids``). LEAN's ``ProfitLoss`` is
  gross and ``TotalFees`` positive, so they map to gross P&L and commission.
* **MetaTrader 5** Strategy Tester report, Deals table (HTML report or the table saved as CSV):
  ``Time, Deal, Symbol, Type, Direction, Volume, Price, Order, [Cost,] Commission, [Fee,] Swap, Profit,
  Balance, Comment``. Deals are fills, not trades: ``in`` opens, ``out``/``out by`` closes and
  ``in/out`` reverses. Exits are paired first-in first-out within symbol and side. Profit on an exit
  deal is gross; commission and fee are signed costs and swap is financing.

Nothing is dropped silently: every excluded row (open trades, balance rows, unmatched exits) is
counted in the import notes, which surface in the report.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from collections.abc import Callable
from html.parser import HTMLParser

import pandas as pd

CANONICAL_ORDER = ["trade_id", "symbol", "direction", "entry_time", "exit_time", "entry_price", "exit_price",
                   "quantity", "gross_pnl", "net_pnl", "commission", "adverse_excursion"]


@dataclass
class PlatformImport:
    platform: str  # tradingview | quantconnect | metatrader5
    label: str
    frame: pd.DataFrame  # canonical column names, string cells (validation parses them)
    mapping: dict[str, str]  # canonical field -> column in ``frame``
    source_rows: int
    notes: list[str] = field(default_factory=list)
    stats: dict[str, float] = field(default_factory=dict)  # figures the report states about itself


def _n(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


_NUM_JUNK = re.compile(r"[\s\u00a0\u202f,$€£¥]")


def _num(cell: object) -> float | None:
    """Parse a numeric cell: thousands separators, currency signs and the Unicode minus are tolerated."""
    s = str(cell).strip().replace("\u2212", "-")
    if not s or s.lower() in {"nan", "none", "-", "—"}:
        return None
    s = _NUM_JUNK.sub("", s)
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return float(s)
    except ValueError:
        return None


def _fmt(x: float | None) -> str:
    return "" if x is None else repr(round(x, 10))


def _frame(rows: list[dict[str, str]], extra: list[str]) -> pd.DataFrame:
    if not rows:  # recognised, but nothing closed: ingestion reports it instead of guessing a mapping
        return pd.DataFrame(columns=["entry_time", "exit_time"], dtype=str)
    cols = [c for c in CANONICAL_ORDER if any(c in r for r in rows)] + [c for c in extra if any(c in r for r in rows)]
    return pd.DataFrame([{c: r.get(c, "") for c in cols} for r in rows], columns=cols, dtype=str)


def _identity(frame: pd.DataFrame) -> dict[str, str]:
    return {c: c for c in frame.columns if c in CANONICAL_ORDER}


# --------------------------------------------------------------------------------------------- TradingView
_TV_TYPE = re.compile(r"^(entry|exit)\s+(long|short)$", re.I)


def _tv_columns(cols: list[str]) -> dict[str, str] | None:
    norm = {c: _n(c) for c in cols}

    def first(pred: Callable[[str, str], bool]) -> str | None:
        return next((c for c in cols if pred(c, norm[c])), None)

    tid = first(lambda c, n: n in {"trade", "tradenumber", "tradeno"})
    typ = first(lambda c, n: n == "type")
    when = first(lambda c, n: n in {"datetime", "dateandtime", "date", "time"})
    price = first(lambda c, n: n.startswith("price") and "%" not in c)
    if not (tid and typ and when and price):
        return None
    out = {"trade": tid, "type": typ, "time": when, "price": price}
    qty = first(lambda c, n: n in {"contracts", "sizeqty", "positionsizeqty", "quantity", "qty"})
    pnl = first(lambda c, n: "%" not in c and (n.startswith("netpnl") or n.startswith("netpl"))) or \
        first(lambda c, n: "%" not in c and n.startswith("profit") and not n.startswith("profitfactor"))
    comm = first(lambda c, n: "%" not in c and n.startswith("commission"))
    sig = first(lambda c, n: n == "signal")
    # The trade's worst point, in money. TradingView has called it "Drawdown" and "Adverse excursion".
    mae = first(lambda c, n: "%" not in c and (n.startswith("adverseexcursion") or (n.startswith("drawdown") and not n.startswith("drawdownpercent"))))
    for k, v in (("qty", qty), ("pnl", pnl), ("commission", comm), ("signal", sig), ("mae", mae)):
        if v:
            out[k] = v
    return out


def _tradingview(df: pd.DataFrame) -> PlatformImport | None:
    cols = _tv_columns(list(df.columns))
    if cols is None:
        return None
    types = df[cols["type"]].astype(str).str.strip()
    if len(df) == 0 or types.map(lambda s: bool(_TV_TYPE.match(s))).mean() < 0.9:
        return None
    notes: list[str] = []
    bad_type = int((~types.map(lambda s: bool(_TV_TYPE.match(s)))).sum())
    groups: dict[str, dict[str, pd.Series]] = {}
    order: list[str] = []
    for i in range(len(df)):
        row = df.iloc[i]
        m = _TV_TYPE.match(str(row[cols["type"]]).strip())
        if not m:
            continue
        tid = str(row[cols["trade"]]).strip()
        if tid not in groups:
            groups[tid] = {}
            order.append(tid)
        leg = m.group(1).lower()
        if leg in groups[tid]:
            notes.append(f"Trade {tid} has more than one {leg} row; the first was used.")
            continue
        groups[tid][leg] = row
    rows: list[dict[str, str]] = []
    open_trades = incomplete = 0
    for tid in order:
        g = groups[tid]
        if "entry" not in g or "exit" not in g:
            incomplete += 1
            continue
        en, ex = g["entry"], g["exit"]
        if str(ex[cols["time"]]).strip().lower() in {"open", ""}:
            open_trades += 1
            continue
        side = _TV_TYPE.match(str(en[cols["type"]]).strip()).group(2).lower()  # type: ignore[union-attr]
        r = {
            "trade_id": tid,
            "direction": side,
            "entry_time": str(en[cols["time"]]).strip(),
            "exit_time": str(ex[cols["time"]]).strip(),
            "entry_price": _fmt(_num(en[cols["price"]])),
            "exit_price": _fmt(_num(ex[cols["price"]])),
        }
        if "qty" in cols:
            q = _num(en[cols["qty"]])
            r["quantity"] = _fmt(abs(q) if q is not None else None)
        if "pnl" in cols:
            r["net_pnl"] = _fmt(_num(ex[cols["pnl"]]))
        if "commission" in cols:
            c = _num(ex[cols["commission"]])
            r["commission"] = _fmt(abs(c) if c is not None else None)
        if "mae" in cols:
            worst = _num(ex[cols["mae"]])
            r["adverse_excursion"] = _fmt(abs(worst) if worst is not None else None)
        if "signal" in cols:
            r["entry_signal"] = str(en[cols["signal"]]).strip()
            r["exit_signal"] = str(ex[cols["signal"]]).strip()
        rows.append(r)
    rows.sort(key=lambda r: (r["entry_time"], r["trade_id"]))
    if open_trades:
        notes.append(f"{open_trades} trade(s) still open at the end of the export were excluded (no exit price).")
    if incomplete:
        notes.append(f"{incomplete} trade number(s) had only an entry or only an exit row and were excluded.")
    if bad_type:
        notes.append(f"{bad_type} row(s) were not Entry/Exit rows and were skipped.")
    notes.append("TradingView writes times without a time zone; they are used as given (the chart's time zone).")
    notes.append("The export has no symbol column; all trades are treated as one instrument.")
    if "pnl" not in cols:
        notes.append("No profit column was found; P&L is derived from prices and quantity.")
    frame = _frame(rows, ["entry_signal", "exit_signal"])
    return PlatformImport("tradingview", "TradingView Strategy Tester (List of trades)", frame, _identity(frame), len(df), notes)


# --------------------------------------------------------------------------------------------- QuantConnect
_QC_REQUIRED = {"entrytime", "exittime", "direction", "entryprice", "exitprice", "quantity", "pl", "fees"}
_QC_MARKERS = {"iswin", "orderids", "symbols", "mae", "mfe"}


def _quantconnect(df: pd.DataFrame) -> PlatformImport | None:
    by = {_n(c): c for c in df.columns}
    if not _QC_REQUIRED <= set(by) or not (_QC_MARKERS & set(by)):
        return None
    notes: list[str] = []
    rows: list[dict[str, str]] = []
    dir_map = {"long": "long", "0": "long", "short": "short", "1": "short"}
    for i in range(len(df)):
        row = df.iloc[i]
        d = str(row[by["direction"]]).strip().lower()
        q = _num(row[by["quantity"]])
        fees = _num(row[by["fees"]])
        r = {
            "trade_id": str(i + 1),
            "direction": dir_map.get(d, d),
            "entry_time": str(row[by["entrytime"]]).strip(),
            "exit_time": str(row[by["exittime"]]).strip(),
            "entry_price": _fmt(_num(row[by["entryprice"]])),
            "exit_price": _fmt(_num(row[by["exitprice"]])),
            "quantity": _fmt(abs(q) if q is not None else None),
            "gross_pnl": _fmt(_num(row[by["pl"]])),
            "commission": _fmt(abs(fees) if fees is not None else None),
        }
        if "mae" in by:
            worst = _num(row[by["mae"]])
            r["adverse_excursion"] = _fmt(abs(worst) if worst is not None else None)
        sym = by.get("symbols") or by.get("symbol")
        if sym:
            r["symbol"] = str(row[sym]).strip()
        rows.append(r)
    if not rows:
        return None
    notes.append("QuantConnect's P&L column is gross (LEAN Trade.ProfitLoss); net P&L is gross minus Fees.")
    notes.append("QuantConnect writes entry and exit times in UTC.")
    frame = _frame(rows, [])
    return PlatformImport("quantconnect", "QuantConnect backtest trades", frame, _identity(frame), len(df), notes)


# --------------------------------------------------------------------------------------------- MetaTrader 5
_MT5_REQUIRED = {"time", "deal", "symbol", "type", "direction", "volume", "price", "profit"}


@dataclass
class _Lot:
    side: str
    volume: float
    price: float
    time: str
    cost_per_lot: float  # entry commission + fee per lot, as a positive cost
    deal: str


def _mt5_time(s: str) -> str:
    s = s.strip()
    m = re.match(r"^(\d{4})\.(\d{2})\.(\d{2})(.*)$", s)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}{m.group(4)}" if m else s


def _metatrader5(df: pd.DataFrame) -> PlatformImport | None:
    by = {_n(c): c for c in df.columns}
    if not _MT5_REQUIRED <= set(by):
        return None
    dirs = df[by["direction"]].astype(str).str.strip().str.lower()
    if not dirs.isin(["in", "out", "in/out", "out by", "inout", "outby"]).any():
        return None
    notes: list[str] = []

    def val(row: pd.Series, key: str) -> float:
        col = by.get(key)
        v = _num(row[col]) if col else None
        return 0.0 if v is None else v

    open_lots: dict[tuple[str, str], list[_Lot]] = {}
    rows: list[dict[str, str]] = []
    non_trade = unmatched = 0
    unmatched_vol = 0.0
    stats: dict[str, float] = dict(df.attrs.get("platform_stats", {}))

    def close(symbol: str, side: str, vol: float, price: float, when: str, profit: float, cost: float, swap: float, deal: str) -> float:
        """Close ``vol`` lots of ``side`` FIFO; returns volume that found no open lot."""
        lots = open_lots.get((symbol, side), [])
        remaining = vol
        while remaining > 1e-12 and lots:
            lot = lots[0]
            take = min(lot.volume, remaining)
            share = take / vol
            gross = profit * share + swap * share
            commission = lot.cost_per_lot * take + cost * share
            rows.append({
                "trade_id": f"{lot.deal}-{deal}",
                "symbol": symbol,
                "direction": side,
                "entry_time": lot.time,
                "exit_time": when,
                "entry_price": _fmt(lot.price),
                "exit_price": _fmt(price),
                "volume_lots": _fmt(take),
                "gross_pnl": _fmt(gross),
                "commission": _fmt(commission),
                "net_pnl": _fmt(gross - commission),
            })
            lot.volume -= take
            remaining -= take
            if lot.volume <= 1e-12:
                lots.pop(0)
        return remaining

    for i in range(len(df)):
        row = df.iloc[i]
        typ = str(row[by["type"]]).strip().lower()
        d = dirs.iloc[i].replace(" ", "")
        if typ not in {"buy", "sell"} or d not in {"in", "out", "in/out", "inout", "outby"}:
            if typ == "balance" and not rows and not open_lots and "initial_deposit" not in stats and val(row, "profit") > 0:
                stats["initial_deposit"] = val(row, "profit")
            non_trade += 1
            continue
        symbol = str(row[by["symbol"]]).strip()
        vol = abs(val(row, "volume"))
        price = val(row, "price")
        when = _mt5_time(str(row[by["time"]]))
        deal = str(row[by["deal"]]).strip()
        # MT5 reports costs as negative amounts; store them as positive costs.
        cost = -(val(row, "commission") + val(row, "fee") + val(row, "cost"))
        swap = val(row, "swap")
        profit = val(row, "profit")
        if vol <= 0:
            non_trade += 1
            continue
        if d == "in":
            side = "long" if typ == "buy" else "short"
            open_lots.setdefault((symbol, side), []).append(_Lot(side, vol, price, when, cost / vol, deal))
        elif d in {"out", "outby"}:
            side = "long" if typ == "sell" else "short"  # a sell closes a long
            left = close(symbol, side, vol, price, when, profit, cost, swap, deal)
            if left > 1e-12:
                unmatched += 1
                unmatched_vol += left
        else:  # in/out: close the whole opposite position, open the remainder in the deal's direction
            closing_side = "long" if typ == "sell" else "short"
            held = sum(lot.volume for lot in open_lots.get((symbol, closing_side), []))
            close_vol = min(held, vol)
            if close_vol > 0:
                close(symbol, closing_side, close_vol, price, when, profit, cost * close_vol / vol, swap, deal)
            rest = vol - close_vol
            if rest > 1e-12:
                new_side = "long" if typ == "buy" else "short"
                open_lots.setdefault((symbol, new_side), []).append(_Lot(new_side, rest, price, when, cost / vol, deal))
    still_open = sum(len(v) for v in open_lots.values())
    if non_trade:
        notes.append(f"{non_trade} non-trade row(s) (balance, deposit or credit entries) were skipped.")
    if still_open:
        notes.append(f"{still_open} position lot(s) still open at the end of the report were excluded (no exit deal).")
    if unmatched:
        notes.append(f"{unmatched} exit deal(s) totalling {unmatched_vol:g} lots had no matching open entry and were excluded.")
    notes.append("Deals were paired first-in first-out within symbol and side. On hedging accounts that close positions out of order, "
                 "entry prices may pair differently, but total P&L is unchanged.")
    notes.append("Gross P&L includes swap (overnight financing); commission includes MetaTrader commission, fee and cost deals.")
    notes.append("Volumes are in lots and the report has no contract size, so trade notional is unknown: cost stress in basis points "
                 "cannot run. Costs already in the report are included.")
    notes.append("MetaTrader times are server time, used as given.")
    if "initial_deposit" in stats:
        notes.append(f"The report starts with a deposit of {stats['initial_deposit']:,.2f}. It is used as the starting capital "
                     "unless a different amount is entered.")
    frame = _frame(rows, ["volume_lots"])
    mapping = _identity(frame)
    return PlatformImport("metatrader5", "MetaTrader 5 Strategy Tester (Deals)", frame, mapping, len(df), notes, stats)


# --------------------------------------------------------------------------------------------- HTML reports
class _Rows(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def looks_like_html(text: str) -> bool:
    head = text.lstrip()[:2000].lower()
    return head.startswith("<!doctype html") or head.startswith("<html") or ("<table" in head and "<tr" in head)


def html_deals_table(text: str) -> pd.DataFrame | None:
    """Extract the Deals table of a MetaTrader 5 HTML report as a string DataFrame."""
    p = _Rows()
    p.feed(text)
    rows = p.rows
    for i, r in enumerate(rows):
        if [c for c in r if c] == ["Deals"]:
            j = i + 1
            while j < len(rows) and not any(rows[j]):
                j += 1
            if j >= len(rows):
                return None
            header = rows[j]
            if not _MT5_REQUIRED <= {_n(c) for c in header}:
                return None
            body = []
            for r2 in rows[j + 1:]:
                if len(r2) < len(header) - 1:
                    break
                body.append((r2 + [""] * len(header))[: len(header)])
            return pd.DataFrame(body, columns=header, dtype=str)
    return None


def html_report_stats(text: str) -> dict[str, float]:
    """The equity drawdown a MetaTrader 5 report states about itself, as a positive fraction.

    "Equity Drawdown Relative" reads ``14.10% (1 410.00)`` and "Equity Drawdown Maximal" reads
    ``1 410.00 (14.10%)``. Equity includes open positions, which the deals list does not show.
    """
    p = _Rows()
    p.feed(text)
    found: list[float] = []
    for row in p.rows:
        cells = [c for c in row if c]
        for label, value in zip(cells, cells[1:]):
            if _n(label.rstrip(":")) in {"equitydrawdownrelative", "equitydrawdownmaximal"}:
                m = re.search(r"(\d+(?:\.\d+)?)\s*%", value)
                if m and float(m.group(1)) <= 100:
                    found.append(float(m.group(1)) / 100)
    return {"equity_drawdown": max(found)} if found else {}


def recognise(df: pd.DataFrame) -> PlatformImport | None:
    """Return a canonical trade import if ``df`` is a known platform export, else None."""
    for f in (_tradingview, _quantconnect, _metatrader5):
        imp = f(df)
        if imp is not None:
            return imp
    return None
