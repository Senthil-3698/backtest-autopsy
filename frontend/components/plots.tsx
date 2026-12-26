"use client";

import type { ReactNode } from "react";

/* Small HTML plots: horizontal bars, intervals, meters and the walk-forward schedule. They are
 * plain elements so every value is real text, and they reflow on narrow screens. */

const clamp = (x: number) => Math.max(0, Math.min(100, x));

export interface BarRow { label: ReactNode; key?: string; value: number | null | undefined; note?: ReactNode; color?: string; strong?: boolean }

/** Horizontal bars from a shared zero line. Negative values extend left when any are present. */
export function BarRows({ rows, format, max, labelWidth = "minmax(6rem, 0.55fr)" }: { rows: BarRow[]; format: (v: number) => string; max?: number; labelWidth?: string }) {
  const vals = rows.map((r) => r.value).filter((v): v is number => v != null && Number.isFinite(v));
  const hi = Math.max(0, max ?? 0, ...vals);
  const lo = Math.min(0, ...vals);
  const span = hi - lo || 1;
  const zero = (-lo / span) * 100;
  return (
    <dl className="space-y-1">
      {rows.map((r, i) => {
        const v = r.value;
        const ok = v != null && Number.isFinite(v);
        const w = ok ? (Math.abs(v) / span) * 100 : 0;
        return (
          <div key={r.key ?? (typeof r.label === "string" ? r.label : i)} className="grid items-center gap-x-4 gap-y-1 rounded px-1 py-1.5 text-[13px] transition-colors hover:bg-panel2/60 [grid-template-columns:1fr_auto] sm:[grid-template-columns:var(--bar-cols)]"
            style={{ "--bar-cols": `${labelWidth} minmax(0, 1fr) 5.5rem` } as React.CSSProperties}>
            <dt className={`leading-snug ${r.strong ? "font-medium text-ink" : "text-muted"}`}>{r.label}{r.note && <span className="block text-[12px] text-subtle">{r.note}</span>}</dt>
            <dd className="num text-right text-ink sm:order-3">{ok ? format(v) : "—"}</dd>
            <div className="relative col-span-2 h-3 sm:order-2 sm:col-span-1" aria-hidden>
              <span className="absolute inset-y-[-3px] w-px bg-line-strong" style={{ left: `${zero}%` }} />
              {ok && <span className="ba-bar absolute inset-y-0 min-w-[2px] rounded-[2px]" style={{ left: `${v >= 0 ? zero : zero - w}%`, width: `${w}%`, transformOrigin: v >= 0 ? "left" : "right", background: r.color ?? (v >= 0 ? "var(--chart-bar)" : "var(--chart-neg)") }} />}
            </div>
          </div>
        );
      })}
    </dl>
  );
}

export interface Mark { v: number; label: string; tone?: "accent" | "muted" | "neg" }

/** One or two nested ranges on a number line, with labelled marks. */
export function IntervalPlot({ outer, inner, marks, refs = [], format, label }: { outer: [number, number]; inner?: [number, number]; marks: Mark[]; refs?: { v: number; label: string }[]; format: (v: number) => string; label: string }) {
  const all = [...outer, ...(inner ?? []), ...marks.map((m) => m.v), ...refs.map((r) => r.v)];
  const lo0 = Math.min(...all);
  const hi0 = Math.max(...all);
  const pad = (hi0 - lo0 || 1) * 0.08;
  const x = (v: number) => clamp(((v - lo0 + pad) / (hi0 - lo0 + 2 * pad)) * 100);
  const color = { accent: "var(--accent)", muted: "var(--muted)", neg: "var(--chart-neg)" };
  return (
    <figure aria-label={`${label}: ${format(outer[0])} to ${format(outer[1])}. ${marks.map((m) => `${m.label} ${format(m.v)}`).join(", ")}.`}>
      <div className="relative h-12" aria-hidden>
        <span className="absolute inset-x-0 top-6 h-px bg-line" />
        {refs.map((r) => <span key={r.label} className="absolute top-0 h-12 border-l border-dashed border-muted" style={{ left: `${x(r.v)}%` }} />)}
        <span className="ba-bar absolute top-[18px] h-3 rounded-[2px] bg-[var(--chart-bar)] opacity-35" style={{ left: `${x(outer[0])}%`, width: `${x(outer[1]) - x(outer[0])}%` }} />
        {inner && <span className="ba-bar absolute top-[18px] h-3 rounded-[2px] bg-[var(--chart-bar)] opacity-70" style={{ left: `${x(inner[0])}%`, width: `${x(inner[1]) - x(inner[0])}%` }} />}
        {marks.map((m) => <span key={m.label} className="absolute top-3 h-6 w-[3px] -translate-x-1/2 rounded-full shadow-[0_0_0_2px_var(--panel)]" style={{ left: `${x(m.v)}%`, background: color[m.tone ?? "accent"] }} />)}
      </div>
      <div className="flex justify-between text-[12px] text-muted"><span className="fig">{format(lo0 - pad)}</span><span className="fig">{format(hi0 + pad)}</span></div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] text-muted">
        <li className="inline-flex items-center gap-1.5"><span className="h-2.5 w-4 rounded-[2px] bg-[var(--chart-bar)] opacity-50" aria-hidden />{label} <span className="fig text-ink">{format(outer[0])} to {format(outer[1])}</span></li>
        {marks.map((m) => <li key={m.label} className="inline-flex items-center gap-1.5"><span className="h-3 w-[3px] rounded-full" style={{ background: color[m.tone ?? "accent"] }} aria-hidden />{m.label} <span className="fig text-ink">{format(m.v)}</span></li>)}
        {refs.map((r) => <li key={r.label} className="inline-flex items-center gap-1.5"><span className="h-3 border-l border-dashed border-muted" aria-hidden />{r.label}</li>)}
      </ul>
    </figure>
  );
}

