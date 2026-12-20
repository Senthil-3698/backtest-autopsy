# Roadmap

This is a direction, not a promise or a claim that listed features exist. Changes should be designed and tested incrementally.

## Foundation

- [x] Repository documentation, baseline CI, local container configuration.
- [x] Minimal API and tested return-series performance metrics.
- [ ] Lock and routinely review dependencies; define release and versioning policy.
- [ ] Establish reproducible analysis configuration and artifact schema.

## Research integrity

- [ ] Timestamped price/return data validation and provenance reporting.
- [ ] Transaction-cost and slippage sensitivity analysis.
- [ ] Out-of-sample and walk-forward evaluation.
- [ ] Parameter sensitivity and Monte Carlo robustness analysis with recorded seeds.
- [ ] Look-ahead and survivorship-bias diagnostics.
- [ ] PBO and Deflated Sharpe Ratio when prerequisites are met.

## Product

- [ ] Interactive analysis dashboard and strategy comparison.
- [ ] Reproducible, downloadable Strategy Integrity Reports (PDF).
- [ ] Secure upload, retention, access-control, and deletion model before handling user data.
- [ ] PostgreSQL-backed persistence after threat modeling and migration design.

Prioritization should follow validated user needs, methodological review, security readiness, and maintainability—not feature count.
