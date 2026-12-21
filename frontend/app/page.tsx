import Link from "next/link";
import { Logo, ThemeToggle } from "@/components/AppShell";
import { RunSampleButton, SampleGrid } from "@/components/SampleRunner";

const QUESTIONS = [
  ["Are the reported metrics correct?", "Every Sharpe, CAGR and drawdown is recalculated from your raw data and compared with what was claimed."],
  ["Can the result be reproduced?", "Each audit records a SHA-256 of the dataset, a hash of the configuration, the engine version and all random seeds."],
  ["Does it survive real trading costs?", "Performance is re-priced under rising commission and slippage to find the cost at which the edge disappears."],
  ["Is it overfitted?", "Parameter sensitivity, walk-forward selection, Probability of Backtest Overfitting (CSCV) and the Deflated Sharpe Ratio."],
  ["Is the sample large enough?", "Probabilistic Sharpe Ratio, minimum track record length and block-bootstrap confidence intervals."],
  ["Does it depend on one regime?", "Calendar subperiods, volatility and trend regimes, and how much of the profit came from a few months."],
];

const NOT = [
  "We do not execute trades or give buy/sell recommendations.",
  "Integrity labels describe evidence quality, never the probability of future profit.",
  "When a test cannot be run from your data, we say “Unable to assess” and explain why.",
  "Uploaded files are processed on our server, never sent to third-party or AI services, and can be deleted at any time.",
];

export default function Landing() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-line bg-bg/90 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-5">
          <Logo />
          <nav className="flex items-center gap-4 text-[13px]" aria-label="Site">
            <Link href="/docs" className="hidden text-muted hover:text-ink sm:inline">Methodology</Link>
            <Link href="/overview" className="text-muted hover:text-ink">Dashboard</Link>
            <ThemeToggle />
          </nav>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-5 pb-14 pt-16">
          <p className="text-[11px] font-semibold uppercase tracking-[0.25em] text-accent">Independent strategy auditing</p>
          <h1 className="mt-4 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">Your Backtest Looks Profitable. But Is It Trustworthy?</h1>
          <p className="mt-5 max-w-2xl text-lg text-muted">Independent quantitative validation, risk diagnostics, and robustness testing for algorithmic trading strategies.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/autopsy/new" className="rounded bg-accent px-5 py-2.5 text-sm font-semibold text-accent-ink hover:brightness-110">Run Your First Autopsy</Link>
            <RunSampleButton id="overfit-random-walk">Explore Sample Report</RunSampleButton>
          </div>
          <p className="mt-3 text-xs text-muted">The sample report runs a live audit on a labelled synthetic dataset. No sign-up needed.</p>

          <div className="mt-12 grid gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-3">
            {[
              ["Workflow A", "Trade history audit", "Upload a trade log with flexible column mapping. P&L is reconciled, costs stress-tested, trade order resampled."],
              ["Workflow B", "OHLCV strategy analysis", "Upload price bars and pick one of eight built-in strategies. We simulate it with next-bar fills, then run a parameter grid, walk-forward and PBO."],
              ["Workflow C", "Research audit", "Upload a return series (and benchmark). Results are clearly separated into what was recalculated and what can only be assessed."],
            ].map(([k, t, d]) => (
              <div key={k} className="bg-panel p-5">
                <div className="text-[10px] font-semibold uppercase tracking-widest text-muted">{k}</div>
                <div className="mt-1 font-semibold">{t}</div>
                <p className="mt-2 text-[13px] text-muted">{d}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="border-y border-line bg-panel/60">
          <div className="mx-auto max-w-6xl px-5 py-14">
            <h2 className="text-2xl font-semibold tracking-tight">The questions every backtest should answer</h2>
            <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {QUESTIONS.map(([q, a]) => (
                <div key={q}>
                  <div className="font-semibold">{q}</div>
                  <p className="mt-1 text-[13px] text-muted">{a}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-5 py-14">
          <h2 className="text-2xl font-semibold tracking-tight">Interactive demonstration</h2>
          <p className="mt-2 max-w-3xl text-[13px] text-muted">
            Synthetic strategies and one synthetic ML signal, each built to exhibit a different weakness, or none. Run any of them to see a complete audit with every finding, chart and PDF report. All of them are generated data and do not represent real market or investment performance.
          </p>
          <div className="mt-6"><SampleGrid /></div>
        </section>

        <section className="border-t border-line bg-panel/60">
          <div className="mx-auto grid max-w-6xl gap-8 px-5 py-14 lg:grid-cols-2">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">Evidence, not opinions</h2>
              <p className="mt-3 text-[13px] text-muted">
                Each finding carries a technical explanation, a plain-English interpretation, the numbers behind it, why it matters financially and the limits of the test. Findings are classified as Critical, High, Moderate or Low concern, No issue detected within tested scope, or Unable to assess.
              </p>
              <p className="mt-3 text-[13px] text-muted">
                The overall label (Strong, Conditional or Weak Evidence, High Integrity Concerns, or Insufficient Evidence) follows published rules. Missing evidence lowers coverage; it is never counted as a pass or a fail.
              </p>
            </div>
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">What we will not do</h2>
              <ul className="mt-3 space-y-2 text-[13px] text-muted">{NOT.map((x) => <li key={x}>— {x}</li>)}</ul>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto max-w-6xl px-5 py-6 text-[11px] text-muted">
          Backtest Autopsy is an analytical and educational research tool. Historical and simulated results do not guarantee future performance. Nothing on this site is investment advice.
        </div>
      </footer>
    </div>
  );
}
