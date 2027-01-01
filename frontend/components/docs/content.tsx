import Link from "next/link";
import type { ReactNode } from "react";
import type { SeverityKey } from "@/lib/api";
import { FORMATS } from "@/lib/landing";
import { DeveloperStrip } from "../landing/DeveloperStrip";
import { OutcomeBadge, SeverityBadge, Table } from "../ui";
import { Formula } from "./Formula";

export interface DocSection { id: string; title: string; body: ReactNode }
export interface DocGroup { title: string; sections: DocSection[] }

const P = ({ children }: { children: ReactNode }) => <p className="max-w-[72ch] text-[15px] leading-[1.7] text-muted">{children}</p>;
const UL = ({ items }: { items: ReactNode[] }) => <ul className="max-w-[72ch] list-disc space-y-2 pl-5 text-[15px] leading-[1.65] text-muted marker:text-subtle">{items.map((x, i) => <li key={i}>{x}</li>)}</ul>;
const H = ({ children }: { children: ReactNode }) => <h3 className="pt-3 text-[16px] font-semibold text-ink">{children}</h3>;

interface Metric { name: string; tex: string; where: ReactNode }
function Metrics({ items }: { items: Metric[] }) {
  return (
    <div className="space-y-8">
      {items.map((m) => (
        <div key={m.name} data-doc-item className="grid gap-3">
          <h3 className="text-[16px] font-semibold text-ink">{m.name}</h3>
          <Formula tex={m.tex} block />
          <P>{m.where}</P>
        </div>
      ))}
    </div>
  );
}
const F = ({ t }: { t: string }) => <Formula tex={t} />;

const PERFORMANCE: Metric[] = [
  { name: "Total return", tex: "\\prod_{t} (1 + r_t) - 1", where: <>Compounded over simple period returns <F t="r_t" />.</> },
  { name: "CAGR", tex: "(\\frac{V_T}{V_0})^{1/Y} - 1", where: <>Compound annual growth rate, with <F t="Y" /> the elapsed calendar years between the first value <F t="V_0" /> and the last <F t="V_T" />.</> },
  { name: "Volatility", tex: "s(r) \\cdot \\sqrt{P}", where: <>Sample standard deviation (ddof = 1) scaled by <F t="P" />, the periods per year inferred from the timestamps.</> },
  { name: "Sharpe ratio", tex: "\\frac{\\text{mean}(r_t - r_f)}{s(r_t - r_f)} \\cdot \\sqrt{P} \\quad r_f = (1 + R_f)^{1/P} - 1", where: <>The annual risk-free rate <F t="R_f" /> is converted to a per-period rate <F t="r_f" /> before it is subtracted.</> },
  { name: "Sortino ratio", tex: "\\frac{\\text{mean}(r_t - \\tau)}{DD} \\cdot \\sqrt{P} \\quad DD = \\sqrt{\\text{mean}(\\min(r_t - \\tau, 0)^2)}", where: <>Downside deviation <F t="DD" /> is taken over all observations, not only the losing ones. <F t="\tau" /> is the target return per period.</> },
  { name: "Profit factor", tex: "\\frac{\\text{gross profit}}{|\\text{gross loss}|}", where: "Undefined (not infinite) when there are no losing trades." },
];
const RISK: Metric[] = [
  { name: "Max drawdown", tex: "\\min_t (\\frac{V_t}{\\max_{s \\le t} V_s} - 1)", where: "The deepest fall from a running peak. The initial capital counts as a peak." },
  { name: "Calmar ratio", tex: "\\frac{\\text{CAGR}}{|\\text{max drawdown}|}", where: "Annual growth earned per unit of the worst drawdown." },
  { name: "Value at Risk and Expected Shortfall", tex: "\\text{VaR} = -Q_{1-\\alpha}(r) \\quad \\text{ES} = -\\text{mean}(r \\mid r \\le Q_{1-\\alpha})", where: "Historical estimates, reported as positive one-period losses. Gaussian and Cornish–Fisher versions are also shown and are model-based." },
  { name: "Break-even cost", tex: "c^* = \\min \\{c \\ge 0 : \\text{net profit}(c) \\le 0\\}", where: "The smallest additional cost per side, in basis points of notional, at which net profit reaches zero. It is found by bisection." },
];
const INFERENCE: Metric[] = [
  { name: "Probabilistic Sharpe Ratio (PSR)", tex: "\\Phi(\\frac{(\\hat{SR} - SR^*) \\sqrt{n - 1}}{\\sqrt{1 - \\gamma_3 \\hat{SR} + \\frac{\\gamma_4 - 1}{4} \\hat{SR}^2}})", where: <>Uses the per-period Sharpe, sample skew <F t="\gamma_3" /> and raw kurtosis <F t="\gamma_4" /> (Bailey and López de Prado, 2012).</> },
  { name: "Deflated Sharpe Ratio (DSR)", tex: "SR_0 = \\sqrt{V[SR_k]} \\cdot ((1 - \\gamma) \\Phi^{-1}(1 - \\frac{1}{N}) + \\gamma \\Phi^{-1}(1 - \\frac{1}{N e}))", where: <>The PSR evaluated at <F t="SR^* = SR_0" />, where <F t="\gamma" /> is the Euler–Mascheroni constant. It requires the number of trials <F t="N" /> and the variance of their Sharpe ratios. Neither is ever imputed.</> },
  { name: "Probability of Backtest Overfitting (PBO)", tex: "\\text{PBO} = \\text{share of splits with } \\lambda \\le 0 \\quad \\lambda = \\ln(\\frac{\\omega}{1 - \\omega})", where: <>Combinatorially symmetric cross-validation over <F t="S" /> blocks of a <F t="T \times N" /> trial-return matrix. <F t="\omega" /> is the out-of-sample relative rank of the variant that was best in sample, so PBO is the share of splits where it lands at or below the median (Bailey, Borwein, López de Prado and Zhu).</> },
  { name: "Bootstrap confidence interval", tex: "[Q_{\\alpha / 2}(\\hat{\\theta}_b), Q_{1 - \\alpha / 2}(\\hat{\\theta}_b)]", where: "Percentile interval from the stationary bootstrap (Politis and Romano) with automatic mean block length (Politis and White, with the Patton–Politis–White correction)." },
];

