"""Evidence-based diagnostic checks.

Each check returns a Finding. Rules of the engine:
- a check that lacks the inputs it needs returns Severity.UNABLE with the reason;
- "No issue detected within tested scope" is the cleanest result any check can return;
- thresholds are heuristics, documented in TECHNICAL_METHODOLOGY.md, and quoted in evidence.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from autopsy_engine.schemas import ClaimedMetrics, Dimension, Finding, Severity
from autopsy_engine.calibration import HLZ_P_HURDLE, HLZ_T_HURDLE
from autopsy_engine.overfitting import min_track_record_context

D, S = Dimension, Severity

SURVIVORSHIP_SIZE = ("Published estimates of the bias: about 1 percentage point a year for mutual-fund samples longer than 15 years "
                     "(Carhart et al. 2002), and about 4 for holding the S&P 500 members of the end of 2001-2006 instead of those at "
                     "the start, which also contains look-ahead (Daniel et al. 2008).")


def _pct(x: float, d: int = 1) -> str:
    """Percentage with ``d`` decimals, or two significant digits when that would print a non-zero value as zero."""
    s = f"{x:.{d}%}"
    if x == 0:
        return f"{0:.{d}%}"
    if float(s.rstrip("%")) != 0:
        return s
    return f"{x:.{min(d + 6, 1 - int(np.floor(np.log10(abs(x) * 100))))}%}"


def _f(check_id: str, title: str, category: str, dim: Dimension, sev: Severity, technical: str, plain: str,
       evidence: dict[str, Any] | None = None, significance: str = "", limitations: str = "", scope: str = "") -> Finding:
    return Finding(check_id=check_id, title=title, category=category, dimension=dim, severity=sev, technical=technical,
                   plain_english=plain, evidence=evidence or {}, significance=significance, limitations=limitations, scope=scope)


# ------------------------------------------------------------------ data integrity

def check_data_quality(dq: dict[str, Any]) -> Finding:
    rec, use, exc = dq["rows_received"], dq["rows_usable"], dq["rows_excluded"]
    counts = dq.get("issue_counts", {})
    warn = {k: v for k, v in counts.items() if k not in ("invalid_timestamp", "non_numeric", "missing_value", "exit_before_entry", "non_positive_price", "ohlc_inconsistent", "missing_pnl", "unknown_direction", "below_total_loss", "duplicate_timestamp")}
    share = exc / rec if rec else 1.0
    if rec == 0 or use == 0:
        sev = S.CRITICAL
    elif share > 0.10:
        sev = S.HIGH
    elif share > 0.02 or counts.get("pnl_mismatch", 0) + counts.get("price_pnl_mismatch", 0) > 0.05 * rec:
        sev = S.MODERATE
    elif exc > 0 or warn:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    return _f("data_quality", "Data quality and completeness", "Data integrity", D.DATA_INTEGRITY, sev,
              f"{exc} of {rec} rows ({share:.1%}) failed blocking validation and were excluded; issue counts: {counts}.",
              "Rows that could not be read correctly were set aside and listed, not silently dropped. The more rows excluded, the less the results represent the full record." if exc else "Every row passed the blocking validation checks.",
              {"rows_received": rec, "rows_usable": use, "rows_excluded": exc, "excluded_share": share, **{f"issue_{k}": v for k, v in counts.items()}},
              "Excluded or inconsistent rows can hide losses or inflate performance.",
              "Validation checks internal consistency only; it cannot confirm that the records match real executions.")


def check_pnl_reconciliation(dq: dict[str, Any], n: int) -> Finding:
    c = dq.get("issue_counts", {})
    mism = c.get("pnl_mismatch", 0) + c.get("price_pnl_mismatch", 0)
    if n == 0:
        return _f("pnl_reconciliation", "P&L reconciliation", "Data integrity", D.DATA_INTEGRITY, S.UNABLE, "No usable trades.", "There were no trades to reconcile.")
    share = mism / n if n else 0
    sev = S.NONE_DETECTED if mism == 0 else S.LOW if share < 0.02 else S.MODERATE if share < 0.10 else S.HIGH
    return _f("pnl_reconciliation", "P&L reconciliation", "Data integrity", D.DATA_INTEGRITY, sev,
              f"{mism} trades ({share:.1%}) where reported P&L does not reconcile with prices x quantity or with gross minus costs (tolerance 0.01 + relative).",
              "We recomputed each trade's profit from its prices, size and costs and compared it with the reported number." + (" They agree." if mism == 0 else " Some do not agree, which suggests missing costs, multipliers or data errors."),
              {"mismatched_trades": mism, "share": share},
              "Unreconciled P&L means headline numbers may not be reproducible.",
              "Contract multipliers and currency conversion are not modelled; futures/FX trades may mismatch for that reason alone.")


# ------------------------------------------------------------------ reproducibility

_TOL = {"total_return": (0.005, 0.02), "cagr": (0.005, 0.02), "sharpe": (0.05, 0.05), "sortino": (0.1, 0.05),
        "max_drawdown": (0.005, 0.05), "win_rate": (0.005, 0.0), "profit_factor": (0.02, 0.02), "n_trades": (0.0, 0.0)}


def check_claims(claimed: ClaimedMetrics, recalculated: dict[str, float | None]) -> tuple[Finding, list[dict[str, Any]]]:
    rows = []
    for k, (abs_tol, rel_tol) in _TOL.items():
        cv = getattr(claimed, k)
        if cv is None:
            continue
        rv = recalculated.get(k)
        if rv is None:
            rows.append({"metric": k, "claimed": cv, "recalculated": None, "difference": None, "status": "not_recalculable"})
            continue
        diff = float(cv) - float(rv)
        ok = abs(diff) <= abs_tol + rel_tol * abs(float(rv))
        rows.append({"metric": k, "claimed": cv, "recalculated": rv, "difference": diff, "status": "consistent" if ok else "inconsistent"})
    if not rows:
        return _f("claimed_metrics", "Reported metrics verification", "Reproducibility", D.REPRODUCIBILITY, S.UNABLE,
                  "No claimed metrics were supplied, so there was nothing to verify against.",
                  "Enter the figures the strategy's author reports (e.g. Sharpe, CAGR, max drawdown) to check them against our recalculation."), rows
    bad = [r for r in rows if r["status"] == "inconsistent"]
    over = [r for r in bad if r["metric"] != "max_drawdown" and r["difference"] is not None and r["difference"] > 0] + \
           [r for r in bad if r["metric"] == "max_drawdown" and r["difference"] is not None and r["difference"] > 0]
    sev = S.NONE_DETECTED if not bad else S.CRITICAL if len(over) >= 2 else S.HIGH if over else S.MODERATE
    return _f("claimed_metrics", "Reported metrics verification", "Reproducibility", D.REPRODUCIBILITY, sev,
              f"{len(rows) - len(bad)} of {len(rows)} claimed metrics are consistent with independent recalculation; {len(over)} inconsistencies favour the strategy (claimed better than recalculated).",
              "We recomputed the reported performance figures from the raw data." + (" They match." if not bad else " Some reported figures could not be reproduced" + (", and the differences make the strategy look better than the data supports." if over else ".")),
              {"checked": len(rows), "inconsistent": len(bad), "favourable_inconsistencies": len(over)},
              "Figures that cannot be reproduced from the underlying data should not be relied on.",
              "Differences can also come from legitimate convention choices (annualisation factor, risk-free rate, compounding). Check the configuration matches the claim's conventions."), rows


def check_reproducible_engine() -> Finding:
    return _f("reproduction", "Independent reproduction", "Reproducibility", D.REPRODUCIBILITY, S.NONE_DETECTED,
              "Strategy signals, fills, costs and equity were computed by the Backtest Autopsy engine from the uploaded bars with a recorded configuration and engine version.",
              "We ran the strategy ourselves from the price data, so every number in this report can be regenerated from the same file and settings.",
              {}, "", "Reproduction covers our implementation of the strategy; it does not prove that any third-party implementation behaves the same way.")


# ------------------------------------------------------------------ statistical reliability

def check_sample_size(n_obs: int, n_trades: int | None, psr: float | None, min_trl: float | None) -> Finding:
    ev: dict[str, Any] = {"observations": n_obs, "trades": n_trades, "psr_vs_zero": psr, "min_track_record_obs_95": min_trl}
    trl = min_track_record_context(min_trl, n_obs)
    ev["min_track_record_informative"] = trl["informative"]
    order = [S.NONE_DETECTED, S.LOW, S.MODERATE, S.HIGH, S.CRITICAL]
    levels = [S.NONE_DETECTED]
    if n_obs < 30:
        levels.append(S.CRITICAL)
    elif n_obs < 126:
        levels.append(S.HIGH)
    if psr is None:
        levels.append(S.MODERATE)
    elif psr < 0.5:
        levels.append(S.HIGH)
    elif psr < 0.9:
        levels.append(S.MODERATE)
    elif psr < 0.95:
        levels.append(S.LOW)
    if min_trl is not None and min_trl > n_obs:
        levels.append(S.MODERATE)
    if n_trades is not None:
        if n_trades < 10:
            levels.append(S.MODERATE)
        elif n_trades < 30:
            levels.append(S.LOW)
    sev = max(levels, key=order.index)
    return _f("sample_size", "Sample size and Sharpe significance", "Statistical reliability", D.STATISTICAL_RELIABILITY, sev,
              f"n = {n_obs} return observations, {n_trades if n_trades is not None else 'n/a'} closed trades. Probabilistic Sharpe Ratio PSR(SR*=0) = {psr if psr is None else round(psr, 3)}; minimum track record length at 95% = {'not available' if min_trl is None else format(round(min_trl), ',') + ' observations'}."
              + (f" {trl['note']}" if trl["note"] else ""),
              "This asks whether there is enough history to tell skill from luck. PSR is the estimated probability that the true Sharpe ratio is above zero, after accounting for skew and fat tails.",
              ev, "Short records make even large Sharpe ratios statistically fragile.",
              "PSR assumes the return process is stationary; serial correlation reduces the effective sample further.")


def check_bootstrap_sharpe(ci: dict[str, Any]) -> Finding:
    if not ci.get("available"):
        return _f("bootstrap_sharpe", "Sharpe ratio confidence interval", "Statistical reliability", D.STATISTICAL_RELIABILITY, S.UNABLE, ci.get("reason", "unavailable"), "There is not enough data for a reliable confidence interval.")
    lo, hi = ci["lower"], ci["upper"]
    sev = S.HIGH if hi <= 0 else S.MODERATE if lo <= 0 else S.LOW if lo < 0.3 else S.NONE_DETECTED
    return _f("bootstrap_sharpe", "Sharpe ratio confidence interval", "Statistical reliability", D.STATISTICAL_RELIABILITY, sev,
              f"Stationary bootstrap ({ci['n_boot']} resamples, mean block {ci['mean_block_length']:.1f}) 95% CI for annualised Sharpe: [{lo:.2f}, {hi:.2f}]; point {ci['point']:.2f}; share of resamples <= 0: {ci['prob_below_zero']:.1%}.",
              "If we re-drew history many times in blocks, this is the range the Sharpe ratio would plausibly fall in." + (" The range includes zero, so the data cannot rule out no edge at all." if lo <= 0 else ""),
              {k: ci[k] for k in ("point", "lower", "upper", "mean_block_length", "prob_below_zero")},
              "A confidence interval that spans zero means the headline Sharpe is not distinguishable from luck at the 95% level.",
              "The block bootstrap preserves short-range dependence but not regime changes longer than the block length.")


def check_dsr(returns: np.ndarray, n_trials: int | None, var_sr: float | None, dsr: dict[str, Any] | None, source: str) -> Finding:
    if n_trials is None or var_sr is None or dsr is None or dsr.get("dsr") is None:
        return _f("deflated_sharpe", "Deflated Sharpe Ratio (multiple testing)", "Data snooping", D.STATISTICAL_RELIABILITY, S.UNABLE,
                  "DSR requires the number of strategy variants tried (N) and the variance of their Sharpe ratios. These were not supplied and are never imputed.",
                  "We cannot correct for how many strategies were tried before this one was picked, because that number was not provided. Enter it (or supply a parameter grid) to run this test.",
                  {}, "Selecting the best of many backtests inflates its Sharpe ratio; without N, that inflation cannot be measured.")
    d = dsr["dsr"]
    sev = S.HIGH if d < 0.5 else S.MODERATE if d < 0.9 else S.LOW if d < 0.95 else S.NONE_DETECTED
    return _f("deflated_sharpe", "Deflated Sharpe Ratio (multiple testing)", "Data snooping", D.STATISTICAL_RELIABILITY, sev,
              f"DSR = {d:.3f} with N = {n_trials} trials ({source}), Var[SR_trials] = {var_sr:.3g} (per-period); expected max Sharpe under the null SR0 = {dsr['sr0_per_period']:.4f} per period vs observed {dsr['sr_per_period']:.4f}.",
              "After accounting for the number of variants tried, this is the probability that the strategy's true Sharpe ratio beats the best result luck alone would produce.",
              {"dsr": d, "n_trials": n_trials, "var_trial_sr": var_sr, "sr0_per_period": dsr["sr0_per_period"], "sr_per_period": dsr["sr_per_period"]},
              "Low DSR means the result is consistent with selection from many random trials.",
              "N counts only the trials disclosed; undisclosed trials make the true DSR lower.")


# ------------------------------------------------------------------ risk

def tail_severity(skew: float | None, kurt: float | None, es_var_ratio: float | None, reject_normal: bool) -> Severity:
    if (kurt is not None and kurt > 10) or (skew is not None and skew < -2):
        return S.HIGH
    if (kurt is not None and kurt > 3) or (skew is not None and skew < -0.5) or (es_var_ratio is not None and es_var_ratio > 1.8):
        return S.MODERATE
    return S.LOW if reject_normal else S.NONE_DETECTED


def check_tail_risk(tails: dict[str, Any], kurt: float | None, skew: float | None) -> Finding:
    hv, hes = tails.get("historical_var"), tails.get("historical_es")
    if hv is None or hes is None:
        return _f("tail_risk", "Tail risk", "Risk", D.RISK_QUALITY, S.UNABLE, "Too few observations.", "Not enough data to estimate tail losses.")
    ratio = hes / hv if hv > 0 else None
    sev = tail_severity(skew, kurt, ratio, bool(tails.get("reject_normal_5pct")))
    return _f("tail_risk", "Tail risk and return distribution", "Risk", D.RISK_QUALITY, sev,
              f"Historical VaR{tails['level']:.0%} = {_pct(hv, 2)}, ES = {_pct(hes, 2)} per period (both are loss sizes: positive means a loss) (ES/VaR = {ratio if ratio is None else round(ratio, 2)}); skew = {skew if skew is None else round(skew, 2)}, excess kurtosis = {kurt if kurt is None else round(kurt, 2)}; Jarque–Bera p = {tails.get('p_value')}.",
              "This looks at how bad the bad days are. Negative skew and fat tails mean occasional losses much larger than volatility suggests, which Sharpe ratios do not capture.",
              {"historical_var": hv, "historical_es": hes, "es_var_ratio": ratio, "skewness": skew, "excess_kurtosis": kurt, "jb_p_value": tails.get("p_value")},
              "Strategies that sell tail risk often show smooth equity curves until a large loss.",
              "Tail estimates from short samples are imprecise; the worst losses may simply not be in the sample yet.")


def check_drawdown(mdd: float, recovery: int | None, in_dd: bool, cagr: float | None, closed_only: bool = False) -> Finding:
    sev = S.CRITICAL if mdd <= -0.6 else S.HIGH if mdd <= -0.4 else S.MODERATE if mdd <= -0.2 else S.LOW if mdd <= -0.15 else S.NONE_DETECTED
    return _f("drawdown", "Drawdown severity", "Risk", D.RISK_QUALITY, sev,
              f"Maximum {'realised ' if closed_only else ''}drawdown {_pct(mdd)} (change from the running peak of {'the closed-trade balance' if closed_only else 'equity'}, so always zero or negative); deepest episode {'recovered after ' + str(recovery) + ' periods' if recovery is not None else 'not recovered by the end of the data'}; currently in drawdown: {in_dd}; Calmar = {round(cagr / abs(mdd), 2) if cagr is not None and mdd < 0 else None}.",
              f"At its worst the strategy lost {_pct(abs(mdd), 0)} from a previous high" + (", counting closed trades only." if closed_only else ".") + (" It had not recovered by the end of the data." if recovery is None and mdd < 0 else ""),
              {"max_drawdown": mdd, "recovery_periods": recovery, "currently_in_drawdown": in_dd},
              "Deep drawdowns force de-risking in practice and are rarely survivable with leverage.",
              "Historical maximum drawdown is a lower bound on what the strategy can lose; see the Monte Carlo distribution.")


def check_trade_concentration(conc: dict[str, Any]) -> Finding:
    if not conc:
        return _f("trade_concentration", "Profit concentration in few trades", "Risk", D.RISK_QUALITY, S.UNABLE, "No trades.", "No trades to analyse.")
    without = conc.get("net_without_top5pct_trades")
    total = without + conc.get("top5pct_trades_pnl", 0) if without is not None else None
    sev = S.NONE_DETECTED
    if total is not None and total > 0 and without is not None:
        if without <= 0:
            sev = S.HIGH
        elif without < 0.3 * total:
            sev = S.MODERATE
    share = conc.get("top_symbol_share_of_net")
    if share is not None and conc.get("n_symbols", 1) > 3 and share > 0.7 and sev == S.NONE_DETECTED:
        sev = S.LOW
    k, n = conc.get("top5pct_trades_count"), conc.get("n_trades")
    # 5% of a small record is less than one trade, and at least one is always removed: say what was done.
    removed = f" ({k} of {n} removed, {k / n:.1%})" if k and n else ""
    small = f" The file has {n} trade{'' if n == 1 else 's'}, so the best 5% rounds up to {k}, or {k / n:.0%} of them. This test is coarse on so few trades." if k and n and k / n > 0.1 else ""
    return _f("trade_concentration", "Profit concentration in few trades", "Risk", D.RISK_QUALITY, sev,
              f"Net P&L {total if total is None else round(total, 2)}; without the best 5% of trades{removed}: {without if without is None else round(without, 2)}. Symbols: {conc.get('n_symbols')}, Herfindahl = {conc.get('symbol_herfindahl')}.",
              "If removing a handful of the best trades wipes out the profit, the result depends on rare events that may not repeat." + small,
              {"trades_removed": k, "trades_total": n, "net_pnl": total, "net_without_top5pct": without, "top_symbol_share": share, "n_symbols": conc.get("n_symbols")},
              "Outlier-dependent strategies have much wider ranges of future outcomes.", "")


# ------------------------------------------------------------------ execution

def check_cost_sensitivity(cost: dict[str, Any], costs_modelled: bool) -> Finding:
    if not cost.get("available"):
        return _f("cost_sensitivity", "Transaction-cost survival", "Execution", D.EXECUTION_REALISM, S.UNABLE, cost.get("reason", ""), "We could not stress costs because trade sizes or prices are missing.")
    be = cost.get("break_even_extra_bps_per_side")
    if be == 0.0:
        return _f("cost_sensitivity", "Transaction-cost survival", "Execution", D.EXECUTION_REALISM, S.HIGH,
                  "Net profit is already zero or negative at the costs in the data/configuration; there is no cost margin to stress.",
                  "The strategy does not make money even before adding any extra trading cost.",
                  {"break_even_bps_per_side": 0.0}, "No cost margin.", "")
    if be is None:
        sev, txt = S.NONE_DETECTED, "not reached within the tested range (up to 2000 bps per side)"
    else:
        sev = S.CRITICAL if be <= 1 else S.HIGH if be < 5 else S.MODERATE if be < 15 else S.LOW if be < 30 else S.NONE_DETECTED
        txt = f"{be:.1f} bps per side"
    if not costs_modelled and sev in (S.NONE_DETECTED, S.LOW):
        sev = S.LOW
    return _f("cost_sensitivity", "Transaction-cost survival", "Execution", D.EXECUTION_REALISM, sev,
              f"Additional per-side cost at which net profit reaches zero: {txt}. Baseline costs modelled in the data: {'yes' if costs_modelled else 'no (zero commission and slippage)'}.",
              "This is how much extra trading cost the strategy can absorb before its profit disappears. Liquid large-cap equities typically cost a few basis points per side; small caps, options and illiquid crypto cost far more.",
              {"break_even_bps_per_side": be, "baseline_costs_modelled": costs_modelled},
              "A thin cost margin means realistic execution can erase the edge entirely.",
              "Flat per-side costs ignore market impact, which grows with order size relative to volume.")


def check_costs_declared(total_costs: float, n_trades: int) -> Finding:
    if n_trades == 0:
        return _f("costs_declared", "Costs included in backtest", "Execution", D.EXECUTION_REALISM, S.UNABLE, "No trades.", "No trades.")
    sev = S.HIGH if total_costs <= 0 else S.NONE_DETECTED
    return _f("costs_declared", "Costs included in backtest", "Execution", D.EXECUTION_REALISM, sev,
              f"Total commission + slippage across {n_trades} trades: {total_costs:.2f}.",
              "The backtest assumes trading is free." if total_costs <= 0 else "The backtest includes some trading costs.",
              {"total_costs": total_costs}, "Zero-cost backtests systematically overstate performance.", "We cannot judge whether the included costs are realistic for the instrument without market data.")


def check_fills_vs_bars(trades: pd.DataFrame | None, bars: pd.DataFrame | None) -> Finding:
    if trades is None or bars is None or "entry_price" not in (trades.columns if trades is not None else []):
        return _f("fill_prices", "Fill prices within traded range", "Look-ahead / execution", D.EXECUTION_REALISM, S.UNABLE,
                  "Requires both trade prices and OHLCV bars for the same instrument.", "Upload price bars alongside the trades to check whether each fill price was actually available.")
    b = bars.sort_index()
    def lookup(times: pd.Series) -> pd.DataFrame:
        pos = b.index.searchsorted(times.to_numpy(), side="right") - 1
        valid = pos >= 0
        out = pd.DataFrame({"low": np.nan, "high": np.nan, "close": np.nan}, index=times.index)
        out.loc[valid, ["low", "high", "close"]] = b.iloc[pos[valid]][["low", "high", "close"]].to_numpy()
        return out
    e, x = lookup(trades["entry_time"]), lookup(trades["exit_time"])
    tol = 1e-6
    out_e = (trades["entry_price"] < e["low"] * (1 - tol)) | (trades["entry_price"] > e["high"] * (1 + tol))
    out_x = (trades["exit_price"] < x["low"] * (1 - tol)) | (trades["exit_price"] > x["high"] * (1 + tol))
    n_out = int((out_e | out_x).sum())
    n = len(trades)
    sev = S.NONE_DETECTED if n_out == 0 else S.LOW if n_out / n < 0.01 else S.HIGH if n_out / n < 0.1 else S.CRITICAL
    return _f("fill_prices", "Fill prices within traded range", "Look-ahead / execution", D.EXECUTION_REALISM, sev,
              f"{n_out} of {n} trades have an entry or exit price outside the [low, high] of the bar containing the fill time.",
              "A fill price that never traded during that bar is impossible in reality, and often signals look-ahead or data errors.",
              {"trades_outside_range": n_out, "share": n_out / n if n else None}, "Impossible fills invalidate the affected trades' P&L.",
              "Bar timestamps are matched to the latest bar at or before each fill time; timezone mismatches can cause false positives.")


def check_simulated_execution(sim_zero_vol: int, n_fills: int, has_volume: bool) -> Finding:
    if not has_volume:
        sev, t = S.LOW, "No volume data: fills on illiquid bars cannot be detected."
    elif sim_zero_vol > 0:
        sev, t = S.MODERATE, f"{sim_zero_vol} of {n_fills} simulated fills occurred on zero-volume bars."
    else:
        sev, t = S.NONE_DETECTED, f"All {n_fills} simulated fills occurred on bars with non-zero volume."
    return _f("execution_timing", "Execution timing and liquidity", "Execution", D.EXECUTION_REALISM, sev,
              "Signals are computed on bar close t and filled at the open of bar t+1, with configured slippage and commission. " + t,
              "Our simulation never trades at a price that was not yet available, and checks that bars were actually traded.",
              {"fills": n_fills, "zero_volume_fills": sim_zero_vol}, "", "Opening auctions can gap; next-open fills of large orders may still be optimistic.")


# ------------------------------------------------------------------ bias

def check_lookahead_strategy() -> Finding:
    return _f("look_ahead", "Look-ahead bias", "Look-ahead", D.BIAS_EXPOSURE, S.NONE_DETECTED,
              "All indicators are causal (rolling/EWM windows ending at t; breakout channels shifted one bar) and positions change at the next bar's open.",
              "The strategy only uses information that was available at the time of each decision.",
              {}, "", "Applies to our simulation of the configured strategy. It cannot detect look-ahead in the input data itself (e.g. revised or back-filled prices).")


def check_lookahead_unverifiable(has_bars: bool) -> Finding:
    return _f("look_ahead", "Look-ahead bias", "Look-ahead", D.BIAS_EXPOSURE, S.UNABLE,
              "Signal generation code and timestamps of the information used are not available; only executed trades/returns were supplied." + (" Fill-price checks against bars are reported separately." if has_bars else ""),
              "We can't see how the trading decisions were made, so we can't confirm they used only past information. Run the strategy through the OHLCV workflow to test this directly.",
              {}, "Look-ahead is the most common cause of backtests that fail live.")


def check_leakage_strategy() -> Finding:
    return _f("leakage", "Information leakage across train/test", "Leakage", D.BIAS_EXPOSURE, S.NONE_DETECTED,
              "Walk-forward and CSCV selection use only training-segment returns; indicators are causal so test-segment returns do not depend on future data.",
              "Parameter choices in out-of-sample tests were made without seeing the test data.", {}, "", "")


def check_survivorship(flag: bool | None, n_symbols: int) -> Finding:
    if flag is None:
        sev = S.UNABLE
        t = "Universe construction is unknown. Survivorship bias cannot be detected from returns or trades alone."
        p = "If the strategy was tested only on assets that still exist today, failed companies are missing and results are flattered. Tell us whether delisted assets were included."
    elif flag:
        sev, t, p = S.NONE_DETECTED, "User states the universe includes delisted/dead instruments.", "The test universe reportedly includes assets that later disappeared."
    else:
        sev = S.HIGH if n_symbols > 1 else S.MODERATE
        t = f"User states the universe excludes delisted instruments ({n_symbols} symbols traded)."
        p = "The test universe contains only survivors, which systematically overstates returns for stock-selection strategies."
    return _f("survivorship", "Survivorship bias", "Survivorship", D.BIAS_EXPOSURE, sev, t, p, {"declared_includes_delisted": flag, "n_symbols": n_symbols},
              SURVIVORSHIP_SIZE, "Based on the user's declaration; not independently verified.")


def check_universe_history(sleeves: list[dict[str, Any]], declared_includes_delisted: bool | None, stress: dict[str, Any] | None = None) -> Finding:
    """Evidence about the universe from the data itself: do any symbols stop trading early?

    A universe drawn from instruments that exist today shows every symbol trading to the end of
    the sample. Symbols that stop early are consistent with delisted or replaced members being
    included. The result is Low when any of them lacks a delisting return, and "no issue detected"
    only when every early-ending symbol has one.
    """
    n = len(sleeves)
    early = [x for x in sleeves if x.get("ends_early")]
    late = [x for x in sleeves if x.get("starts_late")]
    ev = {"n_symbols": n, "ends_early": [x["symbol"] for x in early], "starts_late": [x["symbol"] for x in late],
          "declared_includes_delisted": declared_includes_delisted}
    missing = [x for x in early if x.get("delisting_return") is None]
    ev["early_without_delisting_return"] = [x["symbol"] for x in missing]
    material = False
    if stress and stress.get("available"):
        base = stress["scenarios"][0]["total_return"]
        s30 = next(r for r in stress["scenarios"] if r["assumed_return"] == -0.30)["total_return"]
        ev["total_return_as_supplied"], ev["total_return_minus_30pct_delisting"] = base, s30
        # material: a -30% delisting assumption flips the sign or removes more than 10% of the gain
        material = (base > 0 >= s30) or (base > 0 and (base - s30) / base > 0.10)
    if early:
        sev = (S.MODERATE if material else S.LOW) if missing else S.NONE_DETECTED
        t = (f"{len(early)} of {n} symbols stop trading before the end of the sample ({', '.join(x['symbol'] for x in early[:8])}"
             f"{'…' if len(early) > 8 else ''}); {len(late)} start after it begins. "
             + (f"{len(missing)} of them have no delisting return in the file; their sleeves are frozen at the last close." if missing
                else "Every one has a delisting return, applied to any position still open."))
        p = ("Some instruments disappear part-way through, which is what a universe including delisted members looks like. "
             + ("Their final delisting move (often a large loss) is not in the data, so results may still be slightly flattered." if missing
                else "Their final delisting moves are included, so the usual survivorship flattering is accounted for within this file."))
        if material:
            t += (f" Assuming a -30% delisting return for positions open at those symbols' last bars, total return falls from "
                  f"{ev['total_return_as_supplied']:.1%} to {ev['total_return_minus_30pct_delisting']:.1%}.")
    else:
        sev = S.LOW if declared_includes_delisted else S.MODERATE
        t = f"All {n} symbols trade until the end of the sample ({len(late)} start late)."
        p = ("Every instrument survives the whole test. That is exactly what a universe picked from today's survivors looks like. "
             + ("You stated delisted instruments were included, but none appear in this file." if declared_includes_delisted else
                "It can also be legitimate (for example a fixed set of ETFs or futures), which the data alone cannot tell apart."))
    return _f("universe_history", "Universe history (survivorship evidence)", "Survivorship", D.BIAS_EXPOSURE, sev, t, p, ev,
              SURVIVORSHIP_SIZE,
              "Derived from where each symbol's price history starts and ends and any supplied delisting returns; index membership dates are not available.")


def check_corporate_actions(flag: bool | None, has_adj: bool, extreme_moves: int, kind: str) -> Finding:
    if kind != "ohlcv":
        if flag is None:
            return _f("corporate_actions", "Corporate actions and price adjustment", "Corporate actions", D.BIAS_EXPOSURE, S.UNABLE,
                      "No price series supplied; adjustment status unknown.", "We can't tell whether splits and dividends were handled.")
        return _f("corporate_actions", "Corporate actions and price adjustment", "Corporate actions", D.BIAS_EXPOSURE, S.NONE_DETECTED if flag else S.MODERATE,
                  f"User declares prices {'were' if flag else 'were not'} adjusted.", "Based on your declaration about split/dividend adjustment.", {"declared_adjusted": flag})
    sev = S.NONE_DETECTED
    if extreme_moves > 0 and not has_adj and not flag:
        sev = S.HIGH
    elif extreme_moves > 0:
        sev = S.MODERATE
    elif not has_adj and flag is None:
        sev = S.LOW
    return _f("corporate_actions", "Corporate actions and price adjustment", "Corporate actions", D.BIAS_EXPOSURE, sev,
              f"{extreme_moves} extreme close-to-close moves detected; adjusted-close column present: {has_adj}; declared adjusted: {flag}.",
              "Unadjusted stock splits look like huge one-day crashes or rallies and create fake signals and fake P&L.",
              {"extreme_moves": extreme_moves, "adj_close_present": has_adj, "declared_adjusted": flag},
              "Unadjusted data can create or destroy entire strategies.", "Genuine large moves (earnings, crypto) also trigger this check; review the listed dates.")


def check_benchmark(rel: dict[str, Any] | None) -> Finding:
    if not rel or rel.get("aligned_observations", 0) < 10:
        return _f("benchmark", "Benchmark comparison", "Benchmark", D.BIAS_EXPOSURE, S.UNABLE,
                  "No benchmark series supplied (or fewer than 10 aligned observations).",
                  "Without a benchmark we can't tell whether returns come from skill or from simply holding the market.")
    beta, corr, alpha, ir = rel.get("beta"), rel.get("correlation"), rel.get("alpha_annualized"), rel.get("information_ratio")
    sev = S.NONE_DETECTED
    if beta is not None and beta > 0.8 and (alpha is None or alpha <= 0):
        sev = S.HIGH
    elif beta is not None and beta > 0.5 and (ir is None or ir < 0.3):
        sev = S.MODERATE
    elif ir is not None and ir < 0:
        sev = S.MODERATE
    return _f("benchmark", "Benchmark comparison", "Benchmark", D.BIAS_EXPOSURE, sev,
              f"Beta = {beta if beta is None else round(beta, 2)}, correlation = {corr if corr is None else round(corr, 2)}, annualised alpha = {alpha if alpha is None else round(alpha, 4)}, information ratio = {ir if ir is None else round(ir, 2)} over {rel['aligned_observations']} aligned periods.",
              "This separates what the strategy earned from simply being exposed to the market.",
              {"beta": beta, "correlation": corr, "alpha_annualized": alpha, "information_ratio": ir},
              "High-beta strategies with no alpha are market exposure, not an edge.",
              "Single-factor regression; other factors (size, value, momentum) are not controlled for.")


def check_regime(period: dict[str, Any], regimes: dict[str, Any] | None) -> Finding:
    if not period:
        return _f("regime_dependence", "Regime dependence", "Regime", D.BIAS_EXPOSURE, S.UNABLE, "Too few observations.", "Not enough history.")
    tot, without = period.get("total_log_return"), period.get("return_without_top10pct_months")
    wby = period.get("return_without_best_year")
    pos_years = period.get("positive_years_fraction")
    n_years = period.get("n_years", 0)
    sev = S.NONE_DETECTED
    if tot is not None and tot > 0 and n_years >= 4 and wby is not None and wby <= 0:
        sev = S.HIGH  # every other year combined is flat or negative
    elif n_years >= 4 and pos_years is not None and pos_years < 0.5:
        sev = S.MODERATE
    elif tot is not None and tot > 0 and without is not None and without <= 0:
        sev = S.LOW  # common even for genuine strategies with modest Sharpe; informative, not damning
    if period.get("n_months", 0) < 24 and sev == S.NONE_DETECTED:
        sev = S.LOW
    vr = (regimes or {}).get("volatility_regimes") or []
    signs = [r.get("sharpe") for r in vr if r.get("sharpe") is not None]
    if signs and max(signs) > 0.5 and min(signs) < -0.25 and sev in (S.NONE_DETECTED, S.LOW):
        sev = S.MODERATE
    return _f("regime_dependence", "Regime dependence", "Regime", D.BIAS_EXPOSURE, sev,
              f"Compounded return without the best calendar year: {wby if wby is None else f'{wby:.1%}'}; without the best 10% of months: {without if without is None else f'{without:.1%}'}; positive years: {pos_years if pos_years is None else f'{pos_years:.0%}'} of {period.get('n_years')}; Sharpe by volatility regime: {[(r['regime'], None if r['sharpe'] is None else round(r['sharpe'], 2)) for r in vr]}.",
              "This checks whether profits come steadily or from a few exceptional periods or market conditions.",
              {"return_without_best_year": wby, "return_without_top10pct_months": without, "positive_years_fraction": pos_years, "n_months": period.get("n_months"), "n_years": n_years},
              "Regime-dependent strategies can underperform for years when conditions change.",
              "Regimes are defined from market volatility and trend only.")


def check_overlap(max_concurrent: int, n_symbols: int) -> Finding:
    sev = S.NONE_DETECTED if max_concurrent <= 1 else S.LOW
    return _f("position_overlap", "Overlapping positions", "Execution", D.EXECUTION_REALISM, sev,
              f"Maximum simultaneously open positions: {max_concurrent} across {n_symbols} symbols.",
              "Several trades were open at the same time. Returns are computed on the stated capital, so the capital must have been enough to fund all of them." if max_concurrent > 1 else "Trades did not overlap in time.",
              {"max_concurrent_positions": max_concurrent},
              "Overlapping positions without enough capital imply hidden leverage.", "Margin and position sizing rules are not modelled.")


# ------------------------------------------------------------------ hidden losses

def check_open_loss(ol: dict[str, Any]) -> Finding:
    title, cat = "Losses hidden in open trades", "Risk"
    closed, worst = ol["closed_max_drawdown"], ol["drawdown_including_open"]
    marked, excursion, reported = ol["marked"], ol["excursion"], ol["platform_equity_drawdown"]
    seen_by = ol["observed_by"]
    limits = ("Open positions are valued only at prices where a fill happened, so the loss between fills can be deeper. "
              "Drawdowns are measured from the running peak of each equity line; the worst open loss is a share of the closed-trade balance at that moment, "
              "and a single trade's worst point is a share of the balance when it was opened. "
              "Commission and financing on open positions are not included. A platform's own figure is reported, not verified.")
    ev = {"estimate_type": seen_by["label"] or None, "closed_max_drawdown": closed, "drawdown_including_open": worst, "capital_used": ol["capital_used"],
          "capital_source": ol["capital_source"], "platform_equity_drawdown": reported,
          "worst_open_loss": marked["worst_open_loss"] if marked else None,
          "max_positions_open": marked["max_positions_open"] if marked else None,
          "worst_single_trade_loss": excursion["worst_single_trade_loss"] if excursion else None,
          "longest_blind_days": marked["longest_blind_days"] if marked else None,
          "longest_blind_from": marked["longest_blind_from"] if marked else None}
    if worst is None:
        return _f("open_loss", title, cat, D.RISK_QUALITY, S.UNABLE,
                  "No position was open while another fill happened in its symbol, and the file has no usable adverse excursion or platform equity drawdown.",
                  "This file only shows how each trade ended, so we cannot see how far it went against you while it was open.",
                  ev, "A trade that ends in profit may have been deep in loss on the way.",
                  "For MetaTrader 5, upload the HTML report: it states the equity drawdown. TradingView and QuantConnect trade exports usually include each trade's worst point.")
    gap = closed - worst
    depth = -worst
    if depth >= 0.5 and gap >= 0.2:
        sev = S.CRITICAL
    elif depth >= 0.1 and gap >= 0.05 and depth >= 1.5 * -closed:
        sev = S.HIGH
    elif gap >= 0.05:
        sev = S.MODERATE
    elif gap >= 0.02:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    seen = []
    if marked:
        seen.append(f"open positions valued at {marked['observations']} fill moments: {_pct(marked['max_drawdown'])}")
    if excursion and excursion["max_drawdown"] is not None:
        seen.append(f"trade-by-trade adverse excursion ({excursion['trades_used']} non-overlapping trades): {_pct(excursion['max_drawdown'])}")
    if reported is not None:
        seen.append(f"equity drawdown stated by the platform: {_pct(-reported)}")
    plain = (f"The closed trades show a worst fall of {_pct(-closed)}. Counting trades that were still open, the account fell at least {_pct(depth)}."
             if gap >= 0.02 else
             f"{'No large hidden loss was found in what this file shows' if seen_by['scope'] else 'Counting open trades does not change the picture much'}: "
             f"the worst fall seen is {_pct(depth)}, against {_pct(abs(closed))} on closed trades.")
    if seen_by["scope"]:
        plain += (f" This was checked {seen_by['scope']}. Losses at any other moment cannot be seen, so this does not show that there were none."
                  if sev == S.NONE_DETECTED else f" This was checked {seen_by['scope']}, so the real figure can be worse.")
    # A warning only: it does not change the severity, because how far price went is not known.
    blind = float(marked["longest_blind_days"]) if marked else 0.0
    if blind >= 1.0:
        plain += (f" Trades stayed open for {blind:.1f} trading days with no fill to show the price (from {marked['longest_blind_from'][:10]}). "
                  + ("The platform's own drawdown figure also covers that time." if reported is not None else
                     "The loss in that time could be much bigger than shown."))
    return _f("open_loss", title, cat, D.RISK_QUALITY, sev,
              f"Realised drawdown (closed trades) {_pct(closed)}; {seen_by['label']} including open positions: {_pct(worst)} or worse ({'; '.join(seen) or 'no deeper view'}). "
              f"Percentages of {ol['capital_used']:,.0f} ({ol['capital_source']}).",
              plain, ev, "A smooth line of closed profits can sit on top of a large open loss that one bad move turns into a real one.", limits, scope=seen_by["scope"])


def check_averaging_down(av: dict[str, Any] | None) -> Finding:
    title, cat = "Adding to losing trades", "Risk"
    if av is None:
        return _f("averaging_down", title, cat, D.RISK_QUALITY, S.UNABLE, "Entry prices are not available.",
                  "Without entry prices we cannot tell whether trades were added while others were losing.")
    n, share, ratio = av["added_while_losing"], av["share_of_positions"], av["median_add_size_vs_first"]
    growing = ratio is not None and ratio >= 1.2
    if n >= 5 and share >= 0.10:
        sev = S.CRITICAL if growing else S.HIGH
    elif n >= 2 and share >= 0.05:
        sev = S.MODERATE
    elif n:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    plain = (f"{n} times a new trade was opened in the same direction while the open ones were losing, up to {av['deepest_stack']} at once"
             + (", each usually larger than the first." if growing else ".")
             + " This is often called averaging down or grid trading. It wins often and can lose very heavily."
             if n else "No trade was added while an open trade in the same symbol and direction was losing.")
    return _f("averaging_down", title, cat, D.RISK_QUALITY, sev,
              f"{n} of {av['positions']} positions ({share:.1%}) were opened while same-symbol, same-direction positions were losing at the new entry price; "
              f"deepest stack {av['deepest_stack']}; median size against the first position {ratio if ratio is None else round(ratio, 2)}.",
              plain, dict(av),
              "Losses are postponed instead of taken, so results look steadier than the risk really is.",
              "Judged from entry prices only. A planned scale-in with a fixed total risk and a stop looks the same as an unplanned one.")


def check_loss_sizing(ls: dict[str, Any] | None) -> Finding:
    title, cat = "Raising size after losses", "Risk"
    if ls is None:
        return _f("loss_sizing", title, cat, D.RISK_QUALITY, S.UNABLE, "Position sizes are not available.",
                  "Without position sizes we cannot tell whether bets grew after losses.")
    ratio, biggest = ls["size_ratio"], ls["largest_multiple"]
    enough = ls["entries_after_loss"] >= 5 and (ls["entries_after_win"] >= 5 or not ls["sizes_vary"])
    if not enough or ratio is None:
        return _f("loss_sizing", title, cat, D.RISK_QUALITY, S.UNABLE,
                  f"Entries that could be compared: {ls['entries_after_loss']} after a loss, {ls['entries_after_win']} after a win (5 of each are needed, "
                  "or 5 after a loss when every position has the same size).",
                  "There are too few trades after losses and wins to compare position sizes.", dict(ls))
    elif not ls["sizes_vary"]:
        sev = S.NONE_DETECTED
    elif ratio >= 1.5:
        sev = S.CRITICAL if biggest >= 4 else S.HIGH
    elif ratio >= 1.25:
        sev = S.MODERATE
    else:
        sev = S.NONE_DETECTED
    if sev in (S.CRITICAL, S.HIGH, S.MODERATE):
        plain = (f"After a loss the next trade was typically {ratio:.1f} times as large as after a win, and at its largest {biggest:.0f} times that usual after-win size. "
                 "Raising the bet to win back losses is often called martingale. It can lose the whole account in one losing run.")
    else:
        larger = ls["steps_up"]
        plain = ("Every position had the same size, so size was not raised after losses." if not ls["sizes_vary"] else
                 f"No systematic increase after losses was detected: the typical size after a loss was {ratio:.2f} times the typical size after a win."
                 + (f" {larger} of {ls['entries_after_loss']} entries after a loss were still at least 20% larger than the trade that had just lost." if larger else ""))
    return _f("loss_sizing", title, cat, D.RISK_QUALITY, sev,
              f"Median size after a loss is {ratio if ratio is None else round(ratio, 2)} times the median after a win. Largest size after a loss: {round(biggest, 2)} times the median after a win; "
              f"largest single step: {round(ls['largest_step'], 2)} times the losing position just before it. "
              f"{ls['steps_up']} of {ls['entries_after_loss']} entries after a loss ({ls['step_up_share']:.0%}) were at least 20% larger than that losing position. "
              f"Entries after a loss: {ls['entries_after_loss']}; after a win: {ls['entries_after_win']}." + ("" if ls["sizes_vary"] else " Every position had the same size."),
              plain, dict(ls),
              "Size that grows with losses makes the worst case far larger than the average trade suggests.",
              "Sizes are compared within each symbol. Sizing that depends on volatility or other signals can also change size; check the rule if this is flagged.")


# ------------------------------------------------------------------ OOS / parameter stability

def check_pbo(pbo: dict[str, Any] | None, reason: str = "") -> Finding:
    if not pbo:
        return _f("pbo", "Probability of Backtest Overfitting (CSCV)", "Overfitting", D.PARAMETER_STABILITY, S.UNABLE,
                  reason or "PBO requires the full return series of every strategy variant tested (a T x N matrix). It was not supplied.",
                  "To estimate overfitting we need the results of all the variants that were tried, not just the winner.")
    p = pbo["pbo"]
    sev = S.CRITICAL if p > 0.75 else S.HIGH if p > 0.5 else S.MODERATE if p > 0.25 else S.LOW if p > 0.1 else S.NONE_DETECTED
    note = ""
    # PBO measures whether picking the best variant beats picking a random one. When every
    # variant performs similarly and the selected one stays profitable out of sample, a high
    # PBO reflects near-equivalent variants rather than a fitted one (Bailey et al. 2017 read
    # PBO together with the probability of OOS loss and degradation).
    if sev in (S.CRITICAL, S.HIGH, S.MODERATE) and pbo["prob_oos_loss"] < 0.05:
        sev = S.LOW
        note = " Variants rank almost interchangeably, but the selected variant was profitable out of sample in more than 95% of splits, so selection risk is limited."
    return _f("pbo", "Probability of Backtest Overfitting (CSCV)", "Overfitting", D.PARAMETER_STABILITY, sev,
              f"PBO = {p:.1%} over {pbo['n_combinations']} CSCV splits ({pbo['n_variants']} variants, {pbo['n_blocks']} blocks). P(OOS Sharpe < 0 | selected) = {pbo['prob_oos_loss']:.1%}; IS→OOS degradation slope = {pbo['degradation_slope']}." + note,
              "We repeatedly picked the best variant on one half of history and checked how it ranked on the other half. PBO is how often the 'best' variant turned out below median when it mattered.",
              {"pbo": p, "prob_oos_loss": pbo["prob_oos_loss"], "degradation_slope": pbo["degradation_slope"], "n_variants": pbo["n_variants"]},
              "High PBO means choosing the best backtest is about as good as choosing at random.", "Only the variants supplied are considered.")


def check_walk_forward(wf: dict[str, Any] | None) -> Finding:
    if not wf or not wf.get("available"):
        return _f("walk_forward", "Walk-forward out-of-sample test", "Out-of-sample", D.OOS_ROBUSTNESS, S.UNABLE,
                  (wf or {}).get("reason", "Walk-forward requires a parameter grid to select from."), "A walk-forward test needs a set of parameter choices to re-optimise over time.")
    eff, oos = wf.get("efficiency"), wf.get("oos_sharpe")
    if oos is None or oos <= 0:
        sev = S.HIGH
    elif eff is not None and eff < 0.3:
        sev = S.MODERATE
    elif eff is not None and eff < 0.6:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    return _f("walk_forward", "Walk-forward out-of-sample test", "Out-of-sample", D.OOS_ROBUSTNESS, sev,
              f"{len(wf['folds'])} {'anchored' if wf['anchored'] else 'rolling'} folds. Mean in-sample Sharpe of selected parameters = {wf['mean_is_sharpe']:.2f}; stitched out-of-sample Sharpe = {oos if oos is None else round(oos, 2)}; walk-forward efficiency = {eff if eff is None else round(eff, 2)}.",
              "We re-chose the best parameters using only past data, then measured performance on the next, unseen period.",
              {"mean_is_sharpe": wf["mean_is_sharpe"], "oos_sharpe": oos, "efficiency": eff, "folds": len(wf["folds"])},
              "Out-of-sample decay shows how much of the backtest was fitted to noise.", "Folds share the same overall market history; this is not a substitute for live results.")


def check_split_sample(ss: dict[str, Any], cp: dict[str, Any] | None = None) -> Finding:
    if not ss.get("available"):
        return _f("stability_split", "Early vs late period stability", "Out-of-sample", D.OOS_ROBUSTNESS, S.UNABLE, ss.get("reason", ""), "Not enough history.")
    a, b = ss["first_period"]["sharpe"], ss["second_period"]["sharpe"]
    sev = S.MODERATE if (a is not None and a > 0 and (b is None or b <= 0)) else S.LOW
    rows = ss["sensitivity"]
    weak = sum(1 for r in rows if r["sharpe_late"] is None or r["sharpe_late"] <= 0)
    return _f("stability_split", "Early vs late period stability", "Out-of-sample", D.OOS_ROBUSTNESS, sev,
              f"Sharpe first {ss['fraction']:.0%} = {a if a is None else round(a, 2)}, last {1 - ss['fraction']:.0%} = {b if b is None else round(b, 2)}. "
              f"With the history cut at {', '.join(format(r['fraction'], '.0%') for r in rows)}, the later part had a Sharpe of zero or less in {weak} of {len(rows)} cases."
              + (f" Most likely date of a change in the average return: after {cp['last_before']} (CUSUM p {'< 0.001' if cp['p_value'] < 0.001 else '= ' + format(cp['p_value'], '.3f')}, {cp['lag']}-lag long-run variance)." if cp and cp.get("available") else ""),
              "Performance in the earlier and later parts of history. A true out-of-sample test is not possible here because we don't know when the strategy was designed.",
              {"first_sharpe": a, "second_sharpe": b, "split_fraction": ss["fraction"], "splits_tested": len(rows), "splits_with_late_sharpe_not_positive": weak,
               "change_point_after": cp["last_before"] if cp and cp.get("available") else None, "change_point_p_value": cp["p_value"] if cp and cp.get("available") else None},
              "", "This is a stability check only and can never reach 'No issue detected': it cannot confirm out-of-sample validity. Only the chosen split sets the severity. Small samples and serial dependence weaken all of these comparisons.")


def check_since_change(sc: dict[str, Any] | None) -> Finding:
    title = "Results since the last change"
    lim = ("The date is taken on your word and cannot be verified. It only means something if nothing was tuned on later data. "
           "The severity rules are judgement.")
    if sc is None or not sc.get("available"):
        return _f("since_change", title, "Out-of-sample", D.OOS_ROBUSTNESS, S.UNABLE,
                  "The date the strategy was last changed was not given." if sc is None else str(sc["reason"]),
                  "Tell us when you last changed the strategy and we compare what happened before and after." if sc is None else
                  "There is not enough on both sides of that date to compare.", limitations=lim)
    a, b, z = sc["before"], sc["after"], float(sc["z_drop"])
    sa, sb, beyond = float(a["sharpe"]), float(b["sharpe"]), z >= 1.645
    if sa <= 0:
        sev = S.LOW if sb <= 0 else S.NONE_DETECTED
    elif sb <= 0:
        sev = S.HIGH if beyond else S.MODERATE
    elif sb < 0.5 * sa:
        sev = S.MODERATE
    elif sb < 0.75 * sa:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    if sa <= 0:
        plain = "The strategy did not make money up to your last change" + (" or after it." if sb <= 0 else ", and did better after it.")
    elif sev == S.NONE_DETECTED:
        plain = "Results after your last change held up against the results up to it."
    else:
        plain = ("After your last change the strategy stopped making money." if sb <= 0 else "After your last change the strategy did clearly worse.")
        plain += (" A drop this size is unlikely to be chance alone." if beyond else
                  " There is not enough data to rule out chance.")
    return _f("since_change", title, "Out-of-sample", D.OOS_ROBUSTNESS, sev,
              f"Sharpe {sa:.2f} over {a['periods']} periods up to {sc['last_changed']}, {sb:.2f} over {b['periods']} periods after it "
              f"(one-sided z for the drop = {z:.2f}; total return {a['total_return']:.1%} then {b['total_return']:.1%}).",
              plain, {"last_changed": sc["last_changed"], "sharpe_before": sa, "sharpe_after": sb, "periods_before": a["periods"],
                      "periods_after": b["periods"], "z_drop": z},
              "Rules tuned on past data often weaken on data they have not seen.", lim)


def check_live(live: dict[str, Any]) -> Finding:
    title = "Live account against backtest"
    lim = ("Compares trades over shared dates only. It shows whether the account follows the backtest, not whether the strategy still works. "
           "Both files are taken as supplied. A file with no cost column has its costs counted under prices. The severity rules are judgement.")
    if not live.get("available"):
        return _f("live_check", title, "Execution", D.EXECUTION_REALISM, S.UNABLE, str(live["reason"]),
                  "The two files could not be compared.", limitations=lim)
    m, e, short = float(live["matched_share"]), float(live["extra_share"]), live["execution_shortfall_share"]
    worst = 0.0 if short is None else float(short)
    if m < 0.6 or e > 0.4 or worst > 0.5:
        sev = S.HIGH
    elif m < 0.8 or e > 0.2 or worst > 0.25:
        sev = S.MODERATE
    elif m < 0.95 or e > 0.05 or worst > 0.1 or (short is None and live["execution_shortfall"] > 0):
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    plain = f"Of {live['backtest_trades']} trades the backtest made, your account took {live['matched']} and missed {live['missed']}." + (f" It also made {live['extra']} the backtest did not." if live["extra"] else "")
    if worst > 0.1:
        plain += f" Worse prices and higher costs took {worst:.0%} of the profit the backtest showed on the shared trades."
    if short is None and live["execution_shortfall"] > 0:
        plain += f" Worse prices and higher costs left the account {live['execution_shortfall']:,.2f} behind on the shared trades."
    if live["clock_offset_hours"] is not None:
        plain += f" The clocks of the two files may differ by {live['clock_offset_hours']:+d} hours: check the time zones before trusting these counts."
    return _f("live_check", title, "Execution", D.EXECUTION_REALISM, sev,
              f"{live['from']} to {live['to']}: matched {m:.1%} of backtest positions within {live['tolerance_minutes']} minutes, {e:.1%} of live positions unmatched; "
              f"net {live['live_net']:.2f} live against {live['expected_net']:.2f} expected at the account's size.",
              plain, {"matched": live["matched"], "missed": live["missed"], "extra": live["extra"], "matched_share": m, "extra_share": e,
                      "execution_shortfall_share": short, **live["gap"]},
              "A backtest only describes an account that trades what the backtest traded, at similar prices.", lim)


def check_param_stability(ps: dict[str, Any] | None) -> Finding:
    if not ps or not ps.get("available"):
        return _f("parameter_sensitivity", "Parameter sensitivity", "Overfitting", D.PARAMETER_STABILITY, S.UNABLE,
                  (ps or {}).get("reason", "No parameter grid supplied."), "We need results across several parameter settings to see whether performance depends on a lucky choice.")
    frac, ret = ps["fraction_positive_sharpe"], ps.get("neighbour_retention")
    if frac < 0.3:
        sev = S.HIGH
    elif ret is not None and ret < 0.5:
        sev = S.HIGH
    elif frac < 0.6 or (ret is not None and ret < 0.75):
        sev = S.MODERATE
    elif ret is None:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    return _f("parameter_sensitivity", "Parameter sensitivity", "Overfitting", D.PARAMETER_STABILITY, sev,
              f"{ps['n_combinations']} combinations; {frac:.0%} have positive Sharpe (median {ps['median_sharpe']:.2f}, best {ps['best_sharpe']:.2f}). Neighbouring settings retain {ret if ret is None else f'{ret:.0%}'} of the chosen setting's Sharpe.",
              "Robust strategies keep working when their settings change a little. A strategy that only works at one exact setting is likely fitted to noise.",
              {"fraction_positive": frac, "neighbour_retention": ret, "best_sharpe": ps["best_sharpe"], "median_sharpe": ps["median_sharpe"]},
              "Sharp peaks in parameter space are a classic overfitting signature.", "Only the supplied grid is explored.")


def check_grid_selection(grid: dict[str, Any]) -> Finding:
    """How the audited strategy relates to the uploaded grid of variants it was chosen from."""
    sel, close = grid.get("selected"), grid.get("closest_variant")
    frac = grid.get("fraction_positive_sharpe")
    notes, sev = [], S.NONE_DETECTED
    if sel and not sel.get("found"):
        sev = S.MODERATE
        notes.append(f"The named variant '{sel['name']}' is not a column of the grid, so the grid cannot be tied to the audited strategy.")
    elif sel and sel.get("is_best") and frac is not None and frac < 0.5:
        sev = S.MODERATE
        notes.append(f"The audited variant is the best of {grid['n_variants']} variants, and only {frac:.0%} of them had a positive Sharpe ratio: it was picked from a mostly losing set.")
    elif sel and sel.get("found"):
        notes.append(f"The audited variant ranks at the {sel['rank_percentile']:.0%} percentile of the grid by full-sample Sharpe.")
    if close is not None and close["correlation"] < 0.9 and not (sel and sel.get("found")):
        sev = max(sev, S.LOW, key=lambda x: [S.NONE_DETECTED, S.LOW, S.MODERATE, S.HIGH, S.CRITICAL].index(x))
        notes.append(f"No grid variant tracks the audited returns closely (best correlation {close['correlation']:.2f}); check that the grid belongs to this strategy.")
    if not sel and close is None:
        sev = S.LOW
        notes.append("No variant was named as the audited one and the grid could not be aligned with the audited series by date.")
    return _f("grid_selection", "Selection from the uploaded variant grid", "Overfitting", D.PARAMETER_STABILITY, sev,
              " ".join(notes) or "The audited series corresponds to a variant in the grid.",
              "This checks whether the strategy you are auditing is one of the variants in the uploaded grid, and how it was chosen from them.",
              {"selected": sel, "closest_variant": close, "fraction_positive_sharpe": frac, "n_variants": grid.get("n_variants")},
              "Choosing the best of many mostly unprofitable variants is a classic route to an overfitted backtest.",
              "The grid is taken as complete. Variants that were tried but not exported cannot be accounted for.")


# ------------------------------------------------------------------ ML signals

MIRROR_RHO = 0.8  # same threshold as ml.MIRROR_RHO (feature treated as mirroring the label)
KNN_LABEL = "k-NN baseline (k = 20)"
MIN_LEAVERS_MEMBERSHIP = 3  # same as membership.MIN_LEAVERS


def check_ml_skill(sk: dict[str, Any]) -> Finding:
    if not sk.get("available"):
        return _f("ml_predictive_skill", "Predictive skill of the model's predictions", "Statistical", D.STATISTICAL_RELIABILITY, S.UNABLE,
                  sk.get("reason", ""), "Upload the model's predictions alongside the realised labels to measure skill.")
    ic, p, bs = sk["rank_ic"], sk.get("p_value"), sk.get("bootstrap") or {}
    lo = bs.get("lower") if bs.get("available") else None
    if ic <= 0:
        sev = S.HIGH
    elif p is None or p >= 0.05:
        sev = S.MODERATE
    elif p >= HLZ_P_HURDLE or lo is None or lo <= 0:
        sev = S.LOW  # below the t > 3.0 multiple-testing hurdle (Harvey, Liu & Zhu 2016)
    else:
        sev = S.NONE_DETECTED
    if not sk.get("out_of_sample") and sev == S.NONE_DETECTED:
        sev = S.LOW  # in-sample rows can carry fitted skill
    naive_p = (sk.get("naive") or {}).get("p_value")
    return _f("ml_predictive_skill", "Predictive skill of the model's predictions", "Statistical", D.STATISTICAL_RELIABILITY, sev,
              (f"Mean cross-sectional rank IC = {ic:.3f} over {sk['n']} dates ({sk['mean_assets_per_date']:.0f} assets per date on average) on {sk['scope']}; "
               f"ICIR = {'n/a' if sk.get('icir') is None else format(sk['icir'], '.2f')}; Newey-West p = {p if p is None else f'{p:.4f}'} (lag {sk['newey_west_lag']})"
               if sk.get("panel") else
               f"Rank IC = {ic:.3f} on {sk['scope']}: {sk['n']} rows (effective n = {sk['effective_n']:.0f} after label overlap); p = {p if p is None else f'{p:.4f}'}")
              + f" (naive p ignoring overlap = {naive_p if naive_p is None else f'{naive_p:.4f}'}); 95% bootstrap interval "
              + (f"[{bs['lower']:.3f}, {bs['upper']:.3f}]" if bs.get("available") else "unavailable") + ".",
              "We measured how well the predictions rank the outcomes that followed, counting overlapping labels only once.",
              {"rank_ic": ic, "p_value": p, "naive_p_value": naive_p, "effective_n": sk["effective_n"], "ci_lower": lo},
              "A small positive IC can be real, but only if it is distinguishable from zero once overlapping labels are accounted for.",
              "Measures the supplied predictions only; how they were produced is not visible.")


def check_ml_overlap(ov: dict[str, Any], unit: str = "rows") -> Finding:
    u = ov["average_uniqueness"]
    sev = S.MODERATE if u < 0.2 else S.LOW if u < 0.5 else S.NONE_DETECTED
    return _f("ml_label_overlap", "Overlapping labels", "Statistical", D.STATISTICAL_RELIABILITY, sev,
              f"Labels span {ov['mean_span']:.1f} {unit} on average (max {ov['max_span']}); average uniqueness {u:.2f}; effective sample size {ov['effective_n']:.0f} {unit}.",
              "When each label covers several periods, neighbouring dates share outcomes, so there is less independent evidence than the count suggests.",
              ov, "Ignoring overlap overstates significance by roughly the square root of the label span.",
              "Spans come from the label-end column, or the configured horizon when none is mapped.")


def check_ml_cv_leakage(cv: dict[str, Any]) -> Finding:
    if not cv.get("available"):
        return _f("ml_cv_leakage", "Cross-validation leakage sensitivity", "Leakage", D.BIAS_EXPOSURE, S.UNABLE, cv.get("reason", ""),
                  "Upload the feature values available at each date to test how much random-split validation would overstate skill.")
    def fmt(v: float | None) -> str:
        return "n/a" if v is None else f"{v:.3f}"

    def describe(p: dict[str, Any]) -> str:
        sc = p["schemes"]
        return (f"{KNN_LABEL} on {p['n_features']} features, {p['k']} folds: out-of-fold rank IC shuffled = {fmt(sc['shuffled']['rank_ic'])}, "
                f"contiguous = {fmt(sc['contiguous']['rank_ic'])}, purged + embargoed ({p['embargo']} {p.get('unit', 'rows')}, label span {p['label_span']}) = "
                f"{fmt(sc['purged']['rank_ic'])}. Inflation from shuffling = {fmt(p.get('inflation'))}.")

    def describe_cpcv(p: dict[str, Any]) -> str:
        cp = p.get("cpcv") or {}
        if not cp.get("available"):
            return ""
        return (f" CPCV ({cp['n_groups']} groups, {cp['n_test_groups']} test groups, {cp['n_splits']} splits, {cp['n_paths']} paths): purged path rank IC "
                f"{fmt(cp['min'])} to {fmt(cp['max'])} (mean {fmt(cp['mean'])}); shuffled IC is "
                + ("above every path." if cp.get("shuffled_above_every_path") else "within the range of the purged paths."))

    sc = cv["schemes"]
    probes = [cv]
    text = describe(cv) + describe_cpcv(cv)
    sub = cv.get("excluding_flagged")
    if isinstance(sub, dict) and sub.get("available"):
        probes.append(sub)
        text += f" Repeated without the features that mirror the label ({', '.join(sub['excluded'][:10])}): " + describe(sub) + describe_cpcv(sub)
    scored = [p for p in probes if p.get("inflation") is not None]
    worst = max(scored, key=lambda p: float(p["inflation"])) if scored else None
    inf = float(worst["inflation"]) if worst is not None else None
    sev = S.UNABLE if inf is None else S.HIGH if inf >= 0.10 else S.MODERATE if inf >= 0.05 else S.LOW if inf >= 0.02 else S.NONE_DETECTED
    cp = (worst or {}).get("cpcv") or {}
    within_paths = bool(cp.get("available")) and not cp.get("shuffled_above_every_path", True)
    if within_paths and sev in (S.HIGH, S.MODERATE, S.LOW):
        # the shuffled score does not beat the best honest path: the gap may be path-to-path noise
        sev = {S.HIGH: S.MODERATE, S.MODERATE: S.LOW, S.LOW: S.NONE_DETECTED}[sev]
        text += " Rating lowered one level because the shuffled score does not exceed every purged CPCV path."
    return _f("ml_cv_leakage", "Cross-validation leakage sensitivity", "Leakage", D.BIAS_EXPOSURE, sev,
              text,
              "We fitted the same simple model three ways. If shuffled cross-validation scores much better than purged cross-validation, "
              "information leaks between neighbouring rows, and any result validated with random splits on this data is overstated.",
              {"inflation": inf, "shuffled_ic": sc["shuffled"]["rank_ic"], "purged_ic": sc["purged"]["rank_ic"],
               "cpcv_path_min": cp.get("min"), "cpcv_path_max": cp.get("max"), "shuffled_above_every_cpcv_path": cp.get("shuffled_above_every_path")},
              "Random k-fold on overlapping financial labels is the most common source of inflated ML backtests (López de Prado 2018, ch. 7 and 12).",
              "Uses a transparent k-nearest-neighbour baseline, not your model; it measures the data's exposure to leakage, not your model's skill.")


def check_ml_feature_leakage(screen: list[dict[str, Any]]) -> Finding:
    if not screen:
        return _f("ml_feature_leakage", "Features that mirror the label", "Leakage", D.BIAS_EXPOSURE, S.UNABLE,
                  "No feature columns supplied.", "Upload the feature values to screen them for leakage.")
    top = screen[0]
    r = abs(top["rank_corr_with_label"] or 0.0)
    flagged = [d["feature"] for d in screen if abs(d["rank_corr_with_label"] or 0.0) >= MIRROR_RHO]
    sev = S.HIGH if r >= 0.95 else S.MODERATE if r >= 0.8 else S.NONE_DETECTED
    return _f("ml_feature_leakage", "Features that mirror the label", "Leakage", D.BIAS_EXPOSURE, sev,
              f"Highest same-row rank correlation with the label (mean per date for a panel): {top['feature']} = {top['rank_corr_with_label']:.3f}. "
              + (f"Features at |ρ| ≥ 0.8: {', '.join(flagged[:10])}." if flagged else "No feature reaches |ρ| ≥ 0.8."),
              "Real predictors of future returns are weakly correlated with them. A feature that almost equals the outcome was usually built with data from after the prediction date.",
              {"top_feature": top["feature"], "top_rank_corr": top["rank_corr_with_label"], "flagged": flagged},
              "Leaked features produce spectacular backtests that collapse live.",
              "A screen, not proof: a strong legitimate predictor can also correlate highly, and subtle leakage can hide at low correlations.")


def check_ml_split(sp: dict[str, Any]) -> Finding:
    if not sp.get("available"):
        return _f("ml_oos_decay", "Train vs test decay", "Out-of-sample", D.OOS_ROBUSTNESS, S.UNABLE, sp.get("reason", ""),
                  "Mark which rows were used for training and which were held out to measure out-of-sample decay.")
    tr, te, ret = sp["train_ic"], sp["test_ic"], sp.get("retention")
    if te is None or te <= 0:
        sev = S.HIGH
    elif ret is not None and ret < 0.5:
        sev = S.MODERATE
    elif ret is not None and ret < 0.8:
        sev = S.LOW
    else:
        sev = S.NONE_DETECTED
    if not sp.get("test_after_train") and sev == S.NONE_DETECTED:
        sev = S.LOW
    return _f("ml_oos_decay", "Train vs test decay", "Out-of-sample", D.OOS_ROBUSTNESS, sev,
              f"{'Mean cross-sectional rank IC' if sp.get('panel') else 'Rank IC'} train = {tr if tr is None else f'{tr:.3f}'} ({sp['n_train']} {sp.get('unit', 'rows')}), "
              f"test = {te if te is None else f'{te:.3f}'} ({sp['n_test']} {sp.get('unit', 'rows')}); "
              f"retention = {ret if ret is None else f'{ret:.0%}'}. Test rows {'all come after' if sp['test_after_train'] else 'are interleaved with'} training rows.",
              "We compared how well the predictions worked on data the model was trained on with data it never saw.",
              {"train_ic": tr, "test_ic": te, "retention": ret, "test_after_train": sp["test_after_train"]},
              "Skill that exists only in the training rows is the signature of an overfitted model.",
              "Relies on the user's train/test labels being accurate." + ("" if sp["test_after_train"] else " Interleaved test rows can leak through overlapping labels, so this cannot be clean."))


def check_ml_lookahead() -> Finding:
    return _f("look_ahead", "Look-ahead bias", "Look-ahead", D.BIAS_EXPOSURE, S.UNABLE,
              "Feature construction code and data-availability timestamps were not supplied; only values per date were.",
              "We can't see when each feature value actually became available, so we can't confirm none used future data. The feature-leakage screen catches only the most blatant cases.",
              {}, "Look-ahead is the most common cause of ML backtests that fail live.")


# ------------------------------------------------------------------ point-in-time membership


def check_membership_coverage(cov: dict[str, Any]) -> Finding:
    """Survivorship evidence from a point-in-time membership file: are members that later left the
    index covered by the data as well as members that stayed?"""
    title = "Index membership coverage (survivorship)"
    if not cov.get("available"):
        return _f("universe_membership", title, "Survivorship", D.BIAS_EXPOSURE, S.UNABLE, cov.get("reason", ""),
                  "Upload a point-in-time membership file (symbol, date added, date removed) to test the universe for survivorship bias.")
    cl, cs, r = cov["coverage_leavers"], cov["coverage_stayers"], cov["ratio"]
    ev = {k: cov[k] for k in ("n_members", "n_leavers", "n_stayers", "coverage_all", "coverage_leavers", "coverage_stayers", "ratio", "members_never_in_data")}
    def pct(v: float | None) -> str:
        return "n/a" if v is None else f"{v:.0%}"

    base = (f"{cov['n_members']} symbols were index members during the data's dates: {cov['n_leavers']} left the index before the data ends, "
            f"{cov['n_stayers']} stayed. The data covers {pct(cl)} of the leavers' member-days and {pct(cs)} of the stayers'"
            + (f" (ratio {r:.2f})." if r is not None else ".")
            + (f" Leavers missing entirely: {', '.join(cov['leavers_never_in_data'][:10])}{'…' if len(cov['leavers_never_in_data']) > 10 else ''}." if cov["leavers_never_in_data"] else ""))
    if cov["n_leavers"] < MIN_LEAVERS_MEMBERSHIP or r is None:
        return _f("universe_membership", title, "Survivorship", D.BIAS_EXPOSURE, S.UNABLE,
                  base + f" At least {MIN_LEAVERS_MEMBERSHIP} leavers and some stayer coverage are needed to compare them.",
                  "Too few stocks left the index during your sample to tell whether the data favours the ones that survived.", ev)
    sev = S.HIGH if r < 0.5 else S.MODERATE if r < 0.8 else S.LOW if r < 0.95 else S.NONE_DETECTED
    return _f("universe_membership", title, "Survivorship", D.BIAS_EXPOSURE, sev, base,
              ("Stocks that later dropped out of the index are under-represented in your data compared with stocks that stayed. "
               "That is the signature of a universe built from today's survivors, which flatters results."
               if sev in (S.HIGH, S.MODERATE) else
               "Stocks that later left the index are represented about as well as those that stayed, as a point-in-time universe should be."),
              ev, SURVIVORSHIP_SIZE,
              "Coverage is measured on the dates present in your file and only for symbols the membership file names; it cannot check the membership file itself.")


def check_universe_lookahead(out: dict[str, Any]) -> Finding:
    """Uses of a symbol on dates when it was not an index member (for example before it joined)."""
    title = "Universe look-ahead (use outside membership)"
    if not out.get("available"):
        return _f("universe_lookahead", title, "Look-ahead", D.BIAS_EXPOSURE, S.UNABLE, out.get("reason", ""),
                  "Upload a point-in-time membership file to check that only index members were used on each date.")
    sh = out["share_outside"]
    sev = S.HIGH if sh > 0.05 else S.MODERATE if sh > 0.01 else S.LOW if sh > 0 else S.NONE_DETECTED
    unknown_share = out["n_unknown_symbol"] / out["n"] if out["n"] else 0.0
    if sev == S.NONE_DETECTED and unknown_share > 0.2:
        sev = S.LOW
    top = ", ".join(f"{d['symbol']} ({d['count']})" for d in out["top_outside_symbols"][:6])
    return _f("universe_lookahead", title, "Look-ahead", D.BIAS_EXPOSURE, sev,
              f"{out['n_outside']:,} of {out['n']:,} {out['what']} ({sh:.1%}) use a symbol on a date when it was not an index member"
              + (f"; most often {top}" if top else "") + ". "
              + (f"{out['n_unknown_symbol']:,} {out['what']} use symbols the membership file does not mention." if out["n_unknown_symbol"] else ""),
              ("Some of your data uses stocks on dates when they were not in the index, typically before they were added. "
               "Index additions often follow strong performance, so this can import future information." if sh > 0 else
               "Every symbol is used only while it was an index member."),
              {"share_outside": sh, "n_outside": out["n_outside"], "n": out["n"], "n_unknown_symbol": out["n_unknown_symbol"]},
              "Stocks are usually added to an index after they have risen; trading them before inclusion uses knowledge of that later decision.",
              "Assumes the membership file is itself point-in-time and complete for the period.")


# ------------------------------------------------------------------ ranking portfolios

def check_ranking_breadth(n_eligible: list[int], needed: int, n_symbols: int) -> Finding:
    """Is the ranking actually selecting? Holding most of the eligible universe is close to holding
    everything, so performance says little about the score."""
    title = "Ranking breadth (selection versus universe)"
    inv = [k for k in n_eligible if k >= needed]
    if not inv:
        return _f("ranking_breadth", title, "Statistical", D.STATISTICAL_RELIABILITY, S.UNABLE,
                  f"No rebalance date had the {needed} eligible symbols needed.", "The portfolio never had enough eligible stocks to rank.")
    med = float(np.median(inv))
    ratio = med / needed
    sev = S.MODERATE if ratio < 1.5 else S.LOW if ratio < 3 else S.NONE_DETECTED
    return _f("ranking_breadth", title, "Statistical", D.STATISTICAL_RELIABILITY, sev,
              f"Median {med:.0f} eligible symbols per invested rebalance for {needed} positions (ratio {ratio:.1f}); {n_symbols} symbols in the file.",
              ("The strategy holds most of the stocks it can choose from, so its results mostly reflect the universe, not the ranking."
               if sev == S.MODERATE else
               "The strategy selects from a universe only a few times larger than the portfolio, so the ranking has limited room to matter."
               if sev == S.LOW else
               "The strategy selects a small part of the eligible universe on each rebalance."),
              {"median_eligible": med, "positions": needed, "ratio": ratio, "n_symbols": n_symbols},
              "Cross-sectional strategies are usually tested on hundreds of stocks; a ranking among a handful is fragile.",
              "Heuristic thresholds: ratio below 1.5 Moderate, below 3 Low.")


def check_ranking_signal(ic: dict[str, Any], total_return: float | None) -> Finding:
    """Does the score rank the returns that followed? Profit without a ranking signal points to
    luck, a few names or the market rather than the stated strategy."""
    title = "Ranking score versus subsequent returns"
    if not ic.get("available"):
        return _f("ranking_signal", title, "Statistical", D.STATISTICAL_RELIABILITY, S.UNABLE, ic.get("reason", ""),
                  "There were too few rebalance periods to test whether the ranking predicts returns.")
    m, t, n = ic["mean_ic"], ic["t_stat"], ic["n_periods"]
    profitable = total_return is not None and total_return > 0
    if m <= 0:
        sev = S.MODERATE if profitable else S.LOW
    elif t is None or t < HLZ_T_HURDLE:
        sev = S.LOW  # t < 2: not significant; 2 <= t < 3: below the Harvey, Liu & Zhu (2016) hurdle
    else:
        sev = S.NONE_DETECTED
    return _f("ranking_signal", title, "Statistical", D.STATISTICAL_RELIABILITY, sev,
              f"Mean Spearman rank IC of the score = {m:.3f} over {n} rebalance periods (t = {'n/a' if t is None else f'{t:.2f}'}; "
              f"positive in {ic['share_positive']:.0%} of periods).",
              ("The stocks ranked highest did not go on to do better than the rest, yet the backtest made money. The profit is not explained by the ranking."
               if sev == S.MODERATE else
               "The ranking does not reliably order the returns that followed." if sev == S.LOW and (t is None or t < 2) else
               "The ranking clears the conventional t = 2 bar but not the stricter t = 3 hurdle recommended once many strategies have been tried." if sev == S.LOW else
               "Stocks ranked higher went on to earn higher returns, consistently enough to be distinguishable from zero."),
              {"mean_ic": m, "t_stat": t, "n_periods": n, "share_positive": ic["share_positive"]},
              "A genuine cross-sectional strategy should show a positive rank IC between its score and the returns that follow.",
              "Uses close-to-close returns between decision dates, not the traded fills; t-statistic assumes independent periods. The t = 3 hurdle follows Harvey, Liu & Zhu (2016).")
