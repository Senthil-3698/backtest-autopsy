"""Live Check: matching a real account's trades to its backtest and splitting the profit gap."""

from __future__ import annotations

import pandas as pd
import pytest

from autopsy_engine import bias, livecheck
from autopsy_engine.autopsy import run_pipeline


def _trades(rows: list[dict[str, object]]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["entry_time"] = pd.to_datetime(df["entry_time"])
    df["exit_time"] = df["entry_time"] + pd.Timedelta(hours=4)
    return df


def _row(day: int, symbol: str = "EURUSD", entry: float = 100.0, exit_: float = 101.0, size: float = 2.0, cost: float = 0.0,
         shift_minutes: int = 0, direction: str = "long") -> dict[str, object]:
    sign = 1 if direction == "long" else -1
    gross = (exit_ - entry) * size * sign
    return {"symbol": symbol, "direction": direction, "entry_time": pd.Timestamp("2024-01-01 09:00") + pd.Timedelta(days=day, minutes=shift_minutes),
            "entry_price": entry, "exit_price": exit_, "size": size, "gross_pnl": gross, "net_pnl": gross - cost}


def _check(bt: list[dict], live: list[dict]) -> tuple[dict, str]:
    res = livecheck.analyse(_trades(bt), _trades(live))
    return res, bias.check_live(res).severity.value


BT = [_row(d) for d in range(30)]  # each earns (101 - 100) x 2 = 2


def test_hand_calculated_gap_adds_up() -> None:
    # Half size (scale 0.5); entries 0.1 worse; 0.05 commission; days 28 (missed) and one extra short on day 3.
    live = [_row(d, entry=100.1, size=1.0, cost=0.05, shift_minutes=2) for d in range(30) if d != 28]
    live.append(_row(3, direction="short", entry=100.0, exit_=101.5, size=1.0, shift_minutes=200))
    res, sev = _check(BT, live)
    assert (res["backtest_trades"], res["matched"], res["missed"], res["extra"]) == (30, 29, 1, 1)
    assert res["size_scale"] == pytest.approx(0.5)
    assert res["expected_net"] == pytest.approx(30.0)          # 0.5 x 30 x 2
    assert res["gap"] == pytest.approx({"missed_trades": -1.0, "extra_trades": -1.5, "price_differences": -2.9,  # 29 x (0.9 - 1.0)
                                        "size_differences": 0.0, "cost_differences": -1.45})
    assert res["live_net"] - res["expected_net"] == pytest.approx(sum(res["gap"].values()))
    assert res["execution_shortfall_share"] == pytest.approx((2.9 + 1.45) / 29)   # 15% of the matched 29
    assert res["median_entry_slippage_bps"] == pytest.approx(10.0)                 # 0.1 on 100
    assert sev == "low"


def test_an_exact_follower_has_no_issue_and_a_broker_suffix_is_ignored() -> None:
    res, sev = _check(BT, [_row(d, symbol="EURUSD.m") for d in range(30)])
    assert res["matched"] == 30 and sum(res["gap"].values()) == pytest.approx(0.0) and sev == "none_detected"


@pytest.mark.parametrize("taken,expected", [(30, "none_detected"), (27, "low"), (22, "moderate"), (15, "high")])
def test_severity_follows_the_share_of_trades_taken(taken: int, expected: str) -> None:
    keep = [0, 29] + list(range(1, 29))
    assert _check(BT, [BT[d] for d in sorted(keep[:taken])])[1] == expected


def test_a_clock_difference_is_reported() -> None:
    res, sev = _check(BT, [_row(d, shift_minutes=180) for d in range(30)])
    assert res["clock_offset_hours"] == 3 and res["matched"] == 0 and sev == "high"
    assert "+3 hours" in bias.check_live(res).plain_english


def test_no_shared_dates_is_unable_and_says_what_to_do() -> None:
    res, sev = _check(BT, [_row(d) for d in range(100, 130)])
    assert sev == "unable_to_assess" and "Run the backtest again" in res["reason"]


def _csv(rows: list[dict]) -> bytes:
    return _trades(rows).rename(columns={"size": "quantity"}).to_csv(index=False).encode()


def test_pipeline_attaches_the_comparison_only_when_a_live_file_is_given() -> None:
    out = run_pipeline(_csv(BT), None, None, {"n_simulations": 100}, live_raw=_csv(BT[:24]))
    assert out["live_check"]["matched"] == 24 and out["live_check"]["file"]["rows_usable"] == 24
    assert any(f["check_id"] == "live_check" for f in out["findings"])
    plain = run_pipeline(_csv(BT), None, None, {"n_simulations": 100})
    assert "live_check" not in plain and not any(f["check_id"] == "live_check" for f in plain["findings"])
    assert any("No live account file" in x for x in plain["limitations"])
    same = run_pipeline(_csv(BT), None, None, {"n_simulations": 100}, live_raw=_csv(BT))
    assert "same file" in same["live_check"]["reason"]


def test_worse_prices_are_named_even_when_the_backtest_made_no_profit() -> None:
    flat = [_row(d, exit_=100.0) for d in range(30)]
    res, sev = _check(flat, [_row(d, entry=100.1, exit_=100.0) for d in range(30)])
    assert res["execution_shortfall_share"] is None and res["execution_shortfall"] == pytest.approx(6.0)  # 30 x 0.1 x 2
    assert sev == "low" and "6.00 behind" in bias.check_live(res).plain_english
