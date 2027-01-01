"""Overfitting statistics: PSR, DSR, MinTRL, PBO (CSCV), purged k-fold and CPCV splits.

References
- Bailey & López de Prado (2012), "The Sharpe Ratio Efficient Frontier", J. of Risk.
- Bailey & López de Prado (2014), "The Deflated Sharpe Ratio", J. of Portfolio Management.
- Bailey, Borwein, López de Prado & Zhu (2017), "The Probability of Backtest Overfitting",
  J. of Computational Finance.
- López de Prado (2018), "Advances in Financial Machine Learning", ch. 7 and 12.

All Sharpe ratios here are PER PERIOD (not annualised), as the formulas require.
"""

from __future__ import annotations

import itertools
import math
from typing import Any, Iterator

import numpy as np
from scipy import stats

EULER_GAMMA = 0.5772156649015329


def _moments(returns: np.ndarray) -> tuple[float, float, float, int]:
    r = np.asarray(returns, dtype=float)
    n = r.size
    sd = r.std(ddof=1)
    sr = r.mean() / sd
    g3 = float(stats.skew(r, bias=False))
    g4 = float(stats.kurtosis(r, fisher=False, bias=False))  # raw kurtosis (normal = 3)
    return float(sr), g3, g4, n


def psr_from_stats(sr: float, sr_benchmark: float, n: int, skew: float, kurt_raw: float) -> float | None:
    if n < 2:
        return None
    var_term = 1.0 - skew * sr + (kurt_raw - 1.0) / 4.0 * sr**2
    if var_term <= 0:
        return None
    z = (sr - sr_benchmark) * math.sqrt(n - 1) / math.sqrt(var_term)
    return float(stats.norm.cdf(z))


def probabilistic_sharpe_ratio(returns: np.ndarray, sr_benchmark: float = 0.0) -> float | None:
    r = np.asarray(returns, dtype=float)
    if r.size < 4 or r.std(ddof=1) <= 1e-15:
        return None
    sr, g3, g4, n = _moments(r)
    return psr_from_stats(sr, sr_benchmark, n, g3, g4)


def expected_max_sharpe(n_trials: int, var_trial_sr: float) -> float:
    """E[max SR] under the null of zero true Sharpe across N trials (per-period units)."""
    if n_trials <= 1:
        return 0.0
    n = float(n_trials)
    return math.sqrt(var_trial_sr) * (
        (1 - EULER_GAMMA) * stats.norm.ppf(1 - 1.0 / n) + EULER_GAMMA * stats.norm.ppf(1 - 1.0 / (n * math.e))
    )


def deflated_sharpe_ratio(returns: np.ndarray, n_trials: int, var_trial_sr: float) -> dict[str, float | int | None]:
    r = np.asarray(returns, dtype=float)
    if r.size < 4 or r.std(ddof=1) <= 1e-15:
        return {"dsr": None, "sr0": None}
    sr, g3, g4, n = _moments(r)
    sr0 = expected_max_sharpe(n_trials, var_trial_sr)
    return {"dsr": psr_from_stats(sr, sr0, n, g3, g4), "sr0_per_period": sr0, "sr_per_period": sr, "n_trials": n_trials, "var_trial_sr": var_trial_sr, "observations": n}


def min_track_record_length(returns: np.ndarray, sr_benchmark: float = 0.0, confidence: float = 0.95) -> float | None:
    """Observations needed for PSR(sr_benchmark) >= confidence, given the sample's moments."""
    r = np.asarray(returns, dtype=float)
    if r.size < 4 or r.std(ddof=1) <= 1e-15:
        return None
    sr, g3, g4, _ = _moments(r)
    if sr <= sr_benchmark:
        return None
    var_term = 1.0 - g3 * sr + (g4 - 1.0) / 4.0 * sr**2
    if var_term <= 0:
        return None
    return float(1.0 + var_term * (stats.norm.ppf(confidence) / (sr - sr_benchmark)) ** 2)


MINTRL_INFORMATIVE_MULTIPLE = 10.0


def min_track_record_context(min_trl: float | None, n_obs: int) -> dict[str, Any]:
    """How to read a MinTRL. It assumes the observed Sharpe is the true one, so near a zero Sharpe it
    explodes: a figure many times the record says "no measurable edge", not how long to wait."""
    if min_trl is None:
        return {"informative": None, "note": None}
    if min_trl > MINTRL_INFORMATIVE_MULTIPLE * n_obs:
        return {"informative": False, "note": (f"Conditional estimate, not practically informative: it is more than {MINTRL_INFORMATIVE_MULTIPLE:.0f} times the {n_obs:,} observations "
                                               "available, because the measured Sharpe ratio is close to zero. Read it as no measurable edge, not as a waiting time.")}
    return {"informative": True, "note": "Conditional estimate: it assumes the measured Sharpe ratio, skew and kurtosis are the true ones."}



