"""Losses that are still open, and position sizing driven by losses, measured from closed trades.

A closed-trade list hides what happened while positions were open. A strategy that keeps buying as
the price falls, and only closes when the price comes back, can show a smooth profit line while the
account is deep in loss. Three independent views of that open loss are used:

* **Marked at fill prices** (recalculated). Every fill is a price the market really traded at, so
  positions that were open at that moment can be valued at it. Between two fills the price is not
  known, so the true open loss is at least this large and may be larger.
* **Per-trade adverse excursion** (from the export). Used only for trades that did not overlap any
  other, where the trade's worst point is the account's worst point.
* **The platform's own equity drawdown** (MetaTrader 5 HTML report). A figure supplied by the
  platform; it is reported, not verified.

The money value of one price point per unit of size is inferred per symbol from the closed trades
(``gross P&L / (direction x price move x size)``), so contract and lot sizes need not be known.
The loop over fills is a single pass in time order; it is not vectorised because each step depends
on the positions still open.
"""

from __future__ import annotations

from collections.abc import Hashable
from typing import Any

import numpy as np
import pandas as pd

# A step up in size after a loss counts only if it is at least this large.
STEP_UP = 1.2
# Fill prices of one instrument rarely move this much between consecutive fills. If more than this
# share of them do, the rows are probably several instruments without a symbol, and valuing one at
# another's price would invent losses.
JUMP = 1.25
JUMP_SHARE = 0.02


def _sign(direction: pd.Series) -> np.ndarray:
    return np.where(direction.to_numpy() == "short", -1.0, 1.0)


def _has(trades: pd.DataFrame, *cols: str) -> bool:
    return all(c in trades and bool(trades[c].notna().any()) for c in cols)


def value_per_point(trades: pd.DataFrame) -> dict[Hashable, float]:
    """Money per one price point per unit of size, by symbol (median of the closed trades)."""
    if not _has(trades, "entry_price", "exit_price", "size", "gross_pnl"):
        return {}
    move = (trades["exit_price"] - trades["entry_price"]) * _sign(trades["direction"]) * trades["size"]
    m = (trades["gross_pnl"] / move.where(move != 0)).replace([np.inf, -np.inf], np.nan)
    m = m[m > 0]
    return {k: float(v) for k, v in m.groupby(trades.loc[m.index, "symbol"]).median().items()}


def mixed_prices(trades: pd.DataFrame) -> set[Hashable]:
    """Symbols whose fill prices jump too much to be a single instrument."""
    fills = pd.concat([
        trades[["symbol", "entry_time", "entry_price"]].rename(columns={"entry_time": "t", "entry_price": "p"}),
        trades[["symbol", "exit_time", "exit_price"]].rename(columns={"exit_time": "t", "exit_price": "p"}),
    ]).dropna()
    out: set[Hashable] = set()
    for s, g in fills[fills["p"] > 0].sort_values("t", kind="stable").groupby("symbol", sort=False):
        steps = np.abs(np.diff(np.log(g["p"].to_numpy(dtype=float))))
        if len(steps) and float(np.mean(steps > np.log(JUMP))) > JUMP_SHARE:
            out.add(s)
    return out


def _trading_days(start: pd.Timestamp, end: pd.Timestamp, weekends_trade: bool) -> float:
    """Days from start to end, leaving out Saturdays and Sundays for markets that close on them."""
    if weekends_trade:
        return float((end - start) / pd.Timedelta(days=1))

    def position(t: pd.Timestamp) -> float:
        day = np.datetime64(t.date(), "D")
        into = float((t - t.normalize()) / pd.Timedelta(days=1)) if np.is_busday(day) else 0.0
        return float(np.busday_count(np.datetime64("1970-01-01"), day)) + into

    return position(end) - position(start)


