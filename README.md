# Backtest Autopsy

> **Don't Trust the Backtest. Audit It.**

[![CI](https://github.com/Senthil-3698/backtest-autopsy/actions/workflows/ci.yml/badge.svg)](https://github.com/Senthil-3698/backtest-autopsy/actions/workflows/ci.yml)

Backtest Autopsy is an independent quantitative research platform for auditing trading strategies, validating backtest integrity, detecting statistical biases, evaluating risk, and testing strategy robustness.

**Status: early development.** This repository is a foundation, not a finished auditing product. The current backend provides a health endpoint and a small, tested performance-metrics baseline. Capabilities listed as planned are not yet available; no trading performance is represented or implied.

## Problem

A profitable historical simulation is not, by itself, evidence of a robust strategy. Data quality, execution assumptions, repeated experimentation, look-ahead and survivorship bias, and regime changes can all make backtests misleading. Backtest Autopsy aims to make the assumptions, checks, and limitations behind strategy results inspectable and reproducible.

## Current capabilities

- FastAPI health endpoint and JSON endpoint for basic metrics from periodic simple returns.
- Tested total return, annualized return, annualized volatility, Sharpe ratio, and maximum drawdown calculations, with input validation.
- Python and Next.js starter applications, Docker Compose with PostgreSQL, and CI workflows.

## Planned capabilities

Walk-forward and out-of-sample validation, transaction-cost sensitivity, Monte Carlo and parameter sensitivity analysis, overfitting diagnostics, look-ahead and survivorship-bias diagnostics, PBO and DSR where inputs permit, interactive dashboards, and PDF integrity reports. These are roadmap items, not implemented features.

## Architecture

```text
frontend/             Next.js + React + TypeScript + Tailwind CSS
backend/              FastAPI service and API tests
quantitative-engine/  Reserved for modular research and validation components
  src/backtest_autopsy/metrics.py  Initial, tested return-series metrics
  tests/                            Unit tests
.github/workflows/    Continuous integration
Docker Compose        API, frontend, and PostgreSQL development services
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for boundaries and [TECHNICAL_METHODOLOGY.md](TECHNICAL_METHODOLOGY.md) for metric definitions and assumptions.

## Technology stack

- **Frontend:** Next.js, React, TypeScript, Tailwind CSS.
- **Backend and research:** Python, FastAPI, NumPy (used by the current metrics module); Pandas, SciPy, and Statsmodels are candidates for future research modules and are intentionally not installed yet.
- **Persistence and operations:** PostgreSQL, Docker, GitHub Actions, Pytest.

Dependency ranges and rationale are declared in `frontend/package.json` and `backend/pyproject.toml`. Commit generated lockfiles when stabilizing dependency updates; avoid unreviewed transitive dependency changes.

## Getting started

### Prerequisites

Python 3.11+, Node.js 20+, npm, and (optionally) Docker with Compose.

### Backend

```bash
cd backend
python -m venv .venv
# Activate the virtual environment for your shell, then:
python -m pip install -e '.[dev]'
uvicorn backtest_autopsy.api:app --reload
```

The API is available at `http://localhost:8000`; OpenAPI docs are at `/docs`.

### Frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. The initial page is a status/roadmap shell, not a functioning analytics dashboard.

### Docker Compose

From the repository root, copy `.env.example` to `.env` and run:

```bash
docker compose up --build
```

The API is at `http://localhost:8000`, the frontend at `http://localhost:3000`, and PostgreSQL is exposed on `localhost:5432` for local development. Do not expose the database port or use the example credentials in a public or production environment. The current API does not connect to or persist data in PostgreSQL.

## Usage example

Submit periodic simple returns to the current metrics endpoint:

```bash
curl -X POST http://localhost:8000/api/v1/metrics \
  -H 'Content-Type: application/json' \
  -d '{"returns": [0.01, -0.02, 0.015], "periods_per_year": 252, "risk_free_rate": 0.0}'
```

Returns are decimal simple returns for equally spaced periods (for example, `0.01` means 1%). This endpoint is a calculation primitive, not a complete backtest verifier. See the methodology document for definitions and caveats.

## Testing

```bash
cd backend
python -m pip install -e '.[dev]'
pytest
```

```bash
cd frontend
npm install
npm run typecheck
npm run build
```

## Screenshots

No product screenshots are available yet. Screenshots will be added when a functional dashboard exists.

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md). Contributions should include focused tests, document statistical assumptions, and avoid presenting unvalidated analysis as a financial conclusion.

## Security and data handling

Read [SECURITY.md](SECURITY.md) before reporting a vulnerability. Do not submit confidential account data or credentials in issues. The starter API processes request data in memory and does not persist or transmit it to third parties; the repository is not yet a hardened service for sensitive or production data.

## Disclaimer

Backtest Autopsy is an open-source research and educational project. It is not investment, legal, tax, or accounting advice, and it does not recommend or execute trades. Historical simulations and statistical estimates do not guarantee future results. Users are responsible for validating their data, assumptions, calculations, and compliance obligations. See [LICENSE](LICENSE).
