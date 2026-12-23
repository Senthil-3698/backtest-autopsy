// Content for the landing page. Every figure and claim here describes what the engine and API
// actually do; limits that the server can change are fetched from /api/v1/meta at runtime instead.

import type { Kind } from "./api";

export const EASE = [0.22, 1, 0.36, 1] as const;

export interface Workflow {
  kind: Kind;
  label: string;
  short: string;
  tiny: string;
  accepts: string;
  recalculated: string;
  formats: string[];
  sample: string;
  sampleLabel: string;
}

export const WORKFLOWS: Workflow[] = [
  {
    kind: "trades", label: "Trade history", short: "Trades", tiny: "Trades",
    accepts: "One row per closed trade: entry and exit time, prices, quantity, side, P&L and costs.",
    recalculated: "P&L is reconciled trade by trade, costs are stress-tested and trade order is resampled.",
    formats: ["generic", "tradingview", "quantconnect", "metatrader5"],
    sample: "high-turnover", sampleLabel: "high-turnover scalper",
  },
  {
    kind: "ohlcv", label: "Price bars + strategy", short: "Price bars", tiny: "Bars",
    accepts: "Daily or intraday OHLCV bars. Add a symbol column for a portfolio of up to 50 symbols, or up to 500 for a ranking strategy.",
    recalculated: "One of eleven built-in strategies is simulated with next-bar fills, then re-run across a parameter grid.",
    formats: ["generic"],
    sample: "robust-trend", sampleLabel: "robust trend follower",
  },
  {
    kind: "returns", label: "Return series", short: "Returns", tiny: "Returns",
    accepts: "One row per period with the strategy return, and optionally a benchmark return.",
    recalculated: "Metrics are recalculated; anything that needs trades or prices is reported as Unable to assess.",
    formats: ["generic"],
    sample: "severe-drawdown", sampleLabel: "short-volatility return stream",
  },
  {
    kind: "signals", label: "ML signals", short: "ML signals", tiny: "ML",
    accepts: "Predictions and realised labels, one series or a cross-sectional panel with a symbol column.",
    recalculated: "Overlap-aware skill, purged and embargoed cross-validation, and leakage probes on the features.",
    formats: ["generic"],
    sample: "leaky-ml-signal", sampleLabel: "leaky ML signal",
  },
];

export const FORMATS: Record<string, { label: string; help: string }> = {
  generic: { label: "Generic CSV", help: "A .csv, .tsv or .txt file with any column names. The wizard suggests a mapping with a confidence for each field, and you confirm it." },
  tradingview: { label: "TradingView: List of trades", help: "Strategy Tester export, old or new headers. Entry and exit rows are paired; still-open trades are excluded and counted." },
  quantconnect: { label: "QuantConnect: Download Trades", help: "LEAN trade CSV. P&L is read as gross and Fees as commission, as LEAN defines them." },
  metatrader5: { label: "MetaTrader 5: Deals report", help: "Strategy Tester HTML report or its Deals table as CSV. Fills are paired first-in first-out per symbol and side." },
};

export interface Lab {
  id: string;
  title: string;
  body: string;
  checks: string[];
  href?: string;
  span: "wide" | "tall" | "base";
}

export const LABS: Lab[] = [
  { id: "analytics", title: "Strategy Analytics", span: "wide", href: "/lab/analytics",
    body: "Every headline number is recalculated from your raw rows and compared with what was claimed.",
    checks: ["Reported metrics verification", "Sharpe confidence interval", "Probabilistic Sharpe ratio", "Minimum track record length"] },
  { id: "risk", title: "Risk Laboratory", span: "tall", href: "/lab/risk",
    body: "Drawdown depth and duration, tail shape and what happens to the edge as costs rise.",
    checks: ["Tail risk and return distribution", "Transaction-cost survival", "Profit concentration", "Delisting stress"] },
  { id: "robustness", title: "Robustness Laboratory", span: "base", href: "/lab/robustness",
    body: "Is the result a stable plateau or one lucky parameter?",
    checks: ["Probability of backtest overfitting", "Deflated Sharpe ratio", "Walk-forward selection", "Block bootstrap"] },
  { id: "bias", title: "Bias Diagnostics", span: "base", href: "/lab/bias",
    body: "The biases that make backtests look better than trading.",
    checks: ["Look-ahead", "Survivorship", "Point-in-time membership", "Regime dependence"] },
  { id: "data", title: "Data & Reproducibility", span: "base",
    body: "Each audit records a SHA-256 of the file, a hash of the configuration, the engine version and every seed.",
    checks: ["Row-level validation", "Invalid rows counted, never dropped", "Seeds in the report"] },
  { id: "ml", title: "ML signals", span: "base",
    body: "Skill that survives overlapping labels and purged cross-validation, or leakage that does not.",
    checks: ["Label overlap", "Purged CV sensitivity", "Train vs test decay", "Score rank IC"] },
];