def mark_at_fills(trades: pd.DataFrame, capital: float) -> dict[str, Any] | None:
    """Value open positions at every later fill price in the same symbol.

    Returns None when no position was ever open while another fill happened in its symbol, because
    then nothing is learned that the closed trades do not already show.
    """
    vpp = value_per_point(trades)
    mixed = mixed_prices(trades) if vpp else set()
    vpp = {k: v for k, v in vpp.items() if k not in mixed}
    if not vpp:
        return None
    rows = list(zip(trades["symbol"], trades["entry_time"], trades["exit_time"], trades["entry_price"],
                    trades["exit_price"], trades["size"], _sign(trades["direction"]), trades["net_pnl"]))
    entries: dict[pd.Timestamp, list[int]] = {}
    exits: dict[pd.Timestamp, list[int]] = {}
    for i, r in enumerate(rows):
        entries.setdefault(r[1], []).append(i)
        exits.setdefault(r[2], []).append(i)

    def markable(i: int) -> bool:
        s, _, _, p0, p1, q, _, _ = rows[i]
        return s in vpp and bool(np.isfinite([p0, p1, q]).all()) and q > 0

    exposure: dict[Hashable, float] = {}   # sum of sign * size * value per point over open positions
    basis: dict[Hashable, float] = {}      # the same, times entry price
    count: dict[Hashable, int] = {}
    price: dict[Hashable, float] = {}
    realised = capital
    times: list[pd.Timestamp] = []
    equity: list[float] = []
    closed_equity: list[float] = []
    worst_open = 0.0
    worst_open_time: pd.Timestamp | None = None
    most_open = 0
    observed = 0
    last_fill: dict[Hashable, pd.Timestamp] = {}
    blind_days = 0.0
    blind_from: pd.Timestamp | None = None
    weekends_trade = bool((pd.concat([trades["entry_time"], trades["exit_time"]]).dt.day_of_week >= 5).mean() > 0.02)

    def record(t: pd.Timestamp) -> None:
        nonlocal worst_open, worst_open_time
        floating = sum(price[s] * exposure[s] - basis[s] for s in exposure if count[s])
        times.append(t)
        equity.append(realised + floating)
        closed_equity.append(realised)
        share = floating / realised if realised > 0 else (-1.0 if floating < 0 else 0.0)
        if share < worst_open:
            worst_open, worst_open_time = share, t

    for t in sorted(set(entries) | set(exits)):
        new, gone = entries.get(t, []), exits.get(t, [])
        held_before = {s for s, n in count.items() if n}
        for i in new:
            if markable(i):
                price[rows[i][0]] = float(rows[i][3])
        for i in gone:
            if markable(i):
                price[rows[i][0]] = float(rows[i][4])
        leaving: dict[Hashable, int] = {}
        for i in gone:
            if markable(i) and rows[i][1] < t:
                leaving[rows[i][0]] = leaving.get(rows[i][0], 0) + 1
        touched = {rows[i][0] for i in new + gone if markable(i)}
        # A position of the symbol was open before this fill and stays open after it: its value at
        # this price is something the closed trades do not show. (A close-and-reverse does not count.)
        observed += sum(1 for s in touched & held_before if count[s] > leaving.get(s, 0))
        # Time since the last price seen in this symbol while positions stayed open in it.
        for s in touched:
            if s in held_before:
                days = _trading_days(last_fill[s], t, weekends_trade)
                if days > blind_days:
                    blind_days, blind_from = days, last_fill[s]
            last_fill[s] = t
        for i in new:
            if markable(i):
                s, _, _, p0, _, q, sg, _ = rows[i]
                e = sg * q * vpp[s]
                exposure[s] = exposure.get(s, 0.0) + e
                basis[s] = basis.get(s, 0.0) + e * p0
                count[s] = count.get(s, 0) + 1
        most_open = max(most_open, sum(count.values()))
        record(t)
        for i in gone:
            s, _, _, p0, _, q, sg, net = rows[i]
            realised += float(net)
            if markable(i):
                e = sg * q * vpp[s]
                exposure[s] -= e
                basis[s] -= e * p0
                count[s] -= 1
                if not count[s]:
                    exposure[s] = basis[s] = 0.0
        record(t)

    if not observed:
        return None

    def drawdown(values: list[float]) -> pd.Series:
        v = np.array([capital, *values])
        peak = np.maximum.accumulate(v)
        return pd.Series(np.clip(v[1:] / peak[1:] - 1.0, -1.0, 0.0), index=pd.DatetimeIndex(times))

    dd = drawdown(equity)
    return {
        "max_drawdown": float(dd.min()),
        "max_drawdown_time": str(dd.idxmin()),
        "closed_max_drawdown": float(drawdown(closed_equity).min()),
        "worst_open_loss": float(worst_open),
        "worst_open_loss_time": None if worst_open_time is None else str(worst_open_time),
        "max_positions_open": most_open,
        "observations": observed,
        "longest_blind_days": blind_days,
        "longest_blind_from": None if blind_from is None else str(blind_from),
        "unmarked_trades": sum(1 for i in range(len(rows)) if not markable(i)),
    }


