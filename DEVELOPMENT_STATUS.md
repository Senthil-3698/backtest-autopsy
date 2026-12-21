# DEVELOPMENT_STATUS.md

_Last updated: 2026-12-21 · Merged to `main`_

**Stage:** working end-to-end locally. Not deployed. Not production-hardened (see Known gaps).

## Completed

- **Engine** (`autopsy_engine` 0.1.0): ingestion with column-mapping suggestions; trades / OHLCV /
  returns validation with data-quality reports; performance, trade, risk and benchmark metrics;
  cost stress and break-even; 8 causal strategies and a t+1-open simulator; PSR, DSR, MinTRL,
  PBO (CSCV), purged k-fold, CPCV; stationary bootstrap, Monte Carlo, walk-forward, parameter
  stability, regimes and subperiods; about 25 bias checks; scoring and outcome labels; five
  labelled synthetic samples.
- **API** (`backtest_autopsy` 0.2.0): uploads with validation, owner-scoped datasets and analyses,
  background jobs with stage progress, 16-section PDF, expiring and revocable redacted share links,
  retention purge, delete-everything, rate limiting (per owner cookie, IP fallback), security headers.
- **Web UI** (Next.js 16): landing page, Overview, New Autopsy wizard (upload, mapping, validation,
  configuration), My Audits, audit dashboard with Strategy Analytics, Risk, Robustness, Bias and
  Data & Reproducibility tabs, lab pages, Reports, Documentation, Settings, shared-report view,
  dark and light themes, mobile navigation, chart data-table toggles.
- **Ops**: API and frontend Dockerfiles, compose with PostgreSQL 16, GitHub Actions CI
  (Python 3.11–3.13, frontend typecheck and build, Playwright smoke).

## Verified test results (2026-12-21, in the development container)

| Suite | Result |
|---|---|
| `pytest quantitative_engine/tests` | 55 passed |
| `pytest backend/tests` | 16 passed |
| `npx tsc --noEmit` (frontend) | pass |
| `npm run build` (frontend) | pass |
| `node tests/e2e/smoke.mjs` (Playwright, Chromium) | pass |
| GitHub Actions CI on `main` (run 50705877453): Python 3.11/3.12/3.13, frontend, E2E | all jobs passed |

Sample outcomes (fixed by tests): robust-trend Strong Evidence (composite 95, coverage 0.90);
overfit-random-walk High Integrity Concerns; high-turnover High Integrity Concerns;
severe-drawdown High Integrity Concerns; regime-dependent Insufficient Evidence.

## Not verified

- Docker image builds and `docker compose up` (no Docker in the development container).
- PostgreSQL (only SQLite was exercised; the code uses portable SQLAlchemy types).
- Windows-specific behaviour.

## Known gaps and bugs

- No Alembic migrations; schema changes need a migration story before production data exists.
- Rate limiter and job queue are in-process; one API instance only.
- No user accounts; losing the owner cookie loses access to that data.
- Uploaded files live on local disk; ephemeral on most free hosts.
- Multi-asset portfolio backtests are not supported (OHLCV is single-symbol; trade files may hold
  many symbols but returns are computed on the stated capital).
- Severity thresholds are documented judgement calls calibrated on synthetic data only.
- CPCV and purged k-fold splitters exist in the engine but are not yet wired into a workflow
  (no label-based ML workflow yet).
