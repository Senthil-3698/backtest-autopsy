"""Trade-level statistics. These describe closed trades, not the equity time series."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _longest_run(mask: np.ndarray) -> int:
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def trade_statistics(trades: pd.DataFrame, pnl_col: str = "net_pnl") -> dict[str, Any]:
    """Statistics over closed trades ordered by exit time.

    Win/loss rates exclude zero-P&L trades from neither numerator nor denominator: they are
    computed over all trades, and zero-P&L trades are reported separately (``breakeven_trades``).
    Profit factor is None (undefined) when there are no losing trades.
    """
    n = int(len(trades))
    if n == 0:
        return {"n_trades": 0}
    t = trades.sort_values("exit_time") if "exit_time" in trades else trades
    pnl = t[pnl_col].to_numpy(dtype=float)
    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]
    gross_profit = float(wins.sum())
    gross_loss = float(losses.sum())
    out: dict[str, float | int | None] = {
        "n_trades": n,
        "winning_trades": int(wins.size),
        "losing_trades": int(losses.size),
        "breakeven_trades": int(n - wins.size - losses.size),
        "win_rate": wins.size / n,
        "loss_rate": losses.size / n,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "net_profit": float(pnl.sum()),
        "profit_factor": gross_profit / abs(gross_loss) if losses.size else None,
        "average_win": float(wins.mean()) if wins.size else None,
        "average_loss": float(losses.mean()) if losses.size else None,
        "expectancy": float(pnl.mean()),
        "payoff_ratio": float(wins.mean() / abs(losses.mean())) if wins.size and losses.size else None,
        "best_trade": float(pnl.max()),
        "worst_trade": float(pnl.min()),
        "max_consecutive_wins": _longest_run(pnl > 0),
        "max_consecutive_losses": _longest_run(pnl < 0),
        "pnl_std": float(pnl.std(ddof=1)) if n > 1 else None,
    }
    if "entry_time" in t and "exit_time" in t:
        hold = (t["exit_time"] - t["entry_time"]).dt.total_seconds() / 86400.0
        out["average_holding_days"] = float(hold.mean())
        out["median_holding_days"] = float(hold.median())
    if "return_pct" in t:
        rp = t["return_pct"].to_numpy(dtype=float)
        rp = rp[np.isfinite(rp)]
        if rp.size:
            out["average_trade_return"] = float(rp.mean())
    if "direction" in t:
        for side in ("long", "short"):
            m = (t["direction"] == side).to_numpy()
            out[f"{side}_trades"] = int(m.sum())
            out[f"{side}_net_profit"] = float(pnl[m].sum())
    return out


def exposure_fraction(trades: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> float | None:
    """Fraction of calendar time with at least one open position (union of intervals)."""
    if len(trades) == 0 or end <= start:
        return None
    iv = sorted(zip(trades["entry_time"], trades["exit_time"]))
    covered = pd.Timedelta(0)
    cur_s, cur_e = iv[0]
    for s, e in iv[1:]:
        if s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            covered += cur_e - cur_s
            cur_s, cur_e = s, e
    covered += cur_e - cur_s
    return float(min(covered / (end - start), 1.0))


def max_concurrent_positions(trades: pd.DataFrame) -> int:
    if len(trades) == 0:
        return 0
    ev = [(t, 1) for t in trades["entry_time"]] + [(t, -1) for t in trades["exit_time"]]
    ev.sort(key=lambda x: (x[0], x[1]))  # exits before entries at the same timestamp
    cur = best = 0
    for _, d in ev:
        cur += d
        best = max(best, cur)
    return best