def excursion_drawdown(trades: pd.DataFrame, capital: float) -> dict[str, Any] | None:
    """Drawdown including each trade's worst point, for trades that overlapped no other trade."""
    if not _has(trades, "adverse_excursion"):
        return None
    t = trades.sort_values(["entry_time", "exit_time"], kind="stable")
    entry, exit_ = t["entry_time"].to_numpy(), t["exit_time"].to_numpy()
    latest_before = np.maximum.accumulate(exit_)
    overlaps = np.zeros(len(t), dtype=bool)
    overlaps[1:] = entry[1:] < latest_before[:-1]
    overlaps[:-1] |= entry[1:] < exit_[:-1]

    by_exit = t.sort_values("exit_time", kind="stable")
    closed = capital + by_exit["net_pnl"].cumsum().to_numpy()
    peaks = np.maximum.accumulate(np.concatenate([[capital], closed]))
    n_closed = np.searchsorted(by_exit["exit_time"].to_numpy(), entry, side="right")
    balance = np.concatenate([[capital], closed])[n_closed]
    mae = t["adverse_excursion"].to_numpy(dtype=float)
    have = np.isfinite(mae) & (balance > 0)
    if not have.any():
        return None
    alone = have & ~overlaps
    low = np.clip((balance - mae) / peaks[n_closed] - 1.0, -1.0, 0.0)
    return {
        "max_drawdown": float(low[alone].min()) if alone.any() else None,
        "worst_single_trade_loss": float(-np.max(mae[have] / balance[have])),
        "trades_with_figure": int(have.sum()),
        "trades_used": int(alone.sum()),
    }


def positions(trades: pd.DataFrame) -> pd.DataFrame:
    """Trades merged into the positions that were opened: rows with the same symbol, direction,
    entry time and entry price are one entry that was closed in parts."""
    keys = ["symbol", "direction", "entry_time"] + (["entry_price"] if "entry_price" in trades else [])
    agg: dict[str, Any] = {"exit_time": ("exit_time", "max"), "net_pnl": ("net_pnl", "sum")}
    if "size" in trades:
        agg["size"] = ("size", "sum")
    out: pd.DataFrame = trades.groupby(keys, sort=False, dropna=False).agg(**agg).reset_index()
    ordered: pd.DataFrame = out.sort_values("entry_time", kind="stable").reset_index(drop=True)
    return ordered


def averaging_down(trades: pd.DataFrame) -> dict[str, Any] | None:
    """Positions added in the same symbol and direction while the open ones were losing."""
    if not _has(trades, "entry_price"):
        return None
    pos = positions(trades)
    sizes = pos["size"].to_numpy(dtype=float) if "size" in pos else np.full(len(pos), np.nan)
    have_size = bool(np.isfinite(sizes).all() and (sizes > 0).all())
    weights = sizes if have_size else np.ones(len(pos))
    adds = losing = 0
    depth = 1
    ratios: list[float] = []
    for _, g in pos.groupby(["symbol", "direction"], sort=False):
        sg = -1.0 if g["direction"].iat[0] == "short" else 1.0
        entry, exit_ = g["entry_time"].to_numpy(), g["exit_time"].to_numpy()
        px, w = g["entry_price"].to_numpy(dtype=float), weights[g.index.to_numpy()]
        held: list[int] = []
        for k in range(len(g)):
            held = [j for j in held if exit_[j] > entry[k]]
            earlier = [j for j in held if entry[j] < entry[k]]
            if earlier and np.isfinite(px[k]):
                adds += 1
                avg = float(np.average(px[earlier], weights=w[earlier]))
                if sg * (px[k] - avg) < 0:
                    losing += 1
                    depth = max(depth, len(held) + 1)
                    if have_size:
                        ratios.append(float(w[k] / w[earlier[0]]))
            held.append(k)
    return {
        "positions": len(pos),
        "added_while_open": adds,
        "added_while_losing": losing,
        "share_of_positions": losing / len(pos) if len(pos) else 0.0,
        "deepest_stack": depth,
        "median_add_size_vs_first": float(np.median(ratios)) if ratios else None,
    }


