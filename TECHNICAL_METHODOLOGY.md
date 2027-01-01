# TECHNICAL_METHODOLOGY.md — Backtest Autopsy

_Last updated: 2026-12-21 · Status: implemented in `quantitative_engine/autopsy_engine` (engine 0.1.0).
Sections 0–9 are the method; section 10 lists the exact thresholds the code applies; section 11
covers uploaded variant grids. Formula-level
detail with code references is in `documentation/QUANTITATIVE_FORMULAS.md`._

## 0. Conventions

- Simple period returns $r_t = V_t / V_{t-1} - 1$; log returns $\ell_t = \ln(1+r_t)$.
- $P$ = periods per year, inferred from the median timestamp spacing and confirmed by the user
  (daily equities 252, crypto daily 365, weekly 52, monthly 12, intraday = bars/day × trading days).
  Irregular sampling is flagged; annualised figures are then marked approximate.
- Risk-free rate $R_f$ (annual, user-configurable, default 0) converted per period as
  $r_f = (1+R_f)^{1/P} - 1$.
- Sample standard deviation uses $\text{ddof}=1$.
- **Time-series metrics** (from an equity/return series) and **trade-level metrics** (from closed
  trades) are reported in separate tables and never mixed without explanation.

## 1. Performance (time-series)

| Metric | Definition |
|--------|-----------|
| Total return | $V_T/V_0 - 1 = \prod(1+r_t) - 1$ |
| CAGR | $(V_T/V_0)^{1/Y} - 1$, $Y$ = elapsed calendar years (days/365.25); undefined if $V_T \le 0$ |
| Arithmetic mean | $\bar r = \frac1n\sum r_t$; annualised $\bar r \cdot P$ (labelled as such) |
| Geometric mean | $\left(\prod(1+r_t)\right)^{1/n} - 1$ |
| Annualised volatility | $\sigma \sqrt{P}$ (i.i.d. assumption disclosed) |
| Sharpe | $\dfrac{\text{mean}(r_t - r_f)}{\text{std}(r_t - r_f)}\sqrt{P}$; undefined when std = 0 |
| Downside deviation | $\sqrt{\frac1n\sum \min(r_t - \tau, 0)^2}$ over **all** $n$ observations, $\tau$ = MAR per period |
| Sortino | $\dfrac{\text{mean}(r_t-\tau)}{DD}\sqrt{P}$ |
| Max drawdown | $\min_t (V_t / \max_{s\le t} V_s - 1)$ |
| Calmar | $\text{CAGR} / |\text{MDD}|$ (full sample unless stated) |
| Drawdown duration | bars/days from peak to recovery to a new peak; open drawdowns reported as unrecovered |
| Skewness / kurtosis | bias-corrected sample estimators; kurtosis reported as **excess** |
| Exposure | fraction of bars with non-zero position |
| Turnover | $\sum |\Delta w_t| / 2$ per year |

## 2. Trade-level statistics

Win rate = wins / trades with non-zero P&L (zero-P&L trades counted separately); profit factor =
gross profit / |gross loss| (∞ reported as "undefined: no losing trades"); expectancy = mean net P&L
per trade; payoff ratio = avg win / |avg loss|; best/worst trade; max consecutive wins/losses;
average holding period. Gross vs. net P&L reconciled: $\text{net} = \text{gross} - \text{commission}
- \text{slippage}$, mismatches beyond tolerance become data-quality findings.

## 3. Risk

- **Historical VaR$_\alpha$**: $-Q_{1-\alpha}(r)$ (empirical quantile, linear interpolation).
- **Historical ES$_\alpha$**: $-\text{mean}(r \mid r \le Q_{1-\alpha})$.
- **Parametric (Gaussian) VaR**: $-(\mu + z_{1-\alpha}\sigma)$; shown only alongside a normality test
  (Jarque–Bera) and labelled as model-dependent.
- **Cornish–Fisher VaR**: skew/kurtosis-adjusted quantile; flagged unreliable for extreme moments.
- Rolling volatility and rolling Sharpe with user window (default 63 bars).
- Concentration: Herfindahl index of P&L by symbol and by month; long/short P&L contribution.

## 4. Transaction-cost stress testing

- Scenarios: zero-cost baseline, user costs, commission grid, slippage grid (bps), half-spread grid.
- Trades re-priced: buy fill × (1 + c), sell fill × (1 − c), with c in fractional terms.
- **Break-even cost**: smallest per-side cost $c^*$ where net total return (or Sharpe) ≤ 0, found by
  bisection; reported as "not reached within tested range" if applicable.
- **Market impact** (only when volume/ADV and volatility exist): square-root model
  $I = Y \sigma_{daily}\sqrt{Q/ADV}$ with $Y$ user-set (default 1.0). Disclosed as an approximation.
  A flat cost is never described as a market-impact model.

## 5. Robustness

- Parameter sensitivity grid + stability metric (dispersion of Sharpe across neighbouring params).
- Walk-forward: rolling or anchored train/test windows; parameters chosen in-sample only.
- IS vs. OOS degradation ratio $SR_{OOS}/SR_{IS}$.
- Monte Carlo trade-order reshuffle (seeded) → distribution of MDD and final equity.
- **Stationary bootstrap** (Politis–Romano) for metric confidence intervals; block length via
  Politis–White; i.i.d. bootstrap only as a labelled comparison.
- Execution perturbation: random fill delay / price noise within user bounds.
- Subperiod and regime analysis (volatility terciles, trend vs. range via benchmark, user dates).

## 6. Overfitting statistics

- **PSR** (Bailey & López de Prado 2012), non-annualised $\widehat{SR}$, $n$ observations,
  skew $\gamma_3$, raw kurtosis $\gamma_4$:
  $PSR(SR^*) = \Phi\!\left(\dfrac{(\widehat{SR}-SR^*)\sqrt{n-1}}{\sqrt{1-\gamma_3\widehat{SR}+\frac{\gamma_4-1}{4}\widehat{SR}^2}}\right)$
- **DSR** (Bailey & López de Prado 2014): PSR with
  $SR^* = \sqrt{V[\widehat{SR}_k]}\left((1-\gamma)\Phi^{-1}\!\left(1-\tfrac1N\right)+\gamma\Phi^{-1}\!\left(1-\tfrac1{Ne}\right)\right)$,
  $\gamma \approx 0.5772$. **Requires** the number of trials $N$ and the variance of trial Sharpes;
  without them DSR is "Unable to assess" — never imputed.
