# DEVELOPMENT_STATUS.md

_Last updated: 2027-01-01 · Findings of an independent evaluation_

**Stage:** live at https://backtestautopsy.com. Not production-hardened (see Known gaps).

## Completed

- **Independent evaluation acted on** (engine 0.16.0, calibration 1.6; TECHNICAL_METHODOLOGY §10.4 and §10.5). An outside reviewer ran nine synthetic cases on engine 0.14.1; the calculations agreed with their references. Each suggestion was checked against the code first:
  - Confirmed and fixed: a five-trade file could show 85/100 (now an "Insufficient evidence" statement before the score, and a cap of 50 below 30 observations); CAGR and Sharpe from a few days carried no warning (now marked unstable); "No issue detected" on open losses did not say it only saw fills; "Position size did not grow after losses" was printed with nothing to compare (now "Unable to assess") and when individual entries did grow; +2.10 on 100,000 printed as 0.00%; "Synthetic: no" on an upload read as a verified fact; a minimum track record of 11,240,481 had no caveat.
  - Added: selectable early/late split with the other splits beside it, a change-point test, rolling expectancy and profit factor, a synthetic-data declaration, count and share for "best 5%".
  - Not built: a synchronised equity or mark series upload (ROADMAP). Sample verdicts and scores did not change, and `scripts/hidden_loss_simulation.py` gives the published medians.
