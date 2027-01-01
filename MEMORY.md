# MEMORY.md — Backtest Autopsy Project Memory

_Last updated: 2027-01-01_

This file carries durable context between work sessions. Keep entries short and dated.
Detailed status lives in `DEVELOPMENT_STATUS.md`; the plan lives in `ROADMAP.md`.

## 1. Product summary

- **Name:** Backtest Autopsy — "Don't Trust the Backtest. Audit It."
- **Purpose:** Independent auditing of trading-strategy backtests. Answers ten questions:
  1. Are reported metrics mathematically correct?
  2. Can results be independently reproduced?
  3. How sensitive is the strategy to transaction costs?
  4. Is it potentially overfitted?
  5. Does it survive out-of-sample testing?
  6. Is performance concentrated in a regime?
  7. Is the sample statistically sufficient?
  8. Are execution assumptions realistic?
  9. Is there excessive tail risk?
  10. What further evidence is needed before trusting it?
- **Signature output:** Strategy Integrity Report (interactive dashboard + PDF, 16 sections).
- **Users:** retail and professional traders, quant researchers, algo developers, PMs, hedge-fund
  research teams, finance students, academics, FinTech developers.
- **Out of scope forever:** trade execution, signals, personalised advice, return guarantees.

## 2. Core workflows

| ID | Workflow | Inputs | Verification level |
|----|----------|--------|--------------------|
| A | Trade History Audit | Trade-level CSV with flexible column mapping | Recalculated from trades |
| B | OHLCV Strategy Analysis | OHLCV CSV + built-in strategy config | Fully reproduced by our engine |
| D | ML Signal Audit | One row per date: label, optional prediction, label end, train/test marker, features | Recalculated from predictions and labels; model not visible |
| C | Advanced Research Audit | Summaries, trades, returns, optimisation grids, benchmark, config | Mixed: each claim tagged *recalculated* or *assessed from summary* |

Built-in strategies (Workflow B): SMA crossover, EMA crossover, RSI, MACD, Bollinger Bands,
Donchian breakout, momentum, mean reversion. Pluggable strategy interface.

