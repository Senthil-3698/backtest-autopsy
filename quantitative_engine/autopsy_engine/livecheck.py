"""Live Check: does a real account follow its backtest, and where does the profit gap come from.

Both files are trade lists. It compares the dates the two have in common: the backtest has to be run
again over the period the account has traded. It says nothing about whether the strategy still works;
a few months of trades cannot show that.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

MIN_TRADES = 20
_HOUR = np.timedelta64(1, "h")


def _positions(trades: pd.DataFrame) -> pd.DataFrame:
    """One row per opened position (partial closes merged), with the columns the comparison needs."""
    t = trades.copy()
    t["cost"] = t["gross_pnl"] - t["net_pnl"]
    t["size"] = t["size"].astype(float) if "size" in t else np.nan
    for c in ("entry_price", "exit_price"):
        if c not in t:
            t[c] = np.nan
    weight = t["size"].fillna(1.0)
    t["exit_value"], t["weight"] = t["exit_price"] * weight, weight.where(t["exit_price"].notna(), 0.0)
    # Brokers add suffixes such as EURUSD.m or EURUSD_i that a tester does not.
    t["key"] = [re.split(r"[._#\-]", str(s).upper())[0] or str(s).upper() for s in t["symbol"]]
    out: pd.DataFrame = t.groupby(["key", "direction", "entry_time", "entry_price"], sort=False, dropna=False).agg(
        gross_pnl=("gross_pnl", "sum"), net_pnl=("net_pnl", "sum"), cost=("cost", "sum"), size=("size", "sum"),
        sizes=("size", "count"), exit_value=("exit_value", "sum"), weight=("weight", "sum")).reset_index()
    out["size"] = out["size"].where(out["sizes"] > 0)
    out["exit_price"] = out["exit_value"] / out["weight"].where(out["weight"] > 0)
    ordered: pd.DataFrame = out.sort_values("entry_time", kind="stable").reset_index(drop=True)
    return ordered


def _times(p: pd.DataFrame) -> np.ndarray:
    return np.asarray(p["entry_time"].to_numpy(), dtype="datetime64[ns]")


def _match(bt: pd.DataFrame, live: pd.DataFrame, tolerance: np.timedelta64) -> list[tuple[int, int]]:
    """One-to-one pairs of the same symbol and direction, closest entry times first."""
    candidates: list[tuple[int, int, int]] = []
    for key, g in bt.groupby(["key", "direction"], sort=False):
        other = live[(live["key"] == key[0]) & (live["direction"] == key[1])]
        times, idx = _times(other), other.index.to_numpy()
        for i, when in zip(g.index.to_numpy(), _times(g)):
            lo, hi = np.searchsorted(times, when - tolerance), np.searchsorted(times, when + tolerance, side="right")
            candidates += [(abs(int((times[k] - when) / np.timedelta64(1, "s"))), int(i), int(idx[k])) for k in range(lo, hi)]
    used_bt: set[int] = set()
    used_live: set[int] = set()
    pairs = []
    for _, i, j in sorted(candidates):
        if i not in used_bt and j not in used_live:
            used_bt.add(i)
            used_live.add(j)
            pairs.append((i, j))
    return pairs


def analyse(backtest: pd.DataFrame, live: pd.DataFrame, tolerance_minutes: int = 60) -> dict[str, Any]:
    base: dict[str, Any] = {"available": False, "tolerance_minutes": tolerance_minutes}
    if not len(backtest) or not len(live):
        return base | {"reason": "One of the two files has no usable trades."}
    bt, lv = _positions(backtest), _positions(live)
    if bt["key"].nunique() == 1 and lv["key"].nunique() == 1:
        lv["key"] = bt["key"].iat[0]  # the same single instrument under two names
    tol = np.timedelta64(tolerance_minutes, "m")
    start = max(_times(bt)[0], _times(lv)[0]) - tol
    end = min(_times(bt)[-1], _times(lv)[-1]) + tol
    span = {"backtest": [str(bt["entry_time"].iat[0].date()), str(bt["entry_time"].iat[-1].date())],
            "live": [str(lv["entry_time"].iat[0].date()), str(lv["entry_time"].iat[-1].date())]}
    base["spans"] = span
    b = bt[(_times(bt) >= start) & (_times(bt) <= end)].reset_index(drop=True)
    a = lv[(_times(lv) >= start) & (_times(lv) <= end)].reset_index(drop=True)
    if len(b) < MIN_TRADES or not len(a):
        return base | {"reason": f"The backtest covers {span['backtest'][0]} to {span['backtest'][1]} and the account {span['live'][0]} to {span['live'][1]}. "
                                 f"Only {len(b)} backtest trades fall in the dates they share; at least {MIN_TRADES} are needed. "
                                 "Run the backtest again over the dates the account has traded."}
    pairs = _match(b, a, tol)
    mb = b.iloc[[i for i, _ in pairs]].reset_index(drop=True)
    ml = a.iloc[[j for _, j in pairs]].reset_index(drop=True)
    missed = b.drop(index=[i for i, _ in pairs])
    extra = a.drop(index=[j for _, j in pairs])

    # A clock difference between the two files looks like missed trades; say so instead of guessing.
    shifts = []  # (trades matched, -total time difference, hours)
    for h in range(-14, 15):
        found, apart = 0, 0.0
        for key, g in b.groupby(["key", "direction"], sort=False):
            times = _times(a[(a["key"] == key[0]) & (a["direction"] == key[1])])
            if not len(times):
                continue
            when = _times(g) + h * _HOUR
            k = np.searchsorted(times, when)
            nearest = np.minimum(np.abs(times[np.minimum(k, len(times) - 1)] - when), np.abs(times[np.maximum(k - 1, 0)] - when))
            found += int((nearest <= tol).sum())
            apart += float((nearest[nearest <= tol] / np.timedelta64(1, "s")).sum())
        shifts.append((found, -apart, h))
    best, _, shift = max(shifts)
    hours: int | None = shift
    if hours == 0 or best - len(pairs) < max(5, 0.2 * len(b)):
        hours = None

    ratio = (ml["size"] / mb["size"]).to_numpy(dtype=float)
    sized = bool(len(ratio)) and bool(np.isfinite(ratio).all() and (ratio > 0).all())
    scale = float(np.median(ratio)) if sized else 1.0
    ratio = ratio if sized else np.ones(len(ratio))
    # live net - scale * backtest net = missed + extra + price + size + costs, exactly.
    gap = {
        "missed_trades": -scale * float(missed["net_pnl"].sum()),
        "extra_trades": float(extra["net_pnl"].sum()),
        "price_differences": float((ml["gross_pnl"].to_numpy() - ratio * mb["gross_pnl"].to_numpy()).sum()),
        "size_differences": float(((ratio - scale) * mb["gross_pnl"].to_numpy()).sum()),
        "cost_differences": float((scale * mb["cost"].to_numpy() - ml["cost"].to_numpy()).sum()),
    }
    expected = scale * float(b["net_pnl"].sum())
    actual = float(a["net_pnl"].sum())
    matched_expected = scale * float(mb["net_pnl"].sum())
    shortfall = -(gap["price_differences"] + gap["cost_differences"])
    sign = np.where(mb["direction"] == "short", -1.0, 1.0)
    slip: dict[str, float | None] = {}
    for name, column, direction in (("entry", "entry_price", sign), ("exit", "exit_price", -sign)):
        bps = direction * (ml[column].to_numpy(dtype=float) / mb[column].to_numpy(dtype=float) - 1.0) * 1e4
        bps = bps[np.isfinite(bps)]
        slip[f"median_{name}_slippage_bps"] = float(np.median(bps)) if bps.size else None
    return base | {
        "available": True, "from": str(pd.Timestamp(start + tol).date()), "to": str(pd.Timestamp(end - tol).date()),
        "backtest_trades": len(b), "live_trades": len(a), "matched": len(pairs), "missed": len(missed), "extra": len(extra),
        "matched_share": len(pairs) / len(b), "extra_share": len(extra) / len(a),
        "live_outside_window": len(lv) - len(a), "size_scale": scale if sized else None,
        "expected_net": expected, "live_net": actual, "gap": gap,
        "execution_shortfall": shortfall,
        "execution_shortfall_share": shortfall / matched_expected if matched_expected > 0 else None,
        "clock_offset_hours": hours, **slip,
    }
