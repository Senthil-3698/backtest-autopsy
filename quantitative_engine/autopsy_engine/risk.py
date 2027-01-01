"""Risk analytics: VaR/ES, tails, rolling statistics, concentration and benchmark relations.

VaR and ES are reported as POSITIVE loss fractions per period (e.g. 0.021 = 2.1% loss).
"""

from __future__ import annotations

from typing import Any
import math

import numpy as np
import pandas as pd
from scipy import stats

from autopsy_engine.metrics.timeseries import per_period_rate


def historical_var(returns: np.ndarray, level: float = 0.95) -> float | None:
    r = np.asarray(returns, dtype=float)
    if r.size < 2:
        return None
    return float(-np.quantile(r, 1.0 - level, method="linear"))


def historical_es(returns: np.ndarray, level: float = 0.95) -> float | None:
    """Mean of returns at or below the (1 - level) empirical quantile, as a positive loss."""
    r = np.asarray(returns, dtype=float)
    if r.size < 2:
        return None
    q = np.quantile(r, 1.0 - level, method="linear")
    tail = r[r <= q]
    return float(-tail.mean()) if tail.size else None


def gaussian_var(returns: np.ndarray, level: float = 0.95) -> float | None:
    r = np.asarray(returns, dtype=float)
    if r.size < 2:
        return None
    mu, sd = r.mean(), r.std(ddof=1)
    return float(-(mu + stats.norm.ppf(1.0 - level) * sd))


def gaussian_es(returns: np.ndarray, level: float = 0.95) -> float | None:
    r = np.asarray(returns, dtype=float)
    if r.size < 2:
        return None
    mu, sd = r.mean(), r.std(ddof=1)
    a = 1.0 - level
    return float(-(mu - sd * stats.norm.pdf(stats.norm.ppf(a)) / a))


def cornish_fisher_var(returns: np.ndarray, level: float = 0.95) -> float | None:
    """Modified VaR using the Cornish–Fisher expansion (sample skew S, excess kurtosis K)."""
    r = np.asarray(returns, dtype=float)
    if r.size < 4 or r.std() <= 1e-15:
        return None
    mu, sd = r.mean(), r.std(ddof=1)
    s = stats.skew(r, bias=False)
    k = stats.kurtosis(r, fisher=True, bias=False)
    z = stats.norm.ppf(1.0 - level)
    zcf = z + (z**2 - 1) * s / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * s**2 / 36
    return float(-(mu + zcf * sd))


def normality_test(returns: np.ndarray) -> dict[str, float | bool | None]:
    r = np.asarray(returns, dtype=float)
    if r.size < 8 or r.std() <= 1e-15:
        return {"jarque_bera": None, "p_value": None, "reject_normal_5pct": None}
    jb = stats.jarque_bera(r)
    return {"jarque_bera": float(jb.statistic), "p_value": float(jb.pvalue), "reject_normal_5pct": bool(jb.pvalue < 0.05)}


def tail_summary(returns: np.ndarray, level: float = 0.95) -> dict[str, float | bool | None]:
    r = np.asarray(returns, dtype=float)
    out: dict[str, float | bool | None] = {
        "level": level,
        "historical_var": historical_var(r, level),
        "historical_es": historical_es(r, level),
        "gaussian_var": gaussian_var(r, level),
        "gaussian_es": gaussian_es(r, level),
        "cornish_fisher_var": cornish_fisher_var(r, level),
        "historical_var_99": historical_var(r, 0.99),
        "historical_es_99": historical_es(r, 0.99),
        "tail_observations": int(np.ceil(r.size * (1 - level))) if r.size else 0,
    }
    out.update(normality_test(r))
    if r.size >= 20 and r.std() > 0:
        sd = r.std(ddof=1)
        out["fraction_beyond_3sd"] = float(np.mean(np.abs(r - r.mean()) > 3 * sd))
        out["normal_expected_beyond_3sd"] = float(2 * stats.norm.sf(3))
    return out


def rolling_volatility(returns: pd.Series, window: int, periods_per_year: float) -> pd.Series:
    return returns.rolling(window).std(ddof=1) * math.sqrt(periods_per_year)


def rolling_sharpe(returns: pd.Series, window: int, periods_per_year: float, risk_free_rate: float = 0.0) -> pd.Series:
    ex = returns - per_period_rate(risk_free_rate, periods_per_year)
    m = ex.rolling(window).mean()
    s = ex.rolling(window).std(ddof=1)
    out = m / s * math.sqrt(periods_per_year)
    return out.where(s > 1e-15)


