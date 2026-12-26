"use client";

import { FlaskConical } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { SeverityKey } from "@/lib/api";
import { int, num, pct } from "@/lib/format";
import { ScoreRing, useReducedMotion } from "../motion";
import { RunSampleButton } from "../SampleRunner";
import { OutcomeBadge, SEVERITY_ICON, SeverityBadge, Skeleton } from "../ui";
import { TabList } from "./TabList";

type Pt = [string, number | null];
interface ShowcaseSample {
  id: string; title: string; description: string; outcome_label: string; outcome_reason: string; composite: number | null; coverage: number;
  counts: Record<SeverityKey, number>;
  stats: { total_return: number | null; sharpe: number | null; max_drawdown: number | null; pbo: number | null; walk_forward_efficiency: number | null };
  stat_severity: Partial<Record<"pbo" | "walk_forward_efficiency" | "max_drawdown", SeverityKey | null>>;
  findings: { title: string; severity: SeverityKey }[];
  equity: Pt[]; drawdown: Pt[]; benchmark: Pt[]; benchmark_label: string | null;
}
interface Showcase { engine_version: string; samples: ShowcaseSample[] }

const NAME: Record<string, string> = { "robust-trend": "Robust trend follower", "overfit-random-walk": "Overfitted strategy", "severe-drawdown": "Short-volatility stream" };
const SEV_TEXT: Record<SeverityKey, string> = { critical: "text-critical", high: "text-high", moderate: "text-moderate", low: "text-low", none_detected: "text-ok", unable_to_assess: "text-na" };
const W = 1000;

function line(pts: Pt[], h: number, lo: number, hi: number, pad = 4) {
  const y = (v: number) => pad + (1 - (v - lo) / (hi - lo || 1)) * (h - 2 * pad);
  const d = pts.reduce((a, [, v], i) => (v == null ? a : `${a}${a ? "L" : "M"}${((i / Math.max(1, pts.length - 1)) * W).toFixed(1)},${y(v).toFixed(1)}`), "");
  return { d, y };
}

/** Finished audits of labelled synthetic samples, computed by the engine and stored in
 * public/showcase.json (regenerated and checked in CI). Nothing here is illustrative. */
