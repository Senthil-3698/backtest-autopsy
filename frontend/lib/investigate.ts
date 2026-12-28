import type { SeverityKey } from "./api";

/** Suggested next step for each check, shown when it raised a concern or could not run. This is
 * fixed editorial guidance written per check, not output of the engine, and the interface says so. */
export const NEXT_STEP: Record<string, string> = {
  data_quality: "Open Data & Reproducibility, review the excluded rows and correct them at the source, then run the audit again on the repaired file.",
  claimed_metrics: "Enter the figures you were quoted in the audit configuration so they can be compared, and ask how any that differ were calculated: period, compounding, risk-free rate and annualisation.",
  reproduction: "Re-run the strategy in the original tool with the same dates and costs, and compare trade by trade with the simulated trades here.",
  pnl_reconciliation: "Check quantity, contract multiplier, currency conversion and whether the P&L column is gross or net of costs.",
  sample_size: "Extend the history or wait for more live observations before relying on the Sharpe ratio. Do not shorten bars to manufacture observations.",
  bootstrap_sharpe: "Treat the lower end of the interval as the planning case and gather more data to narrow it.",
  deflated_sharpe: "Count every variant that was tried, including abandoned ones, and supply it with the variance of their Sharpe ratios or the full variant grid.",
  tail_risk: "Stress the worst days against a wider history, and check whether losses cluster in conditions the backtest barely covers.",
  drawdown: "Decide in advance what drawdown would make you stop, and compare it with the depth and length shown in the Risk Laboratory.",
  cost_sensitivity: "Get realistic spread, commission and impact estimates for your order sizes, and compare them with the break-even cost.",
  costs_declared: "Confirm whether the exported results are net of commission and slippage, and add the cost columns if they exist.",
  fill_prices: "Supply price bars for the same instruments so each fill can be checked against the traded range.",
  open_loss: "Look at the equity line, not the balance line, in your platform, and ask what the largest loss on open trades was. Size the account for that, not for the closed results.",
  averaging_down: "Find the rule that limits how many trades can be added and where the loss is finally taken. Test what happens in a move that does not come back.",
  loss_sizing: "Re-run the strategy with a fixed position size. If the profit disappears, it came from the betting pattern and not from the signals.",
  position_overlap: "Confirm that overlapping positions were possible with the stated capital and margin.",
  execution_timing: "Test with one more bar of delay and with fills at the volume-weighted price instead of the open.",
  look_ahead: "Audit the strategy from price bars so signals can be regenerated, or review each input for data published after the decision time.",
  leakage: "Rebuild features and labels with strict time ordering, and check that nothing was fitted on the test period.",
  survivorship: "Find out whether the data vendor includes delisted securities, and rerun on a universe that does.",
  universe_history: "Add the symbols that stopped trading, with their delisting returns, and run the audit again.",
  universe_membership: "Obtain price history for the members that left the index and add it to the dataset.",
  universe_lookahead: "Restrict selection to symbols that were members on each decision date.",
  corporate_actions: "Confirm that prices are adjusted for splits and dividends, and look at the dates with the largest single-bar moves.",
  benchmark: "Supply the benchmark the strategy would realistically replace, so market exposure can be separated from skill.",
  regime_dependence: "Check whether the favourable regime was over-represented in the sample, and size expectations on the weaker regimes.",
  stability_split: "Look for what changed between the two periods: market structure, costs, or the parameters being chosen on the earlier one.",
  since_change: "Give the date you last changed the strategy, then keep the rules frozen and audit again once more results have come in.",
  live_check: "Find out why trades were missed or added (time zone, connection, broker rules, different settings), then run the backtest over the same dates and compare again.",
  walk_forward: "Provide a parameter grid or variant returns so re-selection can be tested, and keep a final period untouched until the end.",
  pbo: "Reduce the number of variants to those with a prior reason to work, or test the chosen one on data collected after it was chosen.",
  parameter_sensitivity: "Prefer a setting in the middle of a stable region over the single best cell, and widen the grid around it.",
  trade_concentration: "Read the few trades that carry the result and ask whether each could be repeated.",
  ranking_breadth: "Widen the eligible universe or hold more positions, so the result depends less on a few selections.",
  ranking_signal: "Test the score on its own with a longer history before judging the portfolio built on it.",
  ml_predictive_skill: "Collect more independent dates or a longer held-out period before treating the measured IC as skill.",
  ml_label_overlap: "Use non-overlapping labels, or weight samples by uniqueness when training.",
  ml_oos_decay: "Simplify the model or its features and compare train and test skill again.",
  ml_cv_leakage: "Replace shuffled folds with purged and embargoed folds, and reselect the model on those scores.",
  ml_feature_leakage: "Check when each flagged feature becomes known. If it is computed from the label window, remove it.",
};

export const needsNextStep = (s: SeverityKey) => s !== "none_detected";

/** The named bias investigations and the engine checks that answer each one. */
export const BIAS_QUESTIONS: { title: string; asks: string; checks: string[] }[] = [
  { title: "Look-ahead bias", asks: "Did any decision use information from its own future?", checks: ["look_ahead", "fill_prices"] },
  { title: "Survivorship bias", asks: "Are failed or delisted securities missing?", checks: ["survivorship", "universe_history"] },
  { title: "Point-in-time membership", asks: "Was each security in the index when it was used?", checks: ["universe_membership", "universe_lookahead"] },
  { title: "Regime dependence", asks: "Does the result come from one kind of market?", checks: ["regime_dependence"] },
  { title: "Label overlap", asks: "Do training labels share the same future returns?", checks: ["ml_label_overlap"] },
  { title: "Purged cross-validation", asks: "Does skill survive when neighbouring rows are removed?", checks: ["ml_cv_leakage"] },
  { title: "Information leakage", asks: "Does test-period information reach training or features?", checks: ["leakage", "ml_feature_leakage"] },
];

/** Findings listed beside each laboratory. */
export const LAB_CHECKS: Record<string, string[]> = {
  analytics: ["claimed_metrics", "reproduction", "pnl_reconciliation", "sample_size", "benchmark", "ranking_signal", "ranking_breadth"],
  risk: ["tail_risk", "drawdown", "trade_concentration", "benchmark", "costs_declared", "position_overlap"],
  robustness: ["pbo", "deflated_sharpe", "walk_forward", "parameter_sensitivity", "bootstrap_sharpe", "cost_sensitivity", "regime_dependence", "stability_split", "since_change", "execution_timing"],
  ml: ["ml_predictive_skill", "ml_oos_decay", "ml_label_overlap", "ml_cv_leakage", "ml_feature_leakage", "universe_membership", "universe_lookahead"],
};
