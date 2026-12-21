import pytest
from fastapi.testclient import TestClient

from backtest_autopsy.api import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_metrics_endpoint_returns_computed_metrics() -> None:
    response = client.post(
        "/api/v1/metrics",
        json={"returns": [0.10, -0.10], "periods_per_year": 2},
    )
    assert response.status_code == 200
    assert response.json()["total_return"] == pytest.approx(-0.01)
    assert response.json()["max_drawdown"] == pytest.approx(-0.1)


def test_metrics_endpoint_rejects_returns_below_total_loss() -> None:
    response = client.post("/api/v1/metrics", json={"returns": [-1.01]})
    assert response.status_code == 422
