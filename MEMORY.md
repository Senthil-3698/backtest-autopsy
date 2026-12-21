# MEMORY.md — Backtest Autopsy Project Memory

_Last updated: 2026-12-20_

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

## 4. Current state

- **2026-12-20:** Project folder `D:\backtest-autopsy` was empty. Created project memory docs and the
  top-level folder skeleton. **No application code exists yet.** Next step is Phase 1 completion
  (schemas) and Phase 2 (quantitative core). See `ROADMAP.md`.

## 5. Environment notes

- Primary working copy: `D:\backtest-autopsy` on the owner's Windows machine.
- No Git repository or remote attached yet. **Recommended:** initialise Git and push to a private
  GitHub repository so work is versioned and reviewable.
- No deployment credentials available yet; deliverable target is a locally runnable app plus
  deployment-ready Docker configuration.

## 6. Open questions

- Where should the canonical repository live (private GitHub repo vs. local only)?
- Target free-tier hosts to verify at deployment time (candidates: Render, Fly.io, Railway for the
  API; Vercel for the frontend; Neon/Supabase for PostgreSQL). Free-tier limits must be re-checked
  when deploying, not assumed.

## 7. Glossary

- **Recalculated:** metric computed by our engine from raw trades/prices/returns.
- **Assessed from summary:** only user-reported statistics available; plausibility checks only.
- **PSR / DSR:** Probabilistic / Deflated Sharpe Ratio (Bailey & López de Prado).
- **PBO:** Probability of Backtest Overfitting via CSCV (Bailey, Borwein, López de Prado, Zhu).
- **CPCV:** Combinatorial Purged Cross-Validation.
