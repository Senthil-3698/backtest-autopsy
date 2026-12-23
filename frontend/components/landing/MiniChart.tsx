"use client";

import { useId, useMemo, useState, type PointerEvent } from "react";

export interface GallerySeries {
  kind: "equity" | "cumulative_ic";
  label: string;
  start: string;
  end: string;
  n_source: number;
  dates: string[];
  values: number[];
}

/** Equity is shown as growth of 1 (value / first value); cumulative IC as is. */
export function chartValues(s: GallerySeries): number[] {
  if (s.kind !== "equity") return s.values;
  const v0 = s.values[0];
  return s.values.map((v) => v / v0);
}

export const fmtChart = (s: GallerySeries, v: number) => (s.kind === "equity" ? `${v.toFixed(2)}×` : v.toFixed(2));

/** A single-series line from real engine output. `interactive` adds a crosshair and tooltip. */
export function MiniChart({ series, height = 56, interactive = false, className = "" }: { series: GallerySeries; height?: number; interactive?: boolean; className?: string }) {
  const W = 320;
  const H = height;
  const pad = interactive ? 6 : 3;
  const vals = useMemo(() => chartValues(series), [series]);
  const base = series.kind === "equity" ? 1 : 0;
  const lo = Math.min(base, ...vals);
  const hi = Math.max(base, ...vals);
  const x = (i: number) => (i / (vals.length - 1)) * W;
  const y = (v: number) => pad + (1 - (v - lo) / (hi - lo || 1)) * (H - 2 * pad);
  const d = vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const [hover, setHover] = useState<number | null>(null);
  const gid = useId();

  const move = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const k = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
    setHover(Math.round(k * (vals.length - 1)));
  };
  const last = vals[vals.length - 1];
  const summary = `${series.label}, ${series.start} to ${series.end}: ${fmtChart(series, vals[0])} at the start, ${fmtChart(series, last)} at the end, range ${fmtChart(series, Math.min(...vals))} to ${fmtChart(series, Math.max(...vals))}.`;

  return (
    <div className={`relative ${className}`}>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="block h-full w-full overflow-visible" style={{ height: H }} role="img" aria-label={summary}
        onPointerMove={interactive ? move : undefined} onPointerLeave={interactive ? () => setHover(null) : undefined}>
        <defs>
          <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--series-1)" stopOpacity="0.22" />
            <stop offset="100%" stopColor="var(--series-1)" stopOpacity="0" />
          </linearGradient>
        </defs>
        <line x1={0} x2={W} y1={y(base)} y2={y(base)} stroke="var(--chart-ctx)" strokeWidth={1} strokeDasharray="3 4" vectorEffect="non-scaling-stroke" opacity={0.7} />
        <path d={`${d}L${W},${H}L0,${H}Z`} fill={`url(#${gid})`} />
        <path d={d} fill="none" stroke="var(--series-1)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
        {interactive && hover !== null && (
          <line x1={x(hover)} x2={x(hover)} y1={0} y2={H} stroke="var(--line-strong)" strokeWidth={1} vectorEffect="non-scaling-stroke" />
        )}
      </svg>
      {interactive && hover !== null && (
        <>
          <span className="pointer-events-none absolute size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-panel bg-[var(--series-1)]"
            style={{ left: `${(x(hover) / W) * 100}%`, top: y(vals[hover]) }} aria-hidden />
          <div className="pointer-events-none absolute top-0 z-10 -translate-y-full rounded-lg border border-line bg-panel px-2.5 py-1.5 text-[12px] shadow-lg"
            style={{ left: `${Math.min(80, Math.max(0, (x(hover) / W) * 100 - 10))}%` }} aria-hidden>
            <div className="text-muted">{series.dates[hover]}</div>
            <div className="num font-medium text-ink">{fmtChart(series, vals[hover])}</div>
          </div>
        </>
      )}
    </div>
  );
}
