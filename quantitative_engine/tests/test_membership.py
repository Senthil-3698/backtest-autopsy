"""Point-in-time index membership: parsing, boundaries, coverage and look-ahead (methodology section 14)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import bias, membership
from autopsy_engine.autopsy import run_pipeline
from autopsy_engine.schemas import Severity
from autopsy_engine.synthetic import SAMPLES, sample_csv, sample_membership_csv

U = "UTC"


def _m(text: str) -> membership.Membership:
    return membership.parse_membership(text.encode())


def test_parse_synonyms_invalid_rows_and_merges():
    m = _m("Ticker,Date Added,Date Removed\n"
           "AAA,2020-01-01,2020-06-01\n"
           "AAA,2020-05-01,2020-09-01\n"   # overlaps the first period -> merged
           "BBB,2020-01-01,\n"              # still a member
           "CCC,2020-03-01,2020-02-01\n"    # end before start -> excluded
           ",2020-01-01,\n"                 # no symbol -> excluded
           "DDD,not a date,\n")             # bad start -> excluded
    r = m.report
    assert r["rows_received"] == 6 and r["rows_excluded"] == 3 and r["periods_merged"] == 1
    assert r["issue_counts"] == {"missing_symbol": 1, "invalid_start": 1, "end_not_after_start": 1}
    aaa = m.intervals[m.intervals["symbol"] == "AAA"]
    assert len(aaa) == 1 and aaa["end"].iloc[0] == pd.Timestamp("2020-09-01", tz=U)
    assert pd.isna(m.intervals.loc[m.intervals["symbol"] == "BBB", "end"].iloc[0])


def test_parse_rejects_files_without_required_columns():
    with pytest.raises(membership.MembershipError):
        _m("name,value\nA,1\n")
    with pytest.raises(membership.MembershipError):
        _m("symbol,start\nA,bad\n")


def test_membership_interval_is_half_open():
    m = _m("symbol,start,end\nAAA,2020-01-10,2020-01-20\n")
    d = pd.DatetimeIndex(["2020-01-09", "2020-01-10", "2020-01-19", "2020-01-20"], tz=U)
    assert m.is_member(np.array(["AAA"] * 4, dtype=object), d).tolist() == [False, True, True, False]
    assert not m.is_member(np.array(["ZZZ"], dtype=object), d[:1]).any()
    assert m.members_on(pd.Timestamp("2020-01-15", tz=U)) == {"AAA"}


def test_coverage_hand_calculation():
    # calendar: 10 business days. Stayer S on all 10 days, fully in data.
    # Leaver L member for days 0-3 (removed on day 4), in data on days 0-1 only -> 2/4 = 0.5.
    cal = pd.bdate_range("2021-01-04", periods=10, tz=U)
    m = _m(f"symbol,start,end\nS,{cal[0].date()},\nL,{cal[0].date()},{cal[4].date()}\n")
    syms = np.array(["S"] * 10 + ["L"] * 2, dtype=object)
    dates = cal.append(cal[:2])
    cov = membership.coverage(m, syms, dates, cal)
    assert cov["n_leavers"] == 1 and cov["n_stayers"] == 1
    assert cov["coverage_leavers"] == pytest.approx(0.5) and cov["coverage_stayers"] == 1.0
    assert cov["ratio"] == pytest.approx(0.5) and cov["coverage_all"] == pytest.approx(12 / 14)
    # too few leavers to grade
    assert bias.check_membership_coverage(cov).severity == Severity.UNABLE


def test_coverage_grading():
    base = {"available": True, "n_members": 20, "n_stayers": 14, "coverage_all": 0.9, "coverage_stayers": 1.0, "members_never_in_data": 0, "leavers_never_in_data": []}
    for ratio, sev in ((0.4, Severity.HIGH), (0.7, Severity.MODERATE), (0.9, Severity.LOW), (0.99, Severity.NONE_DETECTED)):
        f = bias.check_membership_coverage(base | {"n_leavers": 6, "coverage_leavers": ratio, "ratio": ratio})
        assert f.severity == sev


def test_outside_membership_counts_and_unknown_symbols():
    m = _m("symbol,start,end\nAAA,2020-02-01,\n")
    d = pd.DatetimeIndex(["2020-01-15", "2020-02-15", "2020-03-01", "2020-03-01"], tz=U)
    out = membership.outside_membership(m, np.array(["AAA", "AAA", "AAA", "ZZZ"], dtype=object), d, "rows")
    assert out["n_outside"] == 1 and out["share_outside"] == pytest.approx(0.25) and out["n_unknown_symbol"] == 1
    assert bias.check_universe_lookahead(out).severity == Severity.HIGH
    clean = membership.outside_membership(m, np.array(["AAA"], dtype=object), d[1:2], "rows")
    assert bias.check_universe_lookahead(clean).severity == Severity.NONE_DETECTED


def test_portfolio_sample_with_membership():
    s = SAMPLES["multi-asset-universe"]
    out = run_pipeline(sample_csv(s.id), s.kind, None, s.config, membership_raw=sample_membership_csv(s.id))
    sev = {f["check_id"]: f["severity"] for f in out["findings"]}
    cov = out["membership"]["coverage"]
    assert cov["leavers_never_in_data"] == ["SYN-11", "SYN-12", "SYN-13", "SYN-14"] and cov["coverage_stayers"] == 1.0
    assert sev["universe_membership"] == "high"
    assert out["membership"]["outside"]["top_outside_symbols"][0]["symbol"] == "SYN-10"
    assert sev["universe_lookahead"] in ("low", "moderate", "high")


def test_ml_panel_with_membership_reports_member_only_skill():
    dates = pd.bdate_range("2021-01-04", periods=80)
    rng = np.random.default_rng(3)
    rows = []
    for d_i, d in enumerate(dates):
        for j in range(8):
            y = rng.normal()
            rows.append((d.strftime("%Y-%m-%d"), f"S{j}", y, 0.5 * y + rng.normal()))
    df = pd.DataFrame(rows, columns=["date", "symbol", "label", "prediction"])
    mem = f"symbol,start,end\n" + "".join(f"S{j},{dates[0].date()},\n" for j in range(7)) + f"S7,{dates[40].date()},\n"
    out = run_pipeline(df.to_csv(index=False).encode(), "signals", None, {}, membership_raw=mem.encode())
    m = out["ml"]["membership"]
    assert m["outside"]["n_outside"] == 40 and m["skill_members_only"]["rank_ic"] > 0.2
    sev = {f["check_id"]: f["severity"] for f in out["findings"]}
    assert sev["universe_lookahead"] == "high"  # 40 of 640 rows = 6.25%
    assert sev["universe_membership"] == "unable_to_assess"  # nobody left the index


def test_membership_ignored_with_warning_for_trades():
    s = SAMPLES["high-turnover"]
    out = run_pipeline(sample_csv(s.id), s.kind, None, s.config, membership_raw=b"symbol,start\nA,2020-01-01\n")
    assert any("membership file" in w for w in out["meta"]["ingestion"]["warnings"])
