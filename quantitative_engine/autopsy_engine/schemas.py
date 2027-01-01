"""Shared types: findings, severities, outcome labels and analysis configuration."""

from __future__ import annotations

import math
from datetime import date
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, model_validator, ConfigDict, Field, field_validator


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MODERATE = "moderate"
    LOW = "low"
    NONE_DETECTED = "none_detected"  # "No issue detected within tested scope"
    UNABLE = "unable_to_assess"

    @property
    def label(self) -> str:
        return {
            "critical": "Critical concern",
            "high": "High concern",
            "moderate": "Moderate concern",
            "low": "Low concern",
            "none_detected": "No issue detected within tested scope",
            "unable_to_assess": "Unable to assess",
        }[self.value]


class OutcomeLabel(str, Enum):
    STRONG = "Strong Evidence"
    CONDITIONAL = "Conditional Evidence"
    WEAK = "Weak Evidence"
    HIGH_CONCERNS = "High Integrity Concerns"
    INSUFFICIENT = "Insufficient Evidence"


class Dimension(str, Enum):
    DATA_INTEGRITY = "data_integrity"
    REPRODUCIBILITY = "reproducibility"
    STATISTICAL_RELIABILITY = "statistical_reliability"
    RISK_QUALITY = "risk_quality"
    EXECUTION_REALISM = "execution_realism"
    OOS_ROBUSTNESS = "oos_robustness"
    PARAMETER_STABILITY = "parameter_stability"
    BIAS_EXPOSURE = "bias_exposure"


DIMENSION_LABELS: dict[Dimension, str] = {
    Dimension.DATA_INTEGRITY: "Data integrity",
    Dimension.REPRODUCIBILITY: "Reproducibility",
    Dimension.STATISTICAL_RELIABILITY: "Statistical reliability",
    Dimension.RISK_QUALITY: "Risk quality",
    Dimension.EXECUTION_REALISM: "Execution realism",
    Dimension.OOS_ROBUSTNESS: "Out-of-sample robustness",
    Dimension.PARAMETER_STABILITY: "Parameter stability",
    Dimension.BIAS_EXPOSURE: "Bias exposure",
}


class Finding(BaseModel):
    """One diagnostic result. Every finding carries evidence and limitations."""

    model_config = ConfigDict(use_enum_values=False)

    check_id: str
    title: str
    category: str
    dimension: Dimension
    severity: Severity
    technical: str
    plain_english: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    significance: str = ""
    limitations: str = ""
    # Narrows "No issue detected" when the check saw only part of what it asks about; shown with the label.
    scope: str = ""

    @property
    def label(self) -> str:
        if self.scope and self.severity == Severity.NONE_DETECTED:
            return f"No issue detected {self.scope}"
        return self.severity.label

    @field_validator("evidence")
    @classmethod
    def _finite(cls, v: dict[str, Any]) -> dict[str, Any]:
        return {k: clean_number(x) for k, x in v.items()}


def clean_number(x: Any) -> Any:
    """Convert numpy scalars to Python, and non-finite floats to None (JSON-safe)."""
    try:
        import numpy as np

        if isinstance(x, np.generic):
            x = x.item()
    except ImportError:  # pragma: no cover
        pass
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


class CostConfig(BaseModel):
    commission_bps: float = Field(0.0, ge=0, le=1000, description="Per-side commission in basis points of notional")
    slippage_bps: float = Field(0.0, ge=0, le=1000, description="Per-side slippage in basis points of price")
    fixed_per_trade: float = Field(0.0, ge=0, description="Fixed currency commission per fill")


class ClaimedMetrics(BaseModel):
    """Performance figures the strategy author reports. Used for verification only."""

    total_return: float | None = None
    cagr: float | None = None
    sharpe: float | None = None
    sortino: float | None = None
    max_drawdown: float | None = None  # negative fraction, e.g. -0.12
    win_rate: float | None = None
    profit_factor: float | None = None
    n_trades: int | None = None


class StrategyConfig(BaseModel):
    name: Literal[
        "sma_crossover",
        "ema_crossover",
        "rsi",
        "macd",
        "bollinger",
        "donchian",
        "momentum",
        "mean_reversion",
        "xs_momentum",
        "xs_low_volatility",
        "xs_reversal",
    ]
    params: dict[str, float] = Field(default_factory=dict)
    allow_short: bool = False
    position_fraction: float = Field(1.0, gt=0, le=1.0)
    weighting: Literal["equal", "inverse_volatility", "rank"] = Field(
        "equal", description="Ranking portfolios only: how each leg's capital is split among the selected symbols"
    )
    vol_lookback: int = Field(63, ge=5, le=756, description="Bars of daily log returns for inverse-volatility weights")

    @model_validator(mode="after")
    def _weighting_only_for_ranking(self) -> "StrategyConfig":
        if self.weighting != "equal" and not self.name.startswith("xs_"):
            raise ValueError("weighting applies to cross-sectional ranking strategies only (xs_*); per-symbol strategies use equal-capital sleeves")
        return self
    param_grid: dict[str, list[float]] | None = Field(
        None, description="Optional grid for sensitivity, walk-forward, PBO and DSR"
    )


class AnalysisConfig(BaseModel):
    risk_free_rate: float = Field(0.0, ge=-0.05, le=0.5, description="Annual risk-free rate")
    periods_per_year: float | None = Field(None, gt=0, description="Override inferred sampling frequency")
    initial_capital: float = Field(100_000.0, gt=0)
    costs: CostConfig = Field(default_factory=CostConfig)
    var_level: float = Field(0.95, gt=0.5, lt=1.0)
    rolling_window: int = Field(63, ge=5, le=2520)
    n_simulations: int = Field(1000, ge=100, le=20000)
    seed: int = 20261221
    n_trials_tested: int | None = Field(None, ge=1, description="Strategy variants tried before this one (for DSR)")
    trial_sharpe_variance: float | None = Field(None, ge=0, description="Variance of per-period Sharpe across trials (for DSR)")
    last_changed: date | None = Field(None, description="Date the strategy's rules or settings were last changed; results after it are compared with results up to it")
    live_match_minutes: int = Field(60, ge=1, le=1440, description="Live Check: a live trade matches a backtest trade opened within this many minutes")
    universe_includes_delisted: bool | None = None
    prices_adjusted: bool | None = None
    claimed: ClaimedMetrics = Field(default_factory=ClaimedMetrics)
    strategy: StrategyConfig | None = None
    split_fraction: float = Field(0.7, ge=0.5, le=0.9, description="Share of history in the earlier part of the early/late stability check")
    declared_synthetic: bool | None = Field(None, description="User's own statement that the uploaded data are synthetic (true) or not (false); shown in the report, never verified")
    walk_forward_folds: int = Field(5, ge=2, le=20)
    label_horizon: int = Field(1, ge=1, le=2520, description="ML signals: rows each label spans when no label-end column is mapped")
    cv_folds: int = Field(5, ge=3, le=20, description="ML signals: folds for the cross-validation leakage probe")
    pbo_blocks: int = Field(10, ge=4, le=16)
    ml_probe_max_rows: int = Field(20_000, ge=1_000, le=100_000, description="ML panels: rows used by the k-NN leakage probe (whole symbols are sampled above this; cost is quadratic)")
    selected_trial: str | None = Field(None, max_length=200, description="Column of the uploaded trial grid that is the strategy being audited")
