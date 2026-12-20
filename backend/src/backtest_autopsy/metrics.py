"""Basic metrics for equally spaced periodic simple returns."""

from collections.abc import Iterable
import math

import numpy as np


def performance_metrics(
    returns: Iterable[float],
    *,
    periods_per_year: int = 252,
    risk_free_rate: float = 0.0,
) -> dict[str, float | int | None]:
    """Calculate baseline performance metrics from periodic simple returns.

    ``risk_free_rate`` must be expressed per observation, using the same
    periodicity as ``returns``. Sample standard deviation is used.
    """
    values = np.asarray(list(returns), dtype=float)
    if values.ndim != 1 or values.size == 0:
        raise ValueError("returns must contain at least one value")
    if not np.isfinite(values).all():
        raise ValueError("returns must contain only finite values")
    if (values < -1).any():
        raise ValueError("simple returns cannot be less than -1")
    if isinstance(periods_per_year, bool) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer")
    if not math.isfinite(risk_free_rate):
        raise ValueError("risk_free_rate must be finite")

    equity = np.cumprod(1.0 + values)
    ending_equity = float(equity[-1])
    total_return = ending_equity - 1.0
    annualized_return = (
        -1.0
        if ending_equity == 0.0
        else ending_equity ** (periods_per_year / values.size) - 1.0
    )
    drawdown_path = np.concatenate(([1.0], equity))
    peaks = np.maximum.accumulate(drawdown_path)
    drawdowns = drawdown_path / peaks - 1.0

    volatility: float | None = None
    sharpe: float | None = None
    if values.size >= 2:
        periodic_volatility = float(np.std(values, ddof=1))
        volatility = periodic_volatility * math.sqrt(periods_per_year)
        if periodic_volatility > 0.0:
            sharpe = (
                float(np.mean(values) - risk_free_rate)
                / periodic_volatility
                * math.sqrt(periods_per_year)
            )

    return {
        "observations": int(values.size),
        "total_return": total_return,
        "annualized_return": annualized_return,
        "annualized_volatility": volatility,
        "sharpe_ratio": sharpe,
        "max_drawdown": float(np.min(drawdowns)),
    }
