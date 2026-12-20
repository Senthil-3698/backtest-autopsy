const plannedCapabilities = [
  "Performance and drawdown analytics",
  "Walk-forward and out-of-sample validation",
  "Transaction-cost sensitivity",
  "Monte Carlo and parameter robustness",
  "Bias and overfitting diagnostics",
  "Reproducible integrity reports",
];

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col px-6 py-16 sm:px-10">
      <header className="border-b border-slate-800 pb-10">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-300">
          Independent quantitative research
        </p>
        <h1 className="mt-5 text-4xl font-bold tracking-tight text-white sm:text-6xl">
          Backtest Autopsy
        </h1>
        <p className="mt-4 text-xl text-slate-300">
          Don&apos;t Trust the Backtest. Audit It.
        </p>
      </header>
      <section className="py-10" aria-labelledby="status-title">
        <div className="inline-flex rounded-full border border-amber-400/40 bg-amber-400/10 px-3 py-1 text-sm font-medium text-amber-200">
          Early development
        </div>
        <h2 id="status-title" className="mt-6 text-2xl font-semibold text-white">
          A foundation for more trustworthy strategy research
        </h2>
        <p className="mt-3 max-w-3xl leading-7 text-slate-300">
          The current release is a project scaffold with a small API for basic
          return-series metrics. The capabilities below are planned and are not
          available in this preview.
        </p>
        <ul className="mt-8 grid gap-3 sm:grid-cols-2">
          {plannedCapabilities.map((capability) => (
            <li
              key={capability}
              className="rounded-lg border border-slate-800 bg-slate-900/70 px-4 py-3 text-slate-300"
            >
              <span className="mr-2 text-cyan-300" aria-hidden="true">
                &mdash;
              </span>
              {capability}
            </li>
          ))}
        </ul>
      </section>
      <footer className="mt-auto border-t border-slate-800 pt-6 text-sm text-slate-400">
        Research software, not investment advice. Historical results do not
        guarantee future performance.
      </footer>
    </main>
  );
}
