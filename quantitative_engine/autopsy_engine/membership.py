"""Point-in-time index membership (TECHNICAL_METHODOLOGY.md, section 14).

A membership file lists, for each symbol, the periods during which it belonged to the index or
investable universe: one row per period with a symbol, the date it was added and, if it has left,
the date it was removed. A symbol is a member on dates in [added, removed): the removal date is
the first date it is no longer a member. A blank removal date means it is still a member at the end
of the file.

The audit uses it two ways:
- coverage: were the index members present in the user's data on the dates they were members?
  Members that later left the index are compared with members that stayed. A universe chosen
  from today's survivors covers the stayers and misses the leavers.
- universe look-ahead: does the data (ML rows, or strategy entries) use symbols on dates when they
  were not members, for example before they joined the index?
"""

from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np
import pandas as pd

from autopsy_engine.ingestion import IngestionError, read_table

MAX_MEMBERSHIP_ROWS = 200_000
MIN_LEAVERS = 3  # members removed during the sample needed for the survivor/leaver comparison

_SYMBOL = {"symbol", "ticker", "asset", "instrument", "security", "permno", "secid", "isin", "cusip", "stock", "constituent"}
_START = {"start", "startdate", "added", "addeddate", "dateadded", "from", "fromdate", "effective", "effectivedate", "inclusiondate", "entrydate", "join", "joined"}
_END = {"end", "enddate", "removed", "removeddate", "dateremoved", "to", "todate", "thru", "through", "exclusiondate", "exitdate", "leave", "left"}


def _utc(x: Any) -> pd.DatetimeIndex:
    """Any array of datetimes as a tz-aware UTC DatetimeIndex (naive values are taken as UTC)."""
    d = pd.DatetimeIndex(x)
    return d.tz_localize("UTC") if d.tz is None else d.tz_convert("UTC")


def _norm(c: str) -> str:
    return "".join(ch for ch in str(c).lower() if ch.isalnum())


class MembershipError(ValueError):
    """The file cannot be read as a membership history."""


@dataclasses.dataclass
class Membership:
    """Intervals [start, end) per symbol; end = NaT means still a member."""

    intervals: pd.DataFrame  # columns symbol, start, end (UTC timestamps), sorted, non-overlapping per symbol
    report: dict[str, Any]

    @property
    def symbols(self) -> set[str]:
        return set(self.intervals["symbol"])

    def is_member(self, symbols: np.ndarray, dates: Any) -> np.ndarray:
        """Vectorised membership test for (symbol, date) pairs. Dates must be tz-aware UTC."""
        out = np.zeros(len(symbols), dtype=bool)
        if len(symbols) == 0:
            return out
        q = pd.DataFrame({"symbol": np.asarray(symbols, dtype=object), "date": _utc(dates), "i": np.arange(len(symbols))})
        m = q.merge(self.intervals, on="symbol", how="inner")
        hit = (m["date"] >= m["start"]) & (m["end"].isna() | (m["date"] < m["end"]))
        out[m.loc[hit, "i"].to_numpy(dtype=np.int64)] = True
        return out

    def members_on(self, date: pd.Timestamp) -> set[str]:
        iv = self.intervals
        return set(iv.loc[(iv["start"] <= date) & (iv["end"].isna() | (iv["end"] > date)), "symbol"])