- **Minimum Track Record Length** from the PSR inversion.
- **PBO via CSCV** (Bailey, Borwein, López de Prado, Zhu 2014): $T\times N$ trial-return matrix
  split into $S$ (even) blocks; for each of $\binom{S}{S/2}$ IS/OOS splits select best IS trial,
  compute its OOS relative rank $\omega = \text{rank}/(N+1)$, logit $\lambda=\ln(\omega/(1-\omega))$;
  $PBO = \Pr[\lambda \le 0]$. **Requires** the full trial matrix.
- **Purged k-fold with embargo** and **CPCV** (López de Prado 2018) for label-based strategies.

## 7. Bias diagnostics

Each check outputs a `Finding`: severity ∈ {Critical, High, Moderate, Low, No issue detected within
tested scope, Unable to assess}, technical explanation, plain-English interpretation, evidence
(numbers/charts), financial significance, limitations.

| Bias | Example evidence |
|------|------------------|
| Look-ahead | fills at prices outside the bar's [low, high]; entries at the signal bar's close; fills before signal timestamps |
| Survivorship | universe contains only currently-listed symbols; no delisted tickers; user declaration |
| Data snooping | number of trials reported; DSR; PBO |
| Overfitting | parameter-cliff sensitivity, OOS degradation, PBO |
| Leakage | feature timestamps ≥ label timestamps; overlapping labels without purging |
| Execution | fills at extreme prices, zero slippage on large sizes vs. volume, trading on zero-volume bars |
| Corporate actions | unadjusted vs. adjusted price gaps around splits/dividends |
| Benchmark | correlation/beta to chosen benchmark, asset-class mismatch |
| Regime | share of total P&L from top 5% of months; subperiod Sharpe dispersion |

## 8. Integrity scoring

Dimensions: data integrity, reproducibility, statistical reliability, risk quality, execution
realism, out-of-sample robustness, parameter stability, bias exposure. Each scored on a coarse
ordinal scale with **evidence coverage** (share of applicable checks actually run). Missing evidence
lowers coverage, not the score. Outcome label (Strong / Conditional / Weak Evidence, High Integrity
Concerns, Insufficient Evidence) follows documented rules: e.g. any Critical finding → High
Integrity Concerns; coverage below threshold → Insufficient Evidence. A composite number, if shown,
is rounded to avoid false precision and always shown with its components.

## 9. Reproducibility

Every report lists: dataset SHA-256, config JSON hash, engine version, all seeds, analysis ID and
UTC timestamp. Re-running with the same triple must reproduce identical numbers.

## 10. Implemented execution model and thresholds

### 10.1 Strategy simulator (Workflow B)

- Target position is computed from data up to and including the close of bar *t*; the fill happens
  at the **open of bar t+1**. A test shifts every input after *t* and asserts identical signals
  for all 8 strategies (no look-ahead).
- Fill price = open × (1 ± slippage_bps/10⁴); commission = notional × commission_bps/10⁴ + fixed fee.
- Position size = `position_fraction` × current equity, fractional units, no rebalancing while
  held. Simulation stops if equity reaches zero. Fills on zero-volume bars are counted and reported.
- Break-even cost: bisection on extra per-side bps up to 500 bps (strategy) or 2000 bps (trade
  re-pricing). "Already unprofitable" (break-even 0) is reported as its own High finding.

### 10.2 Severity thresholds (from `bias.py`)

| Check | Critical | High | Moderate | Low |
|---|---|---|---|---|
| Sample size (worst of) | n < 30 | n < 126 or PSR < 0.5 | PSR < 0.9, PSR unavailable, MinTRL > n, trades < 10 | PSR < 0.95, trades < 30 |
| Bootstrap Sharpe CI | | upper ≤ 0 | lower ≤ 0 | lower < 0.3 |
| DSR | | < 0.5 | < 0.9 | < 0.95 |
| Tail risk | | excess kurtosis > 10 or skew < −2 | kurtosis > 3, skew < −0.5, or ES/VaR > 1.8 | normality rejected at 5% |
| Trade concentration | | profit gone without best 5% of trades | < 30% of profit left | top symbol > 70% of P&L (> 3 symbols) |
| Cost survival (break-even, bps/side) | ≤ 1 | < 5, or already unprofitable | < 15 | < 30, or no baseline costs modelled |
| Costs declared | | zero total costs | | |
| Fills outside bar range | ≥ 10% of trades | ≥ 1% | | < 1% |
| P&L reconciliation | | ≥ 10% mismatched | ≥ 2% | > 0 |
| Claimed metrics | ≥ 2 claims overstated | 1 overstated | understated or mismatched | |
| Regime | | profit gone without best year (≥ 4 years) | < 50% positive years; volatility-regime Sharpe sign flip | profit gone without top 10% of months; < 24 months |
| Walk-forward | | OOS Sharpe ≤ 0 | efficiency < 0.3 | efficiency < 0.6 |
| Split sample (70/30) | | | early positive, late ≤ 0 | always at least Low: it is not true OOS |
| Parameter stability | | positive-Sharpe share < 0.3 or neighbour retention < 0.5 | share < 0.6 or retention < 0.75 | retention unavailable |
| PBO | > 0.75 | > 0.5 | > 0.25 | > 0.1 |

**PBO nuance.** When PBO is Moderate or worse but the selected variant lost money out of sample in
fewer than 5% of CSCV splits, the finding is downgraded to Low with an explanation. A high PBO
then reflects near-equivalent variants (selecting the best is no better than random because all are
similar), not a fitted winner. This follows Bailey et al., who read PBO together with the
probability of OOS loss and the performance-degradation slope.

Tolerances for claimed-metric checks are absolute + relative per metric (`_TOL` in `bias.py`).

### 10.3 Scoring

Points: Critical 0, High 25, Moderate 55, Low 80, No issue detected 100. "Unable to assess" earns
no points and lowers coverage. Dimension score = mean points of assessed checks (rounded to 5);
composite = coverage-weighted mean of dimension scores (rounded to 5), then capped at 50 when a hidden-risk check (§18) is High and at 30 when one is Critical, and at 50 when the sample-size check is Critical (judgement; the lowest cap applies). Outcome rules, in order:

1. any Critical finding → High Integrity Concerns
2. two or more High findings → High Integrity Concerns
3. coverage < 50% → Insufficient Evidence
4. composite ≥ 80, no High, walk-forward or PBO scoring ≥ 75, and the open-loss check not "Unable to assess" → Strong Evidence
5. composite ≥ 65 → Conditional Evidence
6. otherwise → Weak Evidence

