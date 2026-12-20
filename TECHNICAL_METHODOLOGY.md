# Technical Methodology

This document describes only the metrics currently implemented and the assumptions future research features must make explicit. The current API accepts a sequence of equally spaced **simple periodic returns** as decimal values.

## Implemented measures

Let `r_t` be periodic simple returns, `n` the observation count, and `A` periods per year.

- **Total return:** `prod(1 + r_t) - 1`.
- **Annualized return:** `(prod(1 + r_t)) ** (A / n) - 1`. A total loss maps to `-1`. This geometric annualization assumes equal period spacing and does not imply the observed rate will persist.
- **Annualized volatility:** sample standard deviation of periodic returns (`ddof=1`) multiplied by `sqrt(A)`. It is undefined for fewer than two observations.
- **Sharpe ratio:** mean of periodic returns minus the per-period risk-free rate, divided by sample standard deviation, multiplied by `sqrt(A)`. Risk-free input must already use the same period convention. Undefined when fewer than two observations or zero sample deviation.
- **Maximum drawdown:** minimum of `equity_t / running_peak_t - 1`, where equity starts at 1 and compounds each return; the initial equity is included as a peak.

## Validation and limitations

Inputs must be finite simple returns, each at least `-1`; `periods_per_year` must be positive; risk-free rate must be finite. These metrics do not validate timestamps, trade execution, data provenance, benchmark alignment, taxes, market impact, or the absence of look-ahead/survivorship bias. They are sensitive to sampling frequency and return construction. A single sequence cannot establish statistical significance or robustness.

No PBO, Deflated Sharpe Ratio, Monte Carlo, walk-forward, cost, or bias diagnostic is currently implemented. Such results require sufficient data and explicit methodological choices; they must never be fabricated or silently inferred. Future methods should cite primary references, document assumptions, and include independently checked formulas and edge-case tests.