export function HeroTerminal() {
  const [data, setData] = useState<Showcase | null>(null);
  const [failed, setFailed] = useState(false);
  const [id, setId] = useState("severe-drawdown");
  const [at, setAt] = useState<number | null>(null);
  const reduced = useReducedMotion();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    fetch("/showcase.json").then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(setData, () => setFailed(true));
  }, []);
  const s = data?.samples.find((x) => x.id === id);
  const g = useMemo(() => {
    if (!s) return null;
    const vals = [...s.equity, ...s.benchmark].map((p) => p[1]).filter((v): v is number => v != null);
    const [lo, hi] = [Math.min(...vals), Math.max(...vals)];
    const ddLo = Math.min(...s.drawdown.map((p) => p[1] ?? 0));
    return { eq: line(s.equity, 220, lo, hi), bm: line(s.benchmark, 220, lo, hi), dd: line(s.drawdown, 80, ddLo, 0, 0), ddLo };
  }, [s]);
  if (failed) return null; // the live samples further down the page still work
  if (!data || !s || !g) return <Skeleton className="h-[560px]" />;

  const n = s.equity.length;
  const pick = (i: number) => setAt(Math.max(0, Math.min(n - 1, i)));
  const onMove = (e: PointerEvent) => {
    const r = box.current?.getBoundingClientRect();
    if (r) pick(Math.round(((e.clientX - r.left) / r.width) * (n - 1)));
  };
  const onKey = (e: KeyboardEvent) => {
    const step = e.shiftKey ? 10 : 1;
    if (e.key === "ArrowRight") pick((at ?? -1) + step);
    else if (e.key === "ArrowLeft") pick((at ?? n) - step);
    else if (e.key === "Home") pick(0);
    else if (e.key === "End") pick(n - 1);
    else if (e.key === "Escape") setAt(null);
    else return;
    e.preventDefault();
  };
  const i = at ?? n - 1;
  const value = s.equity[i][1];
  const draw = reduced ? {} : { pathLength: 1, strokeDasharray: 1, strokeDashoffset: 1, style: { animation: "ba-draw 1.5s cubic-bezier(0.4,0,0.2,1) 0.15s forwards" } };
  const rows: [string, string, SeverityKey | null | undefined][] = [
    ["Max drawdown", pct(s.stats.max_drawdown, 1), s.stat_severity.max_drawdown],
    ["Walk-forward efficiency", num(s.stats.walk_forward_efficiency), s.stat_severity.walk_forward_efficiency],
    ["Probability of overfitting", pct(s.stats.pbo, 1), s.stat_severity.pbo],
  ];
  const checks = Object.values(s.counts).reduce((a, b) => a + b, 0);
  return (
    <div className="overflow-hidden rounded-[var(--radius-card)] border border-line-strong bg-panel shadow-[var(--shadow-pop)]">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line bg-bg2 px-3 py-2.5 sm:px-4">
        <TabList id="hero" label="Sample audits" value={id} onChange={(v) => { setId(v); setAt(null); }} items={data.samples.map((x) => ({ value: x.id, label: NAME[x.id] ?? x.title }))} />
        <span className="inline-flex items-center gap-1.5 text-[12.5px] font-medium text-moderate"><FlaskConical className="size-3.5" strokeWidth={2} aria-hidden />Synthetic data, real engine output</span>
      </div>
      <div key={id} id="hero-panel" role="tabpanel" aria-labelledby={`hero-tab-${id}`} className="grid lg:grid-cols-[minmax(0,1.75fr)_minmax(320px,1fr)]">
        <div className="min-w-0 border-b border-line p-4 sm:p-5 lg:border-b-0 lg:border-r">
          <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
            <dl className="flex flex-wrap gap-x-7 gap-y-2">
              {[["Total return", pct(s.stats.total_return, 1)], ["Sharpe", num(s.stats.sharpe)], ["Equity", int(value)], ["Drawdown", pct(s.drawdown[i]?.[1], 1)]].map(([k, v]) => (
                <div key={k}><dt className="text-[12px] text-muted">{k}</dt><dd className="fig mt-0.5 text-[18px] font-medium text-ink sm:text-[20px]">{v}</dd></div>
              ))}
            </dl>
            <span className="fig text-[12px] text-muted">{at == null ? `${s.equity[0][0]} to ${s.equity[n - 1][0]}` : s.equity[i][0]}</span>
          </div>
          <div ref={box} tabIndex={0} role="group" aria-label={`Equity and drawdown of the synthetic ${NAME[id]}. Equity runs from ${int(s.equity[0][1])} to ${int(s.equity[n - 1][1])}, deepest drawdown ${pct(s.stats.max_drawdown, 1)}. Use the arrow keys to read values.`}
            onPointerMove={onMove} onPointerLeave={() => setAt(null)} onKeyDown={onKey} className="relative mt-4 cursor-crosshair touch-pan-y">
            <svg viewBox={`0 0 ${W} 220`} preserveAspectRatio="none" className="block h-[190px] w-full sm:h-[250px]" aria-hidden>
              {[0, 55, 110, 165, 220].map((y) => <line key={y} x1="0" x2={W} y1={y} y2={y} stroke="var(--chart-grid)" vectorEffect="non-scaling-stroke" />)}
              {[0.2, 0.4, 0.6, 0.8].map((f) => <line key={f} x1={W * f} x2={W * f} y1="0" y2="220" stroke="var(--chart-grid)" vectorEffect="non-scaling-stroke" />)}
              <path d={g.bm.d} fill="none" stroke="var(--chart-ctx)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
              <path d={g.eq.d} fill="none" stroke="var(--chart-1)" strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" {...draw} />
            </svg>
            <svg viewBox={`0 0 ${W} 80`} preserveAspectRatio="none" className="mt-3 block h-[60px] w-full sm:h-[76px]" aria-hidden>
              <line x1="0" x2={W} y1="0.5" y2="0.5" stroke="var(--line-strong)" vectorEffect="non-scaling-stroke" />
              <path d={`${g.dd.d}L${W},0L0,0Z`} fill="color-mix(in srgb, var(--chart-neg) 22%, transparent)" className="ba-fade" />
              <path d={g.dd.d} fill="none" stroke="var(--chart-neg)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" className="ba-fade" />
            </svg>
            {at != null && value != null && <span className="pointer-events-none absolute inset-y-0 w-px bg-muted" style={{ left: `${(at / (n - 1)) * 100}%` }} aria-hidden />}
          </div>
          <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[12.5px] text-muted">
            <span className="inline-flex items-center gap-2"><span className="h-0.5 w-4 bg-[var(--chart-1)]" aria-hidden />Strategy</span>
            {s.benchmark.length > 1 && <span className="inline-flex items-center gap-2"><span className="h-0.5 w-4 bg-[var(--chart-ctx)]" aria-hidden />{s.benchmark_label ?? "Benchmark"}</span>}
            <span className="inline-flex items-center gap-2"><span className="h-2 w-4 bg-[var(--chart-neg)]" aria-hidden />Drawdown</span>
          </div>
        </div>
        <div className="flex min-w-0 flex-col">
          <div className="flex items-center gap-4 border-b border-line p-4 sm:p-5">
            <ScoreRing score={s.composite} outcome={s.outcome_label} size={92} stroke={7} />
            <div className="min-w-0"><OutcomeBadge label={s.outcome_label} /><p className="mt-2 text-[13px] leading-snug text-muted">{s.outcome_reason} <span className="num">{checks}</span> checks, <span className="num">{pct(s.coverage, 0)}</span> coverage.</p></div>
          </div>
          <dl className="divide-y divide-line border-b border-line px-4 sm:px-5">
            {rows.map(([k, v, sev]) => <div key={k} className="grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 py-2.5"><dt className="text-[13px] text-muted">{k}</dt><dd className="fig text-[13px] text-ink">{v}</dd><dd className="flex w-[132px] justify-end">{sev && <SeverityBadge s={sev} />}</dd></div>)}
          </dl>
          <div className="flex-1 p-4 sm:p-5">
            <h3 className="text-[13px] font-medium text-ink">Leading findings</h3>
            {s.findings.length ? (
              <ul className="mt-2 space-y-2">{s.findings.slice(0, 4).map((f) => { const Icon = SEVERITY_ICON[f.severity]; return <li key={f.title} className="flex items-start gap-2 text-[13px] leading-snug text-muted"><Icon className={`mt-0.5 size-3.5 shrink-0 ${SEV_TEXT[f.severity]}`} strokeWidth={2} aria-label={f.severity} />{f.title}</li>; })}</ul>
            ) : <p className="mt-2 text-[13px] leading-relaxed text-muted">No moderate or higher concern within the tested scope. <span className="num">{s.counts.unable_to_assess}</span> checks could not be assessed and lower the coverage.</p>}
          </div>
          <div className="border-t border-line p-4 sm:px-5"><RunSampleButton id={s.id}>Run this audit live</RunSampleButton></div>
        </div>
      </div>
    </div>
  );
}
