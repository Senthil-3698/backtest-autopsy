# Architecture

## Current shape

```text
Browser -> Next.js starter UI
                  |
Client/API caller -> FastAPI
                       |
                 in-memory metrics calculation

Docker Compose also starts PostgreSQL for local infrastructure development;
the API does not currently use it.
```

- `frontend/`: Next.js App Router, React, TypeScript, and Tailwind CSS. Current UI is a static project-status shell.
- `backend/src/backtest_autopsy/api.py`: HTTP boundary, request validation, and health route.
- `backend/src/backtest_autopsy/metrics.py`: pure return-series metric functions without database or web-framework dependencies.
- `backend/tests/`: calculation tests.
- `quantitative-engine/`: reserved for future modular research components; no engine code is currently implemented there.
- `.github/workflows/ci.yml`: backend tests and frontend type/build checks.
- `compose.yaml`: local API, frontend, and PostgreSQL services.

## Intended boundaries

The API should validate and normalize inputs, then delegate computation to pure, testable engine functions. Future data adapters, diagnostics, reports, and persistence should remain separate modules. Statistical procedures must receive explicit inputs/configuration and record assumptions and seeds when randomness is involved. Persistence and upload features require a security and privacy design before implementation.

## API baseline

- `GET /health`: process health response.
- `POST /api/v1/metrics`: computes the currently supported performance metrics for a sequence of equally spaced simple returns.

The API does not ingest brokerage data, construct trades, run backtests, or persist results.
