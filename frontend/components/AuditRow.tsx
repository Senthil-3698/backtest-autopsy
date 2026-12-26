"use client";

import { LoaderCircle } from "lucide-react";
import type { AnalysisSummary } from "@/lib/api";
import { pct } from "@/lib/format";
import { isActive } from "@/lib/useAudits";

/** Status text for one audit, including the live stage while it runs. */
export function StatusCell({ a }: { a: AnalysisSummary }) {
  if (a.status === "failed") return <span className="inline-flex items-center gap-2 text-critical" title={a.error ?? ""}><span className="size-1.5 rounded-full bg-critical" aria-hidden />Failed</span>;
  if (isActive(a)) {
    return (
      <span className="block min-w-36 text-ink">
        <span className="inline-flex items-center gap-1.5"><LoaderCircle className="size-3.5 animate-spin text-accent" strokeWidth={2} aria-hidden /><span className="max-w-44 truncate">{a.stage}</span></span>
        <span className="mt-1 block h-1 rounded-sm bg-panel2" aria-hidden><span className="block h-1 rounded-sm bg-accent transition-all duration-500" style={{ width: `${Math.max(3, a.progress * 100)}%` }} /></span>
      </span>
    );
  }
  return <span className="inline-flex items-center gap-2 text-muted"><span className="size-1.5 rounded-full bg-ok" aria-hidden />Completed</span>;
}

/** A small bar next to a 0-100 score or a 0-1 share. */
export function MeterCell({ value, max = 100, text }: { value: number | null; max?: number; text?: string }) {
  if (value == null) return <span className="text-subtle">—</span>;
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className="hidden h-1 w-12 rounded-sm bg-panel2 xl:block" aria-hidden><span className="block h-1 rounded-sm bg-muted" style={{ width: `${(value / max) * 100}%` }} /></span>
      <span className="fig min-w-[2.5ch] text-right text-ink">{text ?? value}</span>
    </span>
  );
}
export const coverageText = (c: number | null) => pct(c, 0);