def parse_membership(raw: bytes) -> Membership:
    """Read and validate a membership file. Invalid rows are counted and reported, never dropped
    silently. Overlapping or touching periods of one symbol are merged and reported."""
    try:
        df, _, _ = read_table(raw)
    except IngestionError as e:
        raise MembershipError(str(e)) from e
    if len(df) > MAX_MEMBERSHIP_ROWS:
        raise MembershipError(f"{len(df):,} rows; the limit for a membership file is {MAX_MEMBERSHIP_ROWS:,}.")
    cols = {_norm(c): c for c in df.columns}
    pick = {k: next((cols[c] for c in cols if c in names), None) for k, names in (("symbol", _SYMBOL), ("start", _START), ("end", _END))}
    if pick["symbol"] is None or pick["start"] is None:
        raise MembershipError("A membership file needs a symbol column and a start (date added) column; an end (date removed) column is optional. "
                              f"Columns found: {', '.join(map(str, df.columns))}.")
    sym = df[pick["symbol"]].astype(str).str.strip()
    sym = sym.where(~sym.isin(["", "nan", "None", "NaN"]))

    def when(col: Any) -> pd.Series:
        raw_s = df[col].astype(str).str.strip()
        raw_s = raw_s.where(~raw_s.isin(["", "nan", "NaT", "None"]))
        out: pd.Series = pd.to_datetime(raw_s, errors="coerce", utc=True, format="mixed")
        return out

    start = when(pick["start"])
    end = when(pick["end"]) if pick["end"] is not None else pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    end_given = df[pick["end"]].astype(str).str.strip().isin(["", "nan", "NaT", "None"]) if pick["end"] is not None else pd.Series(True, index=df.index)
    issues: dict[str, int] = {
        "missing_symbol": int(sym.isna().sum()),
        "invalid_start": int(start.isna().sum()),
        "invalid_end": int((end.isna() & ~end_given).sum()),
        "end_not_after_start": int((end.notna() & start.notna() & (end <= start)).sum()),
    }
    bad = sym.isna() | start.isna() | (end.isna() & ~end_given) | (end.notna() & start.notna() & (end <= start))
    iv = pd.DataFrame({"symbol": sym[~bad], "start": start[~bad], "end": end[~bad]}).sort_values(["symbol", "start"], kind="mergesort")
    if iv.empty:
        raise MembershipError("No valid membership periods: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in issues.items() if v) + ".")
    merged_rows: list[tuple[str, pd.Timestamp, pd.Timestamp]] = []
    merges = 0
    far = pd.Timestamp("2200-01-01", tz="UTC")  # stands in for "still a member" while merging
    for s, g in iv.groupby("symbol", sort=True):
        periods = [(a, far if pd.isna(b) else b) for a, b in zip(g["start"], g["end"])]
        cur_s, cur_e = periods[0]
        for a, b in periods[1:]:
            if a <= cur_e:  # overlapping or touching periods
                cur_e = max(cur_e, b)
                merges += 1
            else:
                merged_rows.append((str(s), cur_s, cur_e))
                cur_s, cur_e = a, b
        merged_rows.append((str(s), cur_s, cur_e))
    out = pd.DataFrame(merged_rows, columns=["symbol", "start", "end"])
    out["end"] = out["end"].where(out["end"] != far)
    report = {
        "rows_received": int(len(df)), "rows_usable": int((~bad).sum()), "rows_excluded": int(bad.sum()),
        "issue_counts": {k: v for k, v in issues.items() if v}, "periods_merged": merges,
        "n_symbols": int(out["symbol"].nunique()), "n_periods": int(len(out)),
        "first_start": str(out["start"].min()), "last_change": str(pd.concat([out["start"], out["end"].dropna()]).max()),
        "columns": {k: (str(v) if v is not None else None) for k, v in pick.items()},
        "convention": "A symbol is a member from its start date up to, but not including, its end date; a blank end date means still a member.",
    }
    return Membership(out, report)


# ------------------------------------------------------------------ analysis


def coverage(m: Membership, symbols: np.ndarray, dates: Any, calendar: Any) -> dict[str, Any]:
    """Member coverage on the data's own calendar.

    For each member and each calendar date on which it was a member, is there a data row for that
    (symbol, date)? Members are split into leavers (removed on or before the last calendar date)
    and stayers. Ratio = leaver coverage / stayer coverage."""
    cal = _utc(calendar).sort_values()
    lo, hi = cal[0], cal[-1]
    iv = m.intervals[(m.intervals["start"] <= hi) & (m.intervals["end"].isna() | (m.intervals["end"] > lo))]
    present = pd.DataFrame({"symbol": np.asarray(symbols, dtype=object), "date": _utc(dates)}).drop_duplicates()
    present = present[present["date"].isin(cal)]
    hits = present[m.is_member(present["symbol"].to_numpy(), pd.DatetimeIndex(present["date"]))]
    covered_by = hits.groupby("symbol").size().to_dict()
    rows = []
    for sym, g in iv.groupby("symbol", sort=True):
        days = 0
        left = False
        for a, b in zip(g["start"], g["end"]):
            i0 = int(cal.searchsorted(a, side="left"))
            i1 = len(cal) if pd.isna(b) else int(cal.searchsorted(b, side="left"))
            days += max(i1 - i0, 0)
            if pd.notna(b) and b <= hi:
                left = True
        # a symbol that rejoined and is a member at the end counts as a stayer
        still = bool(g["end"].isna().any()) or bool((g["end"] > hi).any())
        if days:
            rows.append({"symbol": str(sym), "member_days": days, "covered_days": int(covered_by.get(sym, 0)), "leaver": left and not still})
    if not rows:
        return {"available": False, "reason": "No membership period overlaps the dates in the data."}
    t = pd.DataFrame(rows)

    def share(part: pd.DataFrame) -> float | None:
        d = int(part["member_days"].sum())
        return float(part["covered_days"].sum() / d) if d else None

    leavers, stayers = t[t["leaver"]], t[~t["leaver"]]
    cov_l, cov_s = share(leavers), share(stayers)
    missing = t[t["covered_days"] == 0]
    out: dict[str, Any] = {
        "available": True, "n_members": int(len(t)), "n_leavers": int(len(leavers)), "n_stayers": int(len(stayers)),
        "coverage_all": share(t), "coverage_leavers": cov_l, "coverage_stayers": cov_s,
        "ratio": (cov_l / cov_s) if cov_l is not None and cov_s else None,
        "members_never_in_data": int(len(missing)),
        "leavers_never_in_data": sorted(missing.loc[missing["leaver"], "symbol"].tolist())[:50],
        "stayers_never_in_data": int((~missing["leaver"]).sum()),
        "calendar_start": str(lo), "calendar_end": str(hi),
    }
    return out


def outside_membership(m: Membership, symbols: np.ndarray, dates: Any, what: str) -> dict[str, Any]:
    """Share of (symbol, date) uses that fall outside the symbol's membership periods. Symbols the
    membership file never mentions are counted separately."""
    n = len(symbols)
    if n == 0:
        return {"available": False, "reason": f"No {what} to check."}
    syms = np.asarray(symbols, dtype=object)
    known = np.isin(syms, list(m.symbols))
    member = m.is_member(syms, _utc(dates))
    outside = known & ~member
    by_sym = pd.Series(syms[outside]).value_counts()
    return {"available": True, "what": what, "n": int(n), "n_outside": int(outside.sum()), "share_outside": float(outside.mean()),
            "n_unknown_symbol": int((~known).sum()), "unknown_symbols": sorted(pd.unique(syms[~known]).tolist())[:50],
            "top_outside_symbols": [{"symbol": str(k), "count": int(v)} for k, v in by_sym.head(10).items()]}


__all__ = ["Membership", "MembershipError", "coverage", "outside_membership", "parse_membership"]
