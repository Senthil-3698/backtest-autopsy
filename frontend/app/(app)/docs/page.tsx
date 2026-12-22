import { PageHeader } from "@/components/PageHeader";
import { CalibrationPanel } from "@/components/CalibrationPanel";
import { Card } from "@/components/ui";

export const metadata = { title: "Documentation" };

const METRICS: [string, string][] = [
  ["Total return", "∏(1 + rₜ) − 1 over simple period returns."],
  ["CAGR", "(V_T / V_0)^(1/Y) − 1, with Y the elapsed calendar years."],
  ["Volatility", "Sample standard deviation (ddof = 1) × √P, where P is periods per year inferred from timestamps."],
  ["Sharpe ratio", "mean(rₜ − r_f) / std(rₜ − r_f) × √P. The annual risk-free rate is converted per period as (1 + R_f)^(1/P) − 1."],
  ["Sortino ratio", "mean(rₜ − τ) / DD × √P, with downside deviation DD = √(mean(min(rₜ − τ, 0)²)) over all observations."],
  ["Max drawdown", "min over t of Vₜ / max_{s≤t} V_s − 1, including the initial capital as a peak."],
  ["Calmar ratio", "CAGR / |max drawdown|."],
  ["VaR / ES", "Historical VaR = −Q_{1−α}(r); ES = −mean(r | r ≤ Q_{1−α}). Reported as positive one-period losses. Gaussian and Cornish–Fisher versions are model-based."],
  ["Profit factor", "Gross profit / |gross loss|; undefined (not infinite) when there are no losing trades."],
  ["PSR", "Φ((ŜR − SR*)√(n − 1) / √(1 − γ₃ŜR + (γ₄ − 1)/4 · ŜR²)), per-period Sharpe, sample skew γ₃ and raw kurtosis γ₄ (Bailey & López de Prado, 2012)."],
  ["DSR", "PSR evaluated at SR₀ = √V[SR_k]·((1 − γ)Φ⁻¹(1 − 1/N) + γΦ⁻¹(1 − 1/(Ne))). Requires the number of trials N and the variance of their Sharpe ratios; never imputed."],
  ["PBO", "Combinatorially symmetric cross-validation over S blocks of a T × N trial-return matrix: share of splits where the best in-sample variant ranks at or below the out-of-sample median (Bailey, Borwein, López de Prado & Zhu)."],
  ["Bootstrap CI", "Stationary bootstrap (Politis & Romano) with automatic mean block length (Politis & White, with the Patton–Politis–White correction)."],
  ["Break-even cost", "Smallest additional per-side cost (bps of notional) at which net profit reaches zero, by bisection."],
];

