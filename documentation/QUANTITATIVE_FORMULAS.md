# QUANTITATIVE_FORMULAS.md

Formula reference with the function that implements each one. Method and thresholds:
`../TECHNICAL_METHODOLOGY.md`. Paths are relative to `quantitative_engine/autopsy_engine/`.

## Conventions

- Simple returns $r_t = V_t/V_{t-1} - 1$. Sample statistics use ddof = 1.
- Periods per year $P$ is inferred from the median spacing of timestamps
  (`metrics/timeseries.py: infer_periods_per_year`) and can be overridden.
- Per-period risk-free rate $r_f = (1+R_f)^{1/P} - 1$.
- VaR and ES are reported as **positive losses**.

## Performance — `metrics/timeseries.py`

| Quantity | Formula | Function |
|---|---|---|
| Total return | $\prod_t (1+r_t) - 1$ | `total_return` |
| CAGR | $(1+R)^{1/Y} - 1$, $Y$ = elapsed calendar days / 365.25; None if $1+R \le 0$ | `cagr`, `elapsed_years` |
| Sharpe | $\overline{(r-r_f)} / s(r-r_f) \cdot \sqrt P$ | `sharpe_ratio` |
| Downside deviation | $\sqrt{\tfrac1n \sum_t \min(r_t-\tau,0)^2}$ over all $n$ | `downside_deviation` |
| Sortino | $\overline{(r-\tau)} / DD \cdot \sqrt P$ | `sortino` |
| Drawdown | $V_t / \max_{s\le t} V_s - 1$, with $V_0$ = initial capital included as a peak | `drawdown_series`, `drawdown_stats` |
| Calmar | CAGR / \|MDD\| | `calmar` |
| Skew, excess kurtosis | bias-corrected sample estimators | `skewness`, `excess_kurtosis` |

## Trades — `metrics/trades.py`

Win rate = wins / non-zero trades; profit factor = gross profit / \|gross loss\| (None if no
losses); expectancy = mean net P&L; payoff = mean win / \|mean loss\|; exposure = length of the
union of holding intervals / total span (`exposure_fraction`).

## Risk — `risk.py`

| Quantity | Formula |
|---|---|
| Historical VaR$_\alpha$ | $-Q_{1-\alpha}(r)$, linear interpolation |
| Historical ES$_\alpha$ | $-\mathbb E[r \mid r \le Q_{1-\alpha}]$ |
| Gaussian VaR | $-(\mu + z_{1-\alpha}\sigma)$ |
| Cornish–Fisher VaR | $-(\mu + z_{cf}\sigma)$, $z_{cf} = z + \tfrac{(z^2-1)S}{6} + \tfrac{(z^3-3z)K}{24} - \tfrac{(2z^3-5z)S^2}{36}$ |
| Jarque–Bera | $\tfrac n6\left(S^2 + \tfrac{K^2}{4}\right) \sim \chi^2_2$ |
| Herfindahl | $\sum_i w_i^2$, $w_i$ = share of absolute P&L |
| Beta, alpha | OLS of strategy on benchmark excess returns; alpha annualised $\times P$ |
| Tracking error, IR | $s(r-b)\sqrt P$; $\overline{(r-b)}P / TE$ |

## Costs — `costs.py`

- Re-pricing: each side pays an extra $c$ bps of its notional; net P&L falls by
  $(|N_{entry}| + |N_{exit}|) \cdot c / 10^4$ (`reprice_trades`).
- Break-even: bisection for the smallest $c$ with net result ≤ 0 (`bisect_break_even`).
- Square-root impact: $I_{bps} = Y \sigma_{daily}\sqrt{Q/ADV} \cdot 10^4$, $Y$ = 1 by default
  (`square_root_impact_bps`). An approximation, not a fill model.

## Overfitting — `overfitting.py`

