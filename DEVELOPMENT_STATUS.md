# Development Status

**Stage:** repository foundation / early development. No production release is available.

## Implemented

- Public MIT-licensed repository and project documentation.
- FastAPI `GET /health` and `POST /api/v1/metrics` endpoints.
- Pure-function metrics for total return, annualized return, annualized volatility, Sharpe ratio, and maximum drawdown, with input checks and focused tests.
- Next.js static status page, local Docker Compose services, and GitHub Actions CI.

## Not implemented

No backtest ingestion or execution, transaction-cost analysis, walk-forward or out-of-sample validation, Monte Carlo analysis, parameter sensitivity, overfitting/bias diagnostics, PBO, DSR, dashboard analytics, PDF reports, authentication, user data storage, or PostgreSQL integration.

## Release readiness

Not production-ready. No data uploads, production deployment configuration, authentication/authorization, database migrations, or operational monitoring are provided. See `SECURITY.md`, `TECHNICAL_METHODOLOGY.md`, and `ROADMAP.md`.
