"""Validation and normalisation of mapped datasets.

Principle: no row is silently discarded. Rows with blocking problems are excluded from
analysis but are counted, listed (up to a cap) and summarised in the DataQualityReport.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

MAX_LISTED_ISSUES = 500
PNL_RECONCILE_TOL = 0.01  # absolute currency tolerance plus relative 1e-6
MAX_PORTFOLIO_SYMBOLS = 50  # equal-capital sleeve portfolios (per-symbol strategies): one simulation per symbol
MAX_OHLCV_SYMBOLS = 500  # any OHLCV file; cross-sectional ranking strategies may use all of them


@dataclass
class Issue:
    row: int | None  # 1-based data row number (header excluded); None = dataset-level
    field: str | None
    code: str
    message: str
    blocking: bool


@dataclass
class DataQualityReport:
    kind: str
    rows_received: int
    rows_usable: int
    rows_excluded: int
    issues: list[Issue] = field(default_factory=list)
    issue_counts: dict[str, int] = field(default_factory=dict)
    missing_by_field: dict[str, int] = field(default_factory=dict)
    derived_fields: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    score: float = 0.0  # 0..100, share of usable rows penalised by non-blocking issue rate

    def add(self, issue: Issue) -> None:
        self.issue_counts[issue.code] = self.issue_counts.get(issue.code, 0) + 1
        if len(self.issues) < MAX_LISTED_ISSUES:
            self.issues.append(issue)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "rows_received": self.rows_received,
            "rows_usable": self.rows_usable,
            "rows_excluded": self.rows_excluded,
            "issue_counts": self.issue_counts,
            "issues": [i.__dict__ for i in self.issues],
            "issues_truncated": sum(self.issue_counts.values()) > len(self.issues),
            "missing_by_field": self.missing_by_field,
            "derived_fields": self.derived_fields,
            "assumptions": self.assumptions,
            "score": round(self.score, 1),
        }


class ValidationError(ValueError):
    """Raised when a dataset cannot be analysed at all (e.g. required column unmapped)."""


def _num(s: pd.Series) -> pd.Series:
    cleaned = (
        s.astype(str)
        .str.strip()
        .str.replace(r"[,$€£\s]", "", regex=True)
        .str.replace(r"^\((.*)\)$", r"-\1", regex=True)  # accounting negatives (123) -> -123
    )
    cleaned = cleaned.where(~cleaned.isin(["", "nan", "NaN", "null", "None", "-"]))
    return pd.to_numeric(cleaned, errors="coerce")


def _time(s: pd.Series) -> pd.Series:
    raw = s.astype(str).str.strip()
    raw = raw.where(~raw.isin(["", "nan", "NaT"]))
    out = pd.to_datetime(raw, errors="coerce", utc=True, format="mixed")
    return out.dt.tz_convert(None)


def _finalise_score(rep: DataQualityReport, flagged_rows: int) -> None:
    if rep.rows_received == 0:
        rep.score = 0.0
        return
    usable = rep.rows_usable / rep.rows_received
    warn_rate = min(flagged_rows / rep.rows_received, 1.0)
    rep.score = 100.0 * usable * (1.0 - 0.5 * warn_rate)


def _flag(rep: DataQualityReport, mask: pd.Series, field_: str | None, code: str, msg: str, blocking: bool, bad: pd.Series) -> None:
    idx = np.flatnonzero(mask.to_numpy())
    for i in idx:
        rep.add(Issue(int(i) + 1, field_, code, msg, blocking))
    if blocking:
        bad |= mask


_DIR_MAP = {
    "long": "long", "buy": "long", "l": "long", "b": "long", "1": "long", "+1": "long", "bull": "long",
    "short": "short", "sell": "short", "s": "short", "-1": "short", "bear": "short", "sellshort": "short",
}


def validate_trades(df: pd.DataFrame, mapping: dict[str, str | None]) -> tuple[pd.DataFrame, DataQualityReport]:
    rep = DataQualityReport("trades", len(df), 0, 0)
    for req in ("entry_time", "exit_time"):
        if not mapping.get(req):
            raise ValidationError(f"Required field '{req}' is not mapped to a column.")
    have_pnl = bool(mapping.get("net_pnl") or mapping.get("gross_pnl"))
    have_px = all(mapping.get(f) for f in ("entry_price", "exit_price", "quantity"))
    if not have_pnl and not have_px:
        raise ValidationError("Map either a P&L column (net or gross) or entry price, exit price and quantity.")

    n = len(df)
    out = pd.DataFrame(index=range(n))
    bad = pd.Series(False, index=range(n))
    warn_rows = pd.Series(False, index=range(n))
    def col(f: str) -> pd.Series | None:
        name = mapping.get(f)
        return df[name].reset_index(drop=True) if name else None

    def required(f: str) -> pd.Series:
        s = col(f)
        if s is None:
            raise ValidationError(f"Required field '{f}' is not mapped to a column.")
        return s

    for f in ("entry_time", "exit_time"):
        parsed = _time(required(f))
        missing = parsed.isna()
        rep.missing_by_field[f] = int(missing.sum())
        _flag(rep, missing, f, "invalid_timestamp", f"{f} is missing or not a valid timestamp", True, bad)
        out[f] = parsed

    for f in ("entry_price", "exit_price", "quantity", "gross_pnl", "net_pnl", "commission", "slippage"):
        raw = col(f)
        if raw is None:
            continue
        vals = _num(raw)
        blank = raw.astype(str).str.strip().isin(["", "nan", "NaN", "null", "None"])
        unparsable = vals.isna() & ~blank
        rep.missing_by_field[f] = int(blank.sum())
        _flag(rep, unparsable, f, "non_numeric", f"{f} is not numeric", True, bad)
        out[f] = vals

    for f in ("trade_id", "symbol", "strategy"):
        raw = col(f)
        out[f] = raw.astype(str).str.strip() if raw is not None else None
    if mapping.get("trade_id") is None:
        out["trade_id"] = [str(i + 1) for i in range(n)]
        rep.derived_fields.append("trade_id (row number)")
    if mapping.get("symbol") is None:
        out["symbol"] = "UNSPECIFIED"
        rep.assumptions.append("No symbol column: all trades treated as one instrument.")

    # Direction
    if mapping.get("direction"):
        d = required("direction").astype(str).str.strip().str.lower().str.replace(r"[\s_-]", "", regex=True)
        mapped = d.map(_DIR_MAP)
        unknown = mapped.isna()
        _flag(rep, unknown, "direction", "unknown_direction", "direction not recognised (expected long/short/buy/sell)", True, bad)
        out["direction"] = mapped
    elif "quantity" in out:
        out["direction"] = np.where(out["quantity"] < 0, "short", "long")
        rep.derived_fields.append("direction (sign of quantity)")
    else:
        out["direction"] = "long"
        rep.assumptions.append("No direction or quantity column: all trades assumed long.")
    if "quantity" in out:
        out["quantity"] = out["quantity"].abs()

    # Temporal sanity
    both = out["entry_time"].notna() & out["exit_time"].notna()
    inverted = both & (out["exit_time"] < out["entry_time"])
    _flag(rep, inverted, "exit_time", "exit_before_entry", "exit timestamp precedes entry timestamp", True, bad)
    same = both & (out["exit_time"] == out["entry_time"])
    _flag(rep, same, "exit_time", "zero_duration", "entry and exit timestamps are identical", False, warn_rows)

    # Prices
    for f in ("entry_price", "exit_price"):
        if f in out:
            nonpos = out[f].notna() & (out[f] <= 0)
            _flag(rep, nonpos, f, "non_positive_price", f"{f} must be positive", True, bad)
            missing = out[f].isna()
            if not have_pnl:
                _flag(rep, missing, f, "missing_price", f"{f} missing and no P&L column to fall back on", True, bad)
    if "quantity" in out:
        zq = out["quantity"].notna() & (out["quantity"] == 0)
        _flag(rep, zq, "quantity", "zero_quantity", "quantity is zero", False, warn_rows)

    # P&L derivation and reconciliation
    sign = np.where(out["direction"] == "short", -1.0, 1.0)
    comm = out["commission"].fillna(0.0) if "commission" in out else pd.Series(0.0, index=out.index)
    slip = out["slippage"].fillna(0.0) if "slippage" in out else pd.Series(0.0, index=out.index)
    comm, slip = comm.abs(), slip.abs()  # costs are magnitudes regardless of sign convention
    out["commission"], out["slippage"] = comm, slip
    if have_px:
        price_gross = (out["exit_price"] - out["entry_price"]) * out["quantity"] * sign
    else:
        price_gross = pd.Series(np.nan, index=out.index)

    if "gross_pnl" not in out:
        if "net_pnl" in out:
            out["gross_pnl"] = out["net_pnl"] + comm + slip
            rep.derived_fields.append("gross_pnl (net_pnl + commission + slippage)")
        else:
            out["gross_pnl"] = price_gross
            rep.derived_fields.append("gross_pnl ((exit - entry) x quantity x direction)")
    else:
        fill = out["gross_pnl"].isna() & price_gross.notna()
        out.loc[fill, "gross_pnl"] = price_gross[fill]
    if "net_pnl" not in out:
        out["net_pnl"] = out["gross_pnl"] - comm - slip
        rep.derived_fields.append("net_pnl (gross_pnl - commission - slippage)")
    else:
        fill = out["net_pnl"].isna() & out["gross_pnl"].notna()
        out.loc[fill, "net_pnl"] = out.loc[fill, "gross_pnl"] - comm[fill] - slip[fill]

    no_pnl = out["net_pnl"].isna()
    _flag(rep, no_pnl, "net_pnl", "missing_pnl", "P&L missing and cannot be derived", True, bad)

    if mapping.get("gross_pnl") and mapping.get("net_pnl"):
        diff = (out["gross_pnl"] - comm - slip - out["net_pnl"]).abs()
        tol = PNL_RECONCILE_TOL + 1e-6 * out["gross_pnl"].abs()
        mism = diff > tol
        _flag(rep, mism.fillna(False), "net_pnl", "pnl_mismatch", "net P&L differs from gross minus commission and slippage", False, warn_rows)
    if have_px and (mapping.get("gross_pnl") or mapping.get("net_pnl")):
        ref = out["gross_pnl"]
        diff = (price_gross - ref).abs()
        tol = PNL_RECONCILE_TOL + 1e-4 * ref.abs()
        mism = (diff > tol) & price_gross.notna() & ref.notna()
        _flag(rep, mism, "gross_pnl", "price_pnl_mismatch", "gross P&L differs from (exit - entry) x quantity x direction", False, warn_rows)

    # Return per trade (only when notional is known)
    if have_px:
        notional = out["entry_price"] * out["quantity"]
        out["entry_notional"] = notional
        out["exit_notional"] = out["exit_price"] * out["quantity"]
        out["return_pct"] = np.where(notional > 0, out["net_pnl"] / notional, np.nan)

    # Position size and worst point of the trade, used only for the open-loss and sizing checks.
    # MetaTrader reports lots without a contract size, so lots are a size but not a quantity.
    if "quantity" in out:
        out["size"] = out["quantity"]
    elif "volume_lots" in df.columns:
        out["size"] = _num(df["volume_lots"].reset_index(drop=True)).abs()
    mae = mapping.get("adverse_excursion") or ("adverse_excursion" if "adverse_excursion" in df.columns else None)
    if mae:
        out["adverse_excursion"] = _num(df[mae].reset_index(drop=True)).abs()

    # Duplicates (identical economic content)
    key_cols = [c for c in ("symbol", "entry_time", "exit_time", "entry_price", "exit_price", "quantity", "direction", "net_pnl") if c in out]
    dup = out.duplicated(subset=key_cols, keep="first") & ~bad
    _flag(rep, dup, None, "duplicate_trade", "row duplicates an earlier trade (kept in analysis; review)", False, warn_rows)
    if mapping.get("trade_id"):
        dup_id = out["trade_id"].duplicated(keep="first") & ~bad
        _flag(rep, dup_id, "trade_id", "duplicate_trade_id", "trade ID repeated", False, warn_rows)

    out["source_row"] = np.arange(1, n + 1)
    clean = out[~bad].copy().sort_values(["exit_time", "entry_time"]).reset_index(drop=True)
    rep.rows_usable = int(len(clean))
    rep.rows_excluded = int(bad.sum())
    if rep.rows_usable == 0 and n > 0:
        rep.add(Issue(None, None, "no_usable_rows", "No usable trades after validation", True))
    _finalise_score(rep, int((warn_rows & ~bad).sum()))
    return clean, rep


def validate_ohlcv(df: pd.DataFrame, mapping: dict[str, str | None]) -> tuple[pd.DataFrame, DataQualityReport]:
    rep = DataQualityReport("ohlcv", len(df), 0, 0)
    for req in ("timestamp", "open", "high", "low", "close"):
        if not mapping.get(req):
            raise ValidationError(f"Required field '{req}' is not mapped to a column.")
    n = len(df)
    bad = pd.Series(False, index=range(n))
    warn_rows = pd.Series(False, index=range(n))
    out = pd.DataFrame(index=range(n))
    ts = _time(df[mapping["timestamp"]].reset_index(drop=True))
    rep.missing_by_field["timestamp"] = int(ts.isna().sum())
    _flag(rep, ts.isna(), "timestamp", "invalid_timestamp", "timestamp missing or invalid", True, bad)
    out["timestamp"] = ts
    for f in ("open", "high", "low", "close", "adj_close", "volume"):
        if not mapping.get(f):
            continue
        raw = df[mapping[f]].reset_index(drop=True)
        v = _num(raw)
        rep.missing_by_field[f] = int(v.isna().sum())
        blocking = f in ("open", "high", "low", "close")
        _flag(rep, v.isna(), f, "missing_value" if blocking else "missing_optional", f"{f} missing or not numeric", blocking, bad if blocking else warn_rows)
        out[f] = v
    if mapping.get("delisting_return"):
        raw_d = df[mapping["delisting_return"]].reset_index(drop=True).astype(str).str.strip()
        pct_d = raw_d.str.endswith("%")
        d = _num(raw_d.str.rstrip("%"))
        d = d.where(~pct_d, d / 100.0)
        bad_d = d.notna() & (d < -1)
        _flag(rep, bad_d, "delisting_return", "invalid_delisting_return", "delisting return below -100% (value ignored)", False, warn_rows)
        out["delisting_return"] = d.where(~bad_d)
        if pct_d.any():
            rep.assumptions.append("Delisting returns with a % sign were divided by 100.")
    multi = False
    if mapping.get("symbol"):
        sym = df[mapping["symbol"]].reset_index(drop=True)
        out["symbol"] = sym.where(sym.notna(), "").astype(str).str.strip()
        nsym = out.loc[out["symbol"] != "", "symbol"].nunique()
        if nsym > MAX_OHLCV_SYMBOLS:
            raise ValidationError(
                f"OHLCV file contains {nsym} symbols; the limit is {MAX_OHLCV_SYMBOLS} (ranking strategies) or {MAX_PORTFOLIO_SYMBOLS} (per-symbol strategies). "
                "Split the universe into smaller files."
            )
        multi = nsym > 1
        if multi:
            _flag(rep, out["symbol"] == "", "symbol", "missing_symbol", "symbol missing in a multi-symbol file", True, bad)
            rep.assumptions.append(
                f"File contains {nsym} symbols: audited as an equal-capital portfolio (one sleeve per symbol, no rebalancing between sleeves), "
                "or, with a ranking strategy, as one rebalanced cross-sectional portfolio."
            )
    for f in ("open", "high", "low", "close"):
        _flag(rep, out[f].notna() & (out[f] <= 0), f, "non_positive_price", f"{f} must be positive", True, bad)
    hi_bad = out["high"] < out[["open", "close"]].max(axis=1) - 1e-12
    lo_bad = out["low"] > out[["open", "close"]].min(axis=1) + 1e-12
    hl_bad = out["high"] < out["low"]
    _flag(rep, (hi_bad | lo_bad | hl_bad).fillna(False), None, "ohlc_inconsistent", "high/low do not bound open/close", True, bad)
    if "volume" in out:
        _flag(rep, out["volume"].notna() & (out["volume"] < 0), "volume", "negative_volume", "volume is negative", True, bad)
        zero_vol = out["volume"].notna() & (out["volume"] == 0)
        _flag(rep, zero_vol, "volume", "zero_volume", "zero-volume bar (fills on this bar are unrealistic)", False, warn_rows)
    if multi:
        dup = pd.DataFrame({"s": out["symbol"], "t": ts}).duplicated(keep="first") & ts.notna()
        _flag(rep, dup, "timestamp", "duplicate_timestamp", "duplicate timestamp for this symbol (later row excluded)", True, bad)
        ordered = all(g.dropna().is_monotonic_increasing for _, g in ts.groupby(out["symbol"]))
    else:
        dup = ts.duplicated(keep="first") & ts.notna()
        _flag(rep, dup, "timestamp", "duplicate_timestamp", "duplicate timestamp (later row excluded)", True, bad)
        ordered = not ts.notna().any() or ts.dropna().is_monotonic_increasing
    if not ordered:
        rep.add(Issue(None, "timestamp", "unsorted", "rows were not in chronological order; sorted before analysis", False))
    out["source_row"] = np.arange(1, n + 1)
    keys = ["symbol", "timestamp"] if multi else ["timestamp"]
    clean = out[~bad].sort_values(keys).set_index("timestamp")
    # A delisting return belongs on a symbol's last usable bar; anywhere else it is reported and ignored.
    if "delisting_return" in clean:
        if multi:
            last = clean.groupby("symbol", sort=False).cumcount(ascending=False) == 0
        else:
            last = pd.Series(np.arange(len(clean)) == len(clean) - 1, index=clean.index)
        stray = clean["delisting_return"].notna() & ~last
        for row in clean.loc[stray, "source_row"].to_numpy():
            rep.add(Issue(int(row), "delisting_return", "delisting_return_not_last_bar", "delisting return is not on the symbol's last usable bar (value ignored)", False))
        warn_rows.loc[clean.loc[stray, "source_row"].to_numpy() - 1] = True
        clean.loc[stray.to_numpy(), "delisting_return"] = np.nan
        n_d = int(clean["delisting_return"].notna().sum())
        rep.assumptions.append(f"{n_d} delisting return(s) applied to positions still open at a symbol's last bar." if n_d else "Delisting-return column mapped but no value is on a symbol's last bar.")
    # Extreme moves (possible unadjusted splits or bad ticks), measured within each symbol
    groups = clean.groupby("symbol", sort=False) if multi else [("", clean)]
    for _, g in groups:
        if len(g) <= 2:
            continue
        lr = np.log(g["close"]).diff().abs()
        med = lr.median()
        mad = (lr - med).abs().median()
        thresh = max(med + 15 * 1.4826 * mad, 0.25)
        spikes = (lr > thresh).fillna(False).to_numpy()
        for row, t, v in zip(g["source_row"].to_numpy()[spikes], g.index[spikes], lr.to_numpy()[spikes]):
            who = f"{g['symbol'].iloc[0]}: " if multi else ""
            rep.add(Issue(int(row), "close", "extreme_move", f"{who}close-to-close move of {v:.1%} (log) on {t.date()}; possible split, bad tick or gap", False))
        warn_rows.loc[g["source_row"].to_numpy()[spikes] - 1] = True
    rep.rows_usable = int(len(clean))
    rep.rows_excluded = int(bad.sum())
    _finalise_score(rep, int((warn_rows & ~bad).sum()))
    return clean, rep


def validate_returns(df: pd.DataFrame, mapping: dict[str, str | None], percent: bool | None = None) -> tuple[pd.DataFrame, DataQualityReport]:
    rep = DataQualityReport("returns", len(df), 0, 0)
    for req in ("timestamp", "return"):
        if not mapping.get(req):
            raise ValidationError(f"Required field '{req}' is not mapped to a column.")
    n = len(df)
    bad = pd.Series(False, index=range(n))
    warn_rows = pd.Series(False, index=range(n))
    out = pd.DataFrame(index=range(n))
    ts = _time(df[mapping["timestamp"]].reset_index(drop=True))
    _flag(rep, ts.isna(), "timestamp", "invalid_timestamp", "timestamp missing or invalid", True, bad)
    out["timestamp"] = ts
    raw = df[mapping["return"]].reset_index(drop=True).astype(str).str.strip()
    had_pct_sign = raw.str.endswith("%")
    r = _num(raw.str.rstrip("%"))
    _flag(rep, r.isna(), "return", "missing_value", "return missing or not numeric", True, bad)
    if percent is None:
        percent = bool(had_pct_sign.any() or (r.abs().median() > 0.5 if r.notna().any() else False))
        if percent:
            rep.assumptions.append("Returns interpreted as percentages and divided by 100 (detected % sign or median |r| > 0.5).")
    if percent:
        r = r / 100.0
    out["return"] = r
    if mapping.get("benchmark"):
        b = _num(df[mapping["benchmark"]].reset_index(drop=True).astype(str).str.strip().str.rstrip("%"))
        if percent:
            b = b / 100.0
        _flag(rep, b.isna(), "benchmark", "missing_optional", "benchmark return missing", False, warn_rows)
        out["benchmark"] = b
    _flag(rep, r.notna() & (r < -1), "return", "below_total_loss", "simple return below -100%", True, bad)
    _flag(rep, r.notna() & (r.abs() > 0.5) & (r >= -1), "return", "extreme_return", "absolute period return above 50%", False, warn_rows)
    dup = ts.duplicated(keep="first") & ts.notna()
    _flag(rep, dup, "timestamp", "duplicate_timestamp", "duplicate timestamp (later row excluded)", True, bad)
    out["source_row"] = np.arange(1, n + 1)
    clean = out[~bad].sort_values("timestamp").set_index("timestamp")
    rep.rows_usable = int(len(clean))
    rep.rows_excluded = int(bad.sum())
    _finalise_score(rep, int((warn_rows & ~bad).sum()))
    return clean, rep


MAX_FEATURES = 200
MAX_SIGNAL_SYMBOLS = 5000
_SPLIT_MAP = {"train": "train", "training": "train", "is": "train", "insample": "train", "fit": "train", "0": "train", "false": "train",
              "test": "test", "testing": "test", "oos": "test", "outofsample": "test", "holdout": "test", "validation": "test", "1": "test", "true": "test"}


def validate_signals(df: pd.DataFrame, mapping: dict[str, str | None]) -> tuple[pd.DataFrame, DataQualityReport]:
    """ML-signal rows: timestamp and label required; prediction, label_end, split and symbol optional.
    With a symbol column the file is a cross-sectional panel: one row per (date, symbol).
    Every other column that is at least 90% numeric is a feature; the rest are listed and ignored."""
    rep = DataQualityReport("signals", len(df), 0, 0)
    for req in ("timestamp", "label"):
        if not mapping.get(req):
            raise ValidationError(f"Required field '{req}' is not mapped to a column.")
    n = len(df)
    bad = pd.Series(False, index=range(n))
    warn_rows = pd.Series(False, index=range(n))
    out = pd.DataFrame(index=range(n))
    ts = _time(df[str(mapping["timestamp"])].reset_index(drop=True))
    _flag(rep, ts.isna(), "timestamp", "invalid_timestamp", "timestamp missing or invalid", True, bad)
    out["timestamp"] = ts
    y = _num(df[str(mapping["label"])].reset_index(drop=True))
    _flag(rep, y.isna(), "label", "missing_value", "label missing or not numeric", True, bad)
    out["label"] = y
    if mapping.get("prediction"):
        p = _num(df[str(mapping["prediction"])].reset_index(drop=True))
        _flag(rep, p.isna(), "prediction", "missing_optional", "prediction missing or not numeric (row kept, excluded from skill metrics)", False, warn_rows)
        out["prediction"] = p
    if mapping.get("label_end"):
        le = _time(df[str(mapping["label_end"])].reset_index(drop=True))
        before = le.notna() & ts.notna() & (le < ts)
        _flag(rep, before, "label_end", "label_end_before_timestamp", "label end is before the row's timestamp (value ignored)", False, warn_rows)
        out["label_end"] = le.where(~before)
    if mapping.get("split"):
        raw_s = df[str(mapping["split"])].reset_index(drop=True).astype(str).str.strip().str.lower().str.replace(r"[\s_-]", "", regex=True)
        sp = raw_s.map(_SPLIT_MAP)
        _flag(rep, sp.isna(), "split", "unknown_split", "split value not recognised as train or test (row kept, excluded from the split comparison)", False, warn_rows)
        out["split"] = sp
    if mapping.get("symbol"):
        sym = df[str(mapping["symbol"])].reset_index(drop=True).astype(str).str.strip()
        sym = sym.where(~sym.isin(["", "nan", "None", "NaN"]))
        _flag(rep, sym.isna(), "symbol", "missing_symbol", "symbol missing", True, bad)
        out["symbol"] = sym
        n_sym = int(sym.nunique())
        if n_sym > MAX_SIGNAL_SYMBOLS:
            raise ValidationError(f"{n_sym} symbols found; the limit for an ML-signal panel is {MAX_SIGNAL_SYMBOLS}.")
    used = {str(v) for v in mapping.values() if v}
    features: list[str] = []
    ignored: list[str] = []
    for c in df.columns:
        if str(c) in used:
            continue
        v = _num(df[c].reset_index(drop=True))
        if v.notna().mean() >= 0.9:
            features.append(str(c))
            out[f"feature::{c}"] = v
        else:
            ignored.append(str(c))
    if len(features) > MAX_FEATURES:
        raise ValidationError(f"{len(features)} feature columns found; the limit is {MAX_FEATURES}.")
    if features:
        rep.assumptions.append(f"{len(features)} numeric column(s) treated as features available at each row's timestamp: {', '.join(features[:20])}{'…' if len(features) > 20 else ''}.")
        miss = out[[f"feature::{c}" for c in features]].isna().any(axis=1)
        _flag(rep, miss, None, "missing_feature", "a feature value is missing (row kept, excluded from the leakage probe)", False, warn_rows)
    if ignored:
        rep.assumptions.append(f"Ignored non-numeric column(s): {', '.join(ignored[:20])}.")
    if "symbol" in out:
        dup = out.duplicated(subset=["timestamp", "symbol"], keep="first") & ts.notna() & out["symbol"].notna()
        _flag(rep, dup, "timestamp", "duplicate_timestamp", "duplicate (timestamp, symbol) pair (later row excluded)", True, bad)
        rep.assumptions.append(f"Cross-sectional panel: {int(out.loc[~bad, 'symbol'].nunique())} symbols; skill is measured across symbols on each date.")
    else:
        dup = ts.duplicated(keep="first") & ts.notna()
        _flag(rep, dup, "timestamp", "duplicate_timestamp", "duplicate timestamp (later row excluded); map a symbol column for a panel of several assets", True, bad)
    if ts.notna().any() and not ts.dropna().is_monotonic_increasing:
        rep.add(Issue(None, "timestamp", "unsorted", "rows were not in chronological order; sorted before analysis", False))
    out["source_row"] = np.arange(1, n + 1)
    keys = ["timestamp", "symbol"] if "symbol" in out else ["timestamp"]
    clean = out[~bad].sort_values(keys, kind="mergesort").set_index("timestamp")
    rep.rows_usable = int(len(clean))
    rep.rows_excluded = int(bad.sum())
    _finalise_score(rep, int((warn_rows & ~bad).sum()))
    return clean, rep
