"""Built-in strategy definitions.

Two kinds of strategy are registered here.

- ``per_symbol``: maps one instrument's OHLCV bars to a TARGET POSITION per bar in {-1, 0, +1},
  decided at the bar's close using information up to and including that close. The simulator
  executes the target at the NEXT bar's open, so no strategy can trade on information it could
  not have had. To add one: write ``fn(bars, params, allow_short) -> np.ndarray``.
- ``ranking``: cross-sectional. A causal SCORE per symbol and bar (higher = more attractive) is
  computed from that symbol's own bars up to the close; ``strategies/ranking.py`` ranks the
  eligible symbols on each rebalance date and trades the top (and, if shorting is allowed, the
  bottom) ``top_n`` at the next bar's open. To add one: write ``score(bars, params) -> pd.Series``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from autopsy_engine.strategies import indicators as ind

SignalFn = Callable[[pd.DataFrame, dict[str, float], bool], np.ndarray]
ScoreFn = Callable[[pd.DataFrame, dict[str, float]], pd.Series]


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


# ---- cross-sectional scores (higher = ranked first). Each uses closes up to and including t.

def xs_momentum_score(bars: pd.DataFrame, p: dict[str, float]) -> pd.Series:
    """Return from ``lookback`` bars ago to ``skip`` bars ago (the classic 12-1 momentum skips the
    most recent month to avoid short-term reversal)."""
    c = bars["close"]
    return c.shift(int(p["skip"])) / c.shift(int(p["lookback"])) - 1.0


def xs_low_volatility_score(bars: pd.DataFrame, p: dict[str, float]) -> pd.Series:
    """Negative standard deviation of log returns over ``lookback`` bars (lower volatility ranks first)."""
    lr = pd.Series(np.log(bars["close"].to_numpy(dtype=float)), index=bars.index).diff()
    return -lr.rolling(int(p["lookback"]), min_periods=int(p["lookback"])).std(ddof=1)


def xs_reversal_score(bars: pd.DataFrame, p: dict[str, float]) -> pd.Series:
    """Negative trailing return over ``lookback`` bars (the biggest recent losers rank first)."""
    c = bars["close"]
    return -(c / c.shift(int(p["lookback"])) - 1.0)


def _not_per_symbol(bars: pd.DataFrame, p: dict[str, float], allow_short: bool) -> np.ndarray:
    raise ValueError("ranking strategies are cross-sectional and need a multi-symbol OHLCV file")


@dataclass(frozen=True)
class StrategySpec:
    fn: SignalFn
    defaults: dict[str, float]
    description: str
    integer_params: tuple[str, ...]
    constraints: Callable[[dict[str, float]], str | None] = lambda p: None
    kind: str = "per_symbol"  # "per_symbol" or "ranking"
    score: ScoreFn | None = None


def _ranking_common(p: dict[str, float]) -> str | None:
    if p["rebalance_months"] > 12:
        return "rebalance_months must be at most 12"
    return None


def _momentum_params(p: dict[str, float]) -> str | None:
    if p["skip"] < 0 or abs(p["skip"] - round(p["skip"])) > 1e-9:
        return "skip must be a non-negative integer"
    if p["skip"] >= p["lookback"]:
        return "skip must be smaller than lookback"
    return _ranking_common(p)


_RANK_PARAMS = ("top_n", "rebalance_months", "lookback")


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
    "xs_momentum": StrategySpec(_not_per_symbol, {"top_n": 10, "rebalance_months": 1, "lookback": 252, "skip": 21},
                                "Cross-sectional momentum: each rebalance, hold the top_n symbols by return from lookback to skip bars ago (bottom top_n short, if enabled).",
                                _RANK_PARAMS, _momentum_params, "ranking", xs_momentum_score),
    "xs_low_volatility": StrategySpec(_not_per_symbol, {"top_n": 10, "rebalance_months": 1, "lookback": 63},
                                      "Low volatility: each rebalance, hold the top_n symbols with the lowest trailing volatility (most volatile short, if enabled).",
                                      _RANK_PARAMS, _ranking_common, "ranking", xs_low_volatility_score),
    "xs_reversal": StrategySpec(_not_per_symbol, {"top_n": 10, "rebalance_months": 1, "lookback": 21},
                                "Short-term reversal: each rebalance, hold the top_n biggest losers over the lookback (biggest winners short, if enabled).",
                                _RANK_PARAMS, _ranking_common, "ranking", xs_reversal_score),
}

RANKING_STRATEGIES = tuple(k for k, v in STRATEGIES.items() if v.kind == "ranking")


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
