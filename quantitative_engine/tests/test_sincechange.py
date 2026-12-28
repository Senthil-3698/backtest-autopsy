"""Before-and-after comparison around the date a strategy was last changed."""

from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pandas as pd
import pytest

from autopsy_engine import bias, sincechange
from autopsy_engine.autopsy import run_pipeline

CUT = dt.date(2024, 1, 20)


def _returns(before: list[float], after: list[float]) -> pd.Series:
    r = before + after
    return pd.Series(r, index=pd.date_range("2024-01-01", periods=len(r), freq="D"))


def _check(before: list[float], after: list[float], ppy: float = 1.0) -> tuple[dict, str]:
    a, b = sincechange.split_returns(_returns(before, after), CUT)
    res = sincechange.analyse(a, b, CUT, ppy)
    return res, bias.check_since_change(res).severity.value


def test_hand_calculated_drop_to_nothing_is_high() -> None:
    res, sev = _check([0.02, 0.0] * 10, [0.01, -0.01] * 10)
    # before: mean 0.01, sd sqrt(20 * 0.0001 / 19) = 0.0102598; after: mean 0.
    assert res["before"]["sharpe"] == pytest.approx(0.974679, abs=1e-6)
    assert res["after"]["sharpe"] == pytest.approx(0.0, abs=1e-12)
    # Two-point symmetric data: skew 0, bias-corrected raw kurtosis 3 - 36 * 19 / 306 = 0.764706.
    var_before = (1 + (3 - 36 * 19 / 306 - 1) / 4 * 0.974679**2) / 19
    assert res["z_drop"] == pytest.approx(0.974679 / math.sqrt(var_before + 1 / 19), abs=1e-5)
    assert res["before"]["periods"] == res["after"]["periods"] == 20
    assert sev == "high"


def test_the_change_date_itself_counts_as_before() -> None:
    a, b = sincechange.split_returns(_returns([0.0] * 20, [0.0] * 5), CUT)
    assert a.index[-1].date() == CUT and len(b) == 5


@pytest.mark.parametrize("after,expected", [
    ([0.02, 0.0] * 10, "none_detected"),     # same as before
    ([0.016, -0.004] * 10, "low"),           # mean 0.006 against 0.01, same spread: 60%
    ([0.014, -0.006] * 10, "moderate"),      # 40%
])
def test_severity_follows_how_much_the_sharpe_fell(after: list[float], expected: str) -> None:
    assert _check([0.02, 0.0] * 10, after)[1] == expected


def test_a_loss_that_could_be_chance_is_only_moderate() -> None:
    # A barely positive record before cannot show a significant drop.
    res, sev = _check([0.051, -0.049] * 10, [0.049, -0.051] * 10)
    assert res["z_drop"] < 1.645 and sev == "moderate"


def test_too_little_data_or_no_date_is_unable() -> None:
    res, sev = _check([0.02, 0.0] * 10, [0.01, -0.01] * 5)
    assert not res["available"] and sev == "unable_to_assess" and "10 after" in res["reason"]
    assert bias.check_since_change(None).severity.value == "unable_to_assess"
    flat = _check([0.02, 0.0] * 10, [0.0] * 20)
    assert flat[1] == "unable_to_assess"


def _trades_csv(n: int = 120) -> bytes:
    rng = np.random.default_rng(3)
    days = pd.bdate_range("2023-01-02", periods=n)
    rows = ["entry_time,exit_time,symbol,direction,quantity,entry_price,exit_price,net_pnl"]
    for i, d in enumerate(days):
        move = (1.0 if i < 60 else -1.0) + rng.normal(0, 0.5)
        rows.append(f"{d.date()} 09:00,{d.date()} 16:00,X,long,10,100,{100 + move:.4f},{10 * move:.4f}")
    return "\n".join(rows).encode()


def test_trade_audit_splits_by_opening_date_and_flags_the_fall() -> None:
    cut = str(pd.bdate_range("2023-01-02", periods=120)[59].date())
    out = run_pipeline(_trades_csv(), None, None, {"last_changed": cut, "n_simulations": 100})
    sc = out["robustness"]["since_change"]
    assert (sc["trades_before"], sc["trades_after"]) == (60, 60)
    assert sc["before"]["sharpe"] > 0 > sc["after"]["sharpe"]
    assert next(f for f in out["findings"] if f["check_id"] == "since_change")["severity"] == "high"
    none = run_pipeline(_trades_csv(), None, None, {"n_simulations": 100})
    assert none["robustness"]["since_change"] is None
    late = run_pipeline(_trades_csv(), None, None, {"last_changed": "2030-01-01", "n_simulations": 100})
    assert "0 after it" in late["robustness"]["since_change"]["reason"]
