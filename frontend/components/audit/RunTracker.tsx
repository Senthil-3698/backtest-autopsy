"use client";

import { Check, LoaderCircle } from "lucide-react";
import { useEffect, useState } from "react";
import type { AnalysisDetail } from "@/lib/api";
import { DemoBadge } from "../ui";

/** The server reports a stage name and a progress value at fixed points in the job. These groups follow
 * those points, so a step is only ticked once the server has moved past it. */
const ENGINE: Record<string, string> = { trades: "Run trade audit", ohlcv: "Simulate strategy and grid", returns: "Run return-series audit", signals: "Measure skill and probe leakage" };
const STEPS: { upto: number; label: (w: string) => string; body: string }[] = [
  { upto: 0, label: () => "Queued", body: "Waiting for a free worker" },
  { upto: 0.25, label: () => "Read files", body: "Parse the dataset and any grid or membership file" },
  { upto: 0.45, label: () => "Validate data", body: "Count and exclude rows that cannot be used" },
  { upto: 0.9, label: (w) => ENGINE[w] ?? "Run the audit", body: "Recalculate metrics, resample and test for bias" },
  { upto: 1.01, label: () => "Assemble report", body: "Score the findings and build the charts" },
];

function useElapsed(since: string) {
  const [s, setS] = useState<number | null>(null);
  useEffect(() => {
    const tick = () => setS(Math.max(0, Math.round((Date.now() - new Date(since).getTime()) / 1000)));
    tick();
    const t = setInterval(tick, 1000);
    return () => clearInterval(t);
  }, [since]);
  return s == null ? "" : s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
}

export function RunTracker({ a }: { a: AnalysisDetail }) {
  const elapsed = useElapsed(a.created_at);
  const at = a.status === "queued" ? 0 : Math.max(1, STEPS.findIndex((s) => a.progress < s.upto));
  return (
    <section aria-labelledby="run-title" className="overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel">
      <div className="ba-grid border-b border-line px-5 py-6 sm:px-7">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
          <h2 id="run-title" className="flex items-center gap-3 text-[18px] font-semibold text-ink"><span className="ba-pulse size-2 rounded-full bg-accent" aria-hidden />Analysis in progress{a.synthetic && <DemoBadge />}</h2>
          <span className="fig text-[13px] text-muted">{elapsed} elapsed</span>
        </div>
        <p role="status" className="mt-1.5 text-[13.5px] text-muted">Server stage: <span className="text-ink">{a.stage}</span></p>
        <div className="mt-5 h-1.5 overflow-hidden rounded-[2px] bg-panel2" role="progressbar" aria-label="Audit progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(a.progress * 100)}>
          <div className="h-full bg-accent transition-all duration-500" style={{ width: `${Math.max(2, a.progress * 100)}%` }} />
        </div>
      </div>
      <ol className="px-5 py-5 sm:px-7">
        {STEPS.map((s, i) => {
          const done = i < at;
          const on = i === at;
          return (
            <li key={s.body} className="relative flex gap-4 pb-5 last:pb-0" aria-current={on ? "step" : undefined}>
              {i < STEPS.length - 1 && <span className={`absolute left-[11px] top-6 h-[calc(100%-1.5rem)] w-px ${done ? "bg-accent" : "bg-line-strong"}`} aria-hidden />}
              <span className={`flex size-6 shrink-0 items-center justify-center rounded border ${done ? "border-accent text-accent" : on ? "border-accent bg-accent text-accent-ink" : "border-line-strong text-subtle"}`} aria-hidden>
                {done ? <Check className="size-3.5" strokeWidth={2.5} /> : on ? <LoaderCircle className="size-3.5 animate-spin" strokeWidth={2.5} /> : <span className="num text-[12px]">{i + 1}</span>}
              </span>
              <span className="pt-0.5"><span className={`block text-[14px] font-medium leading-tight ${done || on ? "text-ink" : "text-muted"}`}>{s.label(a.workflow)}{done && <span className="sr-only"> (done)</span>}</span><span className="mt-1 block text-[12.5px] text-muted">{s.body}</span></span>
            </li>
          );
        })}
      </ol>
      <p className="border-t border-line px-5 py-3.5 text-[12.5px] leading-relaxed text-muted sm:px-7">Your file is being processed on the server. You can leave this page; the audit keeps running and appears in My Audits. Strategy audits with a parameter grid re-simulate every variant and can take longer.</p>
    </section>
  );
}
