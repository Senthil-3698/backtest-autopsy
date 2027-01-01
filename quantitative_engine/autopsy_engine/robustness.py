"""Robustness testing: resampling, subperiods, regimes, walk-forward and parameter stability.

All stochastic routines take an explicit seed and are reproducible.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats

from autopsy_engine.metrics import timeseries as ts


# ---------------------------------------------------------------- block length / bootstrap

def _flat_top(t: np.ndarray) -> np.ndarray:
    a = np.abs(t)
    return np.where(a <= 0.5, 1.0, np.where(a <= 1.0, 2.0 * (1.0 - a), 0.0))


def politis_white_block_length(x: np.ndarray) -> float:
    """Optimal mean block length for the stationary bootstrap.

    Politis & White (2004) with the correction of Patton, Politis & White (2009).
    """
    x = np.asarray(x, dtype=float)
    n = x.size
    if n < 10 or x.std() <= 1e-15:
        return 1.0
    xc = x - x.mean()
    kn = max(5, int(math.ceil(math.sqrt(math.log10(n)))))
    m_max = int(math.ceil(math.sqrt(n))) + kn
    max_lag = min(m_max + kn, n - 1)
    var0 = float(np.dot(xc, xc) / n)
    acov = np.array([np.dot(xc[: n - k], xc[k:]) / n for k in range(max_lag + 1)])
    rho = acov / var0
    c = 2.0 * math.sqrt(math.log10(n) / n)
    m_hat = None
    for m in range(1, max_lag - kn + 1):
        if np.all(np.abs(rho[m + 1 : m + kn + 1]) < c):
            m_hat = m
            break
    if m_hat is None:
        m_hat = max_lag - kn
    M = min(2 * m_hat, m_max, max_lag)
    if M < 1:
        return 1.0
    k = np.arange(-M, M + 1)
    lam = _flat_top(k / M)
    r_k = acov[np.abs(k)]
    g = float(np.sum(lam * np.abs(k) * r_k))
    g0 = float(np.sum(lam * r_k))
    d_sb = 2.0 * g0**2
    if d_sb <= 0:
        return 1.0
    b = (2.0 * g**2 / d_sb) ** (1.0 / 3.0) * n ** (1.0 / 3.0)
    return float(min(max(b, 1.0), n / 3.0))


def stationary_bootstrap_indices(n: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """One stationary-bootstrap resample (Politis & Romano 1994): geometric block lengths, wrap-around."""
    p = 1.0 / max(mean_block, 1.0)
    idx = np.empty(n, dtype=np.int64)
    idx[0] = rng.integers(n)
    new_block = rng.random(n) < p
    starts = rng.integers(n, size=n)
    for t in range(1, n):
        idx[t] = starts[t] if new_block[t] else (idx[t - 1] + 1) % n
    return idx


def bootstrap_ci(
    returns: np.ndarray,
    stat: Callable[[np.ndarray], float | None],
    n_boot: int = 1000,
    level: float = 0.95,
    seed: int = 0,
    mean_block: float | None = None,
) -> dict[str, Any]:
    r = np.asarray(returns, dtype=float)
    if r.size < 20:
        return {"available": False, "reason": "fewer than 20 observations"}
    b = mean_block if mean_block is not None else politis_white_block_length(r)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        v = stat(r[stationary_bootstrap_indices(r.size, b, rng)])
        if v is not None and np.isfinite(v):
            vals.append(v)
    if len(vals) < n_boot * 0.5:
        return {"available": False, "reason": "statistic undefined in most resamples"}
    a = np.array(vals)
    lo, hi = np.quantile(a, [(1 - level) / 2, 1 - (1 - level) / 2])
    point = stat(r)
    return {
        "available": True,
        "point": point,
        "lower": float(lo),
        "upper": float(hi),
        "level": level,
        "mean_block_length": b,
        "n_boot": len(vals),
        "prob_below_zero": float(np.mean(a <= 0)),
    }


# ---------------------------------------------------------------- Monte Carlo on trades

def monte_carlo_trades(pnl: np.ndarray, initial_capital: float, n_sims: int = 1000, seed: int = 0) -> dict[str, object]:
    """Two experiments on the realised trade P&L sequence (currency, additive):

    1. Permutation: reorder trades. Final P&L is unchanged; the path (max drawdown) varies.
       Shows how much of the reported drawdown depends on the lucky ordering of trades.
    2. Bootstrap (with replacement): resample trades i.i.d. Final P&L varies; estimates
       sampling uncertainty under an i.i.d. trade assumption (stated as a limitation).
    """
    p = np.asarray(pnl, dtype=float)
    if p.size < 10:
        return {"available": False, "reason": "fewer than 10 trades"}
    rng = np.random.default_rng(seed)

    def mdd(path: np.ndarray) -> float:
        eq = initial_capital + np.concatenate(([0.0], np.cumsum(path)))
        peak = np.maximum.accumulate(eq)
        with np.errstate(divide="ignore", invalid="ignore"):
            dd = np.where(peak > 0, eq / peak - 1.0, -1.0)
        return float(max(dd.min(), -1.0))

    actual_mdd = mdd(p)
    perm_mdd = np.array([mdd(rng.permutation(p)) for _ in range(n_sims)])
    boot = rng.choice(p, size=(n_sims, p.size), replace=True)
    boot_final = boot.sum(axis=1)
    boot_mdd = np.array([mdd(row) for row in boot])
    q = [0.05, 0.25, 0.5, 0.75, 0.95]
    return {
        "available": True,
        "n_trades": int(p.size),
        "n_simulations": n_sims,
        "seed": seed,
        "actual_max_drawdown": actual_mdd,
        "permutation_mdd_quantiles": dict(zip(map(str, q), np.quantile(perm_mdd, q).tolist())),
        "actual_mdd_percentile_in_permutations": float(np.mean(perm_mdd <= actual_mdd)),
        "bootstrap_final_pnl_quantiles": dict(zip(map(str, q), np.quantile(boot_final, q).tolist())),
        "bootstrap_prob_loss": float(np.mean(boot_final <= 0)),
        "bootstrap_mdd_quantiles": dict(zip(map(str, q), np.quantile(boot_mdd, q).tolist())),
        "permutation_mdd_histogram": np.histogram(perm_mdd, bins=30)[0].tolist(),
        "permutation_mdd_bin_edges": np.histogram(perm_mdd, bins=30)[1].tolist(),
    }


def price_perturbation_trades(trades: pd.DataFrame, noise_bps: float = 5.0, n_sims: int = 500, seed: int = 0) -> dict[str, object]:
    """Randomly perturb entry and exit fills by N(0, noise_bps) against/for the trader."""
    if "entry_notional" not in trades or len(trades) < 10:
        return {"available": False, "reason": "needs prices/quantity and at least 10 trades"}
    rng = np.random.default_rng(seed)
    en = trades["entry_notional"].abs().to_numpy()
    ex = trades["exit_notional"].abs().to_numpy()
    base = trades["net_pnl"].to_numpy()
    eps = rng.normal(0.0, noise_bps / 1e4, size=(n_sims, len(trades), 2))
    totals = (base[None, :] - eps[:, :, 0] * en[None, :] - eps[:, :, 1] * ex[None, :]).sum(axis=1)
    return {
        "available": True,
        "noise_bps": noise_bps,
        "n_simulations": n_sims,
        "net_profit_actual": float(base.sum()),
        "net_profit_p05": float(np.quantile(totals, 0.05)),
        "net_profit_p50": float(np.quantile(totals, 0.5)),
        "net_profit_p95": float(np.quantile(totals, 0.95)),
        "prob_loss": float(np.mean(totals <= 0)),
    }


# ---------------------------------------------------------------- subperiods and regimes

def subperiod_table(returns: pd.Series, periods_per_year: float, risk_free_rate: float = 0.0) -> list[dict[str, object]]:
    rows = []
    for year, r in returns.groupby(pd.DatetimeIndex(returns.index).year):
        if len(r) < 5:
            continue
        rows.append({
            "period": str(year),
            "observations": int(len(r)),
            "total_return": ts.total_return(r.to_numpy()),
            "sharpe": ts.sharpe_ratio(r.to_numpy(), periods_per_year, risk_free_rate),
            "max_drawdown": ts.max_drawdown(r.to_numpy()),
            "volatility": ts.annualized_volatility(r.to_numpy(), periods_per_year),
        })
    return rows


SPLIT_SENSITIVITY = (0.5, 0.6, 0.7, 0.8)


def split_sample(returns: pd.Series, periods_per_year: float, risk_free_rate: float = 0.0, is_fraction: float = 0.7) -> dict[str, object]:
    n = len(returns)
    if n < 60:
        return {"available": False, "reason": "fewer than 60 observations"}

    def halves(fraction: float) -> tuple[int, np.ndarray, np.ndarray]:
        cut = int(n * fraction + 1e-9)
        return cut, returns.iloc[:cut].to_numpy(), returns.iloc[cut:].to_numpy()

    cut, a, b = halves(is_fraction)
    sa = ts.sharpe_ratio(a, periods_per_year, risk_free_rate)
    sb = ts.sharpe_ratio(b, periods_per_year, risk_free_rate)
    rows = []
    for fraction in sorted({*SPLIT_SENSITIVITY, round(is_fraction, 4)}):
        c, x, y = halves(fraction)
        rows.append({"fraction": fraction, "split_date": str(returns.index[c].date()), "observations_early": int(x.size), "observations_late": int(y.size),
                     "sharpe_early": ts.sharpe_ratio(x, periods_per_year, risk_free_rate), "sharpe_late": ts.sharpe_ratio(y, periods_per_year, risk_free_rate),
                     "selected": fraction == round(is_fraction, 4)})
    return {
        "available": True,
        "fraction": is_fraction,
        "note": "Chronological split of a single series. This is a stability check, not a true out-of-sample test unless the strategy was frozen before the later period.",
        "first_period": {"start": str(returns.index[0].date()), "end": str(returns.index[cut - 1].date()), "sharpe": sa, "total_return": ts.total_return(a), "max_drawdown": ts.max_drawdown(a)},
        "second_period": {"start": str(returns.index[cut].date()), "end": str(returns.index[-1].date()), "sharpe": sb, "total_return": ts.total_return(b), "max_drawdown": ts.max_drawdown(b)},
        "sharpe_ratio_second_over_first": (sb / sa) if sa and sb is not None and sa > 0 else None,
        "sensitivity": rows,
        "sensitivity_note": "The same history cut at other points. Only the selected split sets the severity; the splits overlap, so they are not independent confirmations.",
    }


def change_point(values: pd.Series) -> dict[str, Any]:
    """One-break test on the mean of an ordered series (OLS-based CUSUM).

    Statistic: max_k |S_k| / (omega * sqrt(n)), S_k the cumulative sum of deviations from the mean and
    omega^2 the Bartlett long-run variance with lag floor(4 (n/100)^(2/9)), which allows for short-range
    serial dependence. Its limit is the supremum of a Brownian bridge (Kolmogorov distribution).
    """
    x = values.to_numpy(dtype=float)
    n = x.size
    if n < 60:
        return {"available": False, "reason": "fewer than 60 observations"}
    e = x - x.mean()
    lag = int(4 * (n / 100) ** (2 / 9))
    lrv = float(e @ e) / n + 2 * sum((1 - k / (lag + 1)) * float(e[k:] @ e[:-k]) / n for k in range(1, lag + 1))
    if float(np.std(x)) <= 1e-15 or lrv <= 0:
        return {"available": False, "reason": "the series does not vary enough to test"}
    path = np.abs(np.cumsum(e))[:-1]
    k = int(path.argmax())
    stat = float(path[k] / math.sqrt(lrv * n))
    return {"available": True, "observations": n, "lag": lag, "statistic": stat, "p_value": float(stats.kstwobign.sf(stat)),
            "last_before": str(pd.Timestamp(values.index[k]).date()), "mean_before": float(x[: k + 1].mean()), "mean_after": float(x[k + 1:].mean()),
            "note": "Finds the single most likely date at which the average changed. Strong serial dependence, several breaks or changing volatility make the p-value unreliable. It looks at the whole history, so it is not an out-of-sample test."}


def rolling_trades(trades: pd.DataFrame, window: int = 30) -> dict[str, Any]:
    """Expectancy and profit factor over a moving window of closed trades, in exit order."""
    n = len(trades)
    if n < 2 * window:
        return {"available": False, "reason": f"fewer than {2 * window} closed trades (two full windows of {window})"}
    pnl = pd.Series(trades["net_pnl"].to_numpy(dtype=float), index=pd.DatetimeIndex(trades["exit_time"])).sort_index(kind="stable")
    mean = pnl.rolling(window).mean().iloc[window - 1:]
    gain = pnl.clip(lower=0).rolling(window).sum().iloc[window - 1:]
    loss = (-pnl.clip(upper=0)).rolling(window).sum().iloc[window - 1:]
    losers = (pnl < 0).rolling(window).sum().iloc[window - 1:]
    pf = (gain / loss.where(losers > 0.5)).dropna()  # undefined where a window has no losing trade
    return {"available": True, "window": window, "n_windows": int(mean.size), "share_positive_expectancy": float((mean > 0).mean()),
            "expectancy_min": float(mean.min()), "expectancy_max": float(mean.max()), "expectancy_last": float(mean.iloc[-1]),
            "profit_factor_min": float(pf.min()) if pf.size else None, "profit_factor_max": float(pf.max()) if pf.size else None,
            "profit_factor_last": float(pf.iloc[-1]) if pf.size and pf.index[-1] == mean.index[-1] else None,
            "windows_without_losses": int(mean.size - pf.size), "expectancy": mean, "profit_factor": pf,
            "note": f"Neighbouring windows share {window - 1} of their {window} trades, so consecutive points are not independent."}


def regime_table(returns: pd.Series, market_close: pd.Series | None, market_returns: pd.Series | None, periods_per_year: float, window: int = 63) -> dict[str, object]:
    """Strategy performance by market volatility tercile and by trend state.

    Regimes are computed from MARKET data (underlying or benchmark), lagged one period so the
    regime label at t uses information up to t-1.
    """
    if market_returns is None and market_close is None:
        return {"available": False, "reason": "No market or benchmark series supplied to define regimes."}
    mret = market_returns if market_returns is not None else market_close.pct_change()  # type: ignore[union-attr]
    vol = mret.rolling(window).std().shift(1)
    df = pd.concat([returns.rename("s"), vol.rename("vol")], axis=1, join="inner").dropna()
    out: dict[str, object] = {"available": True, "window": window}
    if len(df) >= 3 * 20:
        terc = pd.qcut(df["vol"], 3, labels=["low_vol", "mid_vol", "high_vol"])
        rows = []
        for lab, g in df.groupby(terc, observed=True):
            r = g["s"].to_numpy()
            rows.append({"regime": str(lab), "observations": int(r.size), "mean_return_annualized": float(r.mean() * periods_per_year), "sharpe": ts.sharpe_ratio(r, periods_per_year), "total_return": ts.total_return(r)})
        out["volatility_regimes"] = rows
    if market_close is not None:
        sma = market_close.rolling(200).mean().shift(1)
        up = (market_close.shift(1) > sma).where(sma.notna())
        d2 = pd.concat([returns.rename("s"), up.rename("up")], axis=1, join="inner").dropna()
        rows = []
        for lab, g in d2.groupby("up"):
            r = g["s"].to_numpy()
            if r.size >= 20:
                rows.append({"regime": "market_above_200d_sma" if lab else "market_below_200d_sma", "observations": int(r.size), "mean_return_annualized": float(r.mean() * periods_per_year), "sharpe": ts.sharpe_ratio(r, periods_per_year), "total_return": ts.total_return(r)})
        out["trend_regimes"] = rows
    return out


def rolling_consistency(returns: pd.Series, window: int, periods_per_year: float) -> dict[str, Any]:
    if len(returns) < window + 10:
        return {"available": False}
    from autopsy_engine.risk import rolling_sharpe

    rs = rolling_sharpe(returns, window, periods_per_year).dropna()
    return {
        "available": True,
        "window": window,
        "fraction_windows_positive_sharpe": float((rs > 0).mean()),
        "min_rolling_sharpe": float(rs.min()),
        "max_rolling_sharpe": float(rs.max()),
        "std_rolling_sharpe": float(rs.std()),
    }


# ---------------------------------------------------------------- parameter grid analyses

def _sr(m: np.ndarray, ppy: float) -> np.ndarray:
    sd = m.std(axis=0, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(sd > 1e-15, m.mean(axis=0) / sd * math.sqrt(ppy), 0.0)


def walk_forward(grid_returns: pd.DataFrame, n_folds: int, periods_per_year: float, anchored: bool = True, min_train: int = 126) -> dict[str, Any]:
    """Walk-forward selection over a matrix of variant returns (columns = parameter sets).

    The data are cut into ``n_folds + 1`` contiguous segments. For fold k, the variant with the
    best Sharpe on the training data (all earlier segments if anchored, else the previous
    segment) is applied to segment k + 1. No information from the test segment is used.
    """
    m = grid_returns.to_numpy()
    t = m.shape[0]
    seg = np.array_split(np.arange(t), n_folds + 1)
    folds = []
    oos_parts = []
    for k in range(1, n_folds + 1):
        train_idx = np.concatenate(seg[:k]) if anchored else seg[k - 1]
        test_idx = seg[k]
        if train_idx.size < min_train or test_idx.size < 5:
            continue
        sr_train = _sr(m[train_idx], periods_per_year)
        best = int(np.argmax(sr_train))
        sr_test = _sr(m[test_idx], periods_per_year)
        test_r = grid_returns.iloc[test_idx, best]
        oos_parts.append(test_r)
        folds.append({
            "fold": k,
            "train_start": str(grid_returns.index[train_idx[0]].date()),
            "train_end": str(grid_returns.index[train_idx[-1]].date()),
            "test_start": str(grid_returns.index[test_idx[0]].date()),
            "test_end": str(grid_returns.index[test_idx[-1]].date()),
            "selected_variant": str(grid_returns.columns[best]),
            "is_sharpe": float(sr_train[best]),
            "oos_sharpe": float(sr_test[best]),
            "oos_rank_percentile": float((sr_test < sr_test[best]).mean()),
            "oos_total_return": ts.total_return(test_r.to_numpy()),
        })
    if not folds:
        return {"available": False, "reason": "not enough data for walk-forward folds"}
    oos = pd.concat(oos_parts)
    is_mean = float(np.mean(np.asarray([f["is_sharpe"] for f in folds], dtype=float)))
    oos_sr = ts.sharpe_ratio(oos.to_numpy(), periods_per_year)
    return {
        "available": True,
        "anchored": anchored,
        "folds": folds,
        "mean_is_sharpe": is_mean,
        "oos_sharpe": oos_sr,
        "oos_total_return": ts.total_return(oos.to_numpy()),
        "efficiency": (oos_sr / is_mean) if oos_sr is not None and is_mean > 0 else None,
        "oos_returns": oos,
    }


def parameter_stability(grid_metrics: Sequence[Mapping[str, Any]], param_names: list[str], chosen: dict[str, float]) -> dict[str, object]:
    """Stability of Sharpe across a parameter grid and around the chosen parameters."""
    df = pd.DataFrame(grid_metrics)
    if len(df) < 3 or "sharpe" not in df:
        return {"available": False, "reason": "fewer than 3 parameter combinations"}
    s = df["sharpe"].astype(float).fillna(0.0)
    best_i = int(np.argmax(s.to_numpy()))
    # neighbours: combos whose every parameter is within one grid step of the chosen point
    steps = {}
    for p in param_names:
        vals = sorted(df[p].unique())
        steps[p] = vals
    def is_neighbour(row: pd.Series, centre: dict[str, float]) -> bool:
        for p in param_names:
            vals = steps[p]
            if centre[p] not in vals:
                return False
            i, j = vals.index(centre[p]), vals.index(row[p])
            if abs(i - j) > 1:
                return False
        return True
    out: dict[str, object] = {
        "available": True,
        "n_combinations": int(len(df)),
        "fraction_positive_sharpe": float((s > 0).mean()),
        "best_sharpe": float(s.max()),
        "median_sharpe": float(s.median()),
        "worst_sharpe": float(s.min()),
        "best_params": {p: float(df[p].to_numpy(dtype=float)[best_i]) for p in param_names},
    }
    centre = {p: float(chosen[p]) for p in param_names}
    mask = df.apply(lambda r: is_neighbour(r, centre), axis=1)
    chosen_rows = df[(df[param_names] == pd.Series(centre)).all(axis=1)]
    if len(chosen_rows) and mask.sum() > 1:
        cs = float(chosen_rows["sharpe"].iloc[0])
        nb = df.loc[mask & ~(df[param_names] == pd.Series(centre)).all(axis=1), "sharpe"].astype(float)
        out["chosen_sharpe"] = cs
        out["neighbour_mean_sharpe"] = float(nb.mean())
        out["neighbour_min_sharpe"] = float(nb.min())
        out["neighbour_retention"] = float(nb.mean() / cs) if cs > 0 else None
        out["chosen_rank_percentile"] = float((s < cs).mean())
    return out


def heatmap_cells(rows: Sequence[Mapping[str, Any]], varying: list[str], value: str = "sharpe") -> dict[str, object] | None:
    """Heatmap over the first two varying parameters.

    With more than two varying parameters each cell is the median over the other parameters,
    and the result says so; a cell never silently shows one arbitrary combination.
    """
    if not varying:
        return None
    x, y = varying[0], (varying[1] if len(varying) > 1 else None)
    df = pd.DataFrame(rows)
    keys = [x] + ([y] if y else [])
    g = df.groupby(keys, dropna=False)[value].agg(["median", "count"]).reset_index()
    cells = [{"x": float(r[x]), "y": float(r[y]) if y else None, "sharpe": None if pd.isna(r["median"]) else float(r["median"]), "n": int(r["count"])} for _, r in g.iterrows()]
    out: dict[str, object] = {"x": x, "y": y, "cells": cells}
    if len(varying) > 2:
        out["aggregation"] = f"Each cell is the median over {', '.join(varying[2:])}."
    return out