def _sharpe_cols(m: np.ndarray) -> np.ndarray:
    sd = m.std(axis=0, ddof=1)
    mu = m.mean(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(sd > 1e-15, mu / sd, 0.0)
    return out


def pbo_cscv(trial_returns: np.ndarray, n_blocks: int = 10, max_combinations: int = 5000, seed: int = 0) -> dict[str, object]:
    """Probability of Backtest Overfitting via Combinatorially Symmetric Cross-Validation.

    ``trial_returns``: T x N matrix, one column per strategy variant, aligned in time.
    For each split of the S blocks into two halves (IS/OOS), the best IS variant (by Sharpe) is
    located in the OOS ranking: omega = rank / (N + 1), lambda = log(omega / (1 - omega)).
    PBO = share of splits with lambda <= 0 (best IS variant at or below the OOS median).
    """
    m = np.asarray(trial_returns, dtype=float)
    t, n = m.shape
    if n < 2:
        raise ValueError("PBO requires at least two strategy variants")
    if n_blocks % 2 or n_blocks < 4:
        raise ValueError("n_blocks must be an even number >= 4")
    if t < 2 * n_blocks:
        raise ValueError("too few observations for the requested number of blocks")
    blocks = np.array_split(np.arange(t), n_blocks)
    combos = list(itertools.combinations(range(n_blocks), n_blocks // 2))
    sampled = False
    if len(combos) > max_combinations:
        rng = np.random.default_rng(seed)
        pick = rng.choice(len(combos), size=max_combinations, replace=False)
        combos = [combos[i] for i in sorted(pick)]
        sampled = True
    lambdas, is_best, oos_of_best, oos_median = [], [], [], []
    for combo in combos:
        is_idx = np.concatenate([blocks[i] for i in combo])
        oos_idx = np.concatenate([blocks[i] for i in range(n_blocks) if i not in combo])
        sr_is = _sharpe_cols(m[is_idx])
        sr_oos = _sharpe_cols(m[oos_idx])
        best = int(np.argmax(sr_is))
        rank = float(stats.rankdata(sr_oos)[best])  # 1 = worst, N = best (average ties)
        omega = rank / (n + 1.0)
        lambdas.append(math.log(omega / (1.0 - omega)))
        is_best.append(float(sr_is[best]))
        oos_of_best.append(float(sr_oos[best]))
        oos_median.append(float(np.median(sr_oos)))
    lam = np.array(lambdas)
    isb, oosb = np.array(is_best), np.array(oos_of_best)
    slope = intercept = r2 = None
    if np.std(isb) > 1e-15:
        lr = stats.linregress(isb, oosb)
        slope, intercept, r2 = float(lr.slope), float(lr.intercept), float(lr.rvalue**2)
    return {
        "pbo": float(np.mean(lam <= 0)),
        "n_variants": n,
        "n_observations": t,
        "n_blocks": n_blocks,
        "n_combinations": len(combos),
        "combinations_sampled": sampled,
        "lambda": lam.tolist(),
        "is_sharpe_of_selected": isb.tolist(),
        "oos_sharpe_of_selected": oosb.tolist(),
        "prob_oos_loss": float(np.mean(oosb < 0)),
        "degradation_slope": slope,
        "degradation_intercept": intercept,
        "degradation_r2": r2,
        "mean_oos_rank_percentile": float(np.mean(1 / (1 + np.exp(-lam)))),
    }


def purged_kfold_splits(n: int, k: int, label_span: int = 1, embargo: int = 0) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Contiguous k-fold with purging and embargo.

    Observation i's label spans [i, i + label_span - 1]. Training observations whose label
    window overlaps the test window are purged; the ``embargo`` observations immediately after
    the test window are also removed from training.
    """
    if k < 2 or n < k:
        raise ValueError("need 2 <= k <= n")
    folds = np.array_split(np.arange(n), k)
    span = max(int(label_span), 1)
    for test in folds:
        t0, t1 = int(test[0]), int(test[-1])
        idx = np.arange(n)
        label_end = idx + span - 1
        overlap = (label_end >= t0) & (idx <= t1 + span - 1)
        emb = (idx > t1) & (idx <= t1 + embargo)
        train = idx[~overlap & ~emb]
        yield train, test


def cpcv_splits(n: int, n_groups: int, n_test_groups: int, label_span: int = 1, embargo: int = 0) -> Iterator[tuple[np.ndarray, np.ndarray, tuple[int, ...]]]:
    """Combinatorial Purged Cross-Validation: every choice of ``n_test_groups`` of ``n_groups``.

    Yields (train_idx, test_idx, test_group_ids). Purging and embargo applied around each test group.
    """
    if not (1 <= n_test_groups < n_groups <= n):
        raise ValueError("need 1 <= n_test_groups < n_groups <= n")
    groups = np.array_split(np.arange(n), n_groups)
    span = max(int(label_span), 1)
    idx = np.arange(n)
    for combo in itertools.combinations(range(n_groups), n_test_groups):
        test = np.concatenate([groups[g] for g in combo])
        keep = np.ones(n, dtype=bool)
        keep[test] = False
        for g in combo:
            t0, t1 = int(groups[g][0]), int(groups[g][-1])
            overlap = (idx + span - 1 >= t0) & (idx <= t1 + span - 1)
            emb = (idx > t1) & (idx <= t1 + embargo)
            keep &= ~overlap & ~emb
        yield idx[keep], test, combo
