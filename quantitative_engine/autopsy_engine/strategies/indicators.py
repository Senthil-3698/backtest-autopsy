"""Causal technical indicators. Every value at index t uses data at or before t only."""

from __future__ import annotations

import pandas as pd


def sma(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(int(n), min_periods=int(n)).mean()


def ema(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(span=int(n), adjust=False, min_periods=int(n)).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's RSI (exponential smoothing with alpha = 1/n)."""
    d = close.diff()
    up = d.clip(lower=0.0)
    dn = (-d).clip(lower=0.0)
    au = up.ewm(alpha=1.0 / n, adjust=False, min_periods=int(n)).mean()
    ad = dn.ewm(alpha=1.0 / n, adjust=False, min_periods=int(n)).mean()
    rs = au / ad
    out = 100.0 - 100.0 / (1.0 + rs)
    return out.where(ad > 0, 100.0).where(au.notna())


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[pd.Series, pd.Series]:
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=int(signal), adjust=False, min_periods=int(signal)).mean()
    return line, sig


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0) -> tuple[pd.Series, pd.Series, pd.Series]:
    mid = sma(close, n)
    sd = close.rolling(int(n), min_periods=int(n)).std(ddof=0)
    return mid - k * sd, mid, mid + k * sd


def zscore(close: pd.Series, n: int) -> pd.Series:
    m = sma(close, n)
    sd = close.rolling(int(n), min_periods=int(n)).std(ddof=1)
    return (close - m) / sd
