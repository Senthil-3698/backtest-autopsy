# CLAUDE.md — Operating Rules for Backtest Autopsy

> Tagline: **"Don't Trust the Backtest. Audit It."**
> Read this file first in every new session, then `MEMORY.md`, then `DEVELOPMENT_STATUS.md`.

## What this project is

Backtest Autopsy is an independent quantitative strategy **auditing** platform. It evaluates how
trustworthy a backtest's historical performance claims are: mathematical correctness,
reproducibility, statistical robustness, risk, execution assumptions and biases. It produces an
explainable **Strategy Integrity Report** (interactive dashboard + PDF).

It is **not** a trading platform, signal service, stock screener or generic backtesting dashboard.
It never executes trades, gives buy/sell instructions, or presents an integrity score as a
probability of future returns.

## Repository layout

```
backtest-autopsy/
├── CLAUDE.md · MEMORY.md · DEVELOPMENT_STATUS.md · ROADMAP.md
├── ARCHITECTURE.md · TECHNICAL_METHODOLOGY.md · SECURITY.md · CONTRIBUTING.md
├── quantitative_engine/       # package `autopsy_engine`: pure-Python analytics + tests/
├── backend/                   # package `backtest_autopsy`: FastAPI, jobs, DB, PDF + tests/
├── frontend/                  # Next.js 16 + React 19 + TypeScript + Tailwind 4 + Recharts
├── tests/e2e/                 # Playwright smoke test of the full journey
├── documentation/             # formulas, API, deployment, testing guides
├── deployment/                # deployment notes (Dockerfiles and compose live at the root)
├── Dockerfile · compose.yaml · .env.example
└── .github/workflows/ci.yml
```

## Non-negotiable rules

1. **Mathematical correctness first.** Every metric has a documented definition in
   `TECHNICAL_METHODOLOGY.md`, a unit test, edge-case tests, and a hand-calculated toy check.
2. **Never fabricate** data, results, test outcomes, parameter trials or independent observations.
   If a test cannot be run from the supplied inputs, report *"Unable to assess"* and say why.
3. **Verified vs. assessed.** Distinguish results recalculated from raw data from results that can
   only be assessed from user-supplied summaries. Never claim to verify what cannot be reproduced.
4. **No look-ahead.** Signals use data up to bar *t*; fills happen at bar *t+1* open (default) or
   later. Any exception is explicit, configurable and disclosed in the report.
5. **Never silently discard data.** Invalid rows are counted, reported and shown to the user.
6. **Absence of evidence ≠ evidence of absence.** "No issue detected within tested scope" is the
   strongest clean label a bias check may emit.
7. **No placeholders presented as features.** No fake buttons, mock numbers or decorative charts.
   Unfinished UI is hidden or clearly marked "not yet available".
8. **Privacy.** User datasets are never sent to third-party AI services. Disclose server-side
   processing honestly. No hardcoded secrets.
9. **Synthetic data is always labelled synthetic** and never presented as real performance.
10. **Never hide failing tests** or edit expected values to make tests pass. Record defects in
    `DEVELOPMENT_STATUS.md`.

## Engineering conventions

- Python ≥ 3.11, type hints everywhere. `mypy --strict` (with pandas-stubs) is enforced in CI for `quantitative_engine`.
- Python dependencies are pinned in `requirements/*.lock` (uv, used as pip constraints); regenerate them when a range changes.
- `quantitative_engine` is importable and testable without FastAPI, a database or a network.
- Deterministic analytics: every stochastic routine takes an explicit `seed`; seeds are stored in
  the analysis configuration and printed in the report.
- Vectorised NumPy/Pandas; no row-wise Python loops on large series unless documented.
- Frontend: TypeScript strict mode, accessible components (WCAG 2.1 AA target), dark + light theme.
- Free/open-source first. Any new dependency needs a reason recorded in `MEMORY.md` → Decisions.

## Session workflow for agents

1. Read `CLAUDE.md`, `MEMORY.md`, `DEVELOPMENT_STATUS.md`.
2. Inspect the code you are about to change.
3. Implement → test → review → fix → re-test.
4. Update `DEVELOPMENT_STATUS.md` (and `MEMORY.md` for decisions, `ROADMAP.md` for scope changes).
5. Never claim a task complete without running its tests.

## Responsible-use disclaimer (must appear in UI and reports)

Backtest Autopsy is an analytical and educational research tool. Historical and simulated results
do not guarantee future performance. Integrity assessments describe the quality of the supplied
backtest evidence, not the likelihood of future profitability. Nothing produced is investment advice.
