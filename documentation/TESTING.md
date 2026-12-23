# TESTING.md

## Suites

| Suite | Command | What it covers |
|---|---|---|
| Engine | `pytest quantitative_engine/tests` | Hand-calculated metric values, Hypothesis property tests, VaR/ES, PSR/DSR/PBO, costs, no-look-ahead for all 8 strategies, simulator accounting identity, dirty-CSV validation, scoring rules, expected sample outcomes, determinism under a fixed seed |
| API | `pytest backend/tests` (set `BA_TEST_DATABASE_URL` to run on PostgreSQL; the database is wiped) | Migrations and model drift; local and S3 storage, including an API flow on object storage; upload → validate → analyse → PDF → share → owner isolation → revoke → cascade delete; rejected uploads; path traversal; bad mapping; sample run; rate limiting per owner and per forwarded client; delete everything |
| Frontend | `cd frontend && npm run typecheck && npm run build` | Types and production build |
| Docker | CI `docker` job | Builds both images, starts compose with PostgreSQL, runs the E2E journey, restarts the API and checks data persisted |
| Dependencies | CI `dependency-audit` job | `pip-audit` and `npm audit --audit-level=high` |
| Demo mode | `node tests/e2e/demo.mjs` (API with `BA_DEMO_MODE=true`) | Uploads refused and hidden; a sample still runs end to end |
| E2E | `node tests/e2e/smoke.mjs` | Landing → sample run → every dashboard tab → PDF → upload wizard with a bad row → returns audit with an uploaded parameterised grid → compare two audits → multi-asset portfolio sample → all pages → lab redirect → theme toggle → mobile menu without horizontal overflow. Fails on any browser console error |
| API snippets | `node tests/e2e/api_snippets.mjs` | Runs the landing page's cURL, Python and JavaScript examples against `BASE_URL`; each must finish a sample audit and (cURL, Python) download a PDF. Needs curl, jq and Python `requests` |

## Running the E2E test

```bash
uvicorn backtest_autopsy.api:app --port 8000 &
cd frontend && npm run build && npm start &         # port 3000
npm i -g playwright && npx playwright install chromium
node tests/e2e/smoke.mjs                             # BASE_URL overrides http://localhost:3000
```

## Last verified results (2026-12-21)

Engine 92 passed · API 28 passed on SQLite and 28 passed on PostgreSQL 16 · typecheck and build pass ·
E2E passes against local servers and against the Docker compose stack · pip-audit and npm audit
clean.

## Rules

Expected values come from hand calculations or published examples, never from the code under
test. A failing test is fixed or recorded in `DEVELOPMENT_STATUS.md`, never silenced.
