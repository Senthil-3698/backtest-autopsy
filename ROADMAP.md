# ROADMAP.md

_Last updated: 2026-12-21. A direction, not a promise. Items move only when implemented and tested._

## Done (Phase 1 to 3)

- [x] Engine: ingestion, validation, metrics, risk, costs, strategies, simulator, overfitting,
      robustness, bias checks, scoring, synthetic samples.
- [x] API: uploads, jobs, persistence, PDF reports, sharing, retention, deletion.
- [x] Web UI covering all ten navigation sections, plus the shared-report view.
- [x] Docker, compose, CI, documentation.

## Next (Phase 4: production readiness)

- [ ] Verify Docker builds and run the CI workflow on GitHub; fix whatever fails.
- [ ] Alembic migrations; exercise PostgreSQL in CI.
- [ ] Object storage for uploads (S3-compatible) so ephemeral-disk hosts work.
- [ ] Deploy a public demo (frontend on Vercel Hobby, API on Render free) with synthetic samples only.
- [ ] `pip-audit` and `npm audit` in CI; pin dependency versions with lock files for Python.

## Later (Phase 5: depth)

- [ ] Optional accounts (email magic link) so audits follow the user across devices.
- [ ] Optimisation-grid upload for Workflow C (trial matrix from external backtesters) in the UI.
- [ ] Label-based ML workflow using the existing purged k-fold and CPCV splitters.
- [ ] Multi-asset portfolio audits; survivorship checks against a delisting list.
- [ ] Strategy comparison view (two audits side by side).
- [ ] Shared queue (Redis/RQ) for multi-instance scaling.
- [ ] Calibrate severity thresholds against a library of documented real-world backtest failures.
