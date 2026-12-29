# Backtest Autopsy

**Don't trust the backtest. Audit it.**

Backtest Autopsy is an open-source quantitative strategy auditing platform. You upload a trade
history, an OHLCV price series (and pick a built-in strategy), or a return series. It recalculates
the performance, stress-tests costs, runs overfitting and out-of-sample checks, screens for common
biases and produces an explainable **Strategy Integrity Report**, both as an interactive dashboard
and as a 16-section PDF.

It is **not** a trading platform. It never executes trades, gives signals or personalised advice,
and its outcome labels describe the quality of the supplied evidence, not future returns.

> **Live at [backtestautopsy.com](https://backtestautopsy.com)**, free and with no sign-up. See
> [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for verified test results and known gaps.

## What it does

| Workflow | Input | What is verified |
|---|---|---|
| A. Trade history audit | Trade-level CSV (flexible column mapping) | P&L reconciliation, trade statistics, realised equity, cost re-pricing, concentration, claimed-metric check |
| B. Strategy audit | OHLCV CSV + one of 8 built-in strategies | Full re-simulation (signal at close *t*, fill at open *t+1*), cost grid, break-even cost, parameter grid, walk-forward, PBO, DSR |
| C. Returns / research audit | Periodic return series, optional benchmark | Risk, tails, bootstrap CIs, PSR/DSR, regime and subperiod analysis |

Trade and return audits also accept a **variant grid** exported from any backtester (the returns
of every parameter set tried). It enables PBO (CSCV), a measured Deflated Sharpe Ratio and a check
of how the audited variant was selected. Completed audits can be **compared side by side**.

Analytics include CAGR, Sharpe, Sortino, Calmar, drawdown episodes, historical / Gaussian /
Cornish–Fisher VaR and ES, Jarque–Bera, rolling volatility and Sharpe, beta / alpha / information
ratio, Probabilistic and Deflated Sharpe Ratio, Minimum Track Record Length, PBO via CSCV, purged
k-fold and CPCV splits, stationary bootstrap (Politis–White block length), Monte Carlo trade
permutation, walk-forward analysis, parameter-neighbour stability, and a square-root market-impact
estimate.

About 25 bias and integrity checks emit findings with a severity (Critical, High, Moderate, Low,
No issue detected within tested scope, Unable to assess), technical and plain-English explanations,
evidence and limitations. Findings roll up into eight dimensions and one of five outcomes:
**Strong Evidence, Conditional Evidence, Weak Evidence, High Integrity Concerns, Insufficient
Evidence**. The rules are documented in [TECHNICAL_METHODOLOGY.md](TECHNICAL_METHODOLOGY.md).

Nine **synthetic** sample datasets (clearly labelled as synthetic everywhere) demonstrate each
workflow and outcome: a robust trend, an overfit random walk, a multi-asset trend portfolio, a
monthly momentum ranking, a leaky ML signal, a cross-sectional ML factor, a high-turnover scalper,
a short-volatility return stream with inflated claims, and a regime-dependent strategy.

Trade exports from **TradingView** (List of trades), **QuantConnect** (Download Trades) and
**MetaTrader 5** (Strategy Tester report) are recognised and converted automatically.

## A finding you can reproduce

`scripts/hidden_loss_simulation.py` runs three robots with no trading skill on simulated random-walk
prices (60 runs each). Grid robots that keep adding to losing trades showed a median closed-trade
drawdown of only 0.7% among the 57 that survived; the report now rates 56 of them High Integrity
Concerns. The fixed-size control robots are also mostly rated High Integrity Concerns (55 of 60),
for other reasons such as deep drawdown and small samples, so read the named checks, not only the
rating.

```bash
PYTHONPATH=quantitative_engine python scripts/hidden_loss_simulation.py
```

## Stack

- `quantitative_engine/` : the `autopsy_engine` Python package (numpy, pandas, scipy, pydantic). No web or DB dependencies.
- `backend/` : the `backtest_autopsy` FastAPI service (SQLAlchemy, SQLite or PostgreSQL, ReportLab + Matplotlib PDFs, database-backed job queue).
- `frontend/` : Next.js 16, React 19, TypeScript, Tailwind CSS 4, Recharts 3. Proxies `/api/*` to the backend.
- `tests/e2e/` : Playwright smoke test of the full user journey.

## Run locally

Requirements: Python 3.11+ and Node.js 22+.

```bash
# 1. Engine + API
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e quantitative_engine[test] -e backend[dev]
uvicorn backtest_autopsy.api:app --port 8000              # data goes to ./data by default

# 2. Web UI (second terminal)
cd frontend
npm ci
npm run dev                                               # http://localhost:3000
```

Or with Docker (API + UI + PostgreSQL):

```bash
cp .env.example .env
docker compose up --build                                 # UI on http://127.0.0.1:3000
```

## Test

```bash
pytest quantitative_engine/tests backend/tests            # 89 tests
cd frontend && npx tsc --noEmit && npm run build
node tests/e2e/smoke.mjs                                  # needs API on :8000, UI on :3000, Playwright installed
```

## Public website

[Deploy to Render](https://render.com/deploy?repo=https://github.com/Senthil-3698/backtest-autopsy)
creates the whole site (website and API in one free service, `Dockerfile.web`) and a free
PostgreSQL database from `render.yaml`. Uploads are on with short retention; set
`BA_DEMO_MODE=true` for samples only. Details and limits: [DEPLOYMENT.md](documentation/DEPLOYMENT.md).

## Privacy

Files are processed **on the server running the API**, not in your browser. Nothing is sent to
third-party AI services. Uploads are scoped to an anonymous browser cookie, raw files are deleted
after 30 days and results after 180 days by default, and you can delete everything from Settings.
Share links are opt-in, expire, can be revoked, and show a redacted report. See
[SECURITY.md](SECURITY.md).

## Documentation

[ARCHITECTURE](ARCHITECTURE.md) · [TECHNICAL_METHODOLOGY](TECHNICAL_METHODOLOGY.md) ·
[QUANTITATIVE_FORMULAS](documentation/QUANTITATIVE_FORMULAS.md) ·
[API](documentation/API_DOCUMENTATION.md) · [DEPLOYMENT](documentation/DEPLOYMENT.md) ·
[TESTING](documentation/TESTING.md) · [SECURITY](SECURITY.md) · [CONTRIBUTING](CONTRIBUTING.md) ·
[ROADMAP](ROADMAP.md)

## Disclaimer

Backtest Autopsy is an analytical and educational research tool. Historical and simulated results
do not guarantee future performance. Integrity assessments describe the quality of the supplied
backtest evidence, not the likelihood of future profitability. Nothing produced is investment advice.

## License

MIT. See [LICENSE](LICENSE).