- Engine 0.15.0, calibration 1.5: when a trade audit cannot check losses on open trades, a "Not checked" notice sits beside the score and in the PDF, and "Strong Evidence" is not given. Scores unchanged. Raised by a public comment. An exposure-scaled buy-and-hold comparison (same comment thread) is not built.
- `scripts/hidden_loss_simulation.py` reproduces the hidden-loss finding (60 runs each of a fixed-size control, grid and martingale robot; rerun 2026-12-29 on engine 0.14.1 and on the engine before §18). Grid survivors: median score 85 before, 50 after. Martingale survivors were already rated High Integrity Concerns before (score 75, now 30). The control is rated High Integrity Concerns in 55 of 60 runs, for drawdown and sample size. README no longer says the site is not deployed.
- Sample reports now offer the visitor's own upload (button, export steps for MT5, TradingView and QuantConnect, privacy note; hidden on demo servers). Also fixed: "Try another file" on a failed audit passed the server's workflow name, which the upload page ignored. Reason: on 2026-12-28 samples had 14 audits from 10 browsers, own files 3 from 1.
- Open-loss finding warns when positions stayed open a trading day or more with no fill to mark them against (engine 0.14.1; warning only, no score change). Raised by a public comment.
- Live Check (engine 0.14.0, calibration 1.4; `livecheck.py`, TECHNICAL_METHODOLOGY §20): attach a live or demo account's trades to a trade audit; matched, missed and extra trades and an exact split of the profit gap, on screen and in the PDF. Cut-offs are judgement and untested on real accounts.
- Results before and after the date a strategy was last changed (engine 0.13.0, calibration 1.3; `sincechange.py`, TECHNICAL_METHODOLOGY §19): optional date on the upload form, screen card, PDF section. The date is user-supplied and does not count as an out-of-sample pass.
- **Hidden losses in trade audits** (engine 0.12.0, calibration 1.2, 2026-12-28): a simulation showed that zero-skill averaging-down robots scored about 85 with under 1% drawdown in the report, because equity came from closed trades. Trade audits now report a drawdown including open trades (positions valued at later fill prices; TradingView and QuantConnect adverse excursion; MetaTrader 5 equity drawdown and starting deposit from the HTML report) and name adding to losers and raising size after losses (three new checks; `openloss.py`, TECHNICAL_METHODOLOGY §18). A High or Critical result on them caps the composite score at 50 or 30, and an MT5 report's deposit is used as starting capital when the default was left unchanged. On 60 simulated runs of each kind, 56 of 57 surviving grid robots and 47 of 47 martingale robots were rated High Integrity Concerns (the other grid robot: Conditional), and no random-entry strategy was flagged by the new checks. Limits: the open-loss figure is a lower bound, a file with no overlap, excursion or platform figure is "unable to assess", and the cut-offs are judgement checked on simulated data.
- **Own domain and discoverability** (2026-12-27): the site runs at https://backtestautopsy.com with a Neon database. Link-preview image (`scripts/build_og_image.mjs`, real engine output on a synthetic sample), canonical addresses, `sitemap.xml`, `robots.txt` and noindex on the workspace and shared reports. Pages on the old `onrender.com` address redirect to the domain; `/api` and `/health` still answer there. The browser-tab icon now matches the logo.
- **Report feedback** (2026-12-28): an optional "Was this report useful?" box under a visitor's own completed audit, stored in `feedback` (migration 0005) without owner, audit or time of day; once per audit, 500 a day at most, removed after a year, off in demo mode and on shared reports. Read it with the query in `documentation/DEPLOYMENT.md`.
- **Calibration 1.1** (engine 0.11.0, 2026-12-27): eight more checks cite published evidence (`bootstrap_sharpe`, `tail_risk`, `drawdown`, `benchmark`, `ml_feature_leakage`, `universe_membership`, `universe_lookahead`, `ranking_breadth`), so 20 of 36 do. Each rationale says which part is still judgement. Drawdown is Moderate from -20% (was -25%). The claim that survivorship adds "1 to 4 points a year (Elton, Gruber & Blake 1996)" could not be confirmed from that paper and now cites figures that were read in their sources. Sources that gave no usable number were not used: overlapping labels (cited, still judgement), regime dependence, trade concentration, zero-volume fills and corporate actions. No sample's verdict changed; only the momentum ranking sample's score moved (85 to 80).
- **Anonymous visit counter** (2026-12-27): daily totals per site area and source (`visits.py`, `visit_counts`, migration 0004), with no cookie, address or outside service; disclosed in Settings, the docs and SECURITY.md. Counts are written with the hourly purge so a visit does not wake the database. Reloads and automated browsers are not counted. There is no page for reading the totals; the query is in `documentation/DEPLOYMENT.md`.
- **Smaller database reads** (2026-12-27): stored results (hundreds of KB each) are read only when a result is opened; the audit list, status checks, purge and queue used to load them too. Shared sample results are kept in memory (8 entries, synthetic samples only). Reason: Neon's free plan suspends the database for the rest of the month after 5 GB of outgoing data, and the first 13 hours used 174 MB. Opening an audit of a visitor's own data still reads its result each time. Automatic deploys on Render did not start for the previous merge although every check passed; cause unknown, use Manual Deploy.
- **Idle job queue** (2026-12-27): `BA_JOB_IDLE_POLL_SECONDS` lets the queue stop reading the database every second when nothing is queued or running, so a Neon database can suspend and stay within its free allowance. Off by default; on in `render.yaml`. `BA_DATABASE_URL` is now set in the Render dashboard so a Blueprint sync cannot replace it.
- **Interface redesign** (2026-12-26): every page rebuilt on one token set (dark-first, light theme kept) with IBM Plex Sans and Mono. No change to the engine, the API, routes or stored data.
  - Shell: grouped and collapsible sidebar, breadcrumbs, audit switcher that keeps the open laboratory, keyboard-operable mobile menu.
  - New Autopsy is six steps (evidence, upload, columns, data quality, configure, run) with byte-level upload progress; running audits show the server's own stages.
  - Laboratories show the question asked, the findings behind the page and what could not be assessed. "Unable to assess" is hatched grey everywhere, never green. Range plots for VaR, bootstrap and Monte Carlo intervals; charts have time ranges and a table view.
  - My Audits: search, filters, date range, sorting and comparison of 2 to 4 audits. The comparison chart now places points by date (rows were evenly spaced before). Reports: searchable library with a preview built from the stored result. Documentation: search, contents list, MathML formulas.
  - Landing page: new hero with real engine output on three synthetic samples; `scripts/build_showcase.py` now writes three samples with a drawdown series and always keeps the deepest point.
  - Score and count-up animations were removed so that no number is ever shown that is not the result.
  Verified: engine 195 and API 65 tests passed (SQLite); typecheck and production build; E2E smoke, API snippets and demo mode passed; axe WCAG 2.1 A/AA clean on 15 pages in both themes after two fixes; no horizontal overflow at 390 px on seven pages.
