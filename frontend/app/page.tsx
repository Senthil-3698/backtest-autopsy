import { ArrowRight, Ban, BookOpen, Brain, CandlestickChart, Coins, Dices, FileSpreadsheet, Fingerprint, Layers, LineChart, Lock, Scale, Sigma, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { Logo, ThemeToggle } from "@/components/AppShell";
import { RunSampleButton, SampleGrid } from "@/components/SampleRunner";

const QUESTIONS: [LucideIcon, string, string][] = [
  [Sigma, "Are the reported metrics correct?", "Every Sharpe, CAGR and drawdown is recalculated from your raw data and compared with what was claimed."],
  [Fingerprint, "Can the result be reproduced?", "Each audit records a SHA-256 of the dataset, a hash of the configuration, the engine version and all random seeds."],
  [Coins, "Does it survive real trading costs?", "Performance is re-priced under rising commission and slippage to find the cost at which the edge disappears."],
  [Layers, "Is it overfitted?", "Parameter sensitivity, walk-forward selection, Probability of Backtest Overfitting (CSCV) and the Deflated Sharpe Ratio."],
  [Dices, "Is the sample large enough?", "Probabilistic Sharpe Ratio, minimum track record length and block-bootstrap confidence intervals."],
  [Scale, "Is the universe honest?", "Survivorship evidence, delisting returns and point-in-time index membership, so a strategy is judged on the stocks it could really have held."],
];

const WORKFLOWS: [LucideIcon, string, string][] = [
  [FileSpreadsheet, "Trade history", "Upload a trade log with flexible column mapping. P&L is reconciled, costs stress-tested and trade order resampled."],
  [CandlestickChart, "Price bars and a strategy", "Eleven built-in strategies, from single-instrument signals to monthly top-N rankings across up to 500 stocks, simulated with next-bar fills."],
  [LineChart, "Return series", "Upload periodic returns and a benchmark. Results are separated into what was recalculated and what can only be assessed."],
  [Brain, "Machine-learning signals", "Predictions and labels, single series or cross-sectional panels: overlap-aware skill, purged cross-validation and leakage probes."],
];

const NOT = [
  "We do not execute trades or give buy or sell recommendations.",
  "Integrity labels describe evidence quality, never the probability of future profit.",
  "When a test cannot be run from your data, we say \u201cUnable to assess\u201d and explain why.",
  "Uploaded files are processed on our server, never sent to third-party or AI services, and can be deleted at any time.",
];

export default function Landing() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-line bg-bg/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <Logo />
          <nav className="flex items-center gap-1 text-[13.5px] sm:gap-2" aria-label="Site">
            <Link href="/docs" className="hidden h-9 items-center rounded-lg px-3 text-muted hover:bg-panel2 hover:text-ink sm:inline-flex">Methodology</Link>
            <Link href="/overview" className="inline-flex h-9 items-center rounded-lg px-3 text-muted hover:bg-panel2 hover:text-ink">Dashboard</Link>
            <ThemeToggle />
          </nav>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-5 pb-20 pt-16 sm:px-8 sm:pt-24 lg:pb-28">
          <p className="inline-flex items-center gap-2 rounded-full border border-line bg-panel px-3 py-1 text-[12.5px] text-muted">
            <Lock className="size-3.5 text-accent" strokeWidth={1.75} aria-hidden /> Independent strategy auditing
          </p>
          <h1 className="mt-6 max-w-3xl text-[40px] font-medium leading-[1.08] tracking-[-0.035em] text-ink sm:text-[56px]">
            Your backtest looks profitable. But is it trustworthy?
          </h1>
          <p className="mt-6 max-w-2xl text-[17px] leading-relaxed text-muted sm:text-[18px]">
            Independent quantitative validation, risk diagnostics and robustness testing for algorithmic trading strategies.
          </p>
          <div className="mt-10 flex flex-col gap-3 sm:flex-row sm:items-start">
            <Link href="/autopsy/new" className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-accent px-5 text-[14.5px] font-medium text-accent-ink transition-opacity hover:opacity-90">
              Run your first autopsy <ArrowRight className="size-4" strokeWidth={1.75} aria-hidden />
            </Link>
            <RunSampleButton id="overfit-random-walk" size="lg">Explore a sample report</RunSampleButton>
          </div>
          <p className="mt-4 text-[13px] text-subtle">The sample report runs a live audit on a labelled synthetic dataset. No sign-up needed.</p>

          <div className="mt-16 grid gap-px overflow-hidden rounded-[var(--radius-card)] border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOWS.map(([Icon, t, d]) => (
              <div key={t} className="bg-panel p-6">
                <Icon className="size-5 text-accent" strokeWidth={1.5} aria-hidden />
                <div className="mt-4 text-[15px] font-medium text-ink">{t}</div>
                <p className="mt-2 text-[13.5px] leading-relaxed text-muted">{d}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="border-y border-line bg-panel">
          <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-24">
            <h2 className="max-w-xl text-[28px] font-medium leading-tight tracking-[-0.025em] sm:text-[34px]">The questions every backtest should answer</h2>
            <div className="mt-12 grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
              {QUESTIONS.map(([Icon, q, a]) => (
                <div key={q}>
                  <span className="flex size-9 items-center justify-center rounded-lg bg-accent-soft text-accent"><Icon className="size-4.5" strokeWidth={1.75} aria-hidden /></span>
                  <div className="mt-4 text-[15px] font-medium text-ink">{q}</div>
                  <p className="mt-2 text-[13.5px] leading-relaxed text-muted">{a}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-24">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <h2 className="text-[28px] font-medium leading-tight tracking-[-0.025em] sm:text-[34px]">Interactive demonstration</h2>
              <p className="mt-3 max-w-2xl text-[14.5px] leading-relaxed text-muted">
                Synthetic strategies and signals, each built to exhibit a different weakness, or none. Run any of them to see a complete audit with every finding, chart and PDF report. All of them are generated data and do not represent real market or investment performance.
              </p>
            </div>
          </div>
          <div className="mt-10"><SampleGrid /></div>
        </section>

        <section className="border-t border-line bg-panel">
          <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 sm:px-8 lg:grid-cols-2 lg:gap-16 lg:py-24">
            <div>
              <h2 className="text-[24px] font-medium tracking-[-0.02em]">Evidence, not opinions</h2>
              <p className="mt-4 text-[14.5px] leading-relaxed text-muted">
                Each finding carries a technical explanation, a plain-English interpretation, the numbers behind it, why it matters financially and the limits of the test. Findings are classified as Critical, High, Moderate or Low concern, No issue detected within tested scope, or Unable to assess.
              </p>
              <p className="mt-4 text-[14.5px] leading-relaxed text-muted">
                The overall label (Strong, Conditional or Weak Evidence, High Integrity Concerns, or Insufficient Evidence) follows published rules. Missing evidence lowers coverage; it is never counted as a pass or a fail.
              </p>
              <Link href="/docs" className="mt-6 inline-flex items-center gap-2 text-[14px] font-medium text-accent hover:opacity-80">
                <BookOpen className="size-4" strokeWidth={1.75} aria-hidden /> Read the methodology
              </Link>
            </div>
            <div>
              <h2 className="text-[24px] font-medium tracking-[-0.02em]">What we will not do</h2>
              <ul className="mt-4 divide-y divide-line border-y border-line">
                {NOT.map((x) => (
                  <li key={x} className="flex gap-3 py-4 text-[14.5px] leading-relaxed text-muted">
                    <Ban className="mt-1 size-4 shrink-0 text-subtle" strokeWidth={1.5} aria-hidden />
                    {x}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-5 py-10 sm:flex-row sm:items-start sm:justify-between sm:px-8">
          <Logo />
          <p className="max-w-xl text-[12.5px] leading-relaxed text-subtle">
            Backtest Autopsy is an analytical and educational research tool. Historical and simulated results do not guarantee future performance. Nothing on this site is investment advice.
          </p>
        </div>
      </footer>
    </div>
  );
}
