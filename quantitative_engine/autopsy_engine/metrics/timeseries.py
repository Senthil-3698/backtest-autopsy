"""Time-series performance metrics for periodic simple returns.

All functions are pure. Conventions (see TECHNICAL_METHODOLOGY.md):
- returns are simple, decimal, equally spaced, one value per period;
- ``periods_per_year`` (P) annualises; ``risk_free_rate`` is ANNUAL and is converted to
  a per-period rate as (1 + Rf) ** (1 / P) - 1;
- sample standard deviation uses ddof=1;
- undefined quantities are returned as ``None``, never as 0 or inf.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def _arr(returns: np.ndarray | pd.Series | list[float]) -> np.ndarray:
    a = np.asarray(returns, dtype=float)
    if a.ndim != 1:
        raise ValueError("returns must be one-dimensional")
    if a.size and not np.isfinite(a).all():
        raise ValueError("returns must be finite")
    if (a < -1.0).any():
        raise ValueError("simple returns cannot be below -1")
    return a


def per_period_rate(annual_rate: float, periods_per_year: float) -> float:
    return float((1.0 + annual_rate) ** (1.0 / periods_per_year)) - 1.0


def equity_curve(returns: np.ndarray, start: float = 1.0) -> np.ndarray:
    """Equity including the initial value: length n + 1."""
    return start * np.concatenate(([1.0], np.cumprod(1.0 + returns)))


def total_return(returns: np.ndarray) -> float:
    r = _arr(returns)
    return float(np.prod(1.0 + r) - 1.0)


def cagr(returns: np.ndarray, years: float) -> float | None:
    """Compound annual growth rate over ``years`` elapsed calendar years."""
    r = _arr(returns)
    if years <= 0 or r.size == 0:
        return None
    growth = float(np.prod(1.0 + r))
    if growth <= 0:
        return -1.0
    return float(growth ** (1.0 / years)) - 1.0


def geometric_mean(returns: np.ndarray) -> float | None:
    r = _arr(returns)
    if r.size == 0:
        return None
    g = float(np.prod(1.0 + r))
    if g <= 0:
        return -1.0
    return float(g ** (1.0 / r.size)) - 1.0


def annualized_volatility(returns: np.ndarray, periods_per_year: float) -> float | None:
    r = _arr(returns)
    if r.size < 2:
        return None
    return float(np.std(r, ddof=1) * math.sqrt(periods_per_year))


def sharpe_ratio(returns: np.ndarray, periods_per_year: float, risk_free_rate: float = 0.0) -> float | None:
    """Annualised Sharpe: mean(excess) / std(excess, ddof=1) * sqrt(P)."""
    r = _arr(returns)
    if r.size < 2:
        return None
    ex = r - per_period_rate(risk_free_rate, periods_per_year)
    sd = float(np.std(ex, ddof=1))
    if sd <= 1e-15:
        return None
    return float(np.mean(ex) / sd * math.sqrt(periods_per_year))


def per_period_sharpe(returns: np.ndarray, risk_free_per_period: float = 0.0) -> float | None:
    r = _arr(returns)
    if r.size < 2:
        return None
    ex = r - risk_free_per_period
    sd = float(np.std(ex, ddof=1))
    if sd <= 1e-15:
        return None
    return float(np.mean(ex) / sd)


def downside_deviation(returns: np.ndarray, mar_per_period: float = 0.0) -> float | None:
    """sqrt(mean(min(r - MAR, 0)^2)) over ALL observations (per period)."""
    r = _arr(returns)
    if r.size == 0:
        return None
    d = np.minimum(r - mar_per_period, 0.0)
    return float(np.sqrt(np.mean(d**2)))


def sortino_ratio(returns: np.ndarray, periods_per_year: float, risk_free_rate: float = 0.0) -> float | None:
    r = _arr(returns)
    if r.size < 2:
        return None
    mar = per_period_rate(risk_free_rate, periods_per_year)
    dd = downside_deviation(r, mar)
    if dd is None or dd <= 1e-15:
        return None
    return float(np.mean(r - mar) / dd * math.sqrt(periods_per_year))


@dataclass
class DrawdownStats:
    max_drawdown: float
    average_drawdown: float | None  # mean of per-episode trough depths
    max_duration_periods: int  # peak to recovery (or to end if unrecovered)
    max_recovery_periods: int | None  # trough to recovery of the deepest episode; None if unrecovered
    n_episodes: int
    currently_in_drawdown: bool
    episodes: list[dict[str, float | int | bool | None]]


def drawdown_series(returns: np.ndarray) -> np.ndarray:
    """Drawdown at each point of the equity curve (length n + 1), values <= 0."""
    eq = equity_curve(_arr(returns))
    peaks = np.maximum.accumulate(eq)
    return np.asarray(eq / peaks - 1.0, dtype=float)


def max_drawdown(returns: np.ndarray) -> float:
    r = _arr(returns)
    if r.size == 0:
        return 0.0
    return float(drawdown_series(r).min())


def drawdown_stats(returns: np.ndarray) -> DrawdownStats:
    dd = drawdown_series(_arr(returns))
    episodes: list[dict[str, float | int | bool | None]] = []
    i, n = 0, dd.size
    while i < n:
        if dd[i] < 0:
            start = i - 1  # index of the peak
            j = i
            trough_idx, trough = i, dd[i]
            while j < n and dd[j] < 0:
                if dd[j] < trough:
                    trough, trough_idx = dd[j], j
                j += 1
            recovered = j < n
            end = j if recovered else n - 1
            episodes.append(
                {
                    "peak_index": start,
                    "trough_index": trough_idx,
                    "recovery_index": j if recovered else None,
                    "depth": float(trough),
                    "duration_periods": int(end - start),
                    "recovery_periods": int(j - trough_idx) if recovered else None,
                    "recovered": recovered,
                }
            )
            i = j
        else:
            i += 1
    if not episodes:
        return DrawdownStats(0.0, None, 0, 0, 0, False, [])
    deepest = min(episodes, key=lambda e: float(e["depth"]))  # type: ignore[arg-type]
    return DrawdownStats(
        max_drawdown=float(dd.min()),
        average_drawdown=float(np.mean(np.asarray([e["depth"] for e in episodes], dtype=float))),
        max_duration_periods=int(max(int(e["duration_periods"]) for e in episodes)),  # type: ignore[arg-type]
        max_recovery_periods=deepest["recovery_periods"],  # type: ignore[arg-type]
        n_episodes=len(episodes),
        currently_in_drawdown=bool(dd[-1] < 0),
        episodes=episodes,
    )


def calmar_ratio(cagr_value: float | None, mdd: float) -> float | None:
    if cagr_value is None or mdd >= 0:
        return None
    return cagr_value / abs(mdd)


def skewness(returns: np.ndarray) -> float | None:
    r = _arr(returns)
    if r.size < 3 or np.std(r) <= 1e-15:
        return None
    return float(stats.skew(r, bias=False))


def excess_kurtosis(returns: np.ndarray) -> float | None:
    r = _arr(returns)
    if r.size < 4 or np.std(r) <= 1e-15:
        return None
    return float(stats.kurtosis(r, fisher=True, bias=False))


def infer_periods_per_year(index: pd.DatetimeIndex) -> tuple[float, str, bool]:
    """Infer sampling frequency from median spacing.

    Returns (periods_per_year, description, irregular_flag). Daily bars with weekend gaps
    map to 252; 7-day-a-week daily data (crypto) maps to 365.
    """
    if len(index) < 3:
        return 252.0, "assumed daily (too few observations to infer)", True
    deltas = pd.Series(index).diff().dt.total_seconds().to_numpy()[1:] / 86400.0  # days (unit-safe)
    med = float(np.median(deltas))
    irregular = bool(np.std(deltas) > 3 * max(med, 1e-9)) if med > 0 else True
    if med <= 0:
        return 252.0, "assumed daily (zero spacing)", True
    if med < 0.9:
        bars_per_day = 1.0 / med
        # trading-day intraday vs 24h markets
        weekend = np.mean(pd.DatetimeIndex(index).day_of_week >= 5)
        days = 365.0 if weekend > 0.05 else 252.0
        # Use observed bars per active day to avoid assuming 24h sessions
        per_day = pd.Series(1, index=index).groupby(index.normalize()).sum()
        observed = float(per_day.median())
        return observed * days, f"intraday (~{observed:.0f} bars/day x {days:.0f} days)", irregular
    if med < 1.5:
        weekend = np.mean(pd.DatetimeIndex(index).day_of_week >= 5)
        if weekend > 0.05:
            return 365.0, "daily, 7 days/week", irregular
        return 252.0, "daily, trading days", irregular
    if med < 4.5:  # daily with gaps (weekends/holidays) — median of 1 normally catches this
        return 252.0, "daily, trading days (gappy)", True
    if med < 10:
        return 52.0, "weekly", irregular
    if med < 45:
        return 12.0, "monthly", irregular
    if med < 120:
        return 4.0, "quarterly", irregular
    return 1.0, "annual", irregular


def elapsed_years(index: pd.DatetimeIndex) -> float:
    if len(index) < 2:
        return 0.0
    return float((index[-1] - index[0]).total_seconds() / (365.25 * 86400.0))


MIN_OBSERVATIONS_ANNUALISED = 30
MIN_TRADES_ANNUALISED = 30


def annualisation_caveat(observations: int, years: float, n_trades: int | None = None) -> dict[str, Any]:
    """Whether annualised figures (CAGR, volatility, Sharpe, Sortino, Calmar) describe an annual rate at all.

    Under one year, annualising extrapolates beyond the record; with fewer than 30 return observations
    or 30 closed trades the estimate moves a lot with each trade. The figures are still reported.
    """
    reasons = []
    if years < 1.0:
        reasons.append(f"the record covers {years * 12:.1f} months, so annual figures extrapolate beyond it")
    if observations < MIN_OBSERVATIONS_ANNUALISED:
        reasons.append(f"there are only {observations} return observations")
    if n_trades is not None and n_trades < MIN_TRADES_ANNUALISED:
        reasons.append(f"there {'is' if n_trades == 1 else 'are'} only {n_trades} closed trade{'' if n_trades == 1 else 's'}")
    text = "; ".join(reasons)
    return {"stable": not reasons, "reasons": reasons,
            "note": None if not reasons else f"Annualised figures are descriptive only, not a yearly rate to expect: {text}."}


def summary(
    returns: np.ndarray,
    periods_per_year: float,
    risk_free_rate: float = 0.0,
    years: float | None = None,
) -> dict[str, Any]:
    """Full time-series metric block. ``years`` defaults to n / P when timestamps are unknown."""
    r = _arr(returns)
    n = r.size
    yrs = years if years is not None and years > 0 else (n / periods_per_year if n else 0.0)
    c = cagr(r, yrs) if n else None
    dds = drawdown_stats(r) if n else None
    mdd = dds.max_drawdown if dds else 0.0
    return {
        "observations": n,
        "periods_per_year": periods_per_year,
        "years": yrs,
        "total_return": total_return(r) if n else None,
        "cagr": c,
        "arithmetic_mean_period": float(np.mean(r)) if n else None,
        "arithmetic_mean_annualized": float(np.mean(r) * periods_per_year) if n else None,
        "geometric_mean_period": geometric_mean(r),
        "annualized_volatility": annualized_volatility(r, periods_per_year),
        "sharpe": sharpe_ratio(r, periods_per_year, risk_free_rate),
        "sortino": sortino_ratio(r, periods_per_year, risk_free_rate),
        "downside_deviation_annualized": (
            None
            if (d := downside_deviation(r, per_period_rate(risk_free_rate, periods_per_year))) is None
            else d * math.sqrt(periods_per_year)
        ),
        "max_drawdown": mdd,
        "average_drawdown": dds.average_drawdown if dds else None,
        "max_drawdown_duration_periods": dds.max_duration_periods if dds else None,
        "max_drawdown_recovery_periods": dds.max_recovery_periods if dds else None,
        "drawdown_episodes": dds.n_episodes if dds else 0,
        "currently_in_drawdown": dds.currently_in_drawdown if dds else False,
        "calmar": calmar_ratio(c, mdd),
        "skewness": skewness(r),
        "excess_kurtosis": excess_kurtosis(r),
        "best_period": float(r.max()) if n else None,
        "worst_period": float(r.min()) if n else None,
        "positive_periods_fraction": float(np.mean(r > 0)) if n else None,
    }
