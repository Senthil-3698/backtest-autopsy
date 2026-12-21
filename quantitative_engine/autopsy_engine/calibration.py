"""Threshold provenance and calibration against published evidence.

Every severity rule in :mod:`autopsy_engine.bias` is listed here with its basis:

* ``published``  - the cut-off is the value a cited paper proposes or uses as its decision rule;
* ``informed``   - the cut-off is a judgement, positioned using magnitudes reported in cited
  studies of real backtest and live-performance outcomes;
* ``judgement``  - a documented judgement call with no direct published anchor (calibrated on
  labelled synthetic data only).

:func:`published_cases` reproduces worked examples and summary statistics from the cited
literature with the engine's own functions, and records the severity each would receive. The cases
are built from *published summary numbers only*; no third-party return series are bundled or
fabricated. They show where the thresholds sit relative to documented real-world outcomes; they
do not prove the thresholds are optimal.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import numpy as np
from scipy import stats

from autopsy_engine.schemas import Severity

CALIBRATION_VERSION = "1.0"

Basis = Literal["published", "informed", "judgement"]

# Two-sided p-value equivalent to the t > 3.0 hurdle of Harvey, Liu & Zhu (2016).
HLZ_T_HURDLE = 3.0
HLZ_P_HURDLE = float(2 * stats.norm.sf(HLZ_T_HURDLE))  # 0.0027


@dataclass(frozen=True)
class Reference:
    id: str
    citation: str
    finding: str
    url: str


@dataclass(frozen=True)
class ThresholdBasis:
    check_id: str
    rule: str
    basis: Basis
    references: tuple[str, ...] = ()
    rationale: str = ""


REFERENCES: dict[str, Reference] = {r.id: r for r in (
    Reference("bailey_ldp_2012",
              "Bailey, D. H. & López de Prado, M. (2012). The Sharpe Ratio Efficient Frontier. Journal of Risk 15(2), 3-44.",
              "Defines the Probabilistic Sharpe Ratio and the Minimum Track Record Length; uses 95% confidence as the decision level.",
              "https://papers.ssrn.com/abstract=1821643"),
    Reference("bailey_ldp_2014",
              "Bailey, D. H. & López de Prado, M. (2014). The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality. Journal of Portfolio Management 40(5), 94-107.",
              "Worked example: annualised SR 2.5 over 1,250 daily observations, 100 trials with annualised SR variance 0.5, skewness -3, kurtosis 10, gives an expected maximum SR of about 1.79 and DSR = 0.9004, which fails the 95% level.",
              "https://papers.ssrn.com/abstract=2460551"),
    Reference("bblz_2017",
              "Bailey, D. H., Borwein, J., López de Prado, M. & Zhu, Q. J. (2017). The Probability of Backtest Overfitting. Journal of Computational Finance 20(4), 39-69.",
              "Defines PBO via CSCV as the probability that the in-sample best configuration ranks below the out-of-sample median; PBO above 0.5 means overfitting is more likely than not.",
              "https://papers.ssrn.com/abstract=2326253"),
    Reference("hlz_2016",
              "Harvey, C. R., Liu, Y. & Zhu, H. (2016). ... and the Cross-Section of Expected Returns. Review of Financial Studies 29(1), 5-68.",
              "Given the hundreds of factors already tried, a newly discovered factor needs a t-ratio greater than 3.0 rather than the conventional 2.0.",
              "https://www.nber.org/papers/w20592"),
    Reference("hxz_2020",
              "Hou, K., Xue, C. & Zhang, L. (2020). Replicating Anomalies. Review of Financial Studies 33(5), 2019-2133 (NBER WP 23394).",
              "286 anomalies (64%) are insignificant at the 5% level when replicated; imposing a t-value cut-off of three raises this to 380 (85%).",
              "https://www.nber.org/papers/w23394"),
    Reference("harvey_liu_2015",
              "Harvey, C. R. & Liu, Y. (2015). Backtesting. Journal of Portfolio Management 42(1), 13-28.",
              "The common 50% Sharpe haircut is only a rule of thumb: too lenient for small Sharpe ratios and too harsh for large ones; multiple-testing adjustments are preferred.",
              "https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF"),
    Reference("mclean_pontiff_2016",
              "McLean, R. D. & Pontiff, J. (2016). Does Academic Research Destroy Stock Return Predictability? Journal of Finance 71(1), 5-32.",
              "Across 97 published predictors, portfolio returns are 26% lower out of sample and 58% lower after publication.",
              "https://rpc.cfainstitute.org/research/cfa-digest/2016/06/does-academic-research-destroy-stock-return-predictability-digest-summary"),
    Reference("suhonen_2017",
              "Suhonen, A., Lennkh, M. & Perez, F. (2017). Quantifying Backtest Overfitting in Alternative Beta Strategies. Journal of Portfolio Management 43(2), 90-104.",
              "For about 215 bank alternative-beta indices, the median Sharpe ratio fell 73% from backtest to live; 30% had a negative live Sharpe ratio; deterioration grew with strategy complexity.",
              "https://alphaarchitect.com/2018/08/20/looking-at-alternatives-avoid-complexity-and-magical-backtests/"),
    Reference("wiecki_2016",
              "Wiecki, T., Campbell, A., Lent, J. & Stauth, J. (2016). All that Glitters Is Not Gold: Comparing Backtest and Out-of-Sample Performance on a Large Cohort of Trading Algorithms. Journal of Investing 25(3).",
              "Across 888 algorithms, in-sample performance metrics explained only about 1-2% of the variance of out-of-sample performance.",
              "https://papers.ssrn.com/abstract=2745220"),
    Reference("shumway_1997",
              "Shumway, T. (1997). The Delisting Bias in CRSP Data. Journal of Finance 52(1), 327-340.",
              "Omitted delisting returns are large; the average return of performance-related NYSE/AMEX delistings is about -30% (-29.9%, 1962-1993).",
              "https://ideas.repec.org/a/bla/jfinan/v52y1997i1p327-40.html"),
    Reference("shumway_warther_1999",
              "Shumway, T. & Warther, V. A. (1999). The Delisting Bias in CRSP's Nasdaq Data and Its Implications for the Size Effect. Journal of Finance 54(6), 2361-2379.",
              "Estimates a corrected return of -55% for missing performance-related Nasdaq delisting returns.",
              "https://ideas.repec.org/a/bla/jfinan/v54y1999i6p2361-2379.html"),
    Reference("novy_marx_velikov_2016",
              "Novy-Marx, R. & Velikov, M. (2016). A Taxonomy of Anomalies and Their Trading Costs. Review of Financial Studies 29(1), 104-147.",
              "Most anomalies with one-sided monthly turnover below 50% keep significant net spreads after costs; few higher-turnover strategies do. Costs always reduce significance.",
              "https://www.nber.org/papers/w20721"),
)}


_J: Basis = "judgement"
_I: Basis = "informed"
_P: Basis = "published"

THRESHOLDS: dict[str, ThresholdBasis] = {t.check_id: t for t in (
    # data integrity
    ThresholdBasis("data_quality", "Critical if no usable rows; High if more than 10% of rows excluded; Moderate above 2% (or P&L mismatches above 5%); Low for any exclusion or warning.", _J),
    ThresholdBasis("pnl_reconciliation", "Low below 2% mismatched trades, Moderate below 10%, High above.", _J),
    ThresholdBasis("claimed_metrics", "Critical if two or more claimed metrics overstate the recalculation; High if one does; Moderate for differences in the other direction.", _J),
    ThresholdBasis("reproduction", "Informational: the engine re-runs the strategy from raw data.", _J),
    ThresholdBasis("corporate_actions", "Moderate or Low when extreme single-bar moves appear without adjusted prices.", _J),
    # statistical reliability
    ThresholdBasis("sample_size", "PSR(0) below 0.95 is a concern (Low 0.90-0.95, Moderate 0.50-0.90, High below 0.50); MinTRL at 95% longer than the record is Moderate; fewer than 126 observations High, fewer than 30 Critical.", _P,
                   ("bailey_ldp_2012",), "The 95% decision level and the MinTRL definition follow Bailey & López de Prado (2012); the lower bands and the observation counts are judgement."),
    ThresholdBasis("bootstrap_sharpe", "High if the 95% block-bootstrap interval lies at or below zero; Moderate if it includes zero; Low if its lower end is below 0.3.", _J,
                   rationale="The 95% interval is conventional; the 0.3 margin is judgement."),
    ThresholdBasis("deflated_sharpe", "DSR below 0.95 is a concern (Low 0.90-0.95, Moderate 0.50-0.90, High below 0.50).", _P,
                   ("bailey_ldp_2014", "wiecki_2016"), "The paper's worked example (DSR 0.9004) fails its 95% level and is graded Low here, never 'No issue detected'."),
    ThresholdBasis("ranking_signal", "Low if the mean rank IC t-statistic is below 3.0, even when it clears the conventional 2.0; Moderate if the IC is not positive while the backtest is profitable.", _P,
                   ("hlz_2016", "hxz_2020"), "Calibration 1.0 raised the clean bar from t = 2 to the multiple-testing hurdle t = 3 (85% of replicated anomalies fail it)."),
    ThresholdBasis("ml_predictive_skill", "High if the IC is not positive; Moderate if p >= 0.05; Low if p >= 0.0027 (the two-sided equivalent of t = 3) or the bootstrap interval includes zero.", _P,
                   ("hlz_2016", "hxz_2020"), "Calibration 1.0 replaced the p < 0.01 clean bar with the t > 3.0 hurdle."),
    ThresholdBasis("ml_label_overlap", "Moderate if fewer than 20% of labels are independent, Low below 50%.", _J),
    # risk
    ThresholdBasis("tail_risk", "High if excess kurtosis above 10 or skew below -2; Moderate if excess kurtosis above 3, skew below -0.5 or ES/VaR above 1.8; Low if normality is rejected.", _J),
    ThresholdBasis("drawdown", "Critical at -60% or worse, High at -40%, Moderate at -25%, Low at -15%.", _J),
    ThresholdBasis("trade_concentration", "High if profit disappears without the best 5% of trades; Moderate if less than 30% of it remains; Low if one symbol earns over 70%.", _J),
    ThresholdBasis("benchmark", "Concern when beta is above 0.8 with no positive alpha, or above 0.5 with information ratio below 0.3, or information ratio below zero.", _J),
    ThresholdBasis("regime_dependence", "Concern when profits come from a minority of years or disappear without the best year.", _J),
    ThresholdBasis("position_overlap", "Low when positions overlap in time (capital adequacy cannot be confirmed).", _J),
    # execution
    ThresholdBasis("cost_sensitivity", "Break-even extra cost per side: Critical at 1 bp or less, High below 5, Moderate below 15, Low below 30 bps.", _I,
                   ("novy_marx_velikov_2016",), "Costs remove the significance of most high-turnover anomalies; the basis-point bands are judgement."),
    ThresholdBasis("costs_declared", "High when the backtest models no trading costs at all.", _I, ("novy_marx_velikov_2016",)),
    ThresholdBasis("fill_prices", "Low below 1% of fills outside the bar's range, High below 10%, Critical above.", _J),
    ThresholdBasis("execution_timing", "Concern when simulated fills fall on zero-volume bars.", _J),
    ThresholdBasis("look_ahead", "Structural: verified causal for built-in strategies; unverifiable for uploaded trades and ML feature files.", _J),
    ThresholdBasis("leakage", "Structural: built-in strategies use only data up to the decision bar.", _J),
    # overfitting and out-of-sample
    ThresholdBasis("pbo", "Critical above 0.75, High above 0.50, Moderate above 0.25, Low above 0.10.", _P,
                   ("bblz_2017",), "0.50 is the definitional 'more likely overfit than not' point; the other bands are judgement."),
    ThresholdBasis("walk_forward", "High if the stitched out-of-sample Sharpe is not positive; Moderate if walk-forward efficiency is below 0.3; Low below 0.6.", _I,
                   ("suhonen_2017", "mclean_pontiff_2016"), "The median alternative-beta index kept 27% of its backtest Sharpe live (worse than 0.3 is Moderate); published predictors kept 74% of their return out of sample (above 0.6 is clean)."),
    ThresholdBasis("ml_oos_decay", "High if test skill is not positive; Moderate if it retains less than 50% of training skill; Low below 80%.", _I,
                   ("mclean_pontiff_2016", "suhonen_2017")),
    ThresholdBasis("stability_split", "Moderate if the early period is profitable and the late one is not; otherwise Low (never clean).", _J),
    ThresholdBasis("parameter_sensitivity", "High if under 30% of settings have positive Sharpe or neighbours keep under 50% of the chosen Sharpe; Moderate under 60% / 75%.", _I,
                   ("harvey_liu_2015",), "A neighbour retaining under 50% is a larger loss than the common 50% haircut."),
    ThresholdBasis("grid_selection", "Concern when the reported variant is the best of a grid most of whose variants fail.", _J),
    ThresholdBasis("ml_cv_leakage", "CV inflation of the baseline probe: High at 0.10 or more, Moderate at 0.05, Low at 0.02.", _J),
    ThresholdBasis("ml_feature_leakage", "High if a feature correlates 0.95 or more with the label, Moderate at 0.8.", _J),
    # survivorship and universe
    ThresholdBasis("survivorship", "High for multi-symbol universes declared to exclude delisted names.", _I, ("shumway_1997",)),
    ThresholdBasis("universe_history", "Concern when symbols end early; delisting stress at -30% and -55%.", _P,
                   ("shumway_1997", "shumway_warther_1999"), "Stress returns are the published average performance-delisting returns."),
    ThresholdBasis("universe_membership", "Leaver coverage ratio: High below 0.5, Moderate below 0.8, Low below 0.95.", _J),
    ThresholdBasis("universe_lookahead", "Share of positions taken before index entry: High above 5%, Moderate above 1%, Low above 0.", _J),
    ThresholdBasis("ranking_breadth", "Eligible names per slot: Moderate below 1.5, Low below 3.", _J),
)}


def basis_for(check_id: str) -> dict[str, Any] | None:
    t = THRESHOLDS.get(check_id)
    if t is None:
        return None
    return {"basis": t.basis, "rule": t.rule, "rationale": t.rationale,
            "references": [{"id": r, "citation": REFERENCES[r].citation} for r in t.references]}


# ------------------------------------------------------------------ published cases

@dataclass
class CaseResult:
    id: str
    title: str
    reference: str
    published: dict[str, Any]
    engine: dict[str, Any]
    severity: str
    reproduced: bool | None
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def _dsr_example() -> CaseResult:
    from autopsy_engine import bias
    from autopsy_engine.overfitting import expected_max_sharpe, psr_from_stats

    ppy, t, n, var_ann, skew, kurt = 250, 1250, 100, 0.5, -3.0, 10.0
    sr = 2.5 / math.sqrt(ppy)
    sr0 = expected_max_sharpe(n, var_ann / ppy)
    dsr = psr_from_stats(sr, sr0, t, skew, kurt)
    f = bias.check_dsr(np.zeros(t), n, var_ann / ppy, {"dsr": dsr, "sr0_per_period": sr0, "sr_per_period": sr}, "published example")
    ok = bool(dsr is not None and abs(dsr - 0.9004) < 5e-4 and abs(sr0 * math.sqrt(ppy) - 1.79) < 5e-3)
    return CaseResult("dsr_worked_example", "Deflated Sharpe ratio worked example", "bailey_ldp_2014",
                      {"sr0_annualised": 1.79, "dsr": 0.9004, "verdict": "fails the 95% level"},
                      {"sr0_annualised": float(sr0 * math.sqrt(ppy)), "dsr": dsr}, f.severity.value, ok,
                      "Daily inputs: SR = 2.5/sqrt(250), V[SR] = 0.5/250, T = 1250, skew -3, kurtosis 10 (raw).")


def _hlz_cases() -> list[CaseResult]:
    from autopsy_engine import bias

    out = []
    for t, label in ((2.5, "passes t = 2, fails t = 3"), (3.2, "clears the t = 3 hurdle")):
        f = bias.check_ranking_signal({"available": True, "mean_ic": 0.03, "t_stat": t, "n_periods": 120, "share_positive": 0.6}, 0.5)
        expected = Severity.LOW if t < HLZ_T_HURDLE else Severity.NONE_DETECTED
        out.append(CaseResult(f"hlz_t_{t}", f"Factor with t = {t} ({label})", "hlz_2016",
                              {"hurdle_t": HLZ_T_HURDLE, "share_failing_t3_hxz": 0.85}, {"t_stat": t},
                              f.severity.value, bool(f.severity == expected)))
    return out


def _walk_forward_cases() -> list[CaseResult]:
    from autopsy_engine import bias

    rows = (("suhonen_median", "Median alternative-beta index, backtest to live", "suhonen_2017", 1 - 0.73, Severity.MODERATE),
            ("mclean_pontiff_oos", "Published predictors, out of sample", "mclean_pontiff_2016", 1 - 0.26, Severity.NONE_DETECTED),
            ("mclean_pontiff_post", "Published predictors, after publication", "mclean_pontiff_2016", 1 - 0.58, Severity.LOW))
    out = []
    for cid, title, ref, eff, expected in rows:
        f = bias.check_walk_forward({"available": True, "efficiency": eff, "oos_sharpe": eff, "mean_is_sharpe": 1.0, "folds": [{}] * 5, "anchored": False})
        out.append(CaseResult(cid, title, ref, {"retention": round(eff, 2)}, {"walk_forward_efficiency": round(eff, 2)},
                              f.severity.value, bool(f.severity == expected),
                              "The published retention of backtest performance is applied as walk-forward efficiency (in-sample Sharpe 1.0, out-of-sample Sharpe equal to the retention)."))
    return out


def _delisting_case() -> CaseResult:
    from autopsy_engine.strategies.portfolio import DELISTING_STRESS

    used = [r for r, _ in DELISTING_STRESS]
    return CaseResult("delisting_returns", "Delisting stress returns", "shumway_1997",
                      {"nyse_amex": -0.299, "nasdaq": -0.55}, {"stress_returns": used}, "n/a",
                      bool(-0.30 in used and -0.55 in used), "Engine stress rounds -29.9% to -30%.")


def published_cases() -> list[dict[str, Any]]:
    cases = [_dsr_example(), *_hlz_cases(), *_walk_forward_cases(), _delisting_case()]
    return [asdict(c) for c in cases]


def registry() -> dict[str, Any]:
    counts = {b: sum(t.basis == b for t in THRESHOLDS.values()) for b in ("published", "informed", "judgement")}
    return {
        "version": CALIBRATION_VERSION,
        "counts": counts,
        "thresholds": [asdict(t) | {"references": list(t.references)} for t in THRESHOLDS.values()],
        "references": [asdict(r) for r in REFERENCES.values()],
        "cases": published_cases(),
        "limitations": ("Thresholds marked 'judgement' are calibrated on labelled synthetic data only. Published cases are "
                        "reconstructed from summary statistics reported in the papers; no third-party return series are used."),
    }
