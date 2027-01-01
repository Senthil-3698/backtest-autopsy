"""Threshold provenance and calibration against published evidence.

Every severity rule in :mod:`autopsy_engine.bias` is listed here with its basis:

* ``published``  - the cut-off is the value a cited paper proposes or uses as its decision rule;
* ``informed``   - the cut-off is a judgement, positioned using figures reported in cited studies
  (live or out-of-sample outcomes, market data, or documented practice);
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

CALIBRATION_VERSION = "1.6"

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
    Reference("ledoit_wolf_2008",
              "Ledoit, O. & Wolf, M. (2008). Robust Performance Hypothesis Testing with the Sharpe Ratio. Journal of Empirical Finance 15(5), 850-859.",
              "Tests Sharpe ratios with a block-bootstrap confidence interval and rejects equality when zero lies outside it; the applications use 95% intervals. Standard tests are not valid for heavy-tailed or serially dependent returns.",
              "https://ideas.repec.org/a/eee/empfin/v15y2008i5p850-859.html"),
    Reference("daniel_moskowitz_2016",
              "Daniel, K. & Moskowitz, T. J. (2016). Momentum Crashes. Journal of Financial Economics 122(2), 221-247 (NBER WP 20439).",
              "Skewness of monthly log returns, 1927-2013: -0.57 for the US market and -4.70 for the winners-minus-losers momentum strategy, which lost 74% in its worst month.",
              "https://www.nber.org/papers/w20439"),
    Reference("chekhlov_2003",
              "Chekhlov, A., Uryasev, S. & Zabarankin, M. (2003). Portfolio Optimization with Drawdown Constraints. Working paper, University of Florida.",
              "Describes practice for managed accounts: a drawdown of about 15% typically triggers a warning, about 20% a shutdown, and a client is unlikely to tolerate 50%.",
              "https://www.cis.upenn.edu/~mkearns/finread/drawdown.pdf"),
    Reference("bossert_2010",
              "Bossert, T., Füss, R., Rindler, P. & Schneider, C. (2010). How \"Informative\" Is the Information Ratio for Evaluating Mutual Fund Managers? Journal of Investing, Spring 2010, 67-81.",
              "Annualised information ratio needed to reach the top quartile of equity funds, 1998-2008: 0.28 in the US, 0.32 in the UK, 0.40 in Europe. Cites Grinold & Kahn (2000), who put the top quartile at 0.5.",
              "https://www.alexandria.unisg.ch/entities/publication/2f89b478-5438-48fe-8abc-2b98a8cc0fa1"),
    Reference("gu_kelly_xiu_2020",
              "Gu, S., Kelly, B. & Xiu, D. (2020). Empirical Asset Pricing via Machine Learning. Review of Financial Studies 33(5), 2223-2273 (NBER WP 25398).",
              "The best of the machine-learning models compared reaches a monthly out-of-sample R-squared of 0.40% for individual US stocks, equivalent to a correlation of roughly 0.06.",
              "https://www.nber.org/papers/w25398"),
    Reference("daniel_sornette_2008",
              "Daniel, G., Sornette, D. & Wohrmann, P. (2008). Look-Ahead Benchmark Bias in Portfolio Performance Evaluation. Swiss Finance Institute Research Paper 08-33 (arXiv:0810.1922).",
              "Holding the S&P 500 members of the end of 2006 from January 2001 earned 6.4% a year against 2.3% for the members known in January 2001 (Sharpe ratio 0.4 against 0.1).",
              "https://arxiv.org/abs/0810.1922"),
    Reference("carhart_2002",
              "Carhart, M. M., Carpenter, J. N., Lynch, A. W. & Musto, D. K. (2002). Mutual Fund Survivorship. Review of Financial Studies 15(5), 1439-1463.",
              "The survivor bias in average annual fund performance grows from 0.07% for one-year samples to about 1% for samples longer than 15 years.",
              "https://pages.stern.nyu.edu/~jcarpen0/pdfs/CarhartCarpenterLynchMusto.pdf"),
    Reference("fama_french_1993",
              "Fama, E. F. & French, K. R. (1993). Common Risk Factors in the Returns on Stocks and Bonds. Journal of Financial Economics 33(1), 3-56.",
              "The value and growth portfolios hold the top and bottom 30% of stocks by book-to-market ratio (30th and 70th NYSE percentiles).",
              "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/six_portfolios.html"),
    Reference("boudoukh_2019",
              "Boudoukh, J., Israel, R. & Richardson, M. (2019). Long-Horizon Predictability: A Cautionary Tale. Financial Analysts Journal 75(1), 17-30.",
              "Overlapping long-horizon returns add only marginal information, and the usual adjustments for overlap leave t-statistics greatly overstated.",
              "https://www.aqr.com/Insights/Research/Working-Paper/Long-Horizon-Predictability-A-Cautionary-Tale"),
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
    ThresholdBasis("corporate_actions", "High when extreme single-bar moves appear and prices are neither adjusted nor declared so; Moderate when they appear anyway; Low when the adjustment status is unknown. For uploaded trades and returns: Moderate if declared unadjusted.", _J),
    # statistical reliability
    ThresholdBasis("sample_size", "PSR(0) below 0.95 is a concern (Low 0.90-0.95, Moderate 0.50-0.90, High below 0.50); MinTRL at 95% longer than the record is Moderate; fewer than 126 observations High, fewer than 30 Critical.", _P,
                   ("bailey_ldp_2012",), "The 95% decision level and the MinTRL definition follow Bailey & López de Prado (2012); the lower bands and the observation counts are judgement."),
    ThresholdBasis("bootstrap_sharpe", "High if the 95% block-bootstrap interval lies at or below zero; Moderate if it includes zero; Low if its lower end is below 0.3.", _P,
                   ("ledoit_wolf_2008",), "Whether zero lies inside a 95% block-bootstrap interval is the paper's decision rule. It applies it to the difference of two Sharpe ratios with a studentised interval; here it is applied to one Sharpe ratio against zero. The 0.3 margin is judgement."),
    ThresholdBasis("deflated_sharpe", "DSR below 0.95 is a concern (Low 0.90-0.95, Moderate 0.50-0.90, High below 0.50).", _P,
                   ("bailey_ldp_2014", "wiecki_2016"), "The paper's worked example (DSR 0.9004) fails its 95% level and is graded Low here, never 'No issue detected'."),
    ThresholdBasis("ranking_signal", "Low if the mean rank IC t-statistic is below 3.0, even when it clears the conventional 2.0; Moderate if the IC is not positive while the backtest is profitable.", _P,
                   ("hlz_2016", "hxz_2020"), "Calibration 1.0 raised the clean bar from t = 2 to the multiple-testing hurdle t = 3 (85% of replicated anomalies fail it)."),
    ThresholdBasis("ml_predictive_skill", "High if the IC is not positive; Moderate if p >= 0.05; Low if p >= 0.0027 (the two-sided equivalent of t = 3) or the bootstrap interval includes zero.", _P,
                   ("hlz_2016", "hxz_2020"), "Calibration 1.0 replaced the p < 0.01 clean bar with the t > 3.0 hurdle."),
    ThresholdBasis("ml_label_overlap", "Moderate if fewer than 20% of labels are independent, Low below 50%.", _J, ("boudoukh_2019",),
                   "The reference supports counting overlapping labels as less evidence; it gives no cut-off, so the levels remain judgement."),
    # risk
    ThresholdBasis("tail_risk", "High if excess kurtosis above 10 or skew below -2; Moderate if excess kurtosis above 3, skew below -0.5 or ES/VaR above 1.8; Low if normality is rejected.", _I, ("daniel_moskowitz_2016",),
                   "The skewness levels sit just above the long-run US market (-0.57) and well above momentum (-4.70), a profitable strategy known for crashes. Kurtosis and ES/VaR levels are judgement."),
    ThresholdBasis("drawdown", "Critical at -60% or worse, High at -40%, Moderate at -20%, Low at -15%.", _I, ("chekhlov_2003",),
                   "Low and Moderate are the typical warning and shutdown levels the paper describes for managed accounts; calibration 1.1 moved Moderate from -25% to -20%. The -50% it calls unlikely to be tolerated is graded High. The High and Critical levels are judgement: Critical alone decides the verdict, and a long-only stock index can fall by half."),
    ThresholdBasis("trade_concentration", "High if profit disappears without the best 5% of trades; Moderate if less than 30% of it remains; Low if one symbol earns over 70%.", _J),
    ThresholdBasis("benchmark", "Concern when beta is above 0.8 with no positive alpha, or above 0.5 with information ratio below 0.3, or information ratio below zero.", _I, ("bossert_2010",),
                   "0.3 is close to where the top quartile of US and UK equity funds began (0.28 and 0.32). The beta levels are judgement."),
    ThresholdBasis("regime_dependence", "Concern when profits come from a minority of years or disappear without the best year.", _J),
    ThresholdBasis("open_loss", "Compares the drawdown including open positions with the closed-trade drawdown. Critical if the former is 50% or worse and 20 points deeper; High if 10% or worse, 5 points deeper and at least 1.5 times as deep; Moderate if 5 points deeper; Low if 2 points deeper.", _J,
                   (), "Losses that a closed-trade list hides are graded on how much they change the picture; the cut-offs are judgement, checked on simulated averaging strategies."),
    ThresholdBasis("averaging_down", "Positions added while the open ones were losing. Critical if at least 5 and 10% of positions, with added sizes at least 1.2 times the first; High if at least 5 and 10%; Moderate if at least 2 and 5%; Low if any.", _J,
                   (), "Occasional scaling in is ordinary practice; repeated adding to losers concentrates risk in the one move that does not come back. The counts are judgement."),
    ThresholdBasis("loss_sizing", "Size of new positions after a loss compared with after a win. Critical if the typical size is at least 1.5 times as large and has reached 4 times; High if 1.5 times; Moderate if 1.25 times. Needs 5 entries after losses and 5 after wins (when every size is the same, 5 after losses).", _J,
                   (), "Raising size to win back losses (martingale) can lose the whole account in one losing run. The ratios are judgement."),
    ThresholdBasis("since_change", "Sharpe after the date the strategy was last changed against Sharpe up to it. High if a positive Sharpe became zero or negative and the drop passes a one-sided 5% test (z of 1.645 or more); Moderate if it became zero or negative without passing, or fell by more than half; Low if it fell by more than a quarter. Needs 20 return periods, and 30 trades for trade files, on each side.", _J,
                   (), "Weaker results after publication or freezing are widely reported; the cut-offs used here are judgement."),
    ThresholdBasis("live_check", "Share of backtest positions the account took, share of its positions the backtest did not have, and profit lost to worse prices and costs on matched trades. High below 60% matched, above 40% extra or above 50% of profit lost; Moderate below 80%, above 20% or above 25%; Low below 95%, above 5% or above 10%. Needs 20 backtest positions in the shared dates.", _J,
                   (), "Whether an account follows its backtest is counted directly; where to draw each line is judgement and has not been tested on real accounts."),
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
    ThresholdBasis("ml_feature_leakage", "High if a feature correlates 0.95 or more with the label, Moderate at 0.8.", _I, ("gu_kelly_xiu_2020",),
                   "Real predictors are weak: the best model in the reference corresponds to a correlation of about 0.06, so 0.8 is more than ten times that. The exact levels are judgement."),
    # survivorship and universe
    ThresholdBasis("survivorship", "High for multi-symbol universes declared to exclude delisted names.", _I, ("shumway_1997", "carhart_2002", "daniel_sornette_2008")),
    ThresholdBasis("universe_history", "Concern when symbols end early; delisting stress at -30% and -55%.", _P,
                   ("shumway_1997", "shumway_warther_1999"), "Stress returns are the published average performance-delisting returns."),
    ThresholdBasis("universe_membership", "Leaver coverage ratio: High below 0.5, Moderate below 0.8, Low below 0.95.", _I, ("daniel_sornette_2008", "carhart_2002"),
                   "A universe with no leavers at all (ratio 0) added about 4 percentage points a year in the reference and is graded High. The levels between are judgement."),
    ThresholdBasis("universe_lookahead", "Share of positions taken before index entry: High above 5%, Moderate above 1%, Low above 0.", _I, ("daniel_sornette_2008",),
                   "Using index members before they joined, together with dropping those that left, added about 4 percentage points a year in the reference. It does not relate the bias to the share of positions, so the 1% and 5% levels are judgement."),
    ThresholdBasis("ranking_breadth", "Eligible names per slot: Moderate below 1.5, Low below 3.", _I, ("fama_french_1993",),
                   "Standard value and growth portfolios hold 30% of the ranked stocks (3.3 eligible names per slot), which passes. Holding more than a third is a broader selection than that. The 1.5 level is judgement."),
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


def _risk_and_universe_cases() -> list[CaseResult]:
    from autopsy_engine import bias

    out = []
    for cid, title, skew, exp in (("market_skew", "US stock market, monthly skewness", -0.57, Severity.MODERATE),
                                  ("momentum_skew", "Momentum strategy, monthly skewness", -4.70, Severity.HIGH)):
        sev = bias.tail_severity(skew, None, None, False)
        out.append(CaseResult(cid, title, "daniel_moskowitz_2016", {"skewness": skew}, {"skewness": skew}, sev.value, bool(sev == exp),
                              "Graded on the published skewness alone (log returns, 1927-2013)."))
    for mdd, label, exp in ((-0.15, "warning level", Severity.LOW), (-0.20, "shutdown level", Severity.MODERATE), (-0.50, "unlikely to be tolerated", Severity.HIGH)):
        sev = bias.check_drawdown(mdd, None, True, None).severity
        out.append(CaseResult(f"drawdown_{abs(mdd):.0%}".rstrip("%"), f"Managed-account drawdown, {label}", "chekhlov_2003",
                              {"drawdown": mdd}, {"max_drawdown": mdd}, sev.value, bool(sev == exp)))
    rho = math.sqrt(0.0040)
    sev = bias.check_ml_feature_leakage([{"feature": "best published model", "rank_corr_with_label": rho}]).severity
    out.append(CaseResult("gkx_best_model", "Best machine-learning stock model, out of sample", "gu_kelly_xiu_2020", {"r_squared": 0.0040},
                          {"correlation": round(rho, 3)}, sev.value, bool(sev == Severity.NONE_DETECTED),
                          "The square root of the published R-squared is used as an approximate correlation."))
    sev = bias.check_ranking_breadth([100], 30, 100).severity
    out.append(CaseResult("fama_french_30pct", "Value portfolio holding 30% of ranked stocks", "fama_french_1993", {"share_held": 0.30},
                          {"eligible_per_slot": round(100 / 30, 2)}, sev.value, bool(sev == Severity.NONE_DETECTED)))
    return out


def _delisting_case() -> CaseResult:
    from autopsy_engine.strategies.portfolio import DELISTING_STRESS

    used = [r for r, _ in DELISTING_STRESS]
    return CaseResult("delisting_returns", "Delisting stress returns", "shumway_1997",
                      {"nyse_amex": -0.299, "nasdaq": -0.55}, {"stress_returns": used}, "n/a",
                      bool(-0.30 in used and -0.55 in used), "Engine stress rounds -29.9% to -30%.")


def published_cases() -> list[dict[str, Any]]:
    cases = [_dsr_example(), *_hlz_cases(), *_walk_forward_cases(), *_risk_and_universe_cases(), _delisting_case()]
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
