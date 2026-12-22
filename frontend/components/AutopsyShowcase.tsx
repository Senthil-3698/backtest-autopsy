"use client";

import { FlaskConical, ScanLine } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { SeverityKey } from "@/lib/api";
import { int, num, pct } from "@/lib/format";
import { CountUp, ScoreRing, useReducedMotion } from "./motion";
import { RunSampleButton } from "./SampleRunner";
import { OutcomeBadge, SeverityBadge } from "./ui";

type Pt = [string, number | null];
interface ShowcaseSample {
  id: string;
  title: string;
  description: string;
  outcome_label: string;
  outcome_reason: string;
  composite: number | null;
  coverage: number;
  dimensions: { label: string; score: number | null }[];
  stats: { total_return: number | null; sharpe: number | null; max_drawdown: number | null; psr: number | null; pbo: number | null; walk_forward_efficiency: number | null };
  stat_severity: Partial<Record<"pbo" | "walk_forward_efficiency" | "max_drawdown" | "psr", SeverityKey | null>>;
  findings: { title: string; severity: SeverityKey; severity_label: string }[];
  equity: Pt[];
  benchmark: Pt[];
  benchmark_label: string | null;
}
interface Showcase { engine_version: string; note: string; samples: ShowcaseSample[] }

const W = 600;
const H = 240;
const PAD = 8;

function scale(s: ShowcaseSample) {
  const vals = [...s.equity, ...s.benchmark].map((p) => p[1]).filter((v): v is number => v != null);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  const span = hi - lo || 1;
  const x = (i: number, n: number) => (n <= 1 ? 0 : (i / (n - 1)) * W);
  const y = (v: number) => PAD + (1 - (v - lo) / span) * (H - 2 * PAD);
  const path = (pts: Pt[]) => pts.reduce((d, p, i) => (p[1] == null ? d : `${d}${d ? " L" : "M"}${x(i, pts.length).toFixed(1)},${y(p[1]).toFixed(1)}`), "");
  return { x, y, path, lo, hi };
}

const SHORT_TITLE: Record<string, string> = {
  "robust-trend": "Robust trend follower",
  "overfit-random-walk": "Overfitted strategy",
};

/** Landing-page preview: two complete audits of labelled synthetic samples, computed by the
 * engine (frontend/public/showcase.json, regenerated and checked in CI). Interactive chart with
 * a crosshair (pointer or arrow keys), animated score and findings. */