Since engine 0.15.0 (calibration 1.5), a trade audit whose open-loss check is "Unable to assess" carries a
notice beside the score and in the PDF saying that losses on open trades were not checked. The composite is
unchanged: missing evidence is not evidence of a fault. Audits without an open-loss check (return series,
price bars, ML signals) are not affected.

The thresholds are judgement calls, documented so they can be challenged. They were first calibrated
on the synthetic samples (nine as of engine 0.9, whose expected labels are fixed in tests); since
calibration 1.4, 20 of the 41 cite published evidence (§16).

### 10.4 What the evidence can support (engine 0.16.0, calibration 1.6)

- **Evidence sufficiency** is stated apart from the score and the label. A report says "Insufficient
  evidence to qualify this backtest" when the sample-size check is Critical (fewer than 30 return
  observations) or coverage is below 50%. The statement comes before the score on screen and in the PDF.
  Only the sample-size case caps the score (at 50); low coverage never does, because missing evidence
  is not evidence of a fault.
- **Annualised figures** (CAGR, volatility, Sharpe, Sortino, Calmar) are marked unstable, and still shown,
  when the record is shorter than one year, has fewer than 30 return observations or, for trade
  histories, fewer than 30 closed trades. The one-year rule follows the GIPS Standards Handbook for
  Firms (discussion of provision 1.A.3: "Returns for periods of less than one year must not be
  annualized"); the two counts are judgement.
- **Scope of a clean open-loss result.** When the check saw only fill moments, or only some trades'
  worst points, the label names that scope, for example "No issue detected at observed fills only".
  The severity, and so the score, is unchanged.
- **Minimum track record length** assumes the measured Sharpe, skew and kurtosis are the true ones.
  Above 10 times the record (judgement) it is marked not informative: near a zero Sharpe the formula
  diverges, which means no measurable edge, not a waiting time.
- **Best 5% of trades** removes ceil(0.05 n) trades, so at least one. The report gives the count and
  the share removed, and says the test is coarse when that share is above 10%.
- **Signs.** VaR and ES are loss sizes (positive = loss). Drawdowns are changes from a running peak
  (zero or negative). Non-zero percentages that would print as zero keep two significant digits.
- **Synthetic data.** "Built-in synthetic sample" is set by the server for the site's own samples.
  `declared_synthetic` is the user's statement about an upload; it is printed and never verified.

### 10.5 Stability over time

- **Split point.** `split_fraction` (0.5 to 0.9, default 0.7) sets the early/late split that is graded.
  The Sharpe ratios for splits at 50, 60, 70 and 80% are shown beside it and do not change the severity.
- **Change point** (`robustness.change_point`, at least 60 observations): OLS-based CUSUM on the mean,
  `max_k |S_k| / (omega sqrt(n))`, with `omega^2` the Bartlett long-run variance at lag
  `floor(4 (n/100)^(2/9))` and the p-value from the Kolmogorov distribution. Toy check: thirty +1 then
  thirty -1 gives omega^2 = 3.75, statistic 2, p = 0.00067. Descriptive; not graded.
- **Rolling trades** (`robustness.rolling_trades`, at least 60 closed trades): mean net P&L and profit
  factor over the last 30 closed trades. Profit factor is undefined in a window without a loss. Not graded.

None of these is an out-of-sample test: they all look at the whole history.

## 11. Uploaded variant grids (trade and return audits)

Users may upload the periodic returns of every variant they tried (wide: date + one column per
variant; or long: date, variant, return). `trials.py` validates it: invalid and duplicate dates
are excluded and counted, constant or empty variants are listed and excluded, and dates on which
any variant is missing are excluded from the matrix (CSCV needs a complete T × N matrix) and
counted. Percent input is detected once for the whole grid. Up to 2,000 variants.

- **PBO** is computed by CSCV on the grid. For large grids the number of splits is capped so that
  splits × T × N ≤ 2·10⁹ (at least 200, at most 5,000), sampled with the audit seed and disclosed.
- **DSR** uses N = max(declared trial count, grid variants), since the grid proves at least that
  many were tried, and the variance of per-period trial Sharpe ratios measured from the grid. It
  is computed from the grid only when the grid's inferred sampling frequency is within ±15% of the
  audited series'; otherwise the reason is reported and declared values (if any) are used.
- **Selection check** (`grid_selection`): Moderate if the named audited variant is not in the grid,
  or if it is the best variant while fewer than 50% of variants have a positive Sharpe; Low if no
  variant correlates ≥ 0.9 with the audited returns (grid may belong to another strategy) or the
  grid cannot be tied to the audited series at all.
- PBO was checked against an independent from-scratch CSCV implementation on the same matrix
  (identical result) during development.
- **Walk-forward re-selection** runs on every uploaded grid (it needs only the variant returns):
  the grid is cut into `walk_forward_folds + 1` contiguous segments; for each fold the best
  in-sample Sharpe variant on all earlier segments (anchored, at least 126 observations) is
  applied to the next segment, and the out-of-sample pieces are stitched. This evaluates the
  selection process behind the grid, not the audited series itself, and the report says so.

### Parameter-aware grids

When every variant name carries the same numeric parameters, written `name=value` or
`name:value` and separated by `|`, `;`, a comma or a space (for example `fast=10|slow=50` or
`lb:20 z:1.5`), `trials.parse_variant_params` reads them (names are case-insensitive). If any
variant does not parse, names a different set of parameters, repeats a parameter, or two
variants have identical values, the whole analysis is reported as *not assessed* with the
reason. Nothing is guessed from partially readable names.

- Each variant's annualised Sharpe, total return and maximum drawdown are computed from its own
  returns at the grid's inferred frequency, and `parameter_stability` (as in Workflow B) gives the
  share of positive-Sharpe variants and the neighbour retention around a **centre** variant.
- The centre is, in order: the variant the user named as the audited one; otherwise the variant
  whose returns correlate ≥ 0.99 with the audited series; otherwise the best in-sample variant.
  The source of the centre is always shown, because in the last case the result describes the
  grid's best point, not the user's own choice.
- Neighbours are variants within one grid step of the centre on every varying parameter
  (steps are the sorted distinct values of each parameter, so irregular grids work).
- The heatmap shows the first two varying parameters. With more than two, each cell is the
  **median** Sharpe over the other parameters, the cell count `n` is kept, and the aggregation is
  stated beside the chart. Combinations absent from the grid are shown as "—", not as zero.

## 12. Multi-asset portfolio audits (OHLCV with a symbol column)

A price file may hold up to 50 symbols in long format (date, symbol, OHLC, optional volume).
Validation runs per symbol: duplicate timestamps are judged within a symbol, extreme moves are
measured within a symbol (so different price levels never look like a jump), rows with an empty
symbol are excluded and counted, and the portfolio construction is stated as an assumption.

**Construction** (`strategies/portfolio.py`):

- N usable symbols (at least 20 bars each; shorter ones are excluded and listed) each receive
  C/N of the starting capital C. Each sleeve runs the selected strategy on its own bars with
  the single-instrument simulator, so signals for a symbol use only that symbol's history up to
  bar t and fill at bar t+1 open. There are no cross-sectional signals, no rebalancing and no
  shared cash.
- The portfolio calendar is the union of all timestamps. Sleeve value on calendar date d is the
  sleeve's equity at its last bar at or before d; before its first bar it is C/N in cash.
  Portfolio equity E_d = Σ sleeve values, and portfolio returns are E_d / E_{d−1} − 1.
- After a symbol's last bar its sleeve is frozen at the last mark. A position open at that point
  is valued at the last close with no exit cost.
- **Delisting returns.** An optional `delisting_return` column (CRSP DLRET style; synonyms `dlret`,
  `delist_return`) gives the return from the last close to the delisting value, on the symbol's
  last usable bar. Values elsewhere, or below −100%, are reported in the data-quality report and
  ignored; a `%` sign is divided by 100. For a position of q units open at the last close P, the
  sleeve value changes by direction × q × P × r on the next calendar date (a short gains when
  r < 0); with no later date (or a single-symbol audit) it is booked on the final bar. Without a
  supplied value no delisting return is applied, which flatters results when the true final move
  was a large loss, and every portfolio report says which case applies.
- Exposure = mean over bars of (sleeves holding a position / N). Turnover = total traded notional
  / 2 / mean portfolio equity / years. Costs, fills and trades are the sums over sleeves.
- Share of capital for a sleeve = (final sleeve value − C/N) / C, so the shares sum to the
  portfolio's total return.
- Benchmark default: equal-capital buy-and-hold of the same symbols under the same sleeve rules,
  without costs, including any supplied delisting returns (a buy-and-hold holder always bears them).
  A sleeve's own total return, Sharpe and drawdown include its delisting step. Regimes use this buy-and-hold index as the market proxy.
- Cost stress, break-even, the parameter grid, walk-forward, PBO, DSR and the one-bar delay test
  re-simulate every sleeve. A grid is limited to 8,000 sleeve simulations (combinations × symbols).

**Delisting stress test** (`portfolio.delisting_stress`, hypothetical and labelled so): for symbols
that end early with a position open and no supplied delisting return, the portfolio is re-run
assuming −30% (Shumway 1997, NYSE/AMEX performance-related delistings), −55% (Shumway & Warther
1999, Nasdaq) and −100%. The table shows total return, CAGR, Sharpe and maximum drawdown for each
assumption next to the as-supplied result. These are published averages, never data from the file.

**Universe history check** (`universe_history`): a symbol "ends early" (or "starts late") when at
least max(5, 1% of calendar bars) fall after its last bar (before its first). If any symbol ends
early: Low when at least one of them has no delisting return (Moderate if, under the −30% stress,
total return turns non-positive or loses more than 10% of the as-supplied gain), and "no issue
detected within tested scope" when every one has one. If none ends early: Moderate, or Low when the user declared delisted members
were included (the declaration is then not visible in the data). Even the clean label only covers
what the file shows: it cannot prove the universe was chosen without hindsight.

## 13. ML-signal audits (Workflow D, `ml.py`)

**Input.** One row per date: a realised label *y_t* (for example the forward return from *t* to
*t+h*), and optionally the model's prediction *p_t*, the label's end time, a train/test marker and
feature values. Every unmapped column that is at least 90% numeric is treated as a feature that
was available at *t*; that availability is assumed, never verified, and the look-ahead finding
is therefore always "Unable to assess". Duplicate timestamps are excluded and reported (panels
of several assets are not yet supported). The user's model is never retrained.

**Label spans and uniqueness** (López de Prado 2018, ch. 4). The span *s_i* is the number of rows
from *t_i* to its label end, inclusive (from the label-end column, else the configured
`label_horizon`), truncated at the last row. Concurrency *c_t* = number of labels covering row
*t*. Uniqueness *u_i* = mean over the span of 1/*c_t*. Effective sample size *n_eff* = Σ *u_i*.
Toy check: spans [2, 2, 1] → *c* = [1, 2, 2], *u* = [0.75, 0.5, 0.5], *n_eff* = 1.75.
Finding `ml_label_overlap`: average uniqueness < 0.2 Moderate, < 0.5 Low.

**Predictive skill.** Rank IC = Spearman correlation of *p* and *y* (Pearson IC and sign hit rate
are shown for context). Measured on test rows when a split marks at least 30 of them, otherwise
on all rows and labelled as possibly in-sample. Significance: *t* = ρ √((*n′* − 2)/(1 − ρ²)) with
*n′* = rows × average uniqueness of the whole series, two-sided Student-*t* with *n′* − 2 degrees of
freedom; the naive p-value (*n′* = rows) is shown beside it. Interval: paired stationary
bootstrap of (*p*, *y*) rows with mean block length max(longest span, Politis–White on *p·y*),
95% percentile interval, seeded. Finding `ml_predictive_skill`: IC ≤ 0 High; p ≥ 0.05 Moderate;
p ≥ 0.01 or interval lower bound ≤ 0 Low; else no issue detected. Without held-out rows the
finding is capped at Low.

**Train/test decay** (`ml_oos_decay`, an out-of-sample check for scoring). Retention = test IC ÷
train IC (undefined when train IC ≤ 0). Test IC ≤ 0 High; retention < 0.5 Moderate; < 0.8 Low.
Capped at Low when test rows are interleaved with training rows rather than strictly after them.

**Cross-validation leakage probe** (`ml_cv_leakage`; López de Prado 2018, ch. 7). A transparent
baseline, *k*-nearest-neighbour regression (*k* = 20, features standardised with training-fold
statistics only), is fitted on the supplied features under three schemes with the configured
number of folds: shuffled k-fold, contiguous k-fold, and contiguous k-fold purged of training
rows whose labels overlap the test fold, with an embargo of max(longest span, ⌈1% of rows⌉).
Out-of-fold predictions are pooled and scored by rank IC. Inflation = IC(shuffled) − IC(purged).
A local learner is used because a linear model barely exploits neighbouring rows and would hide
the effect. Because a feature that mirrors the label dominates the neighbour distance and masks
row-to-row leakage, the probe is repeated without the features flagged by the screen below, and
the larger inflation is graded: ≥ 0.10 High, ≥ 0.05 Moderate, ≥ 0.02 Low. Verified in tests:
labels summing the next 10 i.i.d. shocks with persistent (random-walk) features give inflation
> 0.2; i.i.d. features, or span 1, give |inflation| < 0.05. The probe measures the data's
exposure to leakage under random splits, not the user's model.

**CPCV paths** (López de Prado 2018, ch. 12). The same baseline is also run under combinatorial
purged cross-validation: the rows (dates for a panel) are cut into N = 6 contiguous groups, and
every choice of 2 test groups is one split (C(6, 2) = 15 splits), purged and embargoed around each
test group. Each group is tested in 5 splits; its j-th test is assigned to path j, giving
φ = 2 · 15 / 6 = 5 complete paths, each predicting every row exactly once (checked in tests). Each
path is scored like the probe. If the shuffled score does not exceed every purged path, the
threshold rating is lowered one level, because the gap is then within path-to-path variation of
honest validation. The rating is never raised by CPCV. With only 5 paths this is a coarse guard
against false alarms, not a significance test.

**Feature screen** (`ml_feature_leakage`). Same-row Spearman correlation of each feature with the
label. The largest |ρ| ≥ 0.95 High, ≥ 0.8 Moderate. A legitimate feature rarely explains a
forward label this well; a high value usually means the feature was computed with data from the
label's own window.

### 13.2 Cross-sectional panels (`ml_panel.py`)

A file with a mapped symbol column is a panel: one row per (date, symbol), duplicates of the pair
excluded and reported, at most 5,000 symbols.

- **Date grid and overlap.** Spans and uniqueness are computed on the sorted unique dates. A date's
  label end is the latest label end among its rows (else `label_horizon` dates).
- **Cross-sectional IC.** For each date with at least 5 assets carrying both values, IC_t is the
  Spearman correlation of prediction and label across assets (average ranks for ties). Skill is
  the mean of IC_t over test dates (at least 30), or over all dates labelled as possibly
  in-sample. ICIR = mean / sample SD of IC_t (per date, not annualised).
- **Inference.** Newey-West t-test of mean IC_t = 0 with Bartlett weights and lag = longest span
  − 1: S = γ0 + 2 Σ_{L≤lag} (1 − L/(lag+1)) γL, γL = (1/n) Σ e_t e_{t−L}, SE = √(S/n), Student-t
  with n − 1 d.o.f. Toy check: x = [1, 2, 3, 4], lag 1 → S = 1.25 + 0.3125 = 1.5625, SE = 0.625.
  The naive (lag 0) p-value is shown beside it. Interval: stationary bootstrap of the IC_t series,
  mean block ≥ longest span. The grading of `ml_predictive_skill` is unchanged.
- **Quintile spread.** On dates with at least 10 assets, assets are split into quintiles by
  prediction rank; spread_t = mean label of the top quintile − mean label of the bottom quintile.
  It is reported with a Newey-West t-statistic, equal-weighted and gross of costs, in label units.
  It is not a tradable portfolio return.
- **Train/test decay.** Mean IC_t on training dates vs test dates; the same grading applies.
- **Leakage probe.** Contiguous and purged + embargoed folds are blocks of whole dates (purge and
  embargo in dates). Shuffled folds split individual rows, as a random k-fold on a panel would.
  The label is demeaned within each date. The score is the mean per-date rank IC of the
  out-of-fold predictions. Panels above 20,000 rows are probed on a seeded random subset of whole
  symbols, which keeps each kept symbol's full history and label overlap; the report states the
  subset. In tests, persistent per-asset features with 10-date overlapping labels give inflation
  above 0.1, and i.i.d. features with span 1 give less than 0.05.
- **Feature screen.** Mean per-date rank correlation of each feature with the label.

## 14. Point-in-time index membership (`membership.py`)

**Input.** An optional companion file with one row per membership period: symbol, date added and,
if it left, date removed. Column names are matched by common synonyms. A symbol is a member on
dates in [added, removed). A blank removal date means it is still a member. Rows with no symbol, an
invalid date, or a removal on or before the addition are excluded and counted. Overlapping or
touching periods of one symbol are merged and counted. The file applies to multi-symbol OHLCV
audits and ML-signal panels; for other workflows it is ignored with a warning.

**Coverage** (`universe_membership`, survivorship). Calendar = the dates present in the user's
data. For each member, member-days = calendar dates inside its periods; covered days = those on
which the data has a row for that symbol. A *leaver* is a member removed on or before the last
calendar date and not a member at the end. Coverage of a group = Σ covered / Σ member-days.
Ratio = coverage(leavers) / coverage(stayers). Grading: ratio < 0.5 High, < 0.8 Moderate,
< 0.95 Low, else no issue detected. "Unable to assess" is used when fewer than 3 leavers exist or
when stayers have no coverage. Toy check: stayer covered on 10 of 10 days, leaver a member for 4
days and present on 2 → ratio 0.5.
The ratio rather than raw coverage is graded because a strategy may legitimately trade a subset
of an index; a subset chosen with hindsight under-represents leavers.

**Universe look-ahead** (`universe_lookahead`). Share of uses outside membership: trade entries
(portfolio audits) or rows (ML panels) whose symbol was not a member on that date. > 5% High,
> 1% Moderate, > 0 Low, else no issue detected, raised to Low if more than 20% of uses are of
symbols absent from the membership file. For ML panels with uses outside membership, the mean
per-date IC is recomputed on member rows only and shown beside the headline.

**Limits.** The membership file is taken as point-in-time and complete; nothing can verify that.
Coverage is measured only on dates present in the data.

For ranking portfolios (section 15) membership is *enforced* rather than only measured: a
non-member is never eligible, so `universe_lookahead` counts selections on decision dates and is
"no issue detected" by construction. The report adds a *membership effect*: the same rules re-run
with every symbol in the file eligible, so the user sees how much ignoring membership would
flatter the result.

## 15. Cross-sectional ranking portfolios (`strategies/ranking.py`)

**Strategies** (`library.py`, kind `ranking`; parameters `top_n`, `rebalance_months` 1 to 12, and
`lookback`; momentum also `skip` ≥ 0 and < `lookback`). Scores use only a symbol's own closes up to
and including bar t; higher ranks first.
- `xs_momentum`: s_t = C_{t−skip} / C_{t−lookback} − 1 (12-1 momentum is lookback 252, skip 21).
- `xs_low_volatility`: s_t = −sd(ln C_τ − ln C_{τ−1}, τ = t−lookback+1 … t), sample sd (ddof 1).
- `xs_reversal`: s_t = −(C_t / C_{t−lookback} − 1).

**Calendar and schedule.** Union of all symbols' timestamps. Let m = 12·year + month − 1. A
decision date is the last calendar bar of a month with m mod k = k − 1 (k = `rebalance_months`;
k = 3 gives March, June, September, December), excluding the final bar.

**Eligibility and weights.** Eligible on decision date d: a bar on d, a finite score, and (with a
membership file) membership on d. Sort by score descending, ties by symbol name. Long-only: the
top N share the gross exposure f (`position_fraction`); long-short: the top N share +f / 2 and the
bottom N share −f / 2. Within a leg of N selected symbols (listed best-first; the short leg
worst-first), the split `weighting` is (engine 0.10):

- `equal`: 1 / N each.
- `inverse_volatility`: (1 / σᵢ) / Σⱼ (1 / σⱼ), where σᵢ is the sample standard deviation (ddof 1)
  of symbol i's own daily log returns ln(Cₜ / Cₜ₋₁) over the last `vol_lookback` returns ending at
  the decision close. A symbol without a complete window or with σ = 0 is not eligible that date.
- `rank`: (N − k + 1) / (N (N + 1) / 2) for the k-th of N, so the best long and the worst short
  carry the largest weight.

Toy checks (tests/test_ranking.py): three stocks whose log returns alternate ±1 %, ±2 %, ±4 % have σ
in ratio 1 : 2 : 4, so inverse-volatility top-2 weights are 2/3 and 1/3; rank top-2 long-short gives
+1/3, +1/6, −1/6, −1/3. With fewer than N (2N) eligible symbols the portfolio holds cash until the
next decision; dates before enough scores exist are reported as warm-up.

**Execution.** Orders fill at the open of bar d + 1 (d + 2 for the one-bar delay test). Equity at
the open E_o = cash + Σ q_i · P_i, with P_i the open, or the last close for a symbol with no bar.
Target units q*_i = w_i · E_o / (O_i (1 + s)(1 + c)), s = slippage, c = commission, so a buy from
cash uses exactly the equity before the fixed fee. A fill of Δq pays price O(1 ± s) and fee
|Δq|·O(1 ± s)·c + F. A symbol with no bar at the fill keeps its units (counted as unfilled).
Weights drift between rebalances. Equity is marked at each close with the last close carried
forward.

**End of data.** If a held symbol's data ends before the calendar does, the position becomes cash
on the next calendar bar at P_last (1 + r), r = the supplied delisting return or 0, without costs.
The delisting stress test re-runs with r = −30%, −55%, −100% for symbols that end early while held
and have no supplied r (same published sources as section 12).

**Trades.** A trade is a holding episode of one symbol: it opens when the position leaves zero and
closes when it returns to zero or changes sign. Gross P&L = −Σ Δq·O over its fills (delisting
conversion at P_last (1 + r)), slippage = Σ |Δq|·O·s, commission = Σ fees, net = gross − commission
− slippage. Entry/exit prices are size-weighted fill prices of increasing/decreasing fills;
entry notional = Σ increasing fill notional; return = net / entry notional. Identity tested: Σ
per-symbol net P&L (closed episodes + open positions at the last close) = final equity − initial
capital.

**Diagnostics.**
- `ranking_signal`: Spearman rank IC on each decision date between s_d and the close-to-close
  return to the next decision date (delisting return applied if the data ends inside the period),
  over eligible symbols (≥ 5); at least 6 periods. t = mean / (sd / √n), periods do not overlap.
  Mean ≤ 0 with a profitable backtest: Moderate; mean ≤ 0 otherwise or t < 2: Low; else no issue.
- `ranking_breadth`: median eligible symbols on invested dates / positions. < 1.5 Moderate,
  < 3 Low, else no issue.
- All per-strategy checks (cost stress by re-simulation, parameter grid with PBO, DSR,
  walk-forward, one-bar delay, trade concentration, universe history, membership) run on the
  ranking simulation. Toy checks: `tests/test_ranking.py` (one holding with zero cost; a switch
  with commission, slippage and a fixed fee, all by hand).

**Limits.** Fractional units, no borrow or financing costs on shorts, no market-impact model beyond
the indicative square-root estimate, and the universe is the symbols in the file (or index members
when a membership file is supplied). Up to 500 symbols per file; grids of up to 100 combinations.

## 16. Threshold calibration (`calibration.py`)

Every severity rule carries a basis: **published** (the cut-off is a cited paper's decision rule),
**informed** (a judgement positioned using figures from cited studies: outcomes, market data or
documented practice) or **judgement** (calibrated on labelled synthetic data only). Each finding includes its
basis; `GET /api/v1/calibration` returns the full registry.

**Published examples reproduced by the engine** (from summary statistics; no third-party series):

| Case | Published | Engine | Severity |
|---|---|---|---|
| DSR worked example (Bailey & López de Prado 2014): SR 2.5 ann., T = 1250, N = 100, V[SR] = 0.5 ann., skew -3, kurtosis 10 | SR0 1.79, DSR 0.9004 | SR0 1.7894, DSR 0.9004 | Low (fails 95%) |
| Factor t = 2.5 / 3.2 (Harvey, Liu & Zhu 2016) | hurdle t > 3 | | Low / none |
| Median alternative-beta index, live vs backtest (Suhonen et al. 2017) | retention 0.27 | WFE 0.27 | Moderate |
| Published predictors out of sample / after publication (McLean & Pontiff 2016) | 0.74 / 0.42 | WFE | none / Low |
| Monthly skewness of the US market / momentum (Daniel & Moskowitz 2016) | -0.57 / -4.70 | graded on skewness | Moderate / High |
| Managed-account drawdown: warning / shutdown / unlikely to be tolerated (Chekhlov et al. 2003) | -15% / -20% / -50% | drawdown check | Low / Moderate / High |
| Best machine-learning stock model (Gu, Kelly & Xiu 2020) | R² 0.40% a month | correlation ≈ √0.004 = 0.063 | none |
| Value portfolio of the top 30% (Fama & French 1993) | 30% held | 3.33 eligible per slot | none |
| Delisting returns (Shumway 1997; Shumway & Warther 1999) | -29.9% / -55% | stress -30% / -55% | n/a |

Hand check for SR0: √0.5 · ((1 − 0.5772)·Φ⁻¹(0.99) + 0.5772·Φ⁻¹(1 − 1/(100e))) = 0.7071 · (0.4228·2.3263 + 0.5772·2.6802) = 1.789.

**Change in calibration 1.0.** Ranking IC and ML skill reach "No issue detected" only at t ≥ 3
(two-sided p < 0.0027), the multiple-testing hurdle of Harvey, Liu & Zhu (2016); Hou, Xue & Zhang
(2020) find 85% of replicated anomalies fail it.

**Change in calibration 1.1.** Eight more rules cite evidence, each stating which part remains
judgement. Drawdown becomes Moderate at -20% (was -25%), the typical shutdown level for managed
accounts. Critical stays at -60%: a single Critical finding decides the verdict, and a long-only
stock index can fall by half. The survivorship text now quotes about 1 point a year for mutual funds
(Carhart et al. 2002) and about 4 for end-of-period S&P 500 members (Daniel et al. 2008).

**Limits.** These cases show where thresholds sit relative to documented outcomes; they do not
prove the thresholds optimal. 21 of 41 rules remain judgement.

## References

- Bailey, D. & López de Prado, M. (2012). The Sharpe Ratio Efficient Frontier. *Journal of Risk*.
- Bailey, D. & López de Prado, M. (2014). The Deflated Sharpe Ratio. *Journal of Portfolio Management*.
- Bailey, Borwein, López de Prado & Zhu (2014). The Probability of Backtest Overfitting. *Journal of Computational Finance*.
- López de Prado, M. (2018). *Advances in Financial Machine Learning*. Wiley (ch. 4 sample uniqueness, ch. 7 purged cross-validation).
- Shumway, T. (1997). The Delisting Bias in CRSP Data. *Journal of Finance*.
- Shumway, T. & Warther, V. (1999). The Delisting Bias in CRSP's Nasdaq Data and Its Implications for the Size Effect. *Journal of Finance*.
- Politis, D. & Romano, J. (1994). The Stationary Bootstrap. *JASA*.
- Bailey, Borwein, López de Prado & Zhu (2017). The Probability of Backtest Overfitting (published version).
- Politis, D. & White, H. (2004), with Patton, Politis & White (2009) correction. Automatic block-length selection.
- Almgren, R. et al. (2005). Direct Estimation of Equity Market Impact. *Risk*.
- Harvey, C., Liu, Y. & Zhu, H. (2016). … and the Cross-Section of Expected Returns. *Review of Financial Studies*.
- Hou, K., Xue, C. & Zhang, L. (2020). Replicating Anomalies. *Review of Financial Studies*.
- Harvey, C. & Liu, Y. (2015). Backtesting. *Journal of Portfolio Management*.
- McLean, R. D. & Pontiff, J. (2016). Does Academic Research Destroy Stock Return Predictability? *Journal of Finance*.
- Suhonen, A., Lennkh, M. & Perez, F. (2017). Quantifying Backtest Overfitting in Alternative Beta Strategies. *Journal of Portfolio Management*.
- Wiecki, T., Campbell, A., Lent, J. & Stauth, J. (2016). All that Glitters Is Not Gold. *Journal of Investing*.
- Shumway, T. & Warther, V. (1999). The Delisting Bias in CRSP's Nasdaq Data. *Journal of Finance*.
- Bossert, T., Füss, R., Rindler, P. & Schneider, C. (2010). How "Informative" Is the Information Ratio for Evaluating Mutual Fund Managers? *Journal of Investing*.
- Boudoukh, J., Israel, R. & Richardson, M. (2019). Long-Horizon Predictability: A Cautionary Tale. *Financial Analysts Journal*.
- Carhart, M., Carpenter, J., Lynch, A. & Musto, D. (2002). Mutual Fund Survivorship. *Review of Financial Studies*.
- Chekhlov, A., Uryasev, S. & Zabarankin, M. (2003). Portfolio Optimization with Drawdown Constraints. Working paper, University of Florida.
- Daniel, G., Sornette, D. & Wohrmann, P. (2008). Look-Ahead Benchmark Bias in Portfolio Performance Evaluation. arXiv:0810.1922.
- Daniel, K. & Moskowitz, T. (2016). Momentum Crashes. *Journal of Financial Economics*.
- Fama, E. & French, K. (1993). Common Risk Factors in the Returns on Stocks and Bonds. *Journal of Financial Economics*.
- Gu, S., Kelly, B. & Xiu, D. (2020). Empirical Asset Pricing via Machine Learning. *Review of Financial Studies*.
- Ledoit, O. & Wolf, M. (2008). Robust Performance Hypothesis Testing with the Sharpe Ratio. *Journal of Empirical Finance*.
- Novy-Marx, R. & Velikov, M. (2016). A Taxonomy of Anomalies and Their Trading Costs. *Review of Financial Studies*.

## 17. Platform trade exports

Trade files from three platforms are recognised by their headers and converted to canonical trades
before validation (`autopsy_engine/importers.py`). The conversion only re-arranges what the file
states; every row it cannot use (open trades, balance entries, unmatched exits) is counted in the
import notes shown on the Data tab and in the PDF.

| Platform | Export | Conversion |
|---|---|---|
| TradingView | Strategy Tester, List of trades (CSV) | Entry and exit rows sharing a trade number are paired; P&L (`Profit`/`Net PnL` in the account currency, never the `%` columns) and commission come from the exit row. Times carry no zone and are used as given. No symbol column. |
| QuantConnect | Backtest results, Download Trades (CSV) | `P&L` is LEAN's `Trade.ProfitLoss`, documented as gross, so it maps to gross P&L; `Fees` (always positive) map to commission. Times are UTC. |
| MetaTrader 5 | Strategy Tester report (HTML, UTF-16) or its Deals table as CSV | Deals are fills: `in` opens, `out`/`out by` closes, `in/out` closes the opposite position and opens the remainder. Exits are matched first-in first-out within symbol and side; an exit's profit, commission, fee and swap are split by volume across the lots it closes, and an entry's commission by the volume each exit takes. Gross P&L = profit + swap; commission = −(commission + fee + cost), as MetaTrader books costs as negative amounts. Volumes are lots with no contract size in the report, so quantity is not mapped and notional-based cost stress reports "unable to assess". |

On a hedging account that closes positions out of order, FIFO can pair an exit with a different
entry than the platform did: per-trade entry prices and holding times may differ, total P&L does
not. Formats were taken from the platforms' documentation (QuantConnect export docs and LEAN source)
and from independent open-source parsers of TradingView and MetaTrader exports; the test fixtures are
hand-built in those layouts, not real customer files.


## 18. Open losses and loss-driven sizing (trade audits)

Closed trades do not show how far open positions were under water. Three views are combined
(`openloss.py`); the deepest is reported as the drawdown *including open trades*, and is a lower bound.

**Marked at fill prices.** For symbol *s*, let `m_s` be the median over closed trades of
`gross P&L / (direction x (exit - entry) x size)`, the money value of one price point per unit of size.
At each fill time *t* with price *p*, the floating P&L of the open positions is
`sum(direction x size x m_s x (p - entry))`, with each symbol at its last fill price, and equity is
`capital + realised net P&L + floating`. Drawdown is taken from the running peak of this series.
A file is only used this way if some position stayed open across another fill in its symbol, and a
symbol whose consecutive fill prices jump by more than 25% in over 2% of cases is skipped (rows of
several instruments without a symbol column). Commission and financing on open positions are ignored.

**Adverse excursion.** For a trade that overlapped no other, the account's low point is
`(balance at entry - adverse excursion) / peak closed balance - 1`. Overlapping trades are not summed,
because their worst points need not coincide.

**Denominators.** Both drawdowns are measured from the running peak of their own equity line. The worst
open loss is a share of the closed-trade balance at that moment, and a single trade's worst point a share
of the balance when it was opened.

**Platform figure.** The MetaTrader 5 HTML report's "Equity Drawdown" is shown as the platform states it
(not verified). When the report states its starting deposit, open-loss percentages use that deposit.

*Toy check.* 1,000 of capital, 10 units each: buy 100, buy 90, buy 80, sell all at 95. Closed P&L is
+150 with no closed drawdown. At the price of 80 the first two positions are -200 and -100: a 30% open loss.

**Averaging down.** A position is *added while losing* if, at its entry, earlier positions of the same
symbol and direction were open and the new entry price was worse than their size-weighted average
(partial closes of one entry count as one position).

**Loss sizing.** For each new position take the latest closed result of its symbol. Sizes are divided by
the symbol's median size after a win; the check reports the median and maximum after a loss, both over
that one denominator. The largest single step is reported separately and divides each size by the
losing position just before it. The check needs at least 5 entries after losses and 5 after wins (only
the former when every position has the same size); otherwise it is "Unable to assess".

A High result on any of the three caps the composite score at 50, a Critical one at 30 (§ scoring).
For trade audits, a MetaTrader 5 report's starting deposit is used as the starting capital when the
default was left unchanged.

The severity cut-offs for these three checks are judgement (see the calibration registry). They were
checked on simulated zero-skill grid and martingale strategies, which shows the checks work on those
patterns, not how often the patterns occur in practice.

**Longest stretch without a price.** While positions are open in a symbol, nothing is known between
one fill in it and the next. The longest such stretch is reported in trading days (weekends left out
unless more than 2% of fills fall on them); from 1.0 day the finding says so. It is a warning only and
changes no severity or score. Toy check: two positions open from Monday 10:00 until the next fill on
the following Monday 10:00 is 5.0 trading days.

## 19. Results since the last change (`sincechange.py`)

Optional input: the date the strategy's rules or settings were last changed. Returns dated on or
before it are "before", later ones "after". Trade audits split by the day each trade was **opened**
and build a realised-equity return series for each side from the stated initial capital, so a trade
opened before the change never counts as after it. Not offered for ML-signal audits.

For each side: annualised Sharpe, total return, maximum drawdown. The test for a drop uses
per-period Sharpe ratios and their asymptotic variance (Mertens 2002),
`var(SR) = (1 - g3*SR + (g4 - 1)/4 * SR^2) / (n - 1)` (g3 skew, g4 raw kurtosis):
`z = (SR_before - SR_after) / sqrt(var_before + var_after)`, treating the two sides as independent.

Severity (judgement): with a positive Sharpe before, **High** if it is zero or negative after and
z >= 1.645; **Moderate** if zero or negative after with smaller z, or below half; **Low** below three
quarters; otherwise no issue detected. Without a positive Sharpe before: Low if not positive after
either. **Unable to assess** without a date, or with fewer than 20 return periods (and, for trade
files, 30 trades) on either side.

Toy check: before = (0.02, 0) x 10, after = (0.01, -0.01) x 10 at one period per year: Sharpe
0.9747 then 0, z = 3.05, High.

Limits: the date cannot be verified; if anything was tuned on later data the comparison means
little. It is therefore not counted as the out-of-sample test needed for "Strong Evidence".

## 20. Live Check (`livecheck.py`, trade audits)

Optional second trade file from a real or demo account. Both files go through the same validation;
partial closes are merged into one position; broker symbol suffixes (`EURUSD.m`) are ignored, and
two single-instrument files are treated as the same instrument. Only the shared dates are compared:
from the later of the two first entries to the earlier of the two last entries, widened by the
tolerance. A backtest trade and a live trade **match** when symbol and direction agree and the
entries are within `live_match_minutes` (default 60); pairs are one-to-one, closest first. If a
whole-hour shift between -14 and +14 would match at least 5 and 20% more, it is reported as a likely
time-zone difference and **not** applied.

With `s` = median of live size / backtest size over matched pairs (1 when sizes are missing),
`r_i` that ratio for pair i, `g` gross P&L and `c = gross - net`:

`live net - s * backtest net = - s * sum(missed net) + sum(extra net)
 + sum(g_live - r_i g_bt) [prices] + sum((r_i - s) g_bt) [sizes] + sum(s c_bt - c_live) [costs]`

The identity is exact. Execution shortfall = -(prices + costs), as a share of `s *` matched backtest
net when that is positive. Entry and exit slippage are the median signed price differences in basis
points, positive meaning worse than the backtest.

Severity (judgement, not tested on real accounts): **High** below 60% matched, above 40% extra or
above 50% shortfall; **Moderate** below 80%, above 20% or above 25%; **Low** below 95%, above 5% or
above 10%. When the matched backtest trades made no profit there is no share; any shortfall is
reported as an amount and is at least Low. **Unable to assess** with fewer than 20 backtest positions in the shared dates, or when
the same file is uploaded twice. The check appears only when a live file is supplied; without one the
report's limitations say it was not tested.

Toy check: 30 backtest trades each +2; the account takes 29 at half size, buys 0.1 higher, pays 0.05
each and adds one losing trade of -1.5: expected 30, gap = -1 (missed) - 1.5 (extra) - 2.9 (prices)
- 1.45 (costs), slippage 10 bps.

Not a test of whether the strategy's edge persists: a few months of trades cannot show that.
