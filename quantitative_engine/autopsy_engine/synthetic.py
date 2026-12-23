"""Seeded synthetic datasets for demonstrations and tests.

EVERY dataset here is SYNTHETIC. None of it represents real market data or real investment
performance. File names and descriptions carry the word "synthetic".
"""

from __future__ import annotations

import functools
import io
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pandas as pd

START = "2012-01-02"


def _bdays(n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(START, periods=n)


def ohlcv_from_returns(r: np.ndarray, rng: np.random.Generator, start_price: float = 100.0, idx: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Build internally consistent OHLCV bars from close-to-close log returns."""
    n = r.size
    close = start_price * np.exp(np.cumsum(r))
    prev = np.concatenate(([start_price], close[:-1]))
    gap = rng.normal(0, np.abs(r).mean() * 0.3 + 1e-4, n)
    open_ = prev * np.exp(gap)
    span = np.abs(rng.normal(0, np.abs(r).mean() * 0.8 + 1e-4, n))
    high = np.maximum(open_, close) * np.exp(span)
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, np.abs(r).mean() * 0.8 + 1e-4, n)))
    vol = rng.lognormal(13.5, 0.4, n).round()
    return pd.DataFrame({"date": (idx if idx is not None else _bdays(n)).strftime("%Y-%m-%d"), "open": open_.round(4), "high": high.round(4),
                         "low": low.round(4), "close": close.round(4), "volume": vol.astype(np.int64)})


def robust_trend(seed: int = 21, n: int = 3000) -> pd.DataFrame:
    """Price with persistent drift regimes (Markov-switching drift), so trend following has a genuine,
    broad edge across parameters. Drift regimes last ~150 business days on average."""
    rng = np.random.default_rng(seed)
    state = np.empty(n)
    s = 1.0
    for t in range(n):
        if rng.random() < 1 / 150:
            s = -s
        state[t] = s
    r = 0.0012 * state + rng.normal(0, 0.009, n)
    return ohlcv_from_returns(r, rng)


def random_walk(seed: int = 11, n: int = 2500) -> pd.DataFrame:
    """Driftless random walk: any strategy edge found here is spurious by construction."""
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0, 0.012, n)
    return ohlcv_from_returns(r, rng)


def multi_asset_universe(seed: int = 31, n: int = 2000, n_symbols: int = 10) -> pd.DataFrame:
    """Long-format OHLCV panel of synthetic stocks (symbol SYN-01 ...) sharing a market factor with
    stock-specific drift regimes. Two symbols stop trading part-way through after a decline,
    the way delisted members would appear in a survivorship-free universe file, and carry a
    (synthetic) delisting return on their last bar, as CRSP-style files do."""
    rng = np.random.default_rng(seed)
    idx = _bdays(n)
    market = rng.normal(0.0002, 0.006, n)
    frames = []
    ends = {3: int(n * 0.6), 7: int(n * 0.75)}
    for k in range(n_symbols):
        state = np.empty(n)
        st = 1.0 if rng.random() < 0.5 else -1.0
        for t in range(n):
            if rng.random() < 1 / 120:
                st = -st
            state[t] = st
        r = market + 0.0008 * state + rng.normal(0, 0.011, n)
        end = ends.get(k, n)
        if end < n:
            r[end - 150:end] -= 0.003  # decline into the last bar
        f = ohlcv_from_returns(r[:end], rng, start_price=float(rng.uniform(20, 150)), idx=idx[:end])
        f.insert(1, "symbol", f"SYN-{k + 1:02d}")
        f["delisting_return"] = np.nan
        if end < n:
            f.loc[f.index[-1], "delisting_return"] = -0.35 if k == 3 else -0.30  # synthetic final delisting move
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


def multi_asset_membership(n: int = 2000, n_symbols: int = 10) -> pd.DataFrame:
    """Synthetic point-in-time index history for the multi-asset sample. The index has 14 members
    over the period: the 10 symbols in the price file, of which SYN-04 and SYN-08 are removed when
    their data ends and SYN-10 only joins after 400 bars, plus SYN-11 to SYN-14, which leave the
    index part-way through and are missing from the price file, as they would be from a universe
    built from today's survivors."""
    idx = _bdays(n)
    rows = []
    ends = {4: int(n * 0.6), 8: int(n * 0.75)}
    for k in range(1, n_symbols + 1):
        start = idx[400] if k == 10 else idx[0]
        end = idx[ends[k]] if k in ends else None
        rows.append({"symbol": f"SYN-{k:02d}", "date_added": start.strftime("%Y-%m-%d"), "date_removed": end.strftime("%Y-%m-%d") if end is not None else ""})
    for k, frac in zip(range(11, 15), (0.3, 0.45, 0.55, 0.7)):
        rows.append({"symbol": f"SYN-{k:02d}", "date_added": idx[0].strftime("%Y-%m-%d"), "date_removed": idx[int(n * frac)].strftime("%Y-%m-%d")})
    return pd.DataFrame(rows)


def leaky_ml_signals(seed: int = 41, n: int = 2000, horizon: int = 10) -> pd.DataFrame:
    """Daily rows of a synthetic ML signal with 10-day forward-return labels (overlapping, with a
    label-end column), two legitimate features, one feature that accidentally uses the next 8 days
    (a centred-window bug), and predictions from a model that fits its training rows far better
    than the held-out rows (train = first 70%, test = last 30%)."""
    rng = np.random.default_rng(seed)
    idx = _bdays(n + horizon + 60)
    r = 0.0002 + rng.normal(0, 0.01, idx.size)
    mom = pd.Series(r).rolling(20).sum().shift(1).to_numpy()  # known at t: returns up to t-1
    r[61:] += 0.04 * np.nan_to_num(mom[61:]) / 20  # weak genuine momentum
    fwd = np.array([r[t + 1: t + 1 + horizon].sum() for t in range(idx.size - horizon)])
    vol = pd.Series(r).rolling(20).std().shift(1).to_numpy()
    leak = np.array([r[t + 1: t + 9].sum() for t in range(idx.size - horizon)])
    sl = slice(60, 60 + n)
    y, m, v, lk = fwd[sl], mom[sl], vol[sl], leak[sl]
    train = np.arange(n) < int(0.7 * n)
    pred = 0.3 * (m - np.nanmean(m)) / np.nanstd(m) + rng.normal(0, 1.0, n)
    pred[train] += 2.0 * (y[train] - y.mean()) / y.std()  # memorised training labels
    return pd.DataFrame({
        "date": idx[sl].strftime("%Y-%m-%d"), "label_end": idx[61 + np.arange(n) + horizon - 1].strftime("%Y-%m-%d"),
        "forward_return_10d": y.round(6), "prediction": pred.round(5), "split": np.where(train, "train", "test"),
        "momentum_20d": m.round(6), "volatility_20d": v.round(6), "price_change_8d": lk.round(6),
    })


def ml_factor_panel(seed: int = 57, n_symbols: int = 60, n_days: int = 760, horizon: int = 5) -> pd.DataFrame:
    """Synthetic cross-sectional panel: 60 symbols x ~750 business days. Each symbol carries a slowly
    moving hidden factor that adds a small amount to its next-day return. Labels are overlapping
    5-day forward returns with a label-end column. The model's prediction is a noisy reading of the
    factor, estimated on the first 60% of dates (train) and applied to the rest (test). Features:
    a noisy factor reading, 60-day momentum and 20-day volatility, all computed from data up to t."""
    rng = np.random.default_rng(seed)
    idx = _bdays(n_days + horizon + 61)
    T = idx.size
    f = np.zeros((T, n_symbols))
    f[0] = rng.normal(size=n_symbols)
    for t in range(1, T):  # AR(1) with unit stationary variance
        f[t] = 0.98 * f[t - 1] + np.sqrt(1 - 0.98**2) * rng.normal(size=n_symbols)
    r = 0.0003 + 0.02 * rng.normal(size=(T, n_symbols))
    r[1:] += 0.0005 * f[:-1]  # factor known at t-1 lifts return on t
    csum = np.vstack([np.zeros(n_symbols), np.cumsum(r, axis=0)])
    fwd = csum[np.arange(T - horizon) + 1 + horizon] - csum[np.arange(T - horizon) + 1]  # r[t+1..t+h]
    mom = pd.DataFrame(r).rolling(60).sum().to_numpy()  # known at t: returns up to t
    vol = pd.DataFrame(r).rolling(20).std().to_numpy()
    sl = np.arange(61, 61 + n_days)
    rows = []
    split_at = int(0.6 * n_days)
    noise_f = 0.6 * rng.normal(size=(T, n_symbols))
    noise_p = 1.0 * rng.normal(size=(T, n_symbols))
    for k, t in enumerate(sl.tolist()):
        part = "train" if k < split_at else "test"
        for j in range(n_symbols):
            rows.append((idx[t].strftime("%Y-%m-%d"), f"SYN-{j + 1:02d}", idx[t + horizon].strftime("%Y-%m-%d"), round(float(fwd[t, j]), 6),
                         round(float(f[t, j] + noise_p[t, j]), 5), part, round(float(f[t, j] + noise_f[t, j]), 5), round(float(mom[t, j]), 6), round(float(vol[t, j]), 6)))
    return pd.DataFrame(rows, columns=["date", "symbol", "label_end", "forward_return_5d", "prediction", "split", "value_score", "momentum_60d", "volatility_20d"])


def high_turnover_trades(seed: int = 3, n: int = 1800) -> pd.DataFrame:
    """Intraday-style trade log with a tiny gross edge (~2 bps) and zero costs recorded."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2021-01-04", periods=n // 3 + 5)
    rows = []
    for i in range(n):
        d = days[i // 3]
        et = d + pd.Timedelta(hours=9, minutes=35) + pd.Timedelta(minutes=int(rng.integers(0, 300)))
        xt = et + pd.Timedelta(minutes=int(rng.integers(5, 60)))
        px = 50 + 10 * np.sin(i / 200) + rng.normal(0, 0.5)
        side = "long" if rng.random() < 0.5 else "short"
        move = rng.normal(0.0002, 0.0025)  # +2 bps mean per trade, 25 bps noise
        px = round(px, 4)
        xp = round(px * (1 + move) if side == "long" else px * (1 - move), 4)
        qty = 1000
        pnl = (xp - px) * qty * (1 if side == "long" else -1)
        rows.append({"Trade ID": f"T{i + 1:05d}", "Symbol": "SYNTH-A", "Entry Time": et.strftime("%Y-%m-%d %H:%M"), "Exit Time": xt.strftime("%Y-%m-%d %H:%M"),
                     "Side": side, "Quantity": qty, "Entry Price": round(px, 4), "Exit Price": round(xp, 4), "Commission": 0.0, "Slippage": 0.0, "Net P&L": round(pnl, 2)})
    return pd.DataFrame(rows)


def severe_drawdown_returns(seed: int = 5, n: int = 2520) -> pd.DataFrame:
    """Short-volatility style returns: steady small gains with rare violent losses (negative skew)."""
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0009, 0.004, n)
    crash_days = rng.choice(np.arange(200, n), size=6, replace=False)
    for c in crash_days:
        k = int(rng.integers(3, 8))
        r[c : c + k] += rng.normal(-0.045, 0.02, min(k, n - c))
    bench = rng.normal(0.0003, 0.011, n) + 0.2 * (r - r.mean())
    return pd.DataFrame({"date": _bdays(n).strftime("%Y-%m-%d"), "strategy_return": r.round(6), "benchmark_return": bench.round(6)})


def regime_dependent_returns(seed: int = 9, n: int = 2520) -> pd.DataFrame:
    """Returns that are flat-to-negative except for one exceptional ~9-month burst."""
    rng = np.random.default_rng(seed)
    r = rng.normal(-0.0002, 0.008, n)
    burst = slice(1310, 1500)
    r[burst] += 0.004
    bench = rng.normal(0.0003, 0.010, n)
    bench[burst] += rng.normal(0.0, 0.012, 190)  # burst coincides with a high-volatility market period
    return pd.DataFrame({"date": _bdays(n).strftime("%Y-%m-%d"), "strategy_return": r.round(6), "benchmark_return": bench.round(6)})


RANK_N, RANK_SYMBOLS = 2000, 40
RANK_JOINERS = {5: 500, 12: 800, 19: 1100, 26: 1300, 33: 1500}  # symbol number -> bar it joins the index
RANK_DELISTERS = {8: (900, -0.40), 15: (1150, -0.30), 22: (1400, -0.50), 29: (1600, -0.35), 36: (1750, -0.30), 40: (1850, -0.45)}


def ranking_universe(seed: int = 61, n: int = RANK_N, n_symbols: int = RANK_SYMBOLS) -> pd.DataFrame:
    """Long-format OHLCV panel of 40 synthetic stocks (SYN-R01 ...) for a monthly momentum ranking.
    Stock-specific drift regimes that persist for about 200 bars give a weak, genuine momentum
    effect. Five stocks rally strongly in the 180 bars before they join the index (see
    ``ranking_membership``), the way index additions often follow a run-up, and six decline and
    stop trading with a (synthetic) delisting return on their last bar."""
    rng = np.random.default_rng(seed)
    idx = _bdays(n)
    market = rng.normal(0.0002, 0.007, n)
    frames = []
    for k in range(1, n_symbols + 1):
        state = np.empty(n)
        st = 1.0 if rng.random() < 0.5 else -1.0
        for t in range(n):
            if rng.random() < 1 / 200:
                st = -st
            state[t] = st
        r = market + 0.0005 * state + rng.normal(0, 0.014, n)
        if k in RANK_JOINERS:
            j = RANK_JOINERS[k]
            r[j - 180:j] += 0.0035  # pre-inclusion run-up
        end = n
        if k in RANK_DELISTERS:
            end = RANK_DELISTERS[k][0]
            r[end - 200:end] -= 0.003
        f = ohlcv_from_returns(r[:end], rng, start_price=float(rng.uniform(20, 150)), idx=idx[:end])
        f.insert(1, "symbol", f"SYN-R{k:02d}")
        f["delisting_return"] = np.nan
        if k in RANK_DELISTERS:
            f.loc[f.index[-1], "delisting_return"] = RANK_DELISTERS[k][1]
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


def ranking_membership(n: int = RANK_N, n_symbols: int = RANK_SYMBOLS) -> pd.DataFrame:
    """Synthetic point-in-time index history for ``ranking_universe``: 35 stocks are members from the
    start; five join later (after their run-up); the six that stop trading are removed on the
    calendar bar after their last bar. Every member is present in the price file."""
    idx = _bdays(n)
    rows = []
    for k in range(1, n_symbols + 1):
        start = idx[RANK_JOINERS[k]] if k in RANK_JOINERS else idx[0]
        end = idx[RANK_DELISTERS[k][0]] if k in RANK_DELISTERS else None
        rows.append({"symbol": f"SYN-R{k:02d}", "date_added": start.strftime("%Y-%m-%d"), "date_removed": end.strftime("%Y-%m-%d") if end is not None else ""})
    return pd.DataFrame(rows)


@dataclass(frozen=True)
class Sample:
    id: str
    title: str
    description: str
    expected_story: str
    kind: str  # trades | ohlcv | returns | signals
    filename: str
    build: Callable[[], pd.DataFrame]
    config: dict[str, Any]
    membership: Callable[[], pd.DataFrame] | None = None  # optional point-in-time index membership file


SAMPLES: dict[str, Sample] = {
    "robust-trend": Sample(
        "robust-trend", "Synthetic: robust trend follower",
        "SMA crossover on a synthetic price series with persistent drift regimes, 5 bps commission + 5 bps slippage per side, with a parameter grid.",
        "Edge holds across neighbouring parameters and out-of-sample folds; costs absorbed.",
        "ohlcv", "synthetic_robust_trend_ohlcv.csv", robust_trend,
        {"costs": {"commission_bps": 5, "slippage_bps": 5}, "prices_adjusted": True, "universe_includes_delisted": None,
         "strategy": {"name": "sma_crossover", "params": {"fast": 20, "slow": 100}, "allow_short": True,
                      "param_grid": {"fast": [10, 20, 30, 50], "slow": [80, 100, 150, 200]}}},
    ),
    "overfit-random-walk": Sample(
        "overfit-random-walk", "Synthetic: overfitted strategy",
        "RSI strategy whose parameters were chosen as the best of a 48-variant grid on a driftless random walk.",
        "Good-looking in-sample Sharpe that collapses out of sample; high PBO and low DSR.",
        "ohlcv", "synthetic_overfit_random_walk_ohlcv.csv", random_walk,
        {"costs": {"commission_bps": 2, "slippage_bps": 2}, "prices_adjusted": True,
         "strategy": {"name": "rsi", "params": {"period": 14, "lower": 15, "upper": 80, "exit": 50}, "allow_short": True,
                      "param_grid": {"period": [3, 5, 7, 10, 14, 21], "lower": [15, 20, 25, 30], "upper": [70, 80]}}},
    ),
    "multi-asset-universe": Sample(
        "multi-asset-universe", "Synthetic: multi-asset trend portfolio",
        "Donchian breakout on 10 synthetic stocks as an equal-capital portfolio; two stocks stop trading part-way through with a delisting return, as delisted members would. "
        "A synthetic index membership file shows 4 more members that left the index and are missing from the prices, and one stock traded before it joined. 5 bps commission + 5 bps slippage per side, with a parameter grid.",
        "Delisting returns are applied (the strategy was short both dropped stocks, so they add profit); profit depends on a few large moves; and the membership file exposes the missing leavers and trades before index inclusion.",
        "ohlcv", "synthetic_multi_asset_universe_ohlcv.csv", multi_asset_universe,
        {"costs": {"commission_bps": 5, "slippage_bps": 5}, "prices_adjusted": True, "universe_includes_delisted": True,
         "strategy": {"name": "donchian", "params": {"entry": 55, "exit": 20}, "allow_short": True,
                      "param_grid": {"entry": [20, 40, 55, 80], "exit": [10, 20, 30]}}},
        membership=multi_asset_membership,
    ),
    "ranking-momentum": Sample(
        "ranking-momentum", "Synthetic: monthly momentum ranking",
        "40 synthetic stocks: each month-end, hold the 8 with the best 6-month return (skipping the last month), rebalanced at the next open with 5 bps commission + 5 bps slippage. "
        "A synthetic point-in-time index file shows five stocks joining only after a strong rally and six leaving when they delist; the audit picks only members on each date. Parameter grid over lookback and portfolio size.",
        "The momentum in the data is weak: the ranking score barely predicts the next month (rank IC near zero), profit rests on a few large winners and trails buy-and-hold. Letting the same rules pick stocks before they joined the index would flatter the result considerably.",
        "ohlcv", "synthetic_ranking_momentum_ohlcv.csv", ranking_universe,
        {"costs": {"commission_bps": 5, "slippage_bps": 5}, "prices_adjusted": True, "universe_includes_delisted": True,
         "strategy": {"name": "xs_momentum", "params": {"top_n": 8, "rebalance_months": 1, "lookback": 126, "skip": 21},
                      "param_grid": {"top_n": [4, 8, 12], "lookback": [63, 126, 252]}}},
        membership=ranking_membership,
    ),
    "leaky-ml-signal": Sample(
        "leaky-ml-signal", "Synthetic: leaky ML signal",
        "Daily predictions with overlapping 10-day forward-return labels, a train/test split, and three features, one of which accidentally uses the next 8 days.",
        "Strong training skill that collapses on held-out rows; shuffled cross-validation is inflated and one feature mirrors the label.",
        "signals", "synthetic_leaky_ml_signals.csv", leaky_ml_signals,
        {"cv_folds": 5},
    ),
    "ml-factor-panel": Sample(
        "ml-factor-panel", "Synthetic: cross-sectional ML factor",
        "60 synthetic stocks over about three years: a model's daily scores with overlapping 5-day forward-return labels, a train/test split and three point-in-time features.",
        "A small but genuine cross-sectional edge that survives on held-out dates; overlapping labels and persistent features mean random-split validation would still overstate it.",
        "signals", "synthetic_ml_factor_panel.csv", ml_factor_panel,
        {"cv_folds": 5},
    ),
    "high-turnover": Sample(
        "high-turnover", "Synthetic: high-turnover scalper",
        "1,800 short-holding trades with a ~2 bps average gross edge and no commission or slippage recorded.",
        "Profitable on paper; the edge disappears at a few basis points of realistic cost.",
        "trades", "synthetic_high_turnover_trades.csv", high_turnover_trades,
        {"initial_capital": 100000, "claimed": {"win_rate": 0.53}},
    ),
    "severe-drawdown": Sample(
        "severe-drawdown", "Synthetic: short-volatility return stream",
        "Daily returns with steady small gains punctuated by rare crash episodes, plus a synthetic benchmark.",
        "Attractive Sharpe on most windows, but severe drawdowns and negative skew.",
        "returns", "synthetic_severe_drawdown_returns.csv", severe_drawdown_returns,
        {"claimed": {"sharpe": 2.4, "max_drawdown": -0.12}},
    ),
    "regime-dependent": Sample(
        "regime-dependent", "Synthetic: regime-dependent strategy",
        "Daily returns that are flat or negative in most years, with one exceptional burst.",
        "Almost all of the profit comes from one period; removing the best months erases it.",
        "returns", "synthetic_regime_dependent_returns.csv", regime_dependent_returns,
        {},
    ),
}


@functools.lru_cache(maxsize=None)
def sample_csv(sample_id: str) -> bytes:
    """The sample's CSV bytes. Generation is deterministic, so the bytes are built once per process."""
    s = SAMPLES[sample_id]
    buf = io.StringIO()
    s.build().to_csv(buf, index=False)
    return buf.getvalue().encode()


@functools.lru_cache(maxsize=None)
def sample_membership_csv(sample_id: str) -> bytes | None:
    s = SAMPLES[sample_id]
    if s.membership is None:
        return None
    buf = io.StringIO()
    s.membership().to_csv(buf, index=False)
    return buf.getvalue().encode()