export const PIPELINE = [
  { title: "Upload", body: "Trades, price bars, returns or model predictions, as CSV (comma, semicolon or tab separated) or a platform export. Columns are mapped for you to confirm." },
  { title: "Validate", body: "Every row is checked for dates, duplicates, impossible prices and gaps. Problems are counted and shown, never silently dropped." },
  { title: "Recalculate", body: "Returns, Sharpe, drawdown and P&L are rebuilt from the raw data. Fills happen on the next bar, so a signal never sees its own close." },
  { title: "Stress-test", body: "Costs are raised, history resampled, parameters perturbed and selection bias measured with the trial count you report." },
  { title: "Verdict & PDF", body: "An outcome label from published rules, every finding with its evidence and limits, and a 16-section PDF you can share." },
];

export const FAQ: { q: string; a: string }[] = [
  { q: "Where is my data processed?", a: "On the Backtest Autopsy server, not in your browser. Uploaded files are never sent to third-party or AI services. You can delete a dataset, or everything you have uploaded, at any time from Settings." },
  { q: "How long are files kept?", a: "Raw files and results are deleted automatically after the retention periods the server reports, shown in the launcher at the top of this page. Shared report links leave out your file name, column mapping and raw validation messages." },
  { q: "Are the sample results real?", a: "They are real engine output on synthetic data. Each sample is generated to show one weakness, or none, and every page that shows one labels it synthetic. None of it represents real market or investment performance." },
  { q: "What does the integrity score mean?", a: "It summarises the quality of the evidence you supplied: whether the numbers reproduce, survive costs and hold up out of sample. It is not a probability of future profit." },
  { q: "What if a check cannot run on my data?", a: "It is reported as Unable to assess, with the reason. Missing evidence lowers coverage; it is never counted as a pass. The strongest clean label is \u201cNo issue detected within tested scope\u201d." },
  { q: "Is this investment advice?", a: "No. Backtest Autopsy does not execute trades or make buy or sell recommendations. It is an analytical and educational research tool." },
];

export type SnippetLang = "curl" | "python" | "javascript";

export const SNIPPET_LABEL: Record<SnippetLang, string> = { curl: "cURL", python: "Python", javascript: "JavaScript" };

/** Runs a synthetic sample audit over the public REST API and downloads its PDF. Each snippet is
 * exercised against a local server by tests/e2e/api_snippets.sh. `__ORIGIN__` is replaced with the page origin. */
export const SNIPPETS: Record<SnippetLang, string> = {
  curl: `BASE=__ORIGIN__
# The API scopes your audits to a cookie, so keep one jar for every call.
ID=$(curl -s -c jar -b jar -X POST $BASE/api/v1/samples/robust-trend/run | jq -r .id)

while S=$(curl -s -b jar $BASE/api/v1/analyses/$ID | jq -r .status); [ "$S" != completed ] && [ "$S" != failed ]; do sleep 3; done

curl -s -b jar $BASE/api/v1/analyses/$ID | jq '{status, outcome_label, composite_score, synthetic}'
curl -s -b jar -o report.pdf $BASE/api/v1/analyses/$ID/report.pdf`,
  python: `import time, requests

BASE = "__ORIGIN__"
s = requests.Session()  # keeps the owner cookie that scopes your audits

audit = s.post(f"{BASE}/api/v1/samples/robust-trend/run").json()
while (a := s.get(f"{BASE}/api/v1/analyses/{audit['id']}").json())["status"] not in ("completed", "failed"):
    time.sleep(3)

print(a["status"], a["outcome_label"], a["composite_score"], "synthetic" if a["synthetic"] else "")
open("report.pdf", "wb").write(s.get(f"{BASE}/api/v1/analyses/{audit['id']}/report.pdf").content)`,
  javascript: `const BASE = "__ORIGIN__";
// Node 18+. The API scopes audits to the ba_owner cookie, so send it back on every call.
let cookie = "";
const call = async (path, init = {}) => {
  const res = await fetch(BASE + path, { ...init, headers: { cookie } });
  cookie = res.headers.get("set-cookie")?.split(";")[0] ?? cookie;
  return res.json();
};

const { id } = await call("/api/v1/samples/robust-trend/run", { method: "POST" });
let a;
do {
  await new Promise((r) => setTimeout(r, 3000));
  a = await call(\`/api/v1/analyses/\${id}\`);
} while (a.status !== "completed" && a.status !== "failed");

console.log(a.status, a.outcome_label, a.composite_score, a.synthetic ? "synthetic" : "");`,
};