export function AutopsyShowcase() {
  const [data, setData] = useState<Showcase | null>(null);
  const [failed, setFailed] = useState(false);
  const [sel, setSel] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const [runKey, setRunKey] = useState(0);
  const reduced = useReducedMotion();
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetch("/showcase.json").then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(setData, () => setFailed(true));
  }, []);

  const s = data?.samples[sel];
  const sc = useMemo(() => (s ? scale(s) : null), [s]);

  if (failed) return null; // the section is an enhancement; the live samples below remain
  if (!data || !s || !sc) return <div className="ba-skeleton h-[420px] rounded-[var(--radius-card)]" aria-label="Loading the audit preview" />;

  const n = s.equity.length;
  const pick = (i: number) => setHover(Math.max(0, Math.min(n - 1, i)));
  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    const r = box.current?.getBoundingClientRect();
    if (!r) return;
    pick(Math.round(((e.clientX - r.left) / r.width) * (n - 1)));
  };
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const step = e.shiftKey ? 10 : 1;
    if (e.key === "ArrowRight") pick((hover ?? -1) + step);
    else if (e.key === "ArrowLeft") pick((hover ?? n) - step);
    else if (e.key === "Home") pick(0);
    else if (e.key === "End") pick(n - 1);
    else if (e.key === "Escape") setHover(null);
    else return;
    e.preventDefault();
  };
  const h = hover != null ? s.equity[hover] : null;
  const hb = hover != null ? s.benchmark[Math.round((hover / Math.max(1, n - 1)) * (s.benchmark.length - 1))] : null;
  const first = s.equity[0];
  const last = s.equity[n - 1];
  const choose = (i: number) => {
    setSel(i);
    setHover(null);
    setRunKey((k) => k + 1);
  };

  const stats: [string, React.ReactNode, SeverityKey | null | undefined][] = [
    ["Total return", s.stats.total_return == null ? "—" : <CountUp key={`tr${runKey}`} value={s.stats.total_return * 100} format={(v) => `${v.toFixed(1)}%`} />, null],
    ["Sharpe ratio", s.stats.sharpe == null ? "—" : <CountUp key={`sh${runKey}`} value={s.stats.sharpe} format={(v) => v.toFixed(2)} />, null],
    ["Max drawdown", pct(s.stats.max_drawdown, 1), s.stat_severity.max_drawdown],
    ["Walk-forward efficiency", num(s.stats.walk_forward_efficiency, 2), s.stat_severity.walk_forward_efficiency],
    ["Prob. of backtest overfitting", pct(s.stats.pbo, 1), s.stat_severity.pbo],
  ];

  return (
    <div className="overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel/95 shadow-[0_30px_80px_-40px_rgb(0_0_0/0.6)] backdrop-blur">
      <div className="flex flex-col gap-3 border-b border-line px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div role="tablist" aria-label="Sample audits" className="inline-flex rounded-lg bg-panel2 p-1">
          {data.samples.map((x, i) => (
            <button key={x.id} type="button" role="tab" aria-selected={i === sel} onClick={() => choose(i)}
              className={`rounded-md px-3 py-1.5 text-[13px] font-medium transition-colors ${i === sel ? "bg-panel text-ink shadow-sm" : "text-muted hover:text-ink"}`}>
              {SHORT_TITLE[x.id] ?? x.title}
            </button>
          ))}
        </div>
        <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
          <FlaskConical className="size-3.5 text-accent" strokeWidth={1.75} aria-hidden /> Synthetic data · engine {data.engine_version}
        </span>
      </div>

      <div key={runKey} className="grid lg:grid-cols-[1.45fr_1fr]">
        {/* chart */}
        <div className="border-b border-line p-5 sm:p-6 lg:border-b-0 lg:border-r">
          <div className="flex items-baseline justify-between gap-3">
            <div>
              <div className="text-[13px] text-muted">Equity, {first[0].slice(0, 4)} to {last[0].slice(0, 4)}</div>
              <div className="num mt-1 text-[22px] font-medium tracking-[-0.02em] text-ink">{int(h?.[1] ?? last[1])}</div>
            </div>
            <div className="text-right text-[12px] text-muted">
              <div className="num">{h ? h[0] : `${first[0]} – ${last[0]}`}</div>
              {hb?.[1] != null && <div className="num">{s.benchmark_label ?? "Benchmark"}: {int(hb[1])}</div>}
            </div>
          </div>
          <div ref={box} tabIndex={0} role="img" onPointerMove={onMove} onPointerLeave={() => setHover(null)} onKeyDown={onKey}
            aria-label={`Equity curve of the ${s.title} from ${int(first[1])} to ${int(last[1])}. Use the arrow keys to read values.`}
            className="relative mt-4 h-[200px] cursor-crosshair touch-none sm:h-[240px]">
            <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full overflow-visible" aria-hidden>
              {[0.25, 0.5, 0.75].map((f) => <line key={f} x1="0" x2={W} y1={H * f} y2={H * f} stroke="var(--chart-grid)" strokeWidth="1" vectorEffect="non-scaling-stroke" />)}
              {s.benchmark.length > 1 && (
                <path d={sc.path(s.benchmark)} fill="none" stroke="var(--chart-ctx)" strokeWidth="1.5" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" opacity="0.8" />
              )}
              <path d={`${sc.path(s.equity)} L${W},${H} L0,${H} Z`} fill="url(#ba-eq-fill)" className="ba-fade" style={{ animationDelay: reduced ? "0s" : "0.9s" }} />
              <defs>
                <linearGradient id="ba-eq-fill" x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0" stopColor="var(--series-1)" stopOpacity="0.28" />
                  <stop offset="1" stopColor="var(--series-1)" stopOpacity="0" />
                </linearGradient>
              </defs>
              <path d={sc.path(s.equity)} fill="none" stroke="var(--series-1)" strokeWidth="2" vectorEffect="non-scaling-stroke" pathLength={1}
                strokeDasharray="1" strokeDashoffset={reduced ? 0 : 1} style={reduced ? undefined : { animation: "ba-draw 1.6s cubic-bezier(0.4, 0, 0.2, 1) forwards" }} />
            </svg>
            {!reduced && (
              <div className="pointer-events-none absolute inset-y-0 left-0 w-full overflow-hidden" aria-hidden>
                <div className="absolute inset-y-0 w-16 border-r border-accent/60 bg-gradient-to-r from-transparent to-accent/20"
                  style={{ animation: "ba-scan 1.6s cubic-bezier(0.4, 0, 0.2, 1) forwards" }} />
              </div>
            )}
            {hover != null && h?.[1] != null && (
              <>
                <div className="pointer-events-none absolute inset-y-0 w-px bg-line-strong" style={{ left: `${(hover / (n - 1)) * 100}%` }} aria-hidden />
                <div className="pointer-events-none absolute size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-panel bg-[var(--series-1)]"
                  style={{ left: `${(hover / (n - 1)) * 100}%`, top: `${(sc.y(h[1]) / H) * 100}%` }} aria-hidden />
              </>
            )}
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-[12px] text-muted">
            <span className="inline-flex items-center gap-2"><span className="h-0.5 w-4 rounded bg-[var(--series-1)]" aria-hidden />Strategy</span>
            {s.benchmark.length > 1 && <span className="inline-flex items-center gap-2"><span className="w-4 border-t-[1.5px] border-dashed border-[var(--chart-ctx)]" aria-hidden />{s.benchmark_label ?? "Benchmark"}</span>}
            <span className="ml-auto hidden sm:inline">Hover or use arrow keys</span>
          </div>
          <p className="mt-4 text-[13px] leading-relaxed text-muted">{s.description}</p>
        </div>

        {/* verdict */}
        <div className="p-5 sm:p-6">
          <div className="flex items-center gap-5">
            <ScoreRing score={s.composite} outcome={s.outcome_label} size={112} stroke={8} />
            <div className="min-w-0">
              <div className="mb-2 inline-flex items-center gap-1.5 text-[12px] text-muted"><ScanLine className="size-3.5" strokeWidth={1.75} aria-hidden />Audit verdict</div>
              <OutcomeBadge label={s.outcome_label} />
              <p className="mt-2 text-[12.5px] leading-relaxed text-muted">{s.outcome_reason}</p>
            </div>
          </div>
          <dl className="mt-5 divide-y divide-line border-y border-line">
            {stats.map(([k, v, sev], i) => (
              <div key={k} className="ba-fade-up flex items-center justify-between gap-3 py-2 text-[13px]" style={{ animationDelay: reduced ? "0s" : `${0.25 + i * 0.07}s` }}>
                <dt className="text-muted">{k}</dt>
                <dd className="flex items-center gap-2"><span className="num text-ink">{v}</span>{sev && sev !== "none_detected" && sev !== "unable_to_assess" && <SeverityBadge s={sev} />}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-5">
            <div className="text-[12px] font-medium text-muted">{s.findings.length ? "Main concerns found" : "Concerns found"}</div>
            {s.findings.length ? (
              <ul className="mt-2 space-y-1.5">
                {s.findings.map((f, i) => (
                  <li key={f.title} className="ba-fade-up flex items-center justify-between gap-3 text-[13px]" style={{ animationDelay: reduced ? "0s" : `${0.9 + i * 0.12}s` }}>
                    <span className="truncate text-ink">{f.title}</span>
                    <SeverityBadge s={f.severity} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="ba-fade-up mt-2 text-[13px] text-muted" style={{ animationDelay: reduced ? "0s" : "0.9s" }}>No moderate or higher concerns. Coverage {pct(s.coverage, 0)} of applicable checks.</p>
            )}
          </div>
          <div className="mt-6"><RunSampleButton id={s.id} variant="primary">Run this audit live</RunSampleButton></div>
        </div>
      </div>
    </div>
  );
}
