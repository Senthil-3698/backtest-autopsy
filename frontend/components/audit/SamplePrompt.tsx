"use client";

import { Upload } from "lucide-react";
import { Button } from "@/components/ui";
import { useSiteFacts } from "@/lib/useSiteFacts";

// Menu names as the platforms label them; the file formats are the ones the importers read.
const EXPORTS = [
  ["MetaTrader 5", "In the Strategy Tester, open the Backtest tab, right-click, choose Report, then HTML."],
  ["TradingView", "Open the Strategy Report, go to List of Trades and click Download."],
  ["QuantConnect", "On the backtest results page, open the Trades tab and click Download Trades."],
  ["Anything else", "A CSV of your trades with a header row. You confirm which column is which."],
];

/** Shown above a sample report: the way from the demonstration to the visitor's own file. */
export function SamplePrompt() {
  const { meta } = useSiteFacts();
  // Nothing to offer until the server says uploads are on.
  if (!meta || meta.demo_mode) return null;
  const days = meta.retention_days;
  return (
    <section aria-labelledby="sample-prompt" className="mb-6 rounded-[var(--radius-card)] border border-accent/40 bg-accent-soft px-4 py-4 sm:px-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
        <div>
          <h2 id="sample-prompt" className="text-[15px] font-semibold text-ink">This is a sample. Now check your own trades.</h2>
          <p className="mt-1 text-[13px] leading-relaxed text-muted">
            Upload a trade history and get a report on it, with no sign-up. Your file is processed on our server, is never shared with third parties or AI services, and the raw file is deleted after {days} {days === 1 ? "day" : "days"}.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <Button icon={Upload} href="/autopsy/new?kind=trades">Upload your trades</Button>
          <Button variant="ghost" href="/autopsy/new">Other file types</Button>
        </div>
      </div>
      <details className="mt-3 text-[13px]">
        <summary className="cursor-pointer font-medium text-ink">How to export your trades</summary>
        <dl className="mt-2 space-y-1.5">
          {EXPORTS.map(([platform, steps]) => (
            <div key={platform} className="sm:flex sm:gap-3">
              <dt className="shrink-0 font-medium text-ink sm:w-32">{platform}</dt>
              <dd className="leading-relaxed text-muted">{steps}</dd>
            </div>
          ))}
        </dl>
      </details>
    </section>
  );
}
