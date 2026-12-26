"use client";

import { ArrowRight, FlaskConical } from "lucide-react";
import { num, pct } from "@/lib/format";
import { useGallery } from "@/lib/useGallery";
import { OutcomeBadge, SeverityBadge, Skeleton } from "../ui";

/** What a backtest reports next to what the audit of the same file reports (high-turnover sample). */
export function ClaimVsAudit() {
  const s = useGallery()["high-turnover"];
  if (!s?.stats) return <Skeleton className="h-[330px]" />;
  return (
    <figure>
      <div className="grid overflow-hidden rounded-[var(--radius-card)] border border-line md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div className="bg-bg2 p-6 sm:p-7">
          <h3 className="text-[14px] font-medium text-muted">What the backtest reports</h3>
          <dl className="mt-5 space-y-5">
            {[["Total return", pct(s.stats.total_return, 1)], ["Sharpe ratio", num(s.stats.sharpe)], ["Max drawdown", pct(s.stats.max_drawdown, 1)]].map(([k, v]) => <div key={k}><dt className="text-[13px] text-muted">{k}</dt><dd className="fig text-[32px] font-medium leading-tight tracking-[-0.03em] text-ink">{v}</dd></div>)}
          </dl>
        </div>
        <div className="relative border-t border-line bg-panel p-6 sm:p-7 md:border-l md:border-t-0">
          <span className="absolute -left-4 top-1/2 hidden size-8 -translate-y-1/2 items-center justify-center rounded border border-line-strong bg-panel text-accent md:flex" aria-hidden><ArrowRight className="size-4" strokeWidth={2} /></span>
          <h3 className="text-[14px] font-medium text-muted">What the audit of the same trades adds</h3>
          <div className="mt-5"><OutcomeBadge label={s.outcome_label} large /></div>
          <ul className="mt-5 divide-y divide-line border-y border-line">{s.findings.map((f) => <li key={f.title} className="flex items-center justify-between gap-4 py-3 text-[14.5px] text-ink">{f.title}<SeverityBadge s={f.severity} /></li>)}</ul>
          <p className="mt-4 text-[13px] leading-relaxed text-muted">{s.description}</p>
        </div>
      </div>
      <figcaption className="mt-3 flex items-center gap-2 text-[12.5px] text-muted"><FlaskConical className="size-3.5 text-moderate" strokeWidth={2} aria-hidden />The high-turnover sample. Synthetic trades, real engine output.</figcaption>
    </figure>
  );
}
