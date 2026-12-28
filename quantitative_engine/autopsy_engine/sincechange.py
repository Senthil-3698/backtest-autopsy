"""Results before and after the date the strategy was last changed.

A backtest run up to that date could be fitted to it; only what came after had no say in the rules.
The date is supplied by the user and cannot be verified, so this never counts as a proven
out-of-sample test.
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any

import numpy as np
import pandas as pd

from autopsy_engine import overfitting
from autopsy_engine.metrics import timeseries as ts

MIN_PERIODS = 20
MIN_TRADES = 30


def _side(returns: pd.Series, ppy: float, rf: float) -> tuple[dict[str, Any], float, float] | None:
    """Summary of one side, with its per-period Sharpe and that estimate's variance."""
    r = returns.to_numpy(dtype=float)
    excess = r - ts.per_period_rate(rf, ppy)
    if r.size < MIN_PERIODS or not float(np.std(excess, ddof=1)) > 1e-15:
        return None
    sr, skew, kurt, n = overfitting._moments(excess)
    # Asymptotic variance of an estimated Sharpe ratio (Mertens 2002).
    var = max(1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr**2, 1e-12) / (n - 1)
    block = {"start": str(returns.index[0].date()), "end": str(returns.index[-1].date()), "periods": n,
             "sharpe": sr * math.sqrt(ppy), "total_return": ts.total_return(r), "max_drawdown": ts.max_drawdown(r)}
    return block, sr, var


def analyse(before: pd.Series, after: pd.Series, last_changed: dt.date, ppy: float, rf: float = 0.0,
            trades: tuple[int, int] | None = None) -> dict[str, Any]:
    """Compare two non-overlapping return series. ``trades`` is (opened on or before, opened after)."""
    base: dict[str, Any] = {"available": False, "last_changed": last_changed.isoformat()}
    if trades is not None:
        base |= {"trades_before": trades[0], "trades_after": trades[1]}
        if min(trades) < MIN_TRADES:
            return base | {"reason": f"{trades[0]} trades were opened on or before {last_changed} and {trades[1]} after it; at least {MIN_TRADES} are needed on each side."}
    a, b = _side(before, ppy, rf), _side(after, ppy, rf)
    if a is None or b is None:
        return base | {"reason": f"{len(before)} return periods fall on or before {last_changed} and {len(after)} after it; "
                                 f"at least {MIN_PERIODS} with changing values are needed on each side."}
    z = (a[1] - b[1]) / math.sqrt(a[2] + b[2])
    return base | {"available": True, "before": a[0], "after": b[0], "z_drop": z}


def split_returns(returns: pd.Series, last_changed: dt.date) -> tuple[pd.Series, pd.Series]:
    days = pd.DatetimeIndex(returns.index).normalize()
    later = days > pd.Timestamp(last_changed, tz=days.tz)
    return returns[~later], returns[later]
