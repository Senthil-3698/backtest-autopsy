"""Transaction-cost stress testing.

Two modes:
- Trade-level re-pricing (Workflow A/C): each trade is charged an additional per-side cost of
  ``c`` (fraction of notional) on entry and exit notional. Requires entry/exit notional, i.e.
  prices and quantity. Without notional, costs can only be expressed per trade in currency.
- Strategy re-simulation (Workflow B): the full simulation is re-run under each cost scenario,
  which is exact under the simulator's execution model.

The break-even cost is the smallest additional per-side cost at which net profit (or Sharpe)
reaches zero, solved by bisection on a monotone function.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd

DEFAULT_GRID_BPS = [0.0, 1.0, 2.5, 5.0, 10.0, 15.0, 20.0, 30.0, 50.0, 75.0, 100.0]


def reprice_trades(trades: pd.DataFrame, extra_bps_per_side: float, from_gross: bool = False) -> pd.Series:
    """Net P&L per trade after adding ``extra_bps_per_side`` (bps of notional per fill).

    ``from_gross=True`` starts from gross P&L (zero-cost baseline + scenario cost).
    """
    if "entry_notional" not in trades or "exit_notional" not in trades:
        raise ValueError("trade notional unknown: map entry price, exit price and quantity")
    c = extra_bps_per_side / 1e4
    base = trades["gross_pnl"] if from_gross else trades["net_pnl"]
    return base - c * (trades["entry_notional"].abs() + trades["exit_notional"].abs())


def bisect_break_even(f: Callable[[float], float], lo: float = 0.0, hi: float = 2000.0, tol: float = 0.01) -> float | None:
    """Smallest x in [lo, hi] with f(x) <= 0, for f non-increasing. None if f(hi) > 0; lo if f(lo) <= 0."""
    flo = f(lo)
    if flo <= 0:
        return lo
    if f(hi) > 0:
        return None
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return hi


def trade_cost_stress(trades: pd.DataFrame, equity_builder: Callable[[pd.Series], dict[str, float | None]], grid_bps: list[float] | None = None) -> dict[str, Any]:
    """Stress a trade list. ``equity_builder`` maps a per-trade net P&L series to summary metrics."""
    grid = grid_bps or DEFAULT_GRID_BPS
    if "entry_notional" not in trades:
        return {"available": False, "reason": "Trade notional is unknown (entry/exit price and quantity not mapped), so costs in basis points cannot be applied."}
    rows = []
    baseline = equity_builder(trades["gross_pnl"])
    rows.append({"scenario": "zero_cost", "extra_bps_per_side": None, **baseline})
    rows.append({"scenario": "as_reported", "extra_bps_per_side": 0.0, **equity_builder(trades["net_pnl"])})
    for b in grid:
        if b == 0:
            continue
        rows.append({"scenario": f"+{b:g} bps", "extra_bps_per_side": b, **equity_builder(reprice_trades(trades, b))})
    be_profit = bisect_break_even(lambda x: float(reprice_trades(trades, x).sum()))
    avg_notional = float(((trades["entry_notional"].abs() + trades["exit_notional"].abs()) / 2).mean())
    return {
        "available": True,
        "mode": "trade_repricing",
        "scenarios": rows,
        "break_even_extra_bps_per_side": be_profit,
        "average_trade_notional": avg_notional,
        "average_net_pnl_per_trade_bps": float(trades["net_pnl"].sum() / (trades["entry_notional"].abs().sum()) * 1e4) if trades["entry_notional"].abs().sum() > 0 else None,
        "assumption": "Additional cost is a flat per-side percentage of notional on top of costs already in net P&L. This is not a market-impact model.",
    }


def square_root_impact_bps(order_notional: np.ndarray, adv_notional: np.ndarray, daily_vol: np.ndarray, y: float = 1.0) -> np.ndarray:
    """Square-root market-impact approximation I = Y * sigma_daily * sqrt(Q / ADV), in bps.

    Only meaningful when ADV and volatility are measured for the traded instrument. This is an
    order-of-magnitude approximation (Almgren et al. 2005; Tóth et al. 2011), not a fill model.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        part = np.where(adv_notional > 0, order_notional / adv_notional, np.nan)
    return np.asarray(y * daily_vol * np.sqrt(part) * 1e4, dtype=float)