def herfindahl(values: pd.Series) -> float | None:
    """Herfindahl index of absolute contributions (1/N = perfectly even, 1 = fully concentrated)."""
    a = values.abs()
    tot = a.sum()
    if tot <= 0:
        return None
    w = a / tot
    return float((w**2).sum())


def pnl_concentration(trades: pd.DataFrame) -> dict[str, object]:
    out: dict[str, object] = {}
    if len(trades) == 0:
        return out
    pnl = trades["net_pnl"]
    by_sym = pnl.groupby(trades["symbol"]).sum().sort_values(ascending=False)
    out["n_symbols"] = int(by_sym.size)
    out["pnl_by_symbol"] = {str(k): float(v) for k, v in by_sym.head(25).items()}
    out["symbol_herfindahl"] = herfindahl(by_sym)
    total = float(pnl.sum())
    if total > 0:
        out["top_symbol_share_of_net"] = float(by_sym.iloc[0] / total)
    srt = np.sort(pnl.to_numpy())[::-1]
    k = max(1, int(math.ceil(0.05 * srt.size)))
    out["top5pct_trades_count"] = k
    out["n_trades"] = int(srt.size)
    out["top5pct_trades_pnl"] = float(srt[:k].sum())
    out["net_without_top5pct_trades"] = float(total - srt[:k].sum())
    if "direction" in trades:
        out["long_contribution"] = float(pnl[trades["direction"] == "long"].sum())
        out["short_contribution"] = float(pnl[trades["direction"] == "short"].sum())
    return out


def period_concentration(returns: pd.Series) -> dict[str, Any]:
    """How much of the compounded result comes from the best calendar months/years."""
    if len(returns) < 2:
        return {}
    idx = pd.DatetimeIndex(returns.index)
    monthly = (1 + returns).groupby(idx.to_period("M")).prod() - 1
    yearly = (1 + returns).groupby(idx.to_period("Y")).prod() - 1
    lm = np.log1p(monthly.clip(lower=-0.999999))
    total_log = float(lm.sum())
    k = max(1, int(math.ceil(0.1 * lm.size)))
    top = float(np.sort(lm.to_numpy())[::-1][:k].sum())
    ly = np.log1p(yearly.clip(lower=-0.999999))
    return {
        "best_year": str(yearly.idxmax()) if yearly.size else None,
        "best_year_return": float(yearly.max()),
        "return_without_best_year": float(math.expm1(float(ly.sum()) - float(ly.max()))) if ly.size > 1 else None,
        "n_months": int(monthly.size),
        "positive_months_fraction": float((monthly > 0).mean()),
        "n_years": int(yearly.size),
        "positive_years_fraction": float((yearly > 0).mean()),
        "top10pct_months_log_return": top,
        "total_log_return": total_log,
        "return_without_top10pct_months": float(math.expm1(total_log - top)),
        "best_month": float(monthly.max()),
        "worst_month": float(monthly.min()),
    }


def benchmark_relation(returns: pd.Series, benchmark: pd.Series, periods_per_year: float, risk_free_rate: float = 0.0) -> dict[str, float | int | None]:
    df = pd.concat([returns.rename("s"), benchmark.rename("b")], axis=1, join="inner").dropna()
    n = len(df)
    if n < 10:
        return {"aligned_observations": n}
    rf = per_period_rate(risk_free_rate, periods_per_year)
    s, b = df["s"] - rf, df["b"] - rf
    var_b = float(b.var(ddof=1))
    beta = float(s.cov(b) / var_b) if var_b > 0 else None
    alpha = float((s.mean() - (beta or 0) * b.mean()) * periods_per_year) if beta is not None else None
    active = df["s"] - df["b"]
    te = float(active.std(ddof=1) * math.sqrt(periods_per_year))
    return {
        "aligned_observations": n,
        "correlation": float(df["s"].corr(df["b"])),
        "beta": beta,
        "alpha_annualized": alpha,
        "tracking_error": te,
        "information_ratio": float(active.mean() * periods_per_year / te) if te > 0 else None,
        "benchmark_total_return": float(np.prod(1 + df["b"].to_numpy(dtype=float)) - 1),
        "strategy_total_return": float(np.prod(1 + df["s"].to_numpy(dtype=float)) - 1),
    }