def loss_sizing(trades: pd.DataFrame) -> dict[str, Any] | None:
    """Size of each new position after the latest closed result was a loss, against after a win.

    Sizes are divided by the symbol's median size after a win, so symbols with different lot sizes
    can be pooled. ``size_ratio`` and ``largest_multiple`` therefore share one denominator, the median
    size after a win; ``largest_step`` instead divides each size by the losing position just before it.
    """
    if not _has(trades, "size"):
        return None
    pos = positions(trades)
    pos = pos[pos["size"] > 0]
    after_loss: list[float] = []
    after_win: list[float] = []
    steps_up = 0
    largest = largest_step = 0.0
    for _, g in pos.groupby("symbol", sort=False):
        closed = g.groupby("exit_time").agg(pnl=("net_pnl", "sum"), size=("size", "median"))
        times = closed.index.to_numpy()
        idx = np.searchsorted(times, g["entry_time"].to_numpy(), side="right") - 1
        size = g["size"].to_numpy(dtype=float)
        seen = idx >= 0
        if not seen.any():
            continue
        pnl, previous = closed["pnl"].to_numpy()[idx[seen]], closed["size"].to_numpy(dtype=float)[idx[seen]]
        s = size[seen]
        won, lost = s[pnl > 0], s[pnl < 0]
        if not len(won):
            continue
        base = float(np.median(won))
        after_win += list(won / base)
        after_loss += list(lost / base)
        steps_up += int((lost > previous[pnl < 0] * STEP_UP).sum())
        if len(lost):
            largest = max(largest, float(lost.max() / base))
            largest_step = max(largest_step, float((lost / previous[pnl < 0]).max()))
    n_loss, n_win = len(after_loss), len(after_win)
    return {
        "entries_after_loss": n_loss,
        "entries_after_win": n_win,
        "size_ratio": float(np.median(after_loss)) if n_loss else None,
        "steps_up": steps_up,
        "step_up_share": steps_up / n_loss if n_loss else None,
        "largest_multiple": largest if n_loss else None,
        "largest_step": largest_step if n_loss else None,
        "sizes_vary": bool(pos["size"].nunique() > 1),
    }


def _observed_by(marked: dict[str, Any] | None, excursion: dict[str, Any] | None, reported: float | None, n_trades: int) -> dict[str, Any]:
    """Which evidence the drawdown including open trades rests on, and what it could not see."""
    used = excursion["trades_used"] if excursion and excursion["max_drawdown"] is not None else 0
    kinds = (["platform-stated equity drawdown"] if reported is not None else []) + \
            (["individual adverse excursion"] if used else []) + (["fill-observed lower-bound estimate"] if marked else [])
    if reported is not None or used == n_trades:
        scope = ""
    elif used:
        scope = f"in the {used} of {n_trades} trades whose worst point could be used" + (" and at observed fills" if marked else "")
    elif marked:
        scope = "at observed fills only"
    else:
        scope = ""
    return {"label": " and ".join(kinds) if len(kinds) < 3 else f"{kinds[0]}, {kinds[1]} and {kinds[2]}", "scope": scope}


def analyse(trades: pd.DataFrame, capital: float, platform: dict[str, float] | None = None) -> dict[str, Any]:
    """All open-loss views of one trade list, and the deepest drawdown any of them shows.

    Percentages use the starting capital of the audit, which is the report's starting deposit when
    the report states one and no other capital was entered.
    """
    platform = platform or {}
    basis = capital
    marked = mark_at_fills(trades, basis)
    excursion = excursion_drawdown(trades, basis)
    reported = platform.get("equity_drawdown")
    # Trades closed at the same moment are one change in the balance, whatever order the file lists them in.
    closed = np.concatenate([[basis], basis + trades.groupby("exit_time")["net_pnl"].sum().cumsum().to_numpy()])
    closed_mdd = float(max(-1.0, (closed / np.maximum.accumulate(closed) - 1.0).min()))
    views = [v for v in (marked["max_drawdown"] if marked else None, excursion["max_drawdown"] if excursion else None,
                         -reported if reported is not None else None) if v is not None]
    return {
        "capital_used": float(basis),
        "capital_source": "report starting deposit" if platform.get("initial_deposit") == basis else "configured starting capital",
        "closed_max_drawdown": closed_mdd,
        "marked": marked,
        "excursion": excursion,
        "observed_by": _observed_by(marked, excursion, reported, len(trades)),
        "platform_equity_drawdown": reported,
        "drawdown_including_open": min([closed_mdd, *views]) if views else None,
    }