/** A 0-to-1 statistic on a scale with its reference points. The colour never encodes a verdict:
 * the finding's severity badge does that. */
export function ProbabilityMeter({ label, value, format, refs, help }: { label: string; value: number | null | undefined; format: (v: number) => string; refs: { v: number; label: string }[]; help: ReactNode }) {
  const ok = value != null && Number.isFinite(value);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[13px] font-medium text-ink">{label}</span>
        <span className="num text-[20px] font-medium text-ink">{ok ? format(value) : "Not assessed"}</span>
      </div>
      <div className={`relative mt-2 h-2.5 rounded-[2px] ${ok ? "bg-panel2" : "ba-hatch border border-line"}`} role="img" aria-label={ok ? `${label} ${format(value)}; ${refs.map((r) => `${r.label} at ${format(r.v)}`).join(", ")}` : `${label}: not assessed`}>
        {ok && <span className="ba-bar absolute inset-y-0 left-0 rounded-[2px] bg-[var(--chart-bar)]" style={{ width: `${clamp(value * 100)}%` }} />}
        {ok && refs.map((r) => <span key={r.label} className="absolute inset-y-[-4px] w-0.5 bg-ink" style={{ left: `${clamp(r.v * 100)}%` }} />)}
      </div>
      <p className="mt-2 text-[12.5px] leading-relaxed text-muted">{help}</p>
    </div>
  );
}

export interface Fold { fold: number; trainStart: string; trainEnd: string; testStart: string; testEnd: string }

/** Walk-forward schedule: what each fold was allowed to learn from, and what it was tested on. */
export function FoldTimeline({ folds }: { folds: Fold[] }) {
  const t0 = Math.min(...folds.map((f) => Date.parse(f.trainStart)));
  const t1 = Math.max(...folds.map((f) => Date.parse(f.testEnd)));
  const x = (s: string) => ((Date.parse(s) - t0) / (t1 - t0 || 1)) * 100;
  return (
    <figure>
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <span className="text-[14px] font-semibold text-ink">Training and test windows</span>
        <ul className="flex gap-4 text-[12px] text-muted">
          <li className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-[2px] bg-[var(--chart-ctx)]" aria-hidden />Parameters chosen here</li>
          <li className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-[2px] bg-[var(--chart-1)]" aria-hidden />Tested here</li>
        </ul>
      </figcaption>
      <ol className="space-y-2">
        {folds.map((f) => (
          <li key={f.fold} className="grid grid-cols-[3.25rem_1fr] items-center gap-3 text-[12.5px]">
            <span className="text-muted">Fold {f.fold}</span>
            <span className="relative block h-5 rounded-[2px] bg-bg2" role="img" aria-label={`Trained ${f.trainStart} to ${f.trainEnd}, tested ${f.testStart} to ${f.testEnd}`} title={`Train ${f.trainStart} to ${f.trainEnd} · test ${f.testStart} to ${f.testEnd}`}>
              <span className="ba-bar absolute inset-y-0 rounded-[2px] bg-[var(--chart-ctx)] opacity-60" style={{ left: `${x(f.trainStart)}%`, width: `${x(f.trainEnd) - x(f.trainStart)}%` }} />
              <span className="ba-bar absolute inset-y-0 rounded-[2px] bg-[var(--chart-1)]" style={{ left: `calc(${x(f.testStart)}% + 2px)`, width: `calc(${x(f.testEnd) - x(f.testStart)}% - 2px)` }} />
            </span>
          </li>
        ))}
      </ol>
      <div className="fig mt-2 flex justify-between pl-[4rem] text-[12px] text-muted"><span>{new Date(t0).toISOString().slice(0, 10)}</span><span>{new Date(t1).toISOString().slice(0, 10)}</span></div>
    </figure>
  );
}
