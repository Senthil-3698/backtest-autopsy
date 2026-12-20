"""HTTP API for the initial Backtest Autopsy calculation baseline."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from backtest_autopsy.metrics import performance_metrics

app = FastAPI(
    title="Backtest Autopsy API",
    description="Early-development API for basic periodic-return metrics.",
    version="0.1.0",
)


class MetricsRequest(BaseModel):
    returns: list[float] = Field(min_length=1)
    periods_per_year: int = Field(default=252, gt=0)
    risk_free_rate: float = 0.0


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/metrics")
def calculate_metrics(request: MetricsRequest) -> dict[str, float | int | None]:
    try:
        return performance_metrics(
            request.returns,
            periods_per_year=request.periods_per_year,
            risk_free_rate=request.risk_free_rate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