export default function Docs() {
  return (
    <>
      <PageHeader title="Documentation" subtitle="How Backtest Autopsy computes, classifies and reports. The full methodology lives in TECHNICAL_METHODOLOGY.md in the repository." />
      <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
        <Card title="Workflows">
          <div className="space-y-4 text-[13.5px] leading-relaxed text-muted [&_b]:font-medium [&_b]:text-ink">
            <p><b>Trade history audit.</b> Upload trades (entry/exit times, prices, quantity, side, P&L, costs). Columns are auto-mapped and editable. Trade exports from TradingView (List of trades), QuantConnect (Download Trades) and MetaTrader 5 (Strategy Tester report) are recognised and converted automatically; open trades and non-trade rows are counted and listed, never dropped silently. Equity is built from realised P&L on exit dates, which understates intra-trade drawdowns; the report says so.</p>
            <p><b>OHLCV strategy analysis.</b> Upload one instrument&apos;s bars, or up to 50 symbols in one long file (date, symbol, OHLC) for an equal-capital portfolio of independent sleeves, and choose a built-in strategy. Portfolio audits add per-symbol contributions and survivorship evidence from where each symbol&apos;s history ends. Signals are computed at bar close t and filled at the open of bar t+1 with configured commission and slippage. Add a parameter grid to unlock parameter stability, walk-forward, PBO and DSR.</p>
            <p><b>Cross-sectional ranking strategies.</b> With a symbol column (up to 500 symbols) you can audit a rebalanced ranking portfolio: momentum (return from lookback to skip bars ago), low volatility or short-term reversal. On the last bar of each rebalance month the eligible symbols are ranked by score at the close and the top N are bought at the next bar&apos;s open (with shorting, the bottom N are sold short), in equal weights, weighted by inverse volatility (1 / standard deviation of each stock&apos;s daily log returns over a lookback ending at the decision close), or linearly by rank; cash is shared and weights drift between rebalances. The audit reports turnover and cost per rebalance, whether the score actually ranks the returns that followed (rank IC), how many stocks the ranking chose from, and per-symbol contributions. A held stock whose data ends is converted to cash at its last close, adjusted by a delisting return when your file has one. With a membership file only index members can be selected on each date, and the report shows how much better the same rules would look if they could pick any stock in the file.</p>
            <p><b>Return series audit.</b> Upload periodic returns (and optionally a benchmark column or file). Cost and look-ahead tests cannot run without trades or signal logic, and are marked “Unable to assess”.</p>
            <p><b>ML signal audit.</b> Upload one row per date with the realised label (for example a 10-day forward return), and optionally the model&apos;s prediction, each label&apos;s end date, a train/test marker and the feature values. The audit measures rank IC on held-out rows with a sample size corrected for overlapping labels, compares train and test skill, and probes the features for leakage: a transparent k-nearest-neighbour baseline is cross-validated with shuffled, contiguous and purged + embargoed folds, and each feature&apos;s correlation with its own row&apos;s label is screened. Add a symbol column for a cross-sectional panel (up to 5,000 symbols): skill becomes the mean per-date rank IC across symbols with Newey-West inference and a quintile spread, and cross-validation folds are whole blocks of dates. Your model is never retrained or seen.</p>
            <p><b>Index membership history.</b> For multi-symbol OHLCV audits and ML panels you can attach a point-in-time membership file (symbol, date added, date removed). A symbol counts as a member from its added date up to, but not including, its removed date. The audit compares how well your data covers members that later left the index with members that stayed, and counts trades or rows that use a stock on dates when it was not a member.</p>
          </div>
        </Card>
        <Card title="Accepted files">
          <ul className="list-disc space-y-2 pl-5 text-[13.5px] leading-relaxed text-muted marker:text-subtle">
            <li>CSV, TSV or TXT with a header row; comma, semicolon, tab or pipe delimiters; UTF-8 or Windows-1252.</li>
            <li>Dates in ISO or common formats; numbers may include thousands separators, currency symbols or accounting negatives like (125.00).</li>
            <li>Returns may be decimals (0.012) or percentages (1.2%); percentage detection is reported as an assumption.</li>
            <li>Default limits: 50 MB and 2,000,000 rows per file (configurable by the operator).</li>
          </ul>
        </Card>
        <Card title="Severity scale and outcome labels" className="lg:col-span-2">
          <div className="grid gap-6 text-[13.5px] leading-relaxed text-muted md:grid-cols-2">
            <div>
              <p className="mb-2">Each check returns one of: Critical, High, Moderate or Low concern; No issue detected within tested scope; or Unable to assess. Points: 0 / 25 / 55 / 80 / 100. Unable to assess contributes no points and reduces coverage instead.</p>
              <p>Dimension score = mean points of its assessed checks. Composite = coverage-weighted mean of dimension scores. Both are rounded to the nearest 5 to avoid false precision.</p>
            </div>
            <ol className="list-decimal space-y-2 pl-5 marker:text-subtle">
              <li>Any critical finding → High Integrity Concerns</li>
              <li>Two or more high findings → High Integrity Concerns</li>
              <li>Coverage below 50% → Insufficient Evidence</li>
              <li>Composite ≥ 80, no high findings and a passed out-of-sample test → Strong Evidence</li>
              <li>Composite ≥ 65 → Conditional Evidence</li>
              <li>Otherwise → Weak Evidence</li>
            </ol>
          </div>
        </Card>
        <Card title="Metric definitions" className="lg:col-span-2">
          <dl className="grid gap-x-10 gap-y-5 text-[13.5px] md:grid-cols-2">
            {METRICS.map(([k, v]) => (
              <div key={k}>
                <dt className="font-medium text-ink">{k}</dt>
                <dd className="num mt-1 text-[13px] leading-relaxed text-muted">{v}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <CalibrationPanel />
        <Card title="Privacy">
          <p className="text-[13.5px] leading-relaxed text-muted">Files are uploaded to and processed on the Backtest Autopsy server. They are stored under random identifiers, visible only to the browser that uploaded them, never sent to third-party or AI services, and deleted on request or after the retention period. Share links expose results and charts only, never raw data.</p>
        </Card>
        <Card title="Responsible use">
          <p className="text-[13.5px] leading-relaxed text-muted">This is an analytical and educational tool. It does not execute trades or give investment advice. Historical and simulated results do not guarantee future performance, and an integrity label is not a probability of future success.</p>
        </Card>
      </div>
    </>
  );
}
