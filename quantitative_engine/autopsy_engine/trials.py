"""Trial (optimisation-grid) matrices from external backtesters.

PBO and DSR need the results of *every* variant that was tried, not only the winner. Users
export them from their own backtester as a CSV in one of two layouts:

* wide: one date column, then one column of periodic returns per variant
  (``date, fast=10|slow=50, fast=10|slow=100, ...``)
* long: three columns, date / variant identifier / return.

Validation follows the project rule that nothing is dropped silently: rows with an invalid
date or a duplicate date are excluded and counted; CSCV needs a complete matrix, so dates where
any variant is missing are excluded from the matrix and counted too, and variants that are
entirely empty or constant are listed.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from autopsy_engine import ingestion, overfitting
from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.validation import DataQualityReport, Issue, ValidationError, _num, _time

MAX_VARIANTS = 2000
MIN_OBSERVATIONS = 20
_DATE_NAMES = ("date", "timestamp", "datetime", "time", "period", "day", "month")
_VARIANT_NAMES = ("variant", "trial", "strategy", "params", "parameters", "config", "combo", "id", "name")
_RETURN_NAMES = ("return", "returns", "ret", "pnl_pct", "r")


@dataclass
class TrialMatrix:
    returns: pd.DataFrame  # complete T x N matrix of simple returns, DatetimeIndex
    report: DataQualityReport
    layout: str
    percent: bool
    excluded_variants: dict[str, str] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {
            "layout": self.layout,
            "n_variants": int(self.returns.shape[1]),
            "n_observations": int(self.returns.shape[0]),
            "start": str(self.returns.index.min()) if len(self.returns) else None,
            "end": str(self.returns.index.max()) if len(self.returns) else None,
            "percent_input": self.percent,
            "excluded_variants": self.excluded_variants,
            "variants": [str(c) for c in self.returns.columns[:50]],
            "variants_truncated": self.returns.shape[1] > 50,
        }


def _norm(c: str) -> str:
    return "".join(ch for ch in c.lower() if ch.isalnum())


def _find(columns: list[str], names: tuple[str, ...]) -> str | None:
    for c in columns:
        if _norm(c) in names:
            return c
    return None


def parse_trial_matrix(raw: bytes, percent: bool | None = None) -> TrialMatrix:
    text, enc = ingestion.decode(raw)
    if not text.strip():
        raise ValidationError("Trial file is empty.")
    delim = ingestion.sniff_delimiter(text)
    try:
        df = pd.read_csv(io.StringIO(text), sep=delim, dtype=str, keep_default_na=False, skipinitialspace=True)
    except (pd.errors.ParserError, ValueError) as exc:
        raise ValidationError(f"Could not parse trial CSV: {exc}") from exc
    df.columns = [str(c).strip() for c in df.columns]
    if len(set(df.columns)) != len(df.columns):
        raise ValidationError("Duplicate column names in the trial file header.")
    cols = list(df.columns)
    date_col = _find(cols, _DATE_NAMES) or cols[0]
    variant_col = _find([c for c in cols if c != date_col], _VARIANT_NAMES)
    layout = "wide"
    if len(cols) == 3 and variant_col is not None:
        layout = "long"
        ret_col = _find([c for c in cols if c not in (date_col, variant_col)], _RETURN_NAMES) or [c for c in cols if c not in (date_col, variant_col)][0]
        n_variants = df[variant_col].nunique()
        if n_variants > MAX_VARIANTS:
            raise ValidationError(f"Too many variants ({n_variants} > {MAX_VARIANTS}).")
        dup = df.duplicated([date_col, variant_col], keep="first")
        wide = df[~dup].pivot(index=date_col, columns=variant_col, values=ret_col).reset_index()
        rep_dups = int(dup.sum())
        df = wide.fillna("")
        cols = list(df.columns)
    else:
        rep_dups = 0
        if len(cols) - 1 > MAX_VARIANTS:
            raise ValidationError(f"Too many variants ({len(cols) - 1} > {MAX_VARIANTS}).")
    value_cols = [c for c in cols if c != date_col]
    if len(value_cols) < 2:
        raise ValidationError("A trial file needs a date column and at least two variant return columns.")

    rep = DataQualityReport("trials", len(df), 0, 0)
    if rep_dups:
        rep.issues.append(Issue(None, None, "duplicate_variant_date", f"{rep_dups} duplicate (date, variant) rows in long format; the first was kept", False))
        rep.issue_counts["duplicate_variant_date"] = rep_dups
    t = _time(df[date_col].reset_index(drop=True))
    raw_vals = df[value_cols].reset_index(drop=True).astype(str).apply(lambda s: s.str.strip())
    had_pct = raw_vals.apply(lambda s: s.str.endswith("%")).to_numpy().any()
    vals = raw_vals.apply(lambda s: _num(s.str.rstrip("%")))
    if percent is None:
        med = np.nanmedian(np.abs(vals.to_numpy(dtype=float))) if vals.notna().to_numpy().any() else 0.0
        percent = bool(had_pct or med > 0.5)
        if percent:
            rep.assumptions.append("Trial returns interpreted as percentages and divided by 100 (detected % sign or median |r| > 0.5).")
    if percent:
        vals = vals / 100.0

    def _flag(mask: pd.Series, code: str, message: str) -> None:
        rows = np.flatnonzero(mask.to_numpy())
        for i in rows[:50]:
            rep.issues.append(Issue(int(i) + 1, date_col, code, message, True))
        if len(rows):
            rep.issue_counts[code] = int(len(rows))

    bad = t.isna()
    _flag(bad, "invalid_timestamp", "date missing or invalid")
    dup = t.duplicated(keep="first") & t.notna()
    _flag(dup, "duplicate_timestamp", "duplicate date (later row excluded)")
    below = (vals < -1).any(axis=1) & ~bad & ~dup
    _flag(below, "below_total_loss", "a variant's simple return is below -100%")
    bad = bad | dup | below
    vals.index = t
    vals = vals[~bad.to_numpy()].sort_index()

    excluded: dict[str, str] = {}
    for c in list(vals.columns):
        col = vals[c].dropna()
        if len(col) == 0:
            excluded[str(c)] = "no numeric values"
        elif len(col) < 2 or col.std(ddof=1) <= 1e-15:
            excluded[str(c)] = "constant returns (Sharpe undefined)"
    vals = vals.drop(columns=[c for c in vals.columns if str(c) in excluded])
    incomplete = vals.isna().any(axis=1)
    if incomplete.any():
        rep.issues.append(Issue(None, None, "incomplete_row", f"{int(incomplete.sum())} dates where at least one variant has no return were excluded from the matrix (CSCV needs every variant on every date)", True))
        rep.issue_counts["incomplete_row"] = int(incomplete.sum())
    matrix = vals[~incomplete].astype(float)
    rep.rows_usable = int(len(matrix))
    rep.rows_excluded = int(rep.rows_received - len(matrix))
    rep.score = 100.0 * rep.rows_usable / max(rep.rows_received, 1)
    if matrix.shape[1] < 2:
        raise ValidationError("Fewer than two usable variants remain after validation.")
    if len(matrix) < MIN_OBSERVATIONS:
        raise ValidationError(f"Only {len(matrix)} complete dates remain; at least {MIN_OBSERVATIONS} are needed.")
    return TrialMatrix(matrix, rep, layout, percent, excluded)


def trial_sharpes(matrix: pd.DataFrame) -> np.ndarray:
    """Per-period (non-annualised) Sharpe of each variant, the units DSR's variance needs."""
    return np.array([overfitting._moments(matrix[c].to_numpy())[0] for c in matrix.columns])