- **PSR**: $\Phi\!\left(\frac{(\widehat{SR}-SR^*)\sqrt{n-1}}{\sqrt{1-\gamma_3\widehat{SR}+\frac{\gamma_4-1}{4}\widehat{SR}^2}}\right)$,
  non-annualised SR, raw kurtosis $\gamma_4$ (`psr_from_stats`).
- **Expected max Sharpe** of $N$ trials: $\sqrt{V}\left((1-\gamma)\Phi^{-1}(1-\tfrac1N) + \gamma\Phi^{-1}(1-\tfrac1{Ne})\right)$, $\gamma$ = 0.5772156649 (`expected_max_sharpe`).
- **DSR** = PSR with $SR^*$ = expected max Sharpe (`deflated_sharpe_ratio`). Needs $N$ and the
  variance of trial Sharpes; never imputed. In Workflow B both come from the parameter grid.
- **MinTRL** = $1 + \left(1-\gamma_3\widehat{SR}+\frac{\gamma_4-1}{4}\widehat{SR}^2\right)\left(\frac{z_{conf}}{\widehat{SR}-SR^*}\right)^2$ (`min_track_record_length`).
- **PBO (CSCV)**: split the $T\times N$ matrix into $S$ blocks; for each combination of $S/2$
  in-sample blocks pick the best IS Sharpe, compute its OOS rank $\omega = \text{rank}/(N+1)$,
  $\lambda = \ln\frac{\omega}{1-\omega}$; PBO = share of $\lambda \le 0$. Also reports
  P(OOS Sharpe < 0 \| selected) and the IS→OOS degradation slope. At most 5000 combinations,
  sampled with the seed when $\binom{S}{S/2}$ is larger (`pbo_cscv`).
- **Purged k-fold** with label span and embargo; **CPCV** splits (`purged_kfold_splits`, `cpcv_splits`).

## Uploaded trial grids — `trials.py`

- Per-period trial Sharpe $\widehat{SR}_k = \bar r_k / s_k$ (ddof = 1), the units DSR's
  $V[\widehat{SR}_k]$ requires (`trial_sharpes`, hand-checked in tests).
- Annualised trial Sharpe shown for context only: $\widehat{SR}_k\sqrt{P_{grid}}$.
- Rank of the audited variant = share of variants with a lower full-sample Sharpe.
- Closest variant = maximum Pearson correlation with the audited returns on common dates.

## Robustness — `robustness.py`

- **Stationary bootstrap** (Politis & Romano 1994): blocks with geometric length of mean $b$,
  $b$ from Politis & White (2004) with the Patton, Politis & White (2009) correction
  (`politis_white_block_length`, `stationary_bootstrap_indices`). Percentile CIs (`bootstrap_ci`).
- **Monte Carlo trades**: permutation of trade order (path-dependent drawdown) and bootstrap with
  replacement (`monte_carlo_trades`).
- **Walk-forward**: choose the best in-sample Sharpe variant per fold, stitch the next fold's OOS
  returns; efficiency = OOS Sharpe / mean IS Sharpe (`walk_forward`).
- **Parameter stability**: share of grid points with positive Sharpe; neighbour retention =
  mean Sharpe of adjacent grid points / chosen Sharpe (`parameter_stability`). Uploaded grids
  with `name=value` variant names reuse it (`trials.grid_parameter_analysis`); heatmap cells are
  medians over parameters beyond the first two (`heatmap_cells`).
- **Change point**: $\max_k |S_k| / (\hat\omega\sqrt n)$, Bartlett long-run variance, Kolmogorov p-value (`change_point`).
- **Rolling trades**: mean net P&L and profit factor over the last 30 closed trades (`rolling_trades`).
- **Regimes**: volatility terciles of the lagged 63-bar rolling volatility, and trend vs
  non-trend from the lagged 200-bar SMA (`regime_table`).

## Portfolio — `strategies/portfolio.py`

- Equal capital C/N per symbol sleeve, no rebalancing or shared cash; union calendar; sleeves
  are cash before their first bar and frozen at their last mark after their last bar
  (`simulate_portfolio`, `sleeve_on_calendar`). Equal-capital buy-and-hold benchmark
  (`buy_and_hold`). Share of capital = (sleeve end − C/N) / C.
