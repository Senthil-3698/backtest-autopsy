# ROADMAP.md

_Last updated: 2026-12-21. A direction, not a promise. Items move only when implemented and tested._

## Done (Phase 1 to 3)

- [x] Engine: ingestion, validation, metrics, risk, costs, strategies, simulator, overfitting,
      robustness, bias checks, scoring, synthetic samples.
- [x] API: uploads, jobs, persistence, PDF reports, sharing, retention, deletion.
- [x] Web UI covering all ten navigation sections, plus the shared-report view.
- [x] Docker, compose, CI, documentation.

## Next (Phase 4: production readiness)

- [x] Verify Docker builds and the compose stack end to end; repeat in CI.
- [x] Alembic migrations; exercise PostgreSQL in CI.
- [x] Object storage for uploads (S3-compatible) so ephemeral-disk hosts work.
- [x] `pip-audit` and `npm audit` in CI.
- [x] Public demo kit: Render Blueprint, demo mode, Vercel build guard.
- [x] Deploy the public website (Render Blueprint; live at https://backtest-autopsy.onrender.com since 2026-12-22).
- [x] Pin Python dependency versions with a lock file (`requirements/*.lock`), and enforce `mypy --strict` on the engine in CI.
- [x] Shared rate-limit store and job queue for more than one API instance (database-backed, no Redis).

## Later (Phase 5: depth)

- [x] Cross-device access via private access keys (email magic links are not possible on free hosts, which block SMTP).
- [x] Variant-grid upload (trial matrix from external backtesters) for trade and return audits.
- [x] Label-based ML-signal workflow: held-out skill with overlap-adjusted significance, train/test decay, purged-CV leakage probe, feature screen.
- [x] Cross-sectional ML panels (many assets per date): per-date IC, Newey-West inference, quintile spread, date-blocked purged probe.
- [x] CPCV path distributions for the ML leakage probe.
- [x] Rebalanced, ranking-based portfolio audits (top-N momentum, low volatility, reversal; monthly to yearly).
- [x] Multi-asset portfolio audits (up to 50 symbols, equal-capital sleeves) with survivorship evidence from where each history ends.
- [x] Delisting returns (optional column on the last bar) applied to open positions; survivorship check uses them.
- [x] Point-in-time index membership files: leaver-vs-stayer coverage and universe look-ahead for portfolio and ML-panel audits.
- [x] Audit comparison view (2 to 4 audits side by side).
- [x] Parameter-aware grids (parse parameter values from variant names) for neighbour stability on external grids.
- [x] Shared queue for multi-instance scaling (database-backed; Redis not needed).
- [x] Calibrate severity thresholds against published evidence (calibration 1.0: provenance for every rule, reproduced published examples).
- [x] Extend calibration (1.1): 20 of 36 rules cite evidence; 16 remain judgement.
- [ ] Anchor more judgement thresholds as citable evidence is found.
- [x] Platform trade importers: TradingView, QuantConnect, MetaTrader 5.
- [x] Instant sample reports (reuse identical deterministic runs).
- [x] Weighted ranking portfolios (inverse volatility, linear rank).
- [ ] More importers when users ask (NinjaTrader, Backtrader analyzers, MetaTrader 4 statements).

## Deferred ideas

- **Equity or mark series beside a trade history** (independent evaluation, 2027-01-01): an optional file of time-stamped account equity would measure the drawdown with open trades directly instead of bounding it from fills.
- **Open-loss depth from daily prices** (public comment, 2026-12-28): optional daily high/low file next to a trade history, to estimate the adverse move while positions stayed open with no fill. Value only full days strictly between fills, so the figure stays a lower bound; needs a price feed matching the broker. Check the feed first: every fill should fall inside that day's high-low, allowing for spread and the broker's day boundary; if not, report no depth. Deferred until more visitors upload their own files.