def grid_overfitting(matrix: pd.DataFrame, audited: pd.Series | None, n_blocks: int, seed: int,
                     selected: str | None = None, audited_ppy: float | None = None) -> dict[str, Any]:
    """PBO, DSR inputs and selection diagnostics from an uploaded trial matrix.

    DSR compares the audited strategy's per-period Sharpe with the expected maximum of N trial
    Sharpes in the same units, so it is computed only when the grid and the audited series have
    the same sampling frequency (within 15%). Otherwise the reason is reported instead.
    """
    out: dict[str, Any] = {"available": True, "n_variants": int(matrix.shape[1]), "n_observations": int(len(matrix))}
    # Keep CSCV tractable on large grids: each split costs O(T x N). Sampling is seeded and disclosed.
    max_comb = int(min(5000, max(200, 2e9 // max(matrix.size, 1))))
    try:
        out["pbo"] = overfitting.pbo_cscv(matrix.to_numpy(), n_blocks, max_combinations=max_comb, seed=seed)
        out["pbo_reason"] = None
    except ValueError as e:
        out["pbo"], out["pbo_reason"] = None, str(e)
    srs = trial_sharpes(matrix)
    ppy_grid, _, _ = ts.infer_periods_per_year(matrix.index)
    out["grid_periods_per_year"] = ppy_grid
    out["trial_sharpe_variance"] = float(np.var(srs, ddof=1))
    out["trial_sharpe_annualised"] = {"min": float(srs.min() * np.sqrt(ppy_grid)), "median": float(np.median(srs) * np.sqrt(ppy_grid)), "max": float(srs.max() * np.sqrt(ppy_grid))}
    out["fraction_positive_sharpe"] = float((srs > 0).mean())
    best = str(matrix.columns[int(np.argmax(srs))])
    out["best_full_sample_variant"] = best
    if selected is not None:
        if selected not in matrix.columns:
            out["selected"] = {"name": selected, "found": False}
        else:
            s = srs[list(matrix.columns).index(selected)]
            out["selected"] = {"name": selected, "found": True, "rank_percentile": float((srs < s).mean()), "is_best": selected == best}
    out["dsr_comparable"] = False
    out["dsr_reason"] = "No audited return series to compare with the grid."
    if audited is not None and audited_ppy:
        ratio = audited_ppy / ppy_grid if ppy_grid else 0
        if 0.85 <= ratio <= 1.15:
            out["dsr_comparable"], out["dsr_reason"] = True, None
        else:
            out["dsr_reason"] = (f"The grid is sampled at about {ppy_grid:.0f} periods per year but the audited series at about {audited_ppy:.0f}; "
                                 "per-period Sharpe ratios are not comparable, so DSR is not computed from this grid.")
        common = matrix.index.intersection(audited.index)
        out["overlap_fraction"] = float(len(common) / max(len(audited), 1))
        if len(common) >= MIN_OBSERVATIONS:
            a = audited.reindex(common).astype(float)
            corr = matrix.reindex(common).corrwith(a)
            if corr.notna().any():
                top = corr.idxmax()
                out["closest_variant"] = {"name": str(top), "correlation": float(corr.max())}
    return out
