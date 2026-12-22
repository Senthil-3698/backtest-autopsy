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
  (Python 3.11–3.13, API on PostgreSQL, frontend typecheck and build, Playwright smoke, Docker
  compose end-to-end, dependency audit).
- **Public demo kit**: `render.yaml` Blueprint (API + free Postgres), `BA_DEMO_MODE` (samples only,
  uploads refused), Vercel build guard, `PORT` support, host database URLs accepted. Not yet deployed.
- **Variant grids and comparison (engine 0.2.0)**: upload the returns of every variant tried in an
  external backtester for PBO, a measured DSR and a selection check on trade and return audits;
  side-by-side comparison of 2 to 4 audits (`/compare`).
- **Multi-asset portfolio audits (engine 0.3.0)**: OHLCV files with up to 50 symbols are audited
  as an equal-capital portfolio of independent sleeves, with per-symbol contributions, an
  equal-capital buy-and-hold benchmark, survivorship evidence from where each history ends, and
  a labelled synthetic 10-stock sample.
- **Engineering hardening**: `mypy --strict` clean and enforced in CI; Python dependencies pinned
  with uv lock files used as pip constraints in Docker and CI; pip-audit runs on the pinned set.
  The equal-capital buy-and-hold benchmark and per-sleeve metrics now include supplied delisting
  returns.
- **Delisting returns**: optional `delisting_return` column on a symbol's last bar, validated and
  applied to positions still open (portfolio and single-symbol audits); the universe-history check
  is clean only when every dropped symbol has one. A hypothetical stress test (−30%, −55%, −100%)
  covers dropped symbols without one.
- **Parameter-aware grids**: variant names such as `fast=10|slow=50` unlock parameter stability,
  neighbour retention and a heatmap for uploaded grids; walk-forward re-selection now runs on every
  uploaded grid. Unparseable names are reported as not assessed with the reason.
- **ML-signal audits (engine 0.4.0)**: a fourth workflow for model predictions against realised
  labels. Rank IC on held-out rows with an overlap-adjusted sample size and a block bootstrap
  interval; train/test decay; label uniqueness; a k-NN cross-validation leakage probe (shuffled vs
  purged + embargoed folds, repeated without features that mirror the label); a same-row feature
  screen. Signal Laboratory tab, PDF sections, API support and a labelled synthetic sample
  ("leaky ML signal").
- **Cross-sectional ML panels (engine 0.5.0)**: ML-signal files with a symbol column (up to 5,000 symbols) are
  audited as panels: mean per-date rank IC, ICIR and Newey-West inference, quintile spread,
  date-blocked purged leakage probe (whole-symbol subsample above 20,000 rows), per-date feature
  screen, cumulative IC chart. Labelled synthetic sample "cross-sectional ML factor" (60 symbols).
- **Point-in-time index membership (engine 0.6.0)**: optional membership file (symbol, added,
  removed) for multi-symbol OHLCV audits and ML panels. Survivorship coverage compares leavers with
  stayers; universe look-ahead counts trades or rows outside membership; ML panels also show IC on
  members only. Upload endpoint, wizard step, audit card, PDF block; the multi-asset sample ships
  with a synthetic membership file (4 missing leavers, one stock traded before it joined).
- **CPCV for the ML leakage probe (engine 0.7.0)**: 15 purged splits assembled into 5 backtest
  paths for the k-NN baseline (single series and panels); the leakage rating is lowered one level
  when shuffled CV does not beat every honest path. Shown in the Signal Laboratory and PDF.
- **Rebalanced ranking portfolios (engine 0.8.0)**: cross-sectional momentum, low-volatility and
  reversal strategies that hold the top N (and short the bottom N) on a monthly to yearly calendar
  schedule, with shared cash, fills at the next open, per-fill costs, conversion to cash when a
  held symbol's data ends (with its delisting return), episode-level trades, turnover and cost per
  rebalance. New checks: ranking score IC and ranking breadth. Membership files are enforced (only
  members selectable) and the report shows the result with every file symbol eligible beside it.
  OHLCV files now accept up to 500 symbols for ranking strategies (50 for sleeves). Wizard groups
  the strategies; results card, cumulative score-IC chart, contributions, rebalance log, PDF
  section. Labelled synthetic sample "monthly momentum ranking" (40 stocks, 5 join the index after
  a run-up, 6 delist).
- **Premium redesign of the web app**: one "Alpine slate" palette in light and dark, Inter typeface with
  tabular figures, Lucide icons throughout (navigation, tabs, severity and outcome badges, buttons,
  empty states), refined spacing and 12 px cards, responsive sidebar with an accessible mobile drawer
  (Escape and focus return), no horizontal overflow at 390, 820 or 1440 px. Text colours meet
  4.5:1 contrast on their surfaces; chart series pass the colour-vision checks.
  Verified: CI run 50889054929 8/8 green; Windows 11 (Python 3.13) at 31c70d3: engine 157 passed,
  API 34 passed, build succeeded, ranking-momentum sample completes (High Integrity Concerns).
- **Launch readiness (API 0.4.0)**: cross-device access keys (reveal, use on another device, rotate to
  revoke; no accounts or email needed); a database-backed job queue (conditional-UPDATE claims, heartbeats,
  one retry after a worker dies, `python -m backtest_autopsy.worker` for separate workers) and an optional
  database rate limiter shared by every instance (migration 0002); a cross-site request guard on every
  POST and DELETE; `Dockerfile.web` runs the website and API as one service, and `render.yaml` deploys it
  with PostgreSQL in one click (uploads on, 10 MB, files kept 1 day, results 7 days). Accessibility: axe-core
  WCAG 2.1 AA scan of 10 pages in light and dark found 0 issues after raising two text colours and
  making scrollable tables keyboard-focusable.
  Verified: CI run 50936709007, 9/9 jobs green, including the single-service image under a 512 MB limit.