- **Capacity and reliability** (2026-12-25): reused sample runs no longer store their own copy of the result (about 475 KB of JSON each); they point at one shared copy in the new `result_blobs` table (migration 0003), and the per-run fields (analysis ID, file name, reuse note) are applied when read. Only synthetic sample results are ever stored there; the purge removes a copy once no analysis refers to it, and the original run's owner can delete it without breaking the copies. Each audit has a wall-clock limit (`BA_JOB_TIMEOUT_SECONDS`, default 900), checked between stages because a running thread cannot be killed safely; past it the audit fails with a plain message at its next stage. Report PDFs are kept in an in-memory cache of the 32 most recent (`BA_PDF_CACHE_ENTRIES`), separately for shared (redacted) copies, and dropped when an audit is deleted. Verified: API 65 passed on SQLite and PostgreSQL 16 (new tests for shared results, purge, the time limit and the PDF cache), E2E smoke passed.
- **Demo runs kept apart from the visitor's own data** (2026-12-25): sample runs carry a "Demo · synthetic" badge in Overview, My Audits, Reports and Settings (replacing the "Synthetic:" title prefix and "(synthetic)" suffix); Overview says "Everything here so far is a demo" with an "Audit your own data" button while a visitor has only demo runs, and explains that demos are visible only to that browser; the four laboratories open the visitor's latest audit of their own data and fall back to a demo run only when there is none. Owner chose "keep as opt-in demos, clearer" over removing samples. Verified: tsc, production build, E2E smoke passed, axe 0 violations, a scripted check (demo-only callout shown, hidden after an upload, Risk Laboratory opened the uploaded audit).
- **Pre-launch audit** (2026-12-23): security, functionality, performance, scalability and UI checks of the code, a local production build and the live site. Fixed:
  - Uploads just over the limit hung for about 5 minutes on the live site and then returned a bare 500: the Next.js rewrite proxy truncates bodies above 10 MB by default. `proxyClientMaxBodySize` is now 64 MB and the API refuses an oversized `Content-Length` with 413 before reading the body (10.2, 10.96 and 13.6 MB files answered 413 in under 0.1 s locally). The wizard checks size before uploading the benchmark, variant grid and membership files too.
  - MetaTrader 5 `.htm`/`.html` reports were refused by the wizard's own file check although the API accepts them (new E2E step).
  - New visitors' first POST had no owner cookie, so all of them shared one rate-limit bucket behind the proxy. `GET /api/v1/meta` issues the cookie and the app shell and landing page request it on load.
  - 40 simultaneous sample runs took 17 s (p50) to start, because each run regenerated the sample, wrote its own 4.5 MB copy and loaded 20 full results to look for one to reuse. Samples are cached, stored once in a shared file that a visitor's deletion does not remove, and the reuse query reads only ids and request JSON: now 0.48 s p50, 0.72 s p95 locally.
  - Shared sample files are rebuilt (SHA-256 checked) if the host's disk was cleared; any other missing upload fails with "no longer stored on the server … upload it again" instead of an internal error.
  - A header-only CSV was accepted (now 422); a trial grid or membership file could be used as a benchmark (now 422); a missing benchmark file is 410.
  - A global queue cap (`BA_MAX_QUEUED_JOBS`, default 50) returns 503 with `Retry-After`; the ML probe is capped at 20,000 rows by default; the in-memory rate limiter forgets idle keys; the purge removes orphaned dataset rows and audit-log entries older than 90 days.
  - Uploads and file parsing run on a worker thread, so one large upload no longer stalls other requests.
  - Website pages now carry a Content-Security-Policy; a branded 404 page; "audit unavailable" and "shared report unavailable" pages with a heading and links back; "1 days" wording; the launcher no longer shows "Loading…" forever when meta fails; a 502/503/504 from a sleeping host shows "The server is starting up or busy"; audit polling backs off and retries transient errors.
  - Root cause of the intermittent PostgreSQL failure of `test_each_job_is_claimed_by_exactly_one_worker`: a nested test lifespan replaced `state.jobs`, so the outer job runner was never stopped and kept claiming jobs in the next test's database. Each lifespan now stops the runner it started.
  Verified: engine 195 passed; API 62 passed on SQLite and on PostgreSQL 16; engine `mypy --strict` clean; production build; E2E smoke 22 steps passed (with the CSP, no console errors); API snippets passed; axe 0 violations on the landing page and app pages; no horizontal overflow at 1280 to 1920 px. Not verified locally: client IPs behind Render, live load beyond 800 requests at 20 concurrent, memory with several heavy audits at once.
