"""Built-in strategy definitions.

A strategy maps OHLCV bars to a TARGET POSITION per bar in {-1, 0, +1}, decided at the bar's
close using information up to and including that close. The simulator executes the target at
the NEXT bar's open, so no strategy can trade on information it could not have had.

To add a strategy: write ``fn(bars, params, allow_short) -> np.ndarray`` and register it in
``STRATEGIES`` with its default parameters and a description.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from autopsy_engine.strategies import indicators as ind

SignalFn = Callable[[pd.DataFrame, dict[str, float], bool], np.ndarray]


def _regime(cond_long: pd.Series, cond_short: pd.Series, allow_short: bool) -> np.ndarray:
    pos = np.where(cond_long.fillna(False).to_numpy(), 1.0, 0.0)
    if allow_short:
        pos = np.where(cond_short.fillna(False).to_numpy(), -1.0, pos)
    return pos


def _stateful(enter_long: np.ndarray, exit_long: np.ndarray, enter_short: np.ndarray, exit_short: np.ndarray, allow_short: bool) -> np.ndarray:
    n = enter_long.size
    pos = np.zeros(n)
    cur = 0.0
    for t in range(n):
        if cur == 1.0 and exit_long[t]:
            cur = 0.0
        elif cur == -1.0 and exit_short[t]:
            cur = 0.0
        if cur == 0.0:
            if enter_long[t]:
                cur = 1.0
            elif allow_short and enter_short[t]:
                cur = -1.0
        pos[t] = cur
    return pos


def _b(s: pd.Series) -> np.ndarray:
    return s.fillna(False).to_numpy(dtype=bool)


def sma_crossover(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    f, s = ind.sma(bars["close"], int(p["fast"])), ind.sma(bars["close"], int(p["slow"]))
    return _regime(f > s, f < s, allow_short)


def ema_crossover(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    f, s = ind.ema(bars["close"], int(p["fast"])), ind.ema(bars["close"], int(p["slow"]))
    return _regime(f > s, f < s, allow_short)


def rsi_strategy(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    r = ind.rsi(bars["close"], int(p["period"]))
    lo, hi, ex = p["lower"], p["upper"], p.get("exit", 50.0)
    return _stateful(_b(r < lo), _b(r > ex), _b(r > hi), _b(r < ex), allow_short)


def macd_strategy(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    line, sig = ind.macd(bars["close"], int(p["fast"]), int(p["slow"]), int(p["signal"]))
    return _regime(line > sig, line < sig, allow_short)


def bollinger_strategy(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    c = bars["close"]
    lo, mid, hi = ind.bollinger(c, int(p["window"]), float(p["k"]))
    return _stateful(_b(c < lo), _b(c >= mid), _b(c > hi), _b(c <= mid), allow_short)


def donchian_strategy(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    c = bars["close"]
    n_in, n_out = int(p["entry"]), int(p["exit"])
    upper = bars["high"].rolling(n_in).max().shift(1)  # channel from PRIOR bars only
    lower = bars["low"].rolling(n_in).min().shift(1)
    exit_lo = bars["low"].rolling(n_out).min().shift(1)
    exit_hi = bars["high"].rolling(n_out).max().shift(1)
    return _stateful(_b(c > upper), _b(c < exit_lo), _b(c < lower), _b(c > exit_hi), allow_short)


def momentum_strategy(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    lb = int(p["lookback"])
    mom = bars["close"] / bars["close"].shift(lb) - 1.0
    th = float(p.get("threshold", 0.0))
    return _regime(mom > th, mom < -th, allow_short)


def mean_reversion_strategy(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    z = ind.zscore(bars["close"], int(p["window"]))
    e, x = float(p["z_entry"]), float(p["z_exit"])
    return _stateful(_b(z < -e), _b(z > -x), _b(z > e), _b(z < x), allow_short)


@dataclass(frozen=True)
class StrategySpec:
    fn: SignalFn
    defaults: dict[str, float]
    description: str
    integer_params: tuple[str, ...]
    constraints: Callable[[dict[str, float]], str | None] = lambda p: None


def _fast_slow(p: dict[str, float]) -> str | None:
    return "fast must be smaller than slow" if p["fast"] >= p["slow"] else None


STRATEGIES: dict[str, StrategySpec] = {
    "sma_crossover": StrategySpec(sma_crossover, {"fast": 20, "slow": 100}, "Long when fast SMA > slow SMA (short when below, if enabled).", ("fast", "slow"), _fast_slow),
    "ema_crossover": StrategySpec(ema_crossover, {"fast": 12, "slow": 50}, "Long when fast EMA > slow EMA (short when below, if enabled).", ("fast", "slow"), _fast_slow),
    "rsi": StrategySpec(rsi_strategy, {"period": 14, "lower": 30, "upper": 70, "exit": 50}, "Wilder RSI mean reversion: enter long below 'lower', exit above 'exit'.", ("period",),
                        lambda p: "need lower < exit < upper" if not (p["lower"] < p.get("exit", 50) < p["upper"]) else None),
    "macd": StrategySpec(macd_strategy, {"fast": 12, "slow": 26, "signal": 9}, "Long when MACD line > signal line.", ("fast", "slow", "signal"), _fast_slow),
    "bollinger": StrategySpec(bollinger_strategy, {"window": 20, "k": 2.0}, "Enter long below lower band, exit at middle band.", ("window",)),
    "donchian": StrategySpec(donchian_strategy, {"entry": 55, "exit": 20}, "Breakout above prior N-bar high; exit below prior M-bar low.", ("entry", "exit")),
    "momentum": StrategySpec(momentum_strategy, {"lookback": 126, "threshold": 0.0}, "Time-series momentum: long when trailing return > threshold.", ("lookback",)),
    "mean_reversion": StrategySpec(mean_reversion_strategy, {"window": 20, "z_entry": 2.0, "z_exit": 0.5}, "Z-score mean reversion around rolling mean.", ("window",),
                                   lambda p: "z_exit must be below z_entry" if p["z_exit"] >= p["z_entry"] else None),
}


def resolve_params(name: str, params: dict[str, float] | None) -> dict[str, float]:
    spec = STRATEGIES[name]
    p = {**spec.defaults, **(params or {})}
    unknown = set(p) - set(spec.defaults)
    if unknown:
        raise ValueError(f"Unknown parameters for {name}: {sorted(unknown)}")
    for k in spec.integer_params:
        if p[k] < 1 or abs(p[k] - round(p[k])) > 1e-9:
            raise ValueError(f"{k} must be a positive integer")
        p[k] = float(round(p[k]))
    err = spec.constraints(p)
    if err:
        raise ValueError(f"Invalid parameters for {name}: {err}")
    return p


def generate_targets(name: str, bars: pd.DataFrame, params: dict[str, float], allow_short: bool) -> np.ndarray:
    return STRATEGIES[name].fn(bars, resolve_params(name, params), allow_short)