## 3. Key decisions (ADR log)

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-20 | Modular monolith: Next.js frontend + FastAPI backend + standalone `quantitative_engine` package | Simplest deployable shape; engine stays testable in isolation; no microservices until justified |
| 2026-12-20 | SQLite for local dev, PostgreSQL for production, via SQLAlchemy 2 + Alembic | Zero-setup locally, standard in prod, one migration path |
| 2026-12-20 | Background jobs start as an in-process worker with a DB-backed job table; Redis/RQ optional later | Avoids mandatory Redis on free tiers; job table gives progress tracking and reproducible configs |
| 2026-12-20 | PDF reports via ReportLab + Matplotlib (server-side) | Pure Python, works on Windows/Linux without system libraries (WeasyPrint needs GTK/Pango) |
| 2026-12-20 | Interactive charts via Recharts | React-native, light bundle, adequate for time series, bars and heatmaps |
| 2026-12-20 | Default execution: signal on bar close *t*, fill at open of bar *t+1* | Eliminates the most common look-ahead error |
| 2026-12-20 | Outcome labels: Strong Evidence / Conditional Evidence / Weak Evidence / High Integrity Concerns / Insufficient Evidence | From product spec; describe evidence quality, not future returns |
| 2026-12-20 | Bias severity scale: Critical / High / Moderate / Low / No issue detected within tested scope / Unable to assess | From product spec |
| 2026-12-20 | No paid APIs or third-party AI in core functionality; synthetic datasets for demos | Zero-budget, privacy-first requirement |
| 2026-12-21 | Canonical repo is github.com/Senthil-3698/backtest-autopsy; work lands on branch `build/audit-platform` | Owner's instruction; branch keeps `main` reviewable |
| 2026-12-21 | Package names: engine `autopsy_engine` (dir `quantitative_engine/`), API `backtest_autopsy` (dir `backend/src/`) | Importable names distinct from folder names; existing repo already used `backtest_autopsy` |
| 2026-12-21 | Upgraded frontend from the scaffold's Next 15 to Next 16.5 / React 19.3 / Recharts 3 | Current stable versions at build time |
| 2026-12-21 | No accounts: anonymous random owner cookie, only its SHA-256 stored, all queries owner-scoped | Privacy-first and zero-setup; accounts deferred to the roadmap |
| 2026-12-21 | Rate limit keyed by owner cookie hash, IP fallback; `BA_TRUSTED_PROXY_HOPS` only for proxies that append X-Forwarded-For | Verified that the Next.js rewrite proxy passes client X-Forwarded-For through unchanged and adds nothing, so trusting it would allow spoofing and keying on peer IP would pool all users |
| 2026-12-21 | Jobs: in-process ThreadPoolExecutor, interrupted jobs marked failed on restart | Single free-tier instance; no Redis |
| 2026-12-21 | Results stored as one JSON blob per analysis | Immutable, read whole; avoids premature schema |
| 2026-12-21 | PBO Moderate+ is downgraded to Low when P(OOS loss of selected variant) < 5% | High PBO with near-equivalent profitable variants is not evidence of a fitted winner (Bailey et al. read PBO with OOS-loss probability) |
| 2026-12-21 | Split-sample (70/30) check can never be "No issue detected" | We don't know when the strategy was designed, so it is not true OOS |
| 2026-12-21 | Alembic for schema migrations, run at startup; pre-migration databases stamped at 0001 | Safe schema evolution on PostgreSQL; a test fails on model/migration drift |
| 2026-12-21 | Raw uploads behind a `Storage` interface: local disk or S3-compatible (boto3, optional `s3` extra) | Free hosts have ephemeral disks; S3 API covers AWS, R2, B2, MinIO with one client |
| 2026-12-21 | External variant grids: DSR uses N = max(declared, grid) and grid-measured variance only when sampling frequencies match within 15% | Per-period Sharpe units must match; the grid proves a lower bound on trials |
| 2026-12-21 | Comparison is a backend function that copies stored values; only equity is rebased to growth of 1 | Keeps all financial numbers in one audited place; nothing recomputed in the browser |
| 2026-12-21 | Comparison chart uses categorical slots 1–4 (blue, orange, aqua, yellow); light mode needs legend + table view (contrast WARN) | Validated with the dataviz validator on our panel surfaces |
| 2026-12-21 | Public demo runs with BA_DEMO_MODE (samples only, uploads 403) on Render free + Vercel Hobby | No visitor data on a shared free server; free Postgres expires in 30 days so nothing durable lives there |
| 2026-12-21 | Parameter values for uploaded grids come only from `name=value` variant names, all-or-nothing; centre = named variant, else correlation ≥ 0.99 match, else disclosed best in-sample | Never guess parameters from partially readable names; neighbour retention needs an explicit centre |
| 2026-12-21 | Portfolio audits = equal-capital independent sleeves on a union calendar, frozen at the last mark when a symbol ends | Simplest construction that keeps each signal causal per symbol and every number traceable; cross-sectional strategies would need a new signal API |
| 2026-12-21 | Universe-history check is Low unless every dropped symbol has a supplied delisting return | Without the final delisting move results are flattered; even the clean label covers only what the file shows |
| 2026-12-21 | Lock files via `uv pip compile --universal` (3.11+), consumed as pip constraints; mypy --strict with pandas-stubs and the pydantic plugin enforced in CI | One resolution for all supported Pythons without changing how packages install; type errors caught before merge |
| 2026-12-21 | Buy-and-hold benchmark bears supplied delisting returns; sleeve return series include the delisting step | Otherwise the comparison is unfair to the strategy and sleeve metrics disagree with sleeve P&L |
| 2026-12-21 | Missing delisting returns get a labelled hypothetical stress (Shumway −30%, Shumway–Warther −55%, −100%), never imputed into the main result | Published averages are context, not data; the headline numbers stay what the file supports |
| 2026-12-21 | Delisting returns come from an optional column on the symbol's last bar (CRSP DLRET style), not a separate upload | No new dataset type or storage; values elsewhere are reported and ignored |
| 2026-12-21 | Heatmap cells beyond two varying parameters are medians, with `n` and a stated aggregation | A cell must never silently show one arbitrary combination |
| 2026-12-21 | Charts follow the dataviz rules: one axis only, series blue #257de0 / #338ced, gray benchmark, blue-red diverging with gray midpoint, data-table toggle | Validated palette; the earlier teal palette failed CVD checks |
| 2026-12-21 | ML leakage probe uses a 20-nearest-neighbour baseline, not ridge | A linear model barely exploits neighbouring rows, so ridge showed ≈0 inflation even with heavy label overlap; k-NN shows 0.5 in tests and ≈0 for i.i.d. or span-1 data |
| 2026-12-21 | ML skill is measured on test rows when ≥ 30 are marked; otherwise capped at Low | All-row IC is dominated by training rows and would reward memorisation |
| 2026-12-21 | The CV probe is repeated without features whose same-row absolute ρ with the label ≥ 0.8; the larger inflation is graded | A mirroring feature dominates the k-NN distance and hides row-to-row leakage in the other features |
| 2026-12-21 | ML significance uses n′ = rows × average uniqueness (López de Prado ch. 4) | Overlapping labels are not independent; naive p-values are shown beside it for contrast |