- Delisting: P&L = direction × q × P_last × r for a position open at the last bar, booked on the
  next calendar date (`delisting_pnl`, `with_delisting` for single-symbol audits).
- Delisting stress: re-run with r = −30%, −55%, −100% for dropped symbols with no supplied value
  and an open position (`delisting_stress`); hypothetical, labelled as such.

## Ranking portfolios — `strategies/ranking.py`

- Scores (`library.py`): momentum C_{t−skip}/C_{t−L} − 1; low volatility −sd(log returns, L);
  reversal −(C_t/C_{t−L} − 1). Decision dates: last bar of months with (12·year + month − 1) mod k
  = k − 1 (`decision_dates`). Eligible: bar, finite score, member (if a file is given) (`plan`).
- Weights f/N (long) or ±f/2N (long-short); target units w·E_open/(O(1+s)(1+c)); fills at the
  next open (`simulate_ranking`). Held symbols whose data ends: cash at P_last(1+r).
- Episode trades: gross −ΣΔq·O, slippage Σ|Δq|·O·s, commission Σ fees.
- Score IC: mean Spearman IC between decision-date score and next-period return, t = mean/(sd/√n)
  (`score_ic`). Delisting stress as for sleeves (`delisting_stress`).

## ML signals — `ml.py`

- Span s_i = rows from t_i to label end (inclusive), else `label_horizon`; truncated at the last
  row (`label_spans`). Concurrency c_t = #labels covering t; uniqueness u_i = mean(1/c_t over
  span); n_eff = Σ u_i (`average_uniqueness`).
- Rank IC = Spearman(p, y) (`spearman`); t = ρ √((n′−2)/(1−ρ²)), n′ = rows × average uniqueness,
  Student-t with n′−2 d.o.f. (`ic_significance`); paired stationary bootstrap, mean block ≥ max
  span (`ic_bootstrap`). Test rows only when ≥ 30 are marked (`prediction_skill`).
- Retention = IC_test / IC_train (`split_decay`).
- CV probe: 20-NN regression, out-of-fold rank IC under shuffled, contiguous and purged +
  embargoed k-fold; inflation = IC_shuffled − IC_purged; repeated without features with
  |ρ(feature, label)| ≥ 0.8 (`cv_leakage_probe`, `feature_screen`).
- CPCV: N = 6 groups, 2 test groups, 15 splits, φ = 5 paths; rating lowered one level when
  IC_shuffled ≤ max path IC (`cpcv_paths`).

## ML panels — `ml_panel.py`

- IC_t = per-date Spearman across assets (≥ 5 assets) (`ml.cross_sectional_ic`); skill = mean IC_t;
  ICIR = mean / SD.
- Newey-West: S = γ0 + 2 Σ_{L=1..lag} (1 − L/(lag+1)) γL, SE = √(S/n), lag = max span − 1
  (`newey_west_mean`).
- Quintile spread_t = mean label (top quintile) − mean label (bottom quintile), dates with ≥ 10
  assets (`quantile_spread`).
- Probe: date-blocked purged folds, label demeaned per date, score = mean per-date IC; whole-symbol
  subsample up to 20,000 rows (`probe_sample`).

## Index membership — `membership.py`

- Member on [added, removed); periods merged per symbol (`parse_membership`, `Membership.is_member`).
- Coverage(group) = Σ covered member-days / Σ member-days on the data's calendar; ratio =
  coverage(leavers) / coverage(stayers) (`coverage`).
- Share outside = uses (trade entries or rows) by known symbols on non-member dates / all uses
  (`outside_membership`).

## Simulator — `strategies/simulator.py`

Target from bar $t$ close, fill at bar $t+1$ open with price $O_{t+1}(1 \pm s)$; commission
$= |N|\,c + f$; units = position_fraction × equity / fill price. Identity tested:
final equity = initial capital + Σ net trade P&L + open-position mark-to-market.
