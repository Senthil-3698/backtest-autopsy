import math

import pytest

from backtest_autopsy.metrics import performance_metrics


def test_performance_metrics_match_hand_calculated_values() -> None:
    metrics = performance_metrics([0.10, -0.10], periods_per_year=2)

    assert metrics["observations"] == 2
    assert metrics["total_return"] == pytest.approx(-0.01)
    assert metrics["annualized_return"] == pytest.approx(-0.01)
    assert metrics["annualized_volatility"] == pytest.approx(0.20)
    assert metrics["sharpe_ratio"] == pytest.approx(0.0)
    assert metrics["max_drawdown"] == pytest.approx(-0.10)


def test_single_observation_has_undefined_sample_statistics() -> None:
    metrics = performance_metrics([0.05])
    assert metrics["annualized_volatility"] is None
    assert metrics["sharpe_ratio"] is None


def test_total_loss_has_minus_one_annualized_return() -> None:
    metrics = performance_metrics([-1.0])
    assert metrics["annualized_return"] == -1.0
    assert metrics["max_drawdown"] == -1.0


@pytest.mark.parametrize(
    "values,kwargs",
    [([], {}), ([float("nan")], {}), ([-1.01], {}), ([0.1], {"periods_per_year": 0})],
)
def test_invalid_inputs_are_rejected(values: list[float], kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        performance_metrics(values, **kwargs)


def test_zero_volatility_makes_sharpe_undefined() -> None:
    metrics = performance_metrics([0.01, 0.01])
    assert metrics["sharpe_ratio"] is None
    assert math.isclose(metrics["annualized_volatility"], 0.0)
