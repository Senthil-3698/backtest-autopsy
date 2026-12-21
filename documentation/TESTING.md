# TESTING.md

## Suites

| Suite | Command | What it covers |
|---|---|---|
| Engine | `pytest quantitative_engine/tests` | Hand-calculated metric values, Hypothesis property tests, VaR/ES, PSR/DSR/PBO, costs, no-look-ahead for all 8 strategies, simulator accounting identity, dirty-CSV validation, scoring rules, expected sample outcomes, determinism under a fixed seed |
| API | `pytest backend/tests` | Upload → validate → analyse → PDF → share → owner isolation → revoke → cascade delete; rejected uploads; path traversal; bad mapping; sample run; rate limiting per owner and per forwarded client; delete everything |
| Frontend | `cd frontend && npm run typecheck && npm run build` | Types and production build |
| E2E | `node tests/e2e/smoke.mjs` | Landing → sample run → every dashboard tab → PDF → upload wizard with a bad row → all pages → lab redirect → theme toggle → mobile menu without horizontal overflow. Fails on any browser console error |

## Running the E2E test

```bash
uvicorn backtest_autopsy.api:app --port 8000 &
cd frontend && npm run build && npm start &         # port 3000
npm i -g playwright && npx playwright install chromium
node tests/e2e/smoke.mjs                             # BASE_URL overrides http://localhost:3000
```

## Last verified results (2026-12-21)

Engine 55 passed · API 16 passed · typecheck pass · build pass · E2E pass.
GitHub Actions CI passed on `main` (all five jobs). Docker builds and PostgreSQL have not been run yet.

## Rules

Expected values come from hand calculations or published examples, never from the code under
test. A failing test is fixed or recorded in `DEVELOPMENT_STATUS.md`, never silenced.