| 2026-12-21 | ML panels: skill = mean per-date rank IC with Newey-West (lag = span − 1) inference; probe folds are whole dates; above 20,000 rows the probe samples whole symbols | Standard factor-research practice; NW handles overlap-induced autocorrelation of IC_t; whole-symbol sampling keeps each asset's overlap structure while bounding the O(n²) k-NN cost |

| 2026-12-21 | Membership survivorship is graded on the leaver/stayer coverage ratio, not raw coverage; intervals are [added, removed) | A strategy may trade a deliberate subset of an index; hindsight selection shows up as leavers under-represented relative to stayers. Half-open intervals match how index providers state effective dates |

| 2026-12-21 | Frontend redesign: "Alpine slate" palette (cool stone neutrals, one slate-blue accent, desaturated status colours that always carry an icon and label), Inter via `@fontsource-variable/inter`, icons only from `lucide-react`; light theme is the default unless the OS prefers dark | Owner asked for a sleek, minimalist premium look with Lucide icons only and one palette. Fontsource self-hosts the font (no runtime request to a third party). Chart series validated with the dataviz palette checker in both themes |
| 2026-12-21 | Ranking portfolios: calendar-anchored month-end decisions, equal weights, shared cash, drift between rebalances, episode trades; membership enforced with the unrestricted result shown beside it | Matches how monthly factor portfolios are run and reported; episodes keep the canonical trade schema so every trade-level check applies; showing the unrestricted run quantifies universe look-ahead instead of only flagging it |
| 2026-12-21 | CPCV (6 groups, 2 test, 5 paths) only lowers the CV-leakage rating, never raises it | Five paths are too few for a significance test; using them as a guard against false alarms keeps the fixed thresholds conservative without inventing precision |
| 2026-12-21 | Calibration 1.0: every severity rule carries a provenance tag (published / informed / judgement) in `calibration.py`; clean bar for ranking IC and ML skill raised to t = 3 (Harvey, Liu & Zhu 2016) | Thresholds were synthetic-only. Real failed backtests can't be bundled (licensing, no raw data), so calibration uses published summary statistics and worked examples, reproduced by the engine in tests; the rest is labelled judgement rather than over-claimed |
| 2026-12-22 | Access keys instead of email accounts: the existing 256-bit owner cookie can be revealed, used on another device and rotated | Free hosts block outbound SMTP (Render blocks 25/465/587), and accounts add password/PII risk; the key keeps the no-PII design while solving cross-device access |
| 2026-12-22 | Job queue and rate limiter in the existing database, not Redis | Conditional UPDATE claims work on SQLite and PostgreSQL; no new service or dependency; heartbeat + one retry replaces failing every running job at start-up, which would break other instances |
| 2026-12-22 | Public hosting as one container (`Dockerfile.web`: Next.js standalone + API on 127.0.0.1) on Render | One free service fits Render's 750 instance-hours per workspace, needs one sign-in instead of two hosts, and keeps the cookie first-party with no CORS |
| 2026-12-22 | Same-origin guard on all POST/DELETE (Sec-Fetch-Site, Origin fallback) | A cross-site form POST could overwrite the visitor's owner cookie or plant an attacker's access key |
| 2026-12-22 | Interactive landing: dark hero with an abstract animated backdrop and a live-style showcase built from `frontend/public/showcase.json`, generated by `scripts/build_showcase.py` from real engine runs on the labelled synthetic samples and checked by `test_showcase.py` | The owner asked for a more interactive, finance-themed look. Rule 7 forbids mock numbers and decorative charts, so every figure shown comes from the engine; the backdrop has no axes or values so it can't be read as a price chart. No new dependency (CSS keyframes and inline SVG only); `prefers-reduced-motion` disables all motion. Tailwind theme switched to `@theme inline` so `data-theme` works on any subtree |
| 2026-12-22 | Platform importers (TradingView, QuantConnect, MetaTrader 5) convert inside `ingestion.ingest` so upload, validation and jobs all see the same canonical frame; stdlib `html.parser` for MT5 HTML (no new dependency); MT5 lots are not mapped to quantity | Column mapping is where new users drop off. QuantConnect's P&L is gross (LEAN source), so the generic mapper would have treated it as net; MT5 has no contract size in the report, so mapping lots as quantity would fabricate notional |
| 2026-12-22 | Reuse finished sample runs instead of recomputing per visitor | Samples are deterministic; the free host takes up to 2 minutes per ML sample. Reuse requires identical file hash, effective config hash and engine version and is disclosed in the report |
| 2026-12-22 | Ranking weights: equal, inverse volatility, linear rank (engine 0.10.0) | The three schemes practitioners report most for factor portfolios; all are closed-form and causal. Score-proportional weights were rejected because raw scores change sign by strategy (low-vol and reversal scores are negative) |
| 2026-12-23 | Landing page rebuilt in an "app studio" layout (audit launcher, live metric strip, labs bento, filterable sample gallery with inspect dialog, scroll-linked pipeline, tested REST snippets, FAQ). New dependency `motion` (framer-motion's successor, MIT) for shared-layout tab pills, enter/exit and scroll-linked progress; no state library (React state is enough) | Owner supplied a reference prompt for an AI-studio site and asked to adapt it. `motion` replaces hand-written equivalents of layout and presence animation and honours reduced motion through `MotionConfig reducedMotion="user"`. Every figure is real: limits and calibration counts come from the live API, gallery verdicts from `scripts/build_gallery.py` (checked against a fresh engine run in `test_showcase.py`), and the cURL/Python/JavaScript snippets are executed in CI by `tests/e2e/api_snippets.mjs`. Dark theme uses "obsidian" neutrals scoped to `.ba-studio`; the rest of the app keeps Alpine slate |
| 2026-12-23 | Pre-launch hardening: sample files stored once under a shared key (`sample-<id>-<sha16>.csv`, never deleted per visitor, rebuilt from the deterministic generator if the disk is cleared); global queue cap with 503 + Retry-After; ML probe capped at 20,000 rows by default; owner cookie issued from `GET /meta`; Next.js proxy body limit raised to 64 MB so the API answers 413 itself; website CSP with `'unsafe-inline'` scripts | Measured: 40 simultaneous sample runs went from 17 s to 0.5 s to start. The 10 MB proxy default made near-limit uploads hang for 5 minutes on Render. A nonce CSP would force every page to render dynamically; `'unsafe-inline'` with `connect-src 'self'`, `object-src 'none'`, `base-uri 'self'` and `frame-ancestors 'none'` still blocks exfiltration, plugins, base hijacking and framing, and React escapes all user text. No new dependency |
| 2026-12-25 | Reused sample results stored once (`result_blobs`, keyed by SHA-256) and referenced from each visitor's analysis; per-audit time limit checked between stages; in-memory LRU of 32 PDFs | The free 1 GB PostgreSQL filled at about 5,000–7,000 analyses because every sample run copied a ~475 KB result. Only synthetic results are shared, so no user data is ever pooled. Killing a Python thread is unsafe and a subprocess per job costs memory on a 512 MB host, so the limit is cooperative. No new dependency |
| 2026-12-26 | IBM Plex Sans and Mono (`@fontsource-variable`/`@fontsource`) replace Inter | Self-hosted, OFL; a matching mono with tabular figures suits dense numeric tables. Same number of font families to maintain, no other new dependency |
| 2026-12-26 | Dark-first tokens in `app/globals.css`; lime is reserved for the primary action, the current item and the audited strategy's line | Status colours keep their meaning; chart palettes validated for colour-vision deficiency in both themes |
| 2026-12-26 | Small TeX-to-MathML renderer (`components/docs/Formula.tsx`) instead of a maths library | The docs use a small, fixed set of formulas; browsers render MathML natively and accessibly |
| 2026-12-26 | Uploads use XMLHttpRequest | `fetch` cannot report bytes sent, and the progress bar must be real |
| 2026-12-26 | Report preview is built from the stored result, not an embedded PDF | The Content-Security-Policy forbids framing; the page says it is an excerpt |
| 2026-12-26 | Results are never animated from zero | An audit tool must not show a figure that is not the result, even for a second |
| 2026-12-27 | Neon free plan for the public site's database, with idle polling (`BA_JOB_IDLE_POLL_SECONDS`) | Render's free Postgres expires after 30 days; polling every second would exhaust Neon's 100 CU-hours in about 17 days |
| 2026-12-27 | Own anonymous visit totals instead of an analytics service | The privacy text promises no third-party services; totals answer "is anyone opening the link, and from where" without identifying anyone |
| 2026-12-27 | A check is upgraded from judgement only when the cited source was read and gives a figure or decision rule that bears on the cut-off | Adding citations that merely sound related would overstate the evidence. Critical drawdown stays at -60% although a source calls -50% intolerable for managed accounts: one Critical finding decides the verdict, and long-only stock indices reach -50% |
| 2026-12-28 | Open losses are read from fill prices, platform excursion columns and the MT5 report, and shown as a lower bound next to the closed-trade drawdown, not replacing it | Price bars for the traded instrument are not uploaded, so the loss between fills cannot be known; replacing the figure would present an estimate as a recalculation |
| 2026-12-28 | The before-and-after check uses a user-supplied date, is always listed (Unable to assess without a date) and never counts as an out-of-sample pass | The date cannot be verified, so it may lower an assessment but must not earn "Strong Evidence" |
| 2026-12-28 | Live Check is an optional second file on a trade audit; its finding appears only when a file is given | It judges the account against the backtest, not the backtest itself, so its absence must not lower every report's coverage |
| 2026-12-28 | Report feedback is stored unlinked from the visitor and audit | Traders are wary of being identified with a strategy; the cost is that it cannot be deleted on request, which the form states before sending |
| 2027-01-01 | Unchecked open losses add a notice and block "Strong Evidence" but do not cap the score (owner's choice on a reader's suggestion to cap) | Missing evidence is not evidence of a fault; the label and notice stop false comfort without penalising a clean strategy for data the file lacks |
| 2027-01-01 | Evidence sufficiency is a separate statement; fewer than 30 observations also caps the score at 50, low coverage does not | A list or comparison shows only the number, so a statement alone would leave 85/100 standing on five trades. Coverage stays out of the score, as decided for unchecked open losses |
| 2027-01-01 | Unstable annualised figures are marked, not hidden | They are needed to check claimed metrics, and hiding them would look like a failure to compute. One-year rule from the GIPS handbook; counts are judgement |
| 2027-01-01 | Change point, other splits and rolling trade figures are shown but not graded | They overlap and search the whole history, so grading them would multiply false alarms |

## 4. Current state

- **2026-12-21:** Engine, API, web UI, PDF, sharing, Docker, CI and docs implemented on branch
  `build/audit-platform`. Tests: engine 55 passed, API 16 passed, frontend typecheck and build
  pass, Playwright smoke passes. Merged to `main` on 2026-12-21 with the owner's approval; CI passed on GitHub.
  Production hardening (owner chose it next): migrations, PostgreSQL tests, Docker compose
  verified end to end, S3 storage, dependency audits. Remaining: hosted S3 test, deployment.
  Then (owner chose deeper features): variant-grid upload and audit comparison, engine 0.2.0.
  Then (owner chose public demo): render.yaml, demo mode, Vercel guard. Deployment itself needs the owner's accounts.
  Then (owner chose parameter-aware grids): parameter stability, heatmap and walk-forward for uploaded grids.
  Then (owner asked me to choose): multi-asset portfolio audits, engine 0.3.0, then delisting returns, then the ML-signal audit (engine 0.4.0), then cross-sectional ML panels, then point-in-time index membership (engine 0.6.0), then CPCV for the leakage probe (engine 0.7.0), then rebalanced ranking portfolios (engine 0.8.0), then threshold calibration against published evidence (engine 0.9.0), then launch readiness: access keys, database job queue, one-click single-service hosting (API 0.4.0). Details and gaps: `DEVELOPMENT_STATUS.md`.

## 5. Environment notes

- Owner's working copy: `D:\backtest-autopsy` (Windows). Canonical source: the GitHub repo above.
- No deployment credentials. Deliverable is a locally runnable app plus Docker/compose config.
- Free tiers checked 2026-12-21 (re-check before deploying): Render free web services spin down
  after 15 min idle (about 1 min to wake), 750 instance hours/month, ephemeral filesystem, no
  persistent disk; Render free Postgres expires after 30 days (14-day grace), 1 GB, no backups.
  Vercel Hobby: free, functions up to 300 s, 100 GB transfer, 4 active CPU-hours, 1M invocations.
  Sources: https://render.com/docs/free, https://vercel.com/docs/plans/hobby

## 6. Open questions

- Which host for a public demo, and whether to add object storage for uploads.

## 7. Glossary

- **Recalculated:** metric computed by our engine from raw trades/prices/returns.
- **Assessed from summary:** only user-reported statistics available; plausibility checks only.
- **PSR / DSR:** Probabilistic / Deflated Sharpe Ratio (Bailey & López de Prado).
- **PBO:** Probability of Backtest Overfitting via CSCV (Bailey, Borwein, López de Prado, Zhu).
- **CPCV:** Combinatorial Purged Cross-Validation.
