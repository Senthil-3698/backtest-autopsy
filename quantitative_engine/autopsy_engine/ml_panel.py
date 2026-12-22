"""Cross-sectional ML-signal panels (TECHNICAL_METHODOLOGY.md, section 13.2).

Input: one row per (date, symbol) with a realised label, optionally the model's prediction, the
label's end time, a train/test marker and features. Skill is the Spearman correlation between
prediction and label across symbols on each date (the information coefficient, IC); the time
series of daily ICs is then tested with Newey-West standard errors, because overlapping labels
make consecutive ICs dependent. Nothing here retrains the user's model.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from autopsy_engine.ml import MIN_ROWS_SKILL, cross_sectional_ic, label_spans
from autopsy_engine.robustness import politis_white_block_length, stationary_bootstrap_indices

MIN_DATES = 30  # dates with a valid cross-sectional IC needed for a skill estimate
N_QUANTILES = 5
MIN_ASSETS_QUANTILES = 10  # assets on a date needed to form quintiles
MAX_PROBE_ROWS = 20_000  # k-NN leakage probe cost is quadratic in rows; larger panels sample whole symbols


# ------------------------------------------------------------------ date grid and overlap


def date_codes(df: pd.DataFrame) -> tuple[pd.DatetimeIndex, np.ndarray]:
    """Sorted unique dates and an integer date code for every row (rows must be sorted by date)."""
    idx = pd.DatetimeIndex(df.index)
    dates = pd.DatetimeIndex(idx.unique()).sort_values()
    return dates, np.searchsorted(dates.to_numpy(), idx.to_numpy())


def date_spans(df: pd.DataFrame, dates: pd.DatetimeIndex, codes: np.ndarray, horizon: int) -> np.ndarray:
    """Label span of each date in dates (counting its own date). A date's span is the latest label
    end among its rows; dates without any label end use ``horizon``."""
    if "label_end" in df and bool(df["label_end"].notna().any()):
        ends = df["label_end"].set_axis(codes)
        per_date = ends.groupby(level=0).max().reindex(range(len(dates)))
        return label_spans(dates, per_date, horizon)
    return label_spans(dates, None, horizon)


# ------------------------------------------------------------------ inference on the IC series


def newey_west_mean(x: np.ndarray, lag: int) -> dict[str, float | None]:
    """t-test of mean(x) = 0 with a Newey-West (Bartlett kernel) long-run variance.

    S = γ0 + 2 Σ_{L=1..lag} (1 − L/(lag+1)) γL, with autocovariances γL = (1/n) Σ e_t e_{t−L} and
    e = x − mean(x); SE = √(S/n); two-sided p from Student-t with n − 1 d.o.f. lag = 0 gives the
    i.i.d. standard error with a 1/n variance."""
    n = x.size
    if n < 3:
        return {"mean": float(x.mean()) if n else None, "se": None, "t_stat": None, "p_value": None, "lag": lag}
    e = x - x.mean()
    s = float(e @ e) / n
    lag = int(max(0, min(lag, n - 1)))
    for L in range(1, lag + 1):
        s += 2.0 * (1.0 - L / (lag + 1)) * float(e[L:] @ e[:-L]) / n
    se = math.sqrt(max(s, 0.0) / n)
    if se == 0:
        return {"mean": float(x.mean()), "se": 0.0, "t_stat": None, "p_value": None, "lag": lag}
    t = float(x.mean()) / se
    return {"mean": float(x.mean()), "se": se, "t_stat": t, "p_value": float(2 * stats.t.sf(abs(t), n - 1)), "lag": lag}


def _bootstrap_mean(x: np.ndarray, min_block: float, n_boot: int, seed: int, level: float = 0.95) -> dict[str, Any]:
    n = x.size
    b = max(float(min_block), politis_white_block_length(x))
    rng = np.random.default_rng(seed)
    vals = np.array([x[stationary_bootstrap_indices(n, b, rng)].mean() for _ in range(n_boot)])
    lo, hi = np.quantile(vals, [(1 - level) / 2, 1 - (1 - level) / 2])
    return {"available": True, "lower": float(lo), "upper": float(hi), "mean_block_length": b, "n_boot": int(n_boot),
            "share_at_or_below_zero": float((vals <= 0).mean())}


# ------------------------------------------------------------------ skill


def _test_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    if "split" in df and int(df.loc[df["split"] == "test"].index.nunique()) >= MIN_DATES:
        return df[df["split"] == "test"], "test rows only"
    return df, "all rows (no train/test split supplied, or fewer than 30 test dates; may include training rows)"


def _ic_series(d: pd.DataFrame, dates: pd.DatetimeIndex, codes: np.ndarray) -> pd.DataFrame:
    cs = cross_sectional_ic(d["prediction"].to_numpy(float), d["label"].to_numpy(float), codes)
    cs.index = dates[cs.index.to_numpy(dtype=np.int64)]
    return cs


def quantile_spread(d: pd.DataFrame, codes: np.ndarray, lag: int) -> dict[str, Any]:
    """Per date (with at least 10 assets): sort by prediction into quintiles by rank, then mean
    label of the top quintile minus the bottom quintile. Label units (for example a forward return
    over the label horizon); gross of costs, equal-weighted, not a tradable portfolio."""
    x = pd.DataFrame({"c": codes, "p": d["prediction"].to_numpy(float), "y": d["label"].to_numpy(float)}).dropna()
    size = x.groupby("c")["p"].transform("size")
    x = x[size >= MIN_ASSETS_QUANTILES]
    if x.empty:
        return {"available": False, "reason": f"No date has at least {MIN_ASSETS_QUANTILES} assets with a prediction and a label."}
    pct = x.groupby("c")["p"].rank(method="first", pct=True)
    x = x.assign(q=np.minimum(np.ceil(pct * N_QUANTILES), N_QUANTILES).astype(int))
    means = x.groupby(["c", "q"])["y"].mean().unstack("q")
    spread = (means[N_QUANTILES] - means[1]).dropna().to_numpy(float)
    if spread.size < MIN_DATES:
        return {"available": False, "reason": f"Fewer than {MIN_DATES} dates with at least {MIN_ASSETS_QUANTILES} assets."}
    nw = newey_west_mean(spread, lag)
    return {"available": True, "n_quantiles": N_QUANTILES, "n_dates": int(spread.size), "mean_spread": float(spread.mean()),
            "t_stat": nw["t_stat"], "p_value": nw["p_value"], "hit_rate": float((spread > 0).mean()),
            "mean_label_by_quantile": [float(v) for v in means.mean(axis=0).to_numpy()],
            "note": "Top-minus-bottom quintile of mean label, equal-weighted, gross of costs; in label units, not annualised."}


def panel_skill(df: pd.DataFrame, avg_uniqueness: float, max_span: int, n_boot: int, seed: int) -> dict[str, Any]:
    """Mean cross-sectional rank IC with Newey-West inference (lag = longest label span − 1)."""
    if "prediction" not in df:
        return {"available": False, "reason": "No prediction column supplied, so the model's own skill cannot be measured."}
    d, scope = _test_rows(df)
    d = d.dropna(subset=["prediction", "label"])
    dates, codes = date_codes(d)
    ic = _ic_series(d, dates, codes)
    if len(ic) < MIN_DATES:
        return {"available": False, "reason": f"Fewer than {MIN_DATES} dates with at least 5 assets carrying both a prediction and a label."}
    x = ic["ic"].to_numpy(float)
    lag = max(int(max_span) - 1, 0)
    nw = newey_west_mean(x, lag)
    naive = newey_west_mean(x, 0)
    sd = float(x.std(ddof=1))
    out: dict[str, Any] = {
        "available": True, "panel": True, "unit": "dates", "scope": scope, "out_of_sample": scope == "test rows only",
        "n": int(len(ic)), "n_rows": int(len(d)), "mean_assets_per_date": float(ic["n"].mean()),
        "effective_n": float(len(ic) * avg_uniqueness), "rank_ic": float(x.mean()), "ic_std": sd,
        "icir": float(x.mean() / sd) if sd > 0 else None, "positive_ic_share": float((x > 0).mean()),
        "t_stat": nw["t_stat"], "p_value": nw["p_value"], "newey_west_lag": lag,
        "naive": {"t_stat": naive["t_stat"], "p_value": naive["p_value"]},
        "bootstrap": _bootstrap_mean(x, max_span, n_boot, seed),
        "quantile_spread": quantile_spread(d, codes, lag),
    }
    when = pd.DatetimeIndex(ic.index)
    years = when.year
    out["by_year"] = [{"year": int(yr), "n": int(len(g)), "rank_ic": float(g["ic"].mean())} for yr, g in ic.groupby(years) if len(g) >= 10]
    out["ic_series"] = [{"t": t.isoformat(), "v": float(v)} for t, v in zip(when, ic["ic"].to_numpy(float))]
    return out


def panel_split_decay(df: pd.DataFrame) -> dict[str, Any]:
    """Mean cross-sectional IC on training dates vs test dates."""
    if "prediction" not in df or "split" not in df:
        return {"available": False, "reason": "Needs both a prediction column and a train/test split column."}
    d = df.dropna(subset=["prediction", "label", "split"])
    ics: dict[str, pd.DataFrame] = {}
    for part in ("train", "test"):
        p = d[d["split"] == part]
        dates, codes = date_codes(p)
        ics[part] = _ic_series(p, dates, codes) if len(p) else pd.DataFrame({"ic": [], "n": []})
    if any(len(v) < MIN_DATES for v in ics.values()):
        return {"available": False, "reason": f"Each of the train and test parts needs at least {MIN_DATES} dates with 5 or more assets."}
    tr, te = float(ics["train"]["ic"].mean()), float(ics["test"]["ic"].mean())
    train_dates = pd.DatetimeIndex(d[d["split"] == "train"].index)
    test_dates = pd.DatetimeIndex(d[d["split"] == "test"].index)
    return {"available": True, "panel": True, "unit": "dates", "train_ic": tr, "test_ic": te, "n_train": int(len(ics["train"])), "n_test": int(len(ics["test"])),
            "test_after_train": bool(test_dates.min() > train_dates.max()), "retention": te / tr if tr > 0 else None}


def panel_feature_screen(X: np.ndarray, y: np.ndarray, codes: np.ndarray, names: list[str]) -> list[dict[str, Any]]:
    """Mean per-date rank correlation of each feature with the label."""
    out = []
    for j, name in enumerate(names):
        cs = cross_sectional_ic(X[:, j], y, codes)
        out.append({"feature": name, "rank_corr_with_label": float(cs["ic"].mean()) if len(cs) else None})
    return sorted(out, key=lambda d: -abs(d["rank_corr_with_label"] or 0.0))


def probe_sample(symbols: np.ndarray, seed: int, max_rows: int = MAX_PROBE_ROWS) -> tuple[np.ndarray, int]:
    """Row mask keeping whole symbols (in a seeded random order) up to ``max_rows`` rows, so each
    kept symbol's full history, and therefore its label overlap, is preserved."""
    n = symbols.size
    if n <= max_rows:
        return np.ones(n, dtype=bool), int(pd.unique(symbols).size)
    counts = pd.Series(symbols).value_counts()
    order = np.random.default_rng(seed).permutation(counts.index.to_numpy())
    kept = order[np.cumsum(counts.loc[order].to_numpy()) <= max_rows]
    if kept.size == 0:
        kept = order[:1]
    return np.isin(symbols, kept), int(kept.size)


__all__ = ["MIN_DATES", "MIN_ROWS_SKILL", "date_codes", "date_spans", "newey_west_mean", "panel_feature_screen", "panel_skill", "panel_split_decay", "probe_sample", "quantile_spread"]