const SEV: [SeverityKey, string, string][] = [
  ["critical", "0", "A defect that undermines the result on its own."],
  ["high", "25", "A concern serious enough that the result should not be relied on until it is resolved."],
  ["moderate", "55", "A weakness that limits how far the result can be trusted."],
  ["low", "80", "A minor issue worth knowing about."],
  ["none_detected", "100", "The check ran and found nothing within its tested scope. This is the strongest clean label a check may give."],
  ["unable_to_assess", "none", "The data does not allow the check. It adds no points and lowers coverage instead."],
];

const api = (rows: [string, string, string][]) => <Table label="Endpoints" head={["Method", "Path", "Purpose"]} rows={rows.map(([m, p, d]) => [<span key="m" className="code text-[12px] font-semibold text-accent">{m}</span>, <code key="p">{p}</code>, <span key="d" className="inline-block min-w-[18rem] whitespace-normal text-muted">{d}</span>])} />;

export const DOCS: DocGroup[] = [
  {
    title: "Getting started",
    sections: [
      { id: "introduction", title: "What an autopsy does", body: (
        <>
          <P>Backtest Autopsy evaluates how far a backtest&apos;s performance claims can be trusted. It recalculates the figures from the rows you supply, stress-tests them, looks for common biases and explains each finding in an integrity report.</P>
          <P>Two kinds of statement are kept apart throughout: results <strong className="font-medium text-ink">recalculated</strong> from raw data, and results that can only be <strong className="font-medium text-ink">assessed</strong> from summaries you typed in. When your data cannot support a test, the report says “Unable to assess” and gives the reason.</P>
          <P>The full methodology lives in TECHNICAL_METHODOLOGY.md in the <a href="https://github.com/Senthil-3698/backtest-autopsy" target="_blank" rel="noopener noreferrer" className="text-accent underline underline-offset-2">repository</a>.</P>
        </>
      ) },
      { id: "files", title: "Accepted files", body: (
        <>
          <UL items={["CSV, TSV or TXT with a header row; comma, semicolon, tab or pipe delimiters; UTF-8 or Windows-1252.", "Dates in ISO or common formats; numbers may include thousands separators, currency symbols or accounting negatives like (125.00).", "Returns may be decimals (0.012) or percentages (1.2%); percentage detection is reported as an assumption.", "Default limits: 50 MB and 2,000,000 rows per file (configurable by the operator). The upload page shows this server's limits."]} />
          <H>Platform exports</H>
          <Table label="Platform exports" head={["Export", "What is read"]} rows={["tradingview", "quantconnect", "metatrader5"].map((k) => [FORMATS[k].label, FORMATS[k].help])} />
          <P>Open trades and non-trade rows are counted and listed, never dropped silently.</P>
        </>
      ) },
    ],
  },
  {
    title: "Workflows",
    sections: [
      { id: "trades", title: "Trade history audit", body: <><P>Upload trades with entry and exit times, prices, quantity, side, P&L and costs. Columns are mapped automatically and can be edited. Trade exports from TradingView (List of trades), QuantConnect (Download Trades) and MetaTrader 5 (Strategy Tester report) are recognised and converted automatically.</P><P>Equity is built from realised P&L on exit dates, which understates drawdowns inside a trade; the report says so.</P><P>Because closed trades can hide large open losses, three further checks run on every trade audit. Open positions are valued at each later fill price, and TradingView and QuantConnect adverse excursion and the MetaTrader 5 HTML report's equity drawdown are read when present, so the report states a drawdown including open trades (at least that deep). Trades added while others were losing (averaging down, grid) and position sizes raised after losses (martingale) are named. The open-loss view is a lower bound: the price between two fills is not known.</P><P>If you say when you last changed the strategy, results after that date are compared with results up to it (trade, return-series and OHLCV audits). Trades are split by when they were opened. The date is taken on your word, so this never counts as a proven out-of-sample test.</P><P>Live Check: attach the trade history of a real or demo account to a trade audit. Run your backtest again over the dates the account has traded first. Trades opened within an hour of each other in the same symbol and direction are matched, and the profit gap is split into missed trades, extra trades, prices, sizes and costs. It shows whether the account follows the backtest, not whether the strategy still works.</P></> },
      { id: "ohlcv", title: "OHLCV strategy analysis", body: <><P>Upload one instrument&apos;s bars, or up to 50 symbols in one long file (date, symbol, OHLC) for an equal-capital portfolio of independent sleeves, and choose a built-in strategy. Signals are computed at bar close t and filled at the open of bar t+1 with the commission and slippage you configure.</P><P>Portfolio audits add per-symbol contributions and survivorship evidence from where each symbol&apos;s history ends. A parameter grid unlocks parameter stability, walk-forward, PBO and DSR.</P></> },
      { id: "ranking", title: "Cross-sectional ranking strategies", body: (
        <>
          <P>With a symbol column (up to 500 symbols) you can audit a rebalanced ranking portfolio: momentum (return from lookback to skip bars ago), low volatility or short-term reversal. On the last bar of each rebalance month the eligible symbols are ranked by score at the close and the top N are bought at the next bar&apos;s open. With shorting, the bottom N are sold short.</P>
          <UL items={["Weights are equal, by inverse volatility (1 / standard deviation of each stock's daily log returns over a lookback ending at the decision close), or linear by rank. Cash is shared and weights drift between rebalances.", "The audit reports turnover and cost per rebalance, whether the score actually ranks the returns that followed (rank IC), how many stocks the ranking chose from, and per-symbol contributions.", "A held stock whose data ends is converted to cash at its last close, adjusted by a delisting return when your file has one.", "With a membership file only index members can be selected on each date, and the report shows how much better the same rules would look if they could pick any stock in the file."]} />
        </>
      ) },
      { id: "returns", title: "Return series audit", body: <P>Upload periodic returns, and optionally a benchmark column or file. Cost and look-ahead tests cannot run without trades or signal logic, and are marked “Unable to assess”.</P> },
      { id: "signals", title: "ML signal audit", body: (
        <>
          <P>Upload one row per date with the realised label (for example a 10-day forward return), and optionally the model&apos;s prediction, each label&apos;s end date, a train/test marker and the feature values. Your model is never retrained or seen.</P>
          <UL items={["Rank IC is measured on held-out rows with a sample size corrected for overlapping labels, and train and test skill are compared.", "The features are probed for leakage: a transparent k-nearest-neighbour baseline is cross-validated with shuffled, contiguous and purged + embargoed folds, and each feature's correlation with its own row's label is screened.", "A symbol column makes it a cross-sectional panel (up to 5,000 symbols): skill becomes the mean per-date rank IC across symbols with Newey-West inference and a quintile spread, and cross-validation folds are whole blocks of dates."]} />
        </>
      ) },
      { id: "membership", title: "Index membership history", body: <P>For multi-symbol OHLCV audits and ML panels you can attach a point-in-time membership file (symbol, date added, date removed). A symbol counts as a member from its added date up to, but not including, its removed date. The audit compares how well your data covers members that later left the index with members that stayed, and counts trades or rows that use a stock on dates when it was not a member.</P> },
    ],
  },
  {
    title: "Reading a report",
    sections: [
      { id: "severity", title: "Severity classification", body: <><P>Each check returns one of six results. The points feed the dimension scores.</P><Table label="Severity levels" head={["Result", "Points", "Meaning"]} align={["l", "r", "l"]} rows={SEV.map(([s, pts, m]) => [<SeverityBadge key="s" s={s} short={false} />, pts, <span key="m" className="inline-block min-w-[16rem] whitespace-normal text-muted">{m}</span>])} /></> },
      { id: "outcomes", title: "Scores and outcome labels", body: (
        <>
          <P>A dimension score is the mean points of its assessed checks. The composite is the coverage-weighted mean of the dimension scores. Both are rounded to the nearest 5 to avoid false precision. The first rule that applies decides the label:</P>
          <ol className="max-w-[72ch] divide-y divide-line border-y border-line text-[14.5px] text-muted">
            {([["Any critical finding", "High Integrity Concerns"], ["Two or more high findings", "High Integrity Concerns"], ["Coverage below 50%", "Insufficient Evidence"], ["Composite of 80 or more, no high findings and a passed out-of-sample test", "Strong Evidence"], ["Composite of 65 or more", "Conditional Evidence"], ["Otherwise", "Weak Evidence"]] as const).map(([rule, label], i) => <li key={rule} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5"><span className="fig w-4 text-subtle">{i + 1}</span><span className="min-w-0 flex-1 basis-48">{rule}</span><OutcomeBadge label={label} /></li>)}
          </ol>
          <P>The composite is capped at 50 or 30 when a hidden-risk check is high or critical, and at 50 when there are fewer than 30 return observations. Separately from the score, a report says “Insufficient evidence to qualify this backtest” when there are fewer than 30 return observations or coverage is below 50%. Annualised figures are marked unstable when the record is shorter than a year, has fewer than 30 return observations or, for trade histories, fewer than 30 closed trades.</P>
          <P>Labels describe the quality of the supplied evidence. They are not a probability of future profit.</P>
        </>
      ) },
    ],
  },
  {
    title: "Metric definitions",
    sections: [
      { id: "performance", title: "Performance metrics", body: <Metrics items={PERFORMANCE} /> },
      { id: "risk", title: "Risk and cost metrics", body: <Metrics items={RISK} /> },
      { id: "inference", title: "Overfitting and inference", body: <Metrics items={INFERENCE} /> },
    ],
  },
  { title: "Methodology", sections: [{ id: "calibration", title: "How severity thresholds are set", body: null }] },
  {
    title: "API",
    sections: [
      { id: "api-start", title: "First request", body: <><P>Everything the interface does goes through a public REST API on this origin. There is no account or API key. The API sets a <code>ba_owner</code> cookie on first use and scopes your data to it, so keep the cookie between calls. Another owner&apos;s ids return 404.</P><DeveloperStrip /></> },
      { id: "api-endpoints", title: "Endpoints", body: (
        <>
          <H>Datasets</H>
          {api([["POST", "/api/v1/datasets", "Multipart upload: file, optional kind. Returns the dataset and a preview with the suggested mapping"], ["GET", "/api/v1/datasets", "List your files"], ["POST", "/api/v1/datasets/{id}/validate", "Data-quality report for a mapping"], ["POST", "/api/v1/trial-grids", "Upload the returns of every variant you tried"], ["POST", "/api/v1/membership-files", "Upload an index membership history"], ["DELETE", "/api/v1/datasets/{id}", "Delete a file with its audits and share links"]])}
          <H>Audits</H>
          {api([["POST", "/api/v1/analyses", "Queue an audit; answers 202 with status queued"], ["GET", "/api/v1/analyses", "Summaries, newest first (max 200)"], ["GET", "/api/v1/analyses/{id}", "Status and stage, then the full result"], ["GET", "/api/v1/analyses/{id}/report.pdf", "The 16-section PDF report"], ["POST", "/api/v1/analyses/{id}/share", "Create a read-only link; the token is shown once"], ["DELETE", "/api/v1/analyses/{id}/share", "Revoke every link of an audit"], ["DELETE", "/api/v1/analyses/{id}", "Delete an audit"], ["GET", "/api/v1/compare?ids=a,b", "Two to four completed audits side by side"]])}
          <H>Reference and samples</H>
          {api([["GET", "/api/v1/meta", "Limits, retention periods and versions"], ["GET", "/api/v1/strategies", "Built-in strategies and their parameters"], ["GET", "/api/v1/calibration", "Threshold registry with cited references"], ["POST", "/api/v1/metrics", "Summary metrics for a list of returns (stateless)"], ["GET", "/api/v1/samples", "The nine synthetic datasets"], ["POST", "/api/v1/samples/{id}/run", "Audit a synthetic sample"]])}
          <H>Access and account data</H>
          {api([["POST", "/api/v1/access-key/reveal", "Show this owner's key"], ["POST", "/api/v1/access-key/use", "Switch to another key"], ["POST", "/api/v1/access-key/rotate", "Replace the key; the old one stops working"], ["DELETE", "/api/v1/me", "Delete everything this owner has stored"]])}
        </>
      ) },
      { id: "api-limits", title: "Errors and limits", body: <><Table label="Status codes" head={["Status", "Meaning"]} rows={[["403", "Cross-site request, or uploads are off on a demo server"], ["404", "Unknown id, or it belongs to another owner"], ["409", "The audit has not completed yet"], ["410", "The raw file was deleted by the retention policy"], ["413", "File or row count over the limit"], ["415", "Unsupported file type"], ["422", "The file or the configuration could not be read; the reason is in detail"], ["429", "Too many requests, or three audits are already running"]]} /><P>POST and DELETE requests are rate limited, by default to 30 per minute per owner cookie, or per address when no cookie is sent.</P></> },
    ],
  },
  {
    title: "Policies",
    sections: [
      { id: "privacy", title: "Privacy", body: <><P>Files are uploaded to and processed on the Backtest Autopsy server. They are stored under random identifiers, visible only to the browser that uploaded them, never sent to third-party or AI services, and deleted on request or after the retention period. Share links expose results and charts only, never raw data.</P><P>The site counts page visits as anonymous daily totals: no visitor, address or device is recorded. The count uses no cookie and no outside service.</P><P>Feedback sent from a report is stored without your audit, browser or address attached, so it cannot be deleted on request later. It is removed after a year.</P><P>Manage or delete your data in <Link href="/settings" className="text-accent underline underline-offset-2">Settings</Link>.</P></> },
      { id: "responsible-use", title: "Responsible use", body: <P>This is an analytical and educational tool. It does not execute trades or give investment advice. Historical and simulated results do not guarantee future performance, and an integrity label is not a probability of future success.</P> },
    ],
  },
];
