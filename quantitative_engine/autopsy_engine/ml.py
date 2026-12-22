"""ML-signal audit analytics (TECHNICAL_METHODOLOGY.md, section 13).

Input: one row per date with a realised label (for example a forward return), optionally the
model's prediction made at that date, the label's end time, a train/test marker, and the
feature values available at that date. Nothing here retrains the user's model. Leakage is
probed with a transparent k-nearest-neighbour baseline fitted on the supplied features.

All randomness takes an explicit seed.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from autopsy_engine import overfitting
from autopsy_engine.robustness import politis_white_block_length, stationary_bootstrap_indices

MIN_ROWS_SKILL = 30
MIN_ROWS_CV = 100
KNN_K = 20  # neighbours in the leakage-probe baseline
KNN_BLOCK_ELEMENTS = 1_000_000  # distance-matrix elements per query block
MIRROR_RHO = 0.8  # |same-row rank correlation| at which a feature is treated as mirroring the label


# ------------------------------------------------------------------ label overlap


def label_spans(index: pd.DatetimeIndex, label_end: pd.Series | None, horizon: int) -> np.ndarray:
    """Number of rows each label covers, counting its own row. ``label_end`` (a timestamp per row)
    takes precedence; rows without one use ``horizon``. Spans never run past the last row."""
    n = len(index)
    spans = np.full(n, max(int(horizon), 1), dtype=np.int64)
    if label_end is not None:
        ends = pd.to_datetime(pd.Series(label_end.to_numpy()), errors="coerce")
        ok = ends.notna().to_numpy()
        pos = np.searchsorted(index.to_numpy(), ends[ok].to_numpy(), side="right")
        spans[ok] = np.maximum(pos - np.arange(n)[ok], 1)
    return np.minimum(spans, n - np.arange(n))


def average_uniqueness(spans: np.ndarray) -> dict[str, Any]:
    """López de Prado (2018, ch. 4): concurrency c_t = labels covering row t; a label's uniqueness
    is the mean of 1 / c_t over its span. Effective sample size = sum of uniqueness."""
    n = spans.size
    cover = np.zeros(n + 1)
    starts = np.arange(n)
    np.add.at(cover, starts, 1.0)
    np.add.at(cover, np.minimum(starts + spans, n), -1.0)
    conc = np.cumsum(cover)[:n]
    inv = np.concatenate(([0.0], np.cumsum(1.0 / np.maximum(conc, 1.0))))
    uniq = (inv[np.minimum(starts + spans, n)] - inv[starts]) / spans
    return {"mean_span": float(spans.mean()), "max_span": int(spans.max()), "mean_concurrency": float(conc.mean()),
            "average_uniqueness": float(uniq.mean()), "effective_n": float(uniq.sum())}


# ------------------------------------------------------------------ predictive skill


def spearman(a: np.ndarray, b: np.ndarray) -> float | None:
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3:
        return None
    ra, rb = pd.Series(a[ok]).rank().to_numpy(), pd.Series(b[ok]).rank().to_numpy()
    if ra.std() == 0 or rb.std() == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def ic_significance(rho: float, n_eff: float) -> dict[str, float | None]:
    """t-test of a rank correlation using the overlap-adjusted effective sample size."""
    if n_eff <= 3 or abs(rho) >= 1:
        return {"t_stat": None, "p_value": None}
    t = rho * math.sqrt((n_eff - 2) / (1 - rho * rho))
    return {"t_stat": float(t), "p_value": float(2 * stats.t.sf(abs(t), n_eff - 2))}


def ic_bootstrap(pred: np.ndarray, label: np.ndarray, min_block: float, n_boot: int, seed: int, level: float = 0.95) -> dict[str, Any]:
    """Paired stationary-bootstrap interval for the rank IC. Mean block length is at least the
    label span, so overlapping labels stay together."""
    n = pred.size
    b = max(float(min_block), politis_white_block_length(pred * label))
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        i = stationary_bootstrap_indices(n, b, rng)
        v = spearman(pred[i], label[i])
        if v is not None:
            vals.append(v)
    if len(vals) < n_boot * 0.5:
        return {"available": False, "reason": "rank IC undefined in most resamples"}
    a = np.array(vals)
    lo, hi = np.quantile(a, [(1 - level) / 2, 1 - (1 - level) / 2])
    return {"available": True, "lower": float(lo), "upper": float(hi), "mean_block_length": b, "n_boot": len(vals),
            "share_at_or_below_zero": float((a <= 0).mean())}


def prediction_skill(df: pd.DataFrame, n_eff: float, max_span: int, n_boot: int, seed: int) -> dict[str, Any]:
    """Skill on held-out rows when a train/test split is supplied (at least 30 test rows),
    otherwise on all rows, which may include rows the model was trained on (``scope`` says which)."""
    if "prediction" not in df:
        return {"available": False, "reason": "No prediction column supplied, so the model's own skill cannot be measured."}
    scale = n_eff / max(len(df), 1)  # average uniqueness over the whole series
    scope = "all rows (no train/test split supplied; may include training rows)"
    if "split" in df and int((df["split"] == "test").sum()) >= MIN_ROWS_SKILL:
        df = df[df["split"] == "test"]
        scope = "test rows only"
    d = df[["prediction", "label"]].dropna()
    if len(d) < MIN_ROWS_SKILL:
        return {"available": False, "reason": f"Fewer than {MIN_ROWS_SKILL} rows with both a prediction and a label."}
    p, y = d["prediction"].to_numpy(float), d["label"].to_numpy(float)
    rho = spearman(p, y)
    if rho is None:
        return {"available": False, "reason": "The prediction or the label is constant."}
    nz = (p != 0) & (y != 0)
    out: dict[str, Any] = {
        "available": True, "scope": scope, "out_of_sample": scope == "test rows only", "n": int(len(d)), "effective_n": float(len(d) * scale),
        "rank_ic": rho, "pearson_ic": float(np.corrcoef(p, y)[0, 1]) if p.std() > 0 and y.std() > 0 else None,
        "hit_rate": float((np.sign(p[nz]) == np.sign(y[nz])).mean()) if nz.any() else None,
        "naive": ic_significance(rho, float(len(d))),
    }
    out |= ic_significance(rho, out["effective_n"])
    out["bootstrap"] = ic_bootstrap(p, y, max_span, n_boot, seed)
    years = pd.DatetimeIndex(d.index).year
    out["by_year"] = [{"year": int(yr), "n": int(len(g)), "rank_ic": spearman(g["prediction"].to_numpy(float), g["label"].to_numpy(float))}
                      for yr, g in d.groupby(years) if len(g) >= 10]
    return out


def split_decay(df: pd.DataFrame) -> dict[str, Any]:
    if "prediction" not in df or "split" not in df:
        return {"available": False, "reason": "Needs both a prediction column and a train/test split column."}
    d = df[["prediction", "label", "split"]].dropna()
    parts = {s: d[d["split"] == s] for s in ("train", "test")}
    if any(len(v) < MIN_ROWS_SKILL for v in parts.values()):
        return {"available": False, "reason": f"Each of the train and test parts needs at least {MIN_ROWS_SKILL} rows."}
    ic = {s: spearman(v["prediction"].to_numpy(float), v["label"].to_numpy(float)) for s, v in parts.items()}
    first_test = parts["test"].index.min()
    out: dict[str, Any] = {"available": True, "train_ic": ic["train"], "test_ic": ic["test"],
                           "n_train": int(len(parts["train"])), "n_test": int(len(parts["test"])),
                           "test_after_train": bool(first_test > parts["train"].index.max())}
    tr, te = ic["train"], ic["test"]
    out["retention"] = (te / tr) if tr is not None and te is not None and tr > 0 else None
    return out


# ------------------------------------------------------------------ leakage probes


def _knn_fit_predict(X: np.ndarray, y: np.ndarray, train: np.ndarray, test: np.ndarray, k: int = KNN_K) -> np.ndarray:
    """k-nearest-neighbour regression on features standardised with training statistics only.
    A local, flexible learner: the kind of model most exposed to leakage between neighbouring rows."""
    xt = X[train]
    mu, sd = xt.mean(axis=0), xt.std(axis=0)
    keep = sd > 0
    if not keep.any():
        return np.full(test.size, float(y[train].mean()))
    zt = (xt[:, keep] - mu[keep]) / sd[keep]
    zq = (X[test][:, keep] - mu[keep]) / sd[keep]
    kk = min(k, train.size)
    out = np.empty(test.size)
    sq_t = (zt * zt).sum(axis=1)
    yt = y[train]
    # Query rows per block so each distance block holds about KNN_BLOCK_ELEMENTS floats (8 MB):
    # memory stays flat as the training set grows, which matters on 512 MB hosts.
    step = max(16, min(512, KNN_BLOCK_ELEMENTS // max(1, train.size)))
    for s0 in range(0, test.size, step):
        q = zq[s0:s0 + step]
        d2 = (q * q).sum(axis=1)[:, None] + sq_t[None, :] - 2.0 * q @ zt.T
        nn = np.argpartition(d2, kk - 1, axis=1)[:, :kk]
        out[s0:s0 + step] = yt[nn].mean(axis=1)
    return out


MIN_ASSETS_PER_DATE = 5  # dates with fewer valid (prediction, label) pairs get no cross-sectional IC


def cross_sectional_ic(a: np.ndarray, b: np.ndarray, codes: np.ndarray) -> pd.DataFrame:
    """Spearman correlation of ``a`` and ``b`` within each date code (average ranks for ties).
    Returns one row per date code with at least MIN_ASSETS_PER_DATE finite pairs and non-constant
    ranks: columns ``ic`` and ``n``, indexed by code."""
    ok = np.isfinite(a) & np.isfinite(b)
    d = pd.DataFrame({"c": codes[ok], "a": a[ok], "b": b[ok]})
    if d.empty:
        return pd.DataFrame({"ic": [], "n": []})
    g = d.groupby("c", sort=True)
    ra = g["a"].rank()
    rb = g["b"].rank()
    xa = ra - ra.groupby(d["c"]).transform("mean")
    xb = rb - rb.groupby(d["c"]).transform("mean")
    num = (xa * xb).groupby(d["c"]).sum()
    den = np.sqrt((xa * xa).groupby(d["c"]).sum() * (xb * xb).groupby(d["c"]).sum())
    n = g.size()
    out = pd.DataFrame({"ic": num / den.where(den > 0), "n": n})
    return out[(out["n"] >= MIN_ASSETS_PER_DATE) & out["ic"].notna()]


def _score(pred: np.ndarray, y: np.ndarray, codes: np.ndarray | None) -> float | None:
    """Pooled rank IC for a single series; mean per-date rank IC for a panel."""
    if codes is None:
        return spearman(pred, y)
    cs = cross_sectional_ic(pred, y, codes)
    return float(cs["ic"].mean()) if len(cs) else None


def _oof_ic(X: np.ndarray, y: np.ndarray, splits: list[tuple[np.ndarray, np.ndarray]], codes: np.ndarray | None = None) -> dict[str, Any]:
    oof = np.full(y.size, np.nan)
    fold_ic = []
    for train, test in splits:
        if train.size < KNN_K + 10:
            continue
        pr = _knn_fit_predict(X, y, train, test)
        oof[test] = pr
        fold_ic.append(_score(pr, y[test], None if codes is None else codes[test]))
    ics = [v for v in fold_ic if v is not None]
    return {"rank_ic": _score(oof, y, codes), "fold_rank_ic": ics, "folds": len(ics)}


def _rows_for(date_split: tuple[np.ndarray, np.ndarray], codes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    train_d, test_d = date_split
    return np.flatnonzero(np.isin(codes, train_d)), np.flatnonzero(np.isin(codes, test_d))


CPCV_GROUPS = 6
CPCV_TEST_GROUPS = 2  # C(6, 2) = 15 splits -> 15 * 2 / 6 = 5 complete backtest paths


def cpcv_paths(X: np.ndarray, y: np.ndarray, units: int, codes: np.ndarray | None, max_span: int, embargo: int) -> dict[str, Any]:
    """Combinatorial purged cross-validation of the k-NN baseline (López de Prado 2018, ch. 12).

    The ``units`` (rows, or dates for a panel) are cut into N = 6 contiguous groups; every choice of
    2 test groups is one split (15 splits), purged and embargoed around each test group. Each group
    is tested in 5 splits; its j-th test goes to path j, so the out-of-fold predictions assemble into
    φ = 2 · 15 / 6 = 5 complete backtest paths, each covering every row exactly once. Each path is
    scored like the probe (pooled rank IC, or mean per-date rank IC for a panel)."""
    from math import comb

    n_g, k_g = CPCV_GROUPS, CPCV_TEST_GROUPS
    if units < 2 * n_g:
        return {"available": False, "reason": f"Fewer than {2 * n_g} {'dates' if codes is not None else 'rows'} for {n_g} CPCV groups."}
    n_paths = k_g * comb(n_g, k_g) // n_g
    unit_group = np.empty(units, dtype=np.int64)
    for g, part in enumerate(np.array_split(np.arange(units), n_g)):
        unit_group[part] = g
    row_unit = np.arange(y.size) if codes is None else codes
    row_group = unit_group[row_unit]
    preds = np.full((n_paths, y.size), np.nan)
    seen = [0] * n_g
    n_splits = 0
    for train_u, _, combo in overfitting.cpcv_splits(units, n_g, k_g, label_span=max_span, embargo=embargo):
        train = np.flatnonzero(np.isin(row_unit, train_u)) if codes is not None else train_u
        if train.size < KNN_K + 10:
            return {"available": False, "reason": "Too few training rows left after purging for a CPCV split."}
        test = np.flatnonzero(np.isin(row_group, combo))
        pr = _knn_fit_predict(X, y, train, test)
        for g in combo:
            sel = row_group[test] == g
            preds[seen[g], test[sel]] = pr[sel]
            seen[g] += 1
        n_splits += 1
    coverage = float(np.isfinite(preds).mean(axis=1).min())  # 1.0: every path predicts every row once
    ics = [_score(preds[p], y, codes) for p in range(n_paths)]
    vals = np.array([v for v in ics if v is not None], dtype=float)
    if vals.size == 0:
        return {"available": False, "reason": "Rank IC undefined on every CPCV path."}
    return {"available": True, "n_groups": n_g, "n_test_groups": k_g, "n_splits": n_splits, "n_paths": n_paths, "path_coverage": coverage,
            "path_rank_ic": [None if v is None else float(v) for v in ics], "mean": float(vals.mean()), "min": float(vals.min()), "max": float(vals.max()),
            "share_at_or_below_zero": float((vals <= 0).mean())}


def cv_leakage_probe(X: np.ndarray, y: np.ndarray, max_span: int, k: int, seed: int, codes: np.ndarray | None = None) -> dict[str, Any]:
    """Out-of-fold rank IC of the same k-NN baseline under three validation schemes. The gap
    between shuffled and purged k-fold measures how much random-split validation would overstate
    skill on this dataset.

    ``codes`` (one integer date code per row, rows sorted by date) switches to a cross-sectional
    panel: contiguous and purged folds are blocks of dates, the label is demeaned within each date
    and the score is the mean per-date rank IC. Shuffled folds still split individual rows, which
    is what a random k-fold on a panel does."""
    n = y.size
    if X.shape[1] == 0:
        return {"available": False, "reason": "No feature columns supplied."}
    if n < MIN_ROWS_CV:
        return {"available": False, "reason": f"Fewer than {MIN_ROWS_CV} complete rows with features."}
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n)
    shuffled = [(np.setdiff1d(perm, f), np.sort(f)) for f in np.array_split(perm, k)]
    if codes is None:
        units, target = n, y
        contiguous = list(overfitting.purged_kfold_splits(n, k, label_span=1, embargo=0))
        embargo = max(int(max_span), int(math.ceil(0.01 * n)))
        purged = list(overfitting.purged_kfold_splits(n, k, label_span=max_span, embargo=embargo))
    else:
        units = int(codes.max()) + 1
        if units < 2 * k:
            return {"available": False, "reason": f"Fewer than {2 * k} dates with complete features for {k} date-blocked folds."}
        target = y - pd.Series(y).groupby(codes).transform("mean").to_numpy()
        embargo = max(int(max_span), int(math.ceil(0.01 * units)))
        contiguous = [_rows_for(sp, codes) for sp in overfitting.purged_kfold_splits(units, k, label_span=1, embargo=0)]
        purged = [_rows_for(sp, codes) for sp in overfitting.purged_kfold_splits(units, k, label_span=max_span, embargo=embargo)]
    res = {"shuffled": _oof_ic(X, target, shuffled, codes), "contiguous": _oof_ic(X, target, contiguous, codes), "purged": _oof_ic(X, target, purged, codes)}
    a, c = res["shuffled"]["rank_ic"], res["purged"]["rank_ic"]
    cp = cpcv_paths(X, target, units, codes, max_span, embargo)
    if cp.get("available") and a is not None:
        cp["shuffled_above_every_path"] = bool(a > cp["max"])
        cp["shuffled_minus_best_path"] = float(a - cp["max"])
    out: dict[str, Any] = {"available": True, "k": k, "label_span": int(max_span), "embargo": embargo, "baseline": f"{KNN_K}-nearest-neighbour regression on standardised features",
                           "n_features": int(X.shape[1]), "n": int(n), "schemes": res, "unit": "rows" if codes is None else "dates",
                           "inflation": (a - c) if a is not None and c is not None else None, "cpcv": cp}
    if codes is not None:
        out["n_dates"] = units
        out["score"] = "mean per-date rank IC of out-of-fold predictions; label demeaned within each date"
    return out


def feature_screen(X: np.ndarray, y: np.ndarray, names: list[str]) -> list[dict[str, Any]]:
    """Same-row rank correlation of each feature with the label. A feature that almost equals the
    label usually contains information from the label's own window."""
    out = []
    for j, name in enumerate(names):
        r = spearman(X[:, j], y)
        out.append({"feature": name, "rank_corr_with_label": r})
    return sorted(out, key=lambda d: -abs(d["rank_corr_with_label"] or 0.0))