- **Studio landing page** (2026-12-23): rebuilt home page adapted from the owner's reference prompt. A sticky glass navigation; an audit launcher (four workflows as tabs, platform format selector with what each importer does, upload and retention limits read from `/api/v1/meta`, "Run your first autopsy" opens the wizard on the chosen workflow via `?kind=`, and a button runs that workflow's synthetic sample); a metric strip of engine facts from the calibration registry (thresholds, references, reproduced published examples, engine version); a laboratories bento grid with pointer spotlight; a filterable gallery of all nine samples with their real verdicts, score, stats and equity or IC line (`frontend/public/gallery.json` from `scripts/build_gallery.py`, verified in `test_showcase.py`), and an inspect dialog (synthetic banner, interactive chart with table view, findings, configuration JSON with copy, run live, CSV downloads); a scroll-linked five-stage pipeline; REST snippets in cURL, Python and JavaScript that CI runs against the server (`tests/e2e/api_snippets.mjs`); FAQ accordion; footer with the full disclaimer. Uses `motion` (ADR 2026-12-23). Verified locally: tsc, production build, E2E smoke with a new launcher/filter/dialog step, all three snippets returned Strong Evidence 95 and a PDF, axe 0 violations at 1440 and 375 px in both themes and inside the dialog, no horizontal overflow at 375/768/1280/1440/1920 in both themes, Escape closes the dialog and returns focus.
- **Live site verified at 9fc5285** (2026-12-23, from the owner's PC): engine 0.10.0; live E2E smoke passed 19/19 (91 s on rerun); instant ML-panel sample 12–13 s (was 102–120 s) with the reuse disclosure; inverse-volatility ranking audit 35 s; PDF 2 s. The first live run logged one unexplained console 404 ("Failed to load resource") at the end; not reproduced on a rerun with request logging. Deployed manually; Render auto-deploy still off.
- **Weighted ranking portfolios** (engine 0.10.0, 2026-12-22): ranking strategies take `weighting` = equal, inverse_volatility (1/σ of daily log returns over `vol_lookback` bars ending at the decision close; symbols without a finite positive σ are ineligible) or rank (linear in rank, short leg worst-first), with hand-checked tests and a no-look-ahead test; the wizard, report construction text and docs describe the choice. Per-symbol strategies reject non-equal weighting.
- **Platform importers and instant samples** (2026-12-22): TradingView List of trades (old and new headers), QuantConnect Download Trades and MetaTrader 5 Strategy Tester reports (UTF-16 HTML or Deals CSV; FIFO deal pairing with partial closes and in/out reversals) convert to canonical trades with every excluded row counted in import notes, shown in the wizard, Data tab and PDF (`importers.py`, TECHNICAL_METHODOLOGY §17). `.htm`/`.html` uploads are accepted only when they parse as an MT5 report. Sample audits reuse an identical finished run (same file SHA-256, effective config hash including the probe cap, engine version, and only runs started from the samples endpoint), disclosed in the report; `BA_REUSE_SAMPLE_RESULTS=false` turns it off. Fixtures are hand-built in each documented layout, not real user files.
- **Live site verified at d739f7b** (2026-12-22 03:30 UTC, from the owner's PC): engine 0.9.1, calibration 1.0; full E2E smoke on https://backtest-autopsy.onrender.com passed 18/18 in 294 s; ML panel sample about 2 min (was about 20); PDFs 200 in 2–13 s (failed at 30 s before); HSTS present. Render auto-deploy had not fired since the first deploy; d739f7b went live through a manual deploy. Owner asked to set Auto-Deploy to On Commit or After CI Checks Pass.
- **Interactive frontend** (2026-12-22): dark landing hero with an animated, pointer-reactive backdrop (abstract, no values); an interactive audit showcase of the two synthetic samples (equity chart with pointer and keyboard crosshair, animated score ring, count-ups, staggered findings), data generated by `scripts/build_showcase.py` and verified against a fresh engine run in `test_showcase.py`; a marquee of real check names; scroll reveals; score ring coloured by outcome label in the audit summary; animated dimension bars, overview count-ups and page transitions. Verified: tsc, production build, full local E2E smoke (18 steps), axe 0 violations on 10 pages in both themes, reduced-motion check (chart fully drawn, no animation).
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

- Rate limiting for visitors without a cookie falls back to the address the API sees, which behind Render's proxy is an internal address shared by many visitors; a client that discards its cookie on every request gets a fresh per-owner bucket. The real client IP on Render (`X-Forwarded-For` / `True-Client-IP`) is not yet verified, so `BA_TRUSTED_PROXY_HOPS` stays 0. Edge rate limiting (Cloudflare) is the recommended next step.
- The per-audit time limit is checked between stages, so a single very long stage still runs to its end before the audit is stopped. Audits of users' own data are still stored one result each (about 150–200 KB in PostgreSQL).
- Frontend lint: ESLint is not configured (TypeScript strict and the production build run in CI). Backend `mypy` is not enforced (the engine's is).
- pillow 13.0.0 has CVE-2026-137940 with no fixed release; accepted in the dependency audit and the affected feature is unused.
- Several instances need `BA_RATE_LIMIT_BACKEND=database`; the job queue is shared through the database.
- No user accounts; access is by a private access key that the user can save and move between devices.
- Uploads default to local disk (ephemeral on most free hosts) unless `BA_STORAGE_BACKEND=s3`.
- Sleeve portfolio audits (per-symbol strategies) use equal-capital sleeves without rebalancing;
  ranking portfolios support equal, inverse-volatility and rank weights (no optimiser or risk-parity across legs).
  Delisting returns are applied only when the file supplies them.
- Calibration 1.1 ties 20 of 36 checks to published evidence (7 published decision rules, 13 informed by
  published figures); the other 16 remain documented judgement calls calibrated on synthetic data only.
- ML-signal audits cannot verify that features were available at their row's date. CPCV is used only
  for the baseline probe (the user's model cannot be retrained). Panel probes above 20,000 rows run on a subset of symbols; the panel universe may itself
  carry survivorship bias unless a membership file is attached.
- The CV leakage probe uses a k-NN baseline; its thresholds (0.02 / 0.05 / 0.10 inflation) are
  calibrated on synthetic data only.