- **Live on Render (2026-12-22)**: https://backtest-autopsy.onrender.com. First live test from the owner's PC:
  health, meta, calibration, every page, security headers and 14 of 15 browser-journey steps passed. Two
  defects found and fixed (engine 0.9.1): PDF downloads failed after 30 s (Next.js proxy timeout, now 5 min),
  and the ML panel sample took about 20 minutes and held the single-job queue (multi-threaded BLAS
  oversubscribing the small CPU share; BLAS now single-threaded). `ml_probe_max_rows` is configurable but
  left at 20,000 so hosted and local results match.
- **Threshold calibration (engine 0.9.0, calibration 1.0)**: `calibration.py` records the basis of every
  severity rule (published, informed by published evidence, or judgement) with 12 cited papers; each
  finding, the PDF and the dashboard show it, `GET /api/v1/calibration` serves it and the Documentation
  page lists it. Published examples reproduced in tests: the DSR worked example (0.9004, SR0 1.79),
  the t = 3 hurdle, alternative-beta and anomaly out-of-sample decay, delisting returns. Change: ranking IC
  and ML skill now need t >= 3 (p < 0.0027) for "No issue detected"; sample outcomes unchanged.
  Verified: CI run 50898990810 8/8 green; Windows 11 (Python 3.13): API 35 passed, engine 172 of 173 at
  48d4617. The one failure read engine sources with the Windows default encoding (cp1252); fixed by reading
  them as UTF-8.
- **Production hardening (API 0.3.0)**: Alembic migrations applied at startup (legacy databases
  adopted), S3-compatible upload storage, `.dockerignore` files.

## Verified test results (2026-12-21, in the development container)

| Suite | Result |
|---|---|
| `pytest quantitative_engine/tests` | 157 passed |
| `mypy --strict` on `quantitative_engine` (pandas-stubs) | no issues |
| `pytest backend/tests` (SQLite) | 34 passed |
| `pytest backend/tests` (PostgreSQL 16) | 34 passed |
| Demo mode: API image with injected PORT and `postgresql://` URL, Vercel-style build, `tests/e2e/demo.mjs` | pass |
| Docker: both images build; compose stack on PostgreSQL passes the E2E journey; data survives API restart | pass |
| `pip-audit` (runtime deps) and `npm audit` | no known vulnerabilities |
| `npx tsc --noEmit` (frontend) | pass |
| `npm run build` (frontend) | pass |
| `node tests/e2e/smoke.mjs` (Playwright, Chromium) | pass |
| GitHub Actions CI (run 50884153919, commit a51f3eb): Python 3.11/3.12/3.13, frontend, E2E | all jobs passed |

Sample outcomes (fixed by tests): robust-trend Strong Evidence (composite 95, coverage 0.90);
overfit-random-walk High Integrity Concerns; high-turnover High Integrity Concerns;
severe-drawdown High Integrity Concerns; regime-dependent Insufficient Evidence;
multi-asset-universe High Integrity Concerns (with its membership file: universe_membership High, ratio 0.40; universe_lookahead Moderate, 4 of 217 entries); leaky-ml-signal High Integrity Concerns (composite 50:
no held-out skill, test IC −0.018 vs train 0.879, CV inflation 0.204 without the mirroring feature);
ml-factor-panel Strong Evidence (composite 90: mean test IC 0.051, Newey-West t 4.66, CV inflation 0.052 Moderate);
ranking-momentum High Integrity Concerns with its membership file (total return 17.6% vs 52.9% if any file symbol were eligible;
score IC 0.016, t 0.88; trade concentration High, benchmark High) and Conditional Evidence without it.

## Not verified

- S3 storage against a hosted provider (verified with an in-memory client and the moto S3
  emulator only).
- The new CI jobs (api-postgres, docker, dependency-audit) until their first run on GitHub.
- Docker on Windows. (Native Windows was verified on the owner's PC on 2026-12-21 with Python 3.13 at commit a51f3eb: engine 157 passed, API 34 passed on SQLite; the ranking-momentum sample gave the same result as in CI, and the app built and ran without Docker.)

## Known gaps and bugs

- Several instances need `BA_RATE_LIMIT_BACKEND=database`; the job queue is shared through the database.
- No user accounts; access is by a private access key that the user can save and move between devices.
- Uploads default to local disk (ephemeral on most free hosts) unless `BA_STORAGE_BACKEND=s3`.
- Sleeve portfolio audits (per-symbol strategies) use equal-capital sleeves without rebalancing;
  ranking portfolios rebalance with equal weights only (no score or volatility weighting).
  Delisting returns are applied only when the file supplies them.
- Calibration 1.0 anchors 12 of 36 checks to published evidence (6 published decision rules, 6 informed by
  published outcome studies); the other 24 remain documented judgement calls calibrated on synthetic data only.
- ML-signal audits cannot verify that features were available at their row's date. CPCV is used only
  for the baseline probe (the user's model cannot be retrained). Panel probes above 20,000 rows run on a subset of symbols; the panel universe may itself
  carry survivorship bias unless a membership file is attached.
- The CV leakage probe uses a k-NN baseline; its thresholds (0.02 / 0.05 / 0.10 inflation) are
  calibrated on synthetic data only.
