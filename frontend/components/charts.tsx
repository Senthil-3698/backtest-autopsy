"use client";

import { ChartLine, Table2 } from "lucide-react";
import { useId, useMemo, useState, type ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Hist, Point } from "@/lib/api";
import { num, pct } from "@/lib/format";
import { Segmented } from "./ui";

const C1 = "var(--chart-1)";
const BAR = "var(--chart-bar)";
const CTX = "var(--chart-ctx)";
const NEG = "var(--chart-neg)";
const GRID = "var(--chart-grid)";
const DRAW = { isAnimationActive: "auto" as const, animationDuration: 650 };
const REF_LABEL = { fill: "var(--muted)", fontSize: 11 };

const tipStyle = {
  contentStyle: { background: "var(--raise)", border: "1px solid var(--line-strong)", borderRadius: 6, fontSize: 12.5, color: "var(--ink)", padding: "8px 12px", boxShadow: "var(--pop-shadow)", fontVariantNumeric: "tabular-nums" },
  labelStyle: { color: "var(--muted)", marginBottom: 4 },
  itemStyle: { color: "var(--ink)", padding: 0 },
  cursor: { stroke: "var(--line-strong)" },
};
const MARGIN = { top: 8, right: 12, bottom: 16, left: 4 };

/* ------------------------------------------------------------- time axis */

const DAY = 864e5;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Ticks at the first point of each year, quarter or month, whichever suits the span shown. */
function timeAxis(data: { t: string }[]) {
  const span = data.length > 1 ? (Date.parse(data[data.length - 1].t) - Date.parse(data[0].t)) / DAY : 0;
  const unit = span > 1100 ? 12 : span > 270 ? 3 : 1;
  const key = (t: string) => `${t.slice(0, 4)}-${Math.floor((Number(t.slice(5, 7)) - 1) / unit)}`;
  const firsts: string[] = [];
  let last = data.length ? key(data[0].t) : "";
  for (const d of data) {
    const k = key(d.t);
    if (k !== last) {
      firsts.push(d.t);
      last = k;
    }
  }
  const step = Math.ceil(firsts.length / 12) || 1;
  return {
    dataKey: "t",
    ticks: firsts.filter((_, i) => i % step === 0),
    tickFormatter: (t: string) => (unit === 12 ? t.slice(0, 4) : `${MON[Number(t.slice(5, 7)) - 1]} ${t.slice(2, 4)}`),
    minTickGap: 16,
    tickLine: false,
    axisLine: { stroke: "var(--line-strong)" },
  };
}
const dayLabel = (l: unknown) => String(l).slice(0, 10);
const yAxis = { tickLine: false, axisLine: false };

type RangeKey = "all" | "5" | "3" | "1";
const RANGE_LABEL: Record<RangeKey, string> = { all: "All", "5": "5Y", "3": "3Y", "1": "1Y" };

/** View window for a long series. It only zooms the chart; reported metrics always use the full period. */
function useRange<T extends { t: string }>(data: T[]) {
  const [range, setRange] = useState<RangeKey>("all");
  const end = data.length ? Date.parse(data[data.length - 1].t) : 0;
  const years = data.length ? (end - Date.parse(data[0].t)) / (365.25 * DAY) : 0;
  const options = (["1", "3", "5"] as RangeKey[]).filter((k) => years > Number(k) * 1.15);
  const view = useMemo(() => (range === "all" ? data : data.filter((d) => Date.parse(d.t) >= end - Number(range) * 365.25 * DAY)), [data, range, end]);
  const control = options.length ? (
    <Segmented label="Date range" value={range} onChange={setRange} items={[...options, "all" as RangeKey].map((k) => ({ value: k, label: RANGE_LABEL[k] }))} />
  ) : null;
  return { view, control, zoomed: range !== "all" };
}

function merge(a: Point[], b?: Point[], c?: Point[]) {
  const m = new Map<string, { t: string; a?: number | null; b?: number | null; c?: number | null }>();
  for (const p of a) m.set(p.t, { t: p.t, a: p.v });
  for (const p of b ?? []) m.set(p.t, { ...(m.get(p.t) ?? { t: p.t }), b: p.v });
  for (const p of c ?? []) m.set(p.t, { ...(m.get(p.t) ?? { t: p.t }), c: p.v });
  return [...m.values()].sort((x, y) => (x.t < y.t ? -1 : 1));
}

/* ----------------------------------------------------------------- frame */

export interface LegendItem { label: string; color: string; shape?: "line" | "dash" | "box" | "dot" }

export function ChartLegend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-muted">
      {items.map((it) => (
        <li key={it.label} className="inline-flex items-center gap-1.5">
          {it.shape === "box" ? <span className="size-2.5 rounded-[2px]" style={{ background: it.color }} aria-hidden />
            : it.shape === "dot" ? <span className="size-2 rounded-full" style={{ background: it.color }} aria-hidden />
            : <span className="w-4 border-t-2" style={{ borderColor: it.color, borderStyle: it.shape === "dash" ? "dashed" : "solid" }} aria-hidden />}
          {it.label}
        </li>
      ))}
    </ul>
  );
}

type TableData = { head: string[]; rows: (string | number)[][] };

export function ChartFrame({ title, caption, children, height = 260, table, legend, controls, raw = false }: { title: string; caption?: ReactNode; children: ReactNode; height?: number; table?: TableData; legend?: LegendItem[]; controls?: ReactNode; raw?: boolean }) {
  const [showTable, setShowTable] = useState(false);
  return (
    <figure className="min-w-0">
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <span className="text-[14px] font-semibold text-ink">{title}</span>
        <span className="flex flex-wrap items-center gap-2">
          {controls}
          {table && (
            <button type="button" onClick={() => setShowTable((s) => !s)} aria-pressed={showTable} className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md px-2 text-[12.5px] text-muted transition-colors hover:bg-panel2 hover:text-ink">
              {showTable ? <ChartLine className="size-3.5" strokeWidth={1.75} aria-hidden /> : <Table2 className="size-3.5" strokeWidth={1.75} aria-hidden />}
              {showTable ? "Chart" : "Table"}<span className="sr-only"> view of {title}</span>
            </button>
          )}
        </span>
      </figcaption>
      {legend && !showTable && <div className="mb-2"><ChartLegend items={legend} /></div>}
      {showTable && table ? (
        <div className="scroll-x max-h-[340px] overflow-auto rounded-md border border-line" tabIndex={0} role="region" aria-label={`${title}, data table`}>
          <table className="w-full text-[12px]">
            <thead className="sticky top-0 bg-panel2">
              <tr>{table.head.map((h) => <th key={h} scope="col" className="px-3 py-2 text-left font-medium text-muted">{h}</th>)}</tr>
            </thead>
            <tbody>
              {table.rows.map((r, i) => (
                <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="num px-3 py-1.5">{c}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : raw ? children : (
        <div style={{ height }} className="w-full">
          <ResponsiveContainer width="100%" height="100%">{children as React.ReactElement}</ResponsiveContainer>
        </div>
      )}
      {caption && <p className="mt-3 text-[12.5px] leading-relaxed text-muted">{caption}</p>}
    </figure>
  );
}

/* ----------------------------------------------------------- time series */

/** Equity over the benchmark with the drawdown beneath it, sharing one crosshair and date range. */
export function PerformanceChart({ equity, benchmark, drawdown, benchLabel = "Benchmark" }: { equity: Point[]; benchmark?: Point[]; drawdown?: Point[]; benchLabel?: string }) {
  const id = useId();
  const [scale, setScale] = useState<"linear" | "log">("linear");
  const data = useMemo(() => merge(equity, benchmark, drawdown), [equity, benchmark, drawdown]);
  const { view, control, zoomed } = useRange(data);
  const canLog = useMemo(() => data.every((d) => (d.a ?? 1) > 0 && (d.b ?? 1) > 0), [data]);
  const x = timeAxis(view);
  return (
    <ChartFrame raw title={drawdown ? "Equity and drawdown" : "Equity curve"}
      controls={<>{control}{canLog && <Segmented label="Equity scale" value={scale} onChange={setScale} items={[{ value: "linear", label: "Linear" }, { value: "log", label: "Log" }]} />}</>}
      legend={[{ label: "Strategy", color: C1 }, ...(benchmark ? [{ label: benchLabel, color: CTX }] : []), ...(drawdown ? [{ label: "Drawdown from running peak", color: NEG, shape: "box" as const }] : [])]}
      caption={<>{benchmark ? `Strategy and ${benchLabel.toLowerCase()} start from the same capital, in currency units.` : "Equity in currency units."}{zoomed && " The date range changes this view only; every metric on the page covers the full period."}</>}
      table={{ head: ["Date", "Strategy", ...(benchmark ? [benchLabel] : []), ...(drawdown ? ["Drawdown"] : [])], rows: view.map((d) => [d.t.slice(0, 10), num(d.a, 0), ...(benchmark ? [num(d.b, 0)] : []), ...(drawdown ? [pct(d.c)] : [])]) }}>
      <div className="h-[300px] sm:h-[360px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={view} syncId={id} margin={{ ...MARGIN, bottom: 4 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis {...x} tick={!drawdown} height={drawdown ? 4 : 24} />
            <YAxis {...yAxis} scale={scale} domain={scale === "log" ? ["auto", "auto"] : ["auto", "auto"]} allowDataOverflow={scale === "log"} tickFormatter={(v) => num(v, 0)} width={72} />
            <Tooltip {...tipStyle} formatter={(v) => num(v as number, 0)} labelFormatter={dayLabel} />
            {benchmark && <Line type="linear" dataKey="b" name={benchLabel} stroke={CTX} strokeWidth={1.5} dot={false} connectNulls {...DRAW} />}
            <Line type="linear" dataKey="a" name="Strategy" stroke={C1} strokeWidth={2} dot={false} connectNulls {...DRAW} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      {drawdown && (
        <div className="h-[140px]">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={view} syncId={id} margin={{ ...MARGIN, bottom: 4 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis {...x} height={24} />
              <YAxis {...yAxis} tickFormatter={(v) => pct(v, 0)} width={72} tickCount={4} />
              <Tooltip {...tipStyle} formatter={(v) => pct(v as number)} labelFormatter={dayLabel} />
              <Area type="linear" dataKey="c" name="Drawdown" stroke={NEG} fill={NEG} fillOpacity={0.2} strokeWidth={1.5} connectNulls {...DRAW} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartFrame>
  );
}

export function DrawdownChart({ data, deepest }: { data: Point[]; deepest?: number | null }) {
  const { view, control } = useRange(data);
  return (
    <ChartFrame title="Drawdown from running peak" height={280} controls={control} caption="Percentage decline of equity from its previous high. The dashed line marks the deepest decline of the full period."
      table={{ head: ["Date", "Drawdown"], rows: view.map((d) => [d.t.slice(0, 10), pct(d.v)]) }}>
      <AreaChart data={view} margin={MARGIN}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis {...timeAxis(view)} />
        <YAxis {...yAxis} tickFormatter={(v) => pct(v, 0)} width={52} />
        <Tooltip {...tipStyle} formatter={(v) => pct(v as number)} labelFormatter={dayLabel} />
        {deepest != null && deepest < 0 && <ReferenceLine y={deepest} stroke={NEG} strokeDasharray="4 3" label={{ ...REF_LABEL, value: `max ${pct(deepest, 1)}`, position: "insideBottomRight" }} />}
        <Area type="linear" dataKey="v" name="Drawdown" stroke={NEG} fill={NEG} fillOpacity={0.2} strokeWidth={1.5} {...DRAW} />
      </AreaChart>
    </ChartFrame>
  );
}

export function SeriesChart({ title, data, ylabel, caption, percent = false, zero = true }: { title: string; data: Point[]; ylabel: string; caption?: string; percent?: boolean; zero?: boolean }) {
  const f = (v: number) => (percent ? pct(v, 1) : num(v));
  const { view, control } = useRange(data);
  return (
    <ChartFrame title={title} caption={caption} controls={control} table={{ head: ["Date", ylabel], rows: view.map((d) => [d.t.slice(0, 10), f(d.v ?? NaN)]) }}>
      <LineChart data={view} margin={MARGIN}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis {...timeAxis(view)} />
        <YAxis {...yAxis} tickFormatter={f} width={56} />
        {zero && <ReferenceLine y={0} stroke="var(--muted)" strokeDasharray="3 3" />}
        <Tooltip {...tipStyle} formatter={(v) => f(v as number)} labelFormatter={dayLabel} />
        <Line type="linear" dataKey="v" name={ylabel} stroke={C1} strokeWidth={2} dot={false} connectNulls={false} {...DRAW} />
      </LineChart>
    </ChartFrame>
  );
}

/* --------------------------------------------------------- distributions */

/** Histogram of engine-binned counts. `marks` draws labelled thresholds (for example VaR) in the
 * same units as the axis; bins at or below `tailBelow` are drawn in the loss colour. */
export function Histogram({ title, hist, xlabel, scale = 100, unit = "%", caption, marks = [], tailBelow, digits = 1, height }: { title: string; hist: Hist; xlabel: string; scale?: number; unit?: string; caption?: ReactNode; marks?: { x: number; label: string }[]; tailBelow?: number; digits?: number; height?: number }) {
  const data = hist.counts.map((c, i) => {
    const lo = hist.edges[i] * scale;
    const hi = hist.edges[i + 1] * scale;
    return { mid: (lo + hi) / 2, label: `${lo.toFixed(2)} to ${hi.toFixed(2)}${unit}`, count: c };
  });
  const width = data.length > 1 ? data[1].mid - data[0].mid : 1;
  return (
    <ChartFrame title={title} caption={caption} height={height} table={{ head: ["Bin", "Count"], rows: data.map((d) => [d.label, d.count]) }}>
      <BarChart data={data} margin={{ ...MARGIN, top: marks.length ? 14 + 13 * marks.length : 8 }} barCategoryGap={1}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="mid" type="number" domain={[data[0].mid - width / 2, data[data.length - 1].mid + width / 2]} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} tickFormatter={(v) => `${Number(v).toFixed(digits)}${unit}`} tickCount={8} minTickGap={24} label={{ value: xlabel, position: "insideBottom", offset: -10 }} />
        <YAxis {...yAxis} width={44} allowDecimals={false} />
        <Tooltip {...tipStyle} cursor={{ fill: "var(--panel2)" }} labelFormatter={(_, p) => (p?.[0]?.payload as { label: string } | undefined)?.label ?? ""} formatter={(v) => [v as number, "Count"]} />
        <Bar dataKey="count" {...DRAW}>{data.map((d, i) => <Cell key={i} fill={tailBelow != null && d.mid <= tailBelow ? NEG : BAR} />)}</Bar>
        {marks.map((m, i) => <ReferenceLine key={m.label} x={m.x} stroke="var(--ink)" strokeDasharray="4 3" label={{ ...REF_LABEL, value: m.label, position: "top", dy: -13 * i }} />)}
      </BarChart>
    </ChartFrame>
  );
}

export function CostCurve({ data, breakEven, metric }: { data: { bps: number; net_profit: number | null | undefined; sharpe: number | null | undefined }[]; breakEven: number | null | undefined; metric: "net_profit" | "sharpe" }) {
  const f = metric === "sharpe" ? (v: number) => num(v) : (v: number) => num(v, 0);
  const label = metric === "sharpe" ? "Annualised Sharpe" : "Net profit";
  return (
    <ChartFrame
      title={`${label} vs additional cost`}
      caption="Each point re-prices every fill with an extra per-side cost in basis points. Flat costs are not a market-impact model."
      table={{ head: ["Extra bps / side", label], rows: data.map((d) => [d.bps, f((d[metric] as number) ?? NaN)]) }}
    >
      <LineChart data={data} margin={{ ...MARGIN, top: 18 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="bps" type="number" domain={[0, "dataMax"]} label={{ value: "Additional cost per side (bps)", position: "insideBottom", offset: -10 }} />
        <YAxis {...yAxis} tickFormatter={f} width={72} />
        <ReferenceLine y={0} stroke={NEG} strokeDasharray="4 3" />
        {breakEven != null && breakEven > 0 && breakEven <= (data.at(-1)?.bps ?? 0) && metric === "net_profit" && (
          <ReferenceLine x={breakEven} stroke="var(--high)" strokeDasharray="4 3" label={{ value: `break-even ≈ ${breakEven.toFixed(1)} bps`, position: "top", fill: "var(--muted)", fontSize: 11 }} />
        )}
        <Tooltip {...tipStyle} formatter={(v) => f(v as number)} labelFormatter={(l) => `+${l} bps per side`} />
        <Line type="linear" dataKey={metric} name={label} stroke={C1} strokeWidth={2} dot={{ r: 4, fill: C1, stroke: "var(--panel)", strokeWidth: 2 }} {...DRAW} />
      </LineChart>
    </ChartFrame>
  );
}

export function WalkForwardChart({ data }: { data: { fold: number; is_sharpe: number; oos_sharpe: number }[] }) {
  return (
    <ChartFrame
      title="In-sample and out-of-sample Sharpe by fold"
      legend={[{ label: "In-sample (selected)", color: CTX, shape: "box" }, { label: "Out-of-sample", color: C1, shape: "box" }]}
      caption="For each fold, parameters were chosen on past data only (in-sample), then evaluated on the next unseen segment."
      table={{ head: ["Fold", "In-sample", "Out-of-sample"], rows: data.map((d) => [d.fold, num(d.is_sharpe), num(d.oos_sharpe)]) }}
    >
      <BarChart data={data} margin={MARGIN} barGap={2}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="fold" label={{ value: "Fold", position: "insideBottom", offset: -10 }} />
        <YAxis {...yAxis} width={48} />
        <ReferenceLine y={0} stroke="var(--muted)" />
        <Tooltip {...tipStyle} cursor={{ fill: "var(--panel2)" }} formatter={(v) => num(v as number)} labelFormatter={(l) => `Fold ${l}`} />
        <Bar dataKey="is_sharpe" name="In-sample (selected)" fill={CTX} radius={[3, 3, 0, 0]} {...DRAW} />
        <Bar dataKey="oos_sharpe" name="Out-of-sample" fill={C1} radius={[3, 3, 0, 0]} {...DRAW} />
      </BarChart>
    </ChartFrame>
  );
}

/** Diverging (blue = positive, terracotta = negative, grey midpoint) cell grid. */
function divColor(v: number | null, lim: number): string {
  if (v == null || !Number.isFinite(v)) return "transparent";
  const t = Math.max(-1, Math.min(1, v / (lim || 1)));
  const pole = t >= 0 ? "var(--div-pos)" : "var(--div-neg)";
  return `color-mix(in oklab, ${pole} ${Math.round(Math.abs(t) * 62)}%, var(--div-mid))`; // capped so cell text keeps contrast
}

function DivergingKey({ lim, format }: { lim: number; format: (v: number) => string }) {
  return (
    <span className="inline-flex items-center gap-2 text-[12px] text-muted">
      <span className="num">{format(-lim)}</span>
      <span className="h-2 w-28 rounded-sm" style={{ background: `linear-gradient(90deg, ${divColor(-lim, lim)}, var(--div-mid), ${divColor(lim, lim)})` }} aria-hidden />
      <span className="num">{format(lim)}</span>
    </span>
  );
}

interface HeatCell { x: number; y: number | null; sharpe: number | null; n?: number }

/** Parameter surface. The plateau view fades every cell whose Sharpe is below 80% of the best one:
 * a broad lit area is a stable region, a lone lit cell is an isolated optimum. */
export function Heatmap({ cells, xName, yName, valueLabel, chosen, chosenLabel = "the audited setting" }: { cells: HeatCell[]; xName: string; yName: string | null; valueLabel: string; chosen?: Record<string, number>; chosenLabel?: string }) {
  const xs = [...new Set(cells.map((c) => c.x))].sort((a, b) => a - b);
  const ys = [...new Set(cells.map((c) => c.y ?? 0))].sort((a, b) => b - a);
  const vals = cells.map((c) => c.sharpe).filter((v): v is number => v != null);
  const lim = Math.max(...vals.map(Math.abs), 0.01);
  const best = vals.length ? Math.max(...vals) : null;
  const cell = (x: number, y: number) => cells.find((c) => c.x === x && (c.y ?? 0) === y);
  const [active, setActive] = useState<{ x: number; y: number } | null>(null);
  const [mode, setMode] = useState<"all" | "plateau">("all");
  const inPlateau = (v: number | null | undefined) => best != null && best > 0 && v != null && v >= 0.8 * best;
  const nPlateau = vals.filter(inPlateau).length;
  const a = active && cell(active.x, active.y);
  return (
    <figure className="min-w-0">
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <span className="text-[14px] font-semibold text-ink">{valueLabel} across the parameter grid</span>
        {best != null && best > 0 && <Segmented label="Parameter surface view" value={mode} onChange={setMode} items={[{ value: "all", label: "Full surface" }, { value: "plateau", label: "Within 80% of best" }]} />}
      </figcaption>
      <div className="mb-3 flex min-h-5 flex-wrap items-center justify-between gap-x-6 gap-y-2 text-[12.5px] text-muted">
        <span aria-live="polite">
          {active ? <><span className="fig text-ink">{xName} {active.x}{yName ? ` · ${yName} ${active.y}` : ""}</span>{": "}{a ? <><span className="fig font-medium text-ink">{num(a.sharpe)}</span>{a.n && a.n > 1 ? ` (median of ${a.n} variants)` : ""}</> : "not in the grid"}</>
            : mode === "plateau" ? `${nPlateau} of ${vals.length} cells are within 80% of the best Sharpe (${num(best)}).` : "Point at or focus a cell to read it."}
        </span>
        <DivergingKey lim={lim} format={(v) => num(v, 1)} />
      </div>
      <div className="scroll-x overflow-x-auto pb-1" onMouseLeave={() => setActive(null)}>
        <div className="flex min-w-fit gap-2">
          {yName && <div className="fig flex w-5 items-center justify-center text-[12px] text-muted"><span className="-rotate-90 whitespace-nowrap">{yName}</span></div>}
          <table className="w-full table-fixed border-separate p-[3px]" style={{ borderSpacing: 3, minWidth: xs.length * 58 + 44 }}>
            <tbody>
              {ys.map((y) => (
                <tr key={y}>
                  <th scope="row" className="fig w-11 pr-2 text-right text-[12px] font-normal text-muted">{yName ? y : ""}</th>
                  {xs.map((x) => {
                    const c = cell(x, y);
                    const v = c?.sharpe ?? null;
                    const isChosen = chosen && chosen[xName] === x && (yName == null || chosen[yName] === y);
                    const faded = mode === "plateau" && !inPlateau(v);
                    return (
                      <td key={x} tabIndex={0} onMouseEnter={() => setActive({ x, y })} onFocus={() => setActive({ x, y })} onBlur={() => setActive(null)}
                        aria-label={`${xName} ${x}${yName ? `, ${yName} ${y}` : ""}: ${c ? num(v) : "not in the grid"}${isChosen ? `, ${chosenLabel}` : ""}`}
                        className={`num relative h-12 rounded-[3px] text-center text-[12.5px] transition-[background-color,color] duration-300 ${isChosen ? "shadow-[0_0_0_2px_var(--panel),0_0_0_4px_var(--accent)]" : ""} ${active?.x === x && active.y === y ? "outline outline-2 outline-ink" : ""}`}
                        style={{ background: faded ? "var(--bg2)" : divColor(v, lim), color: faded ? "var(--subtle)" : "var(--ink)" }}>
                        {!c ? "—" : v == null ? "n/a" : v.toFixed(2)}
                      </td>
                    );
                  })}
                </tr>
              ))}
              <tr>
                <td />
                {xs.map((x) => <th key={x} scope="col" className="fig pt-1 text-[12px] font-normal text-muted">{x}</th>)}
              </tr>
            </tbody>
          </table>
        </div>
        <div className="fig mt-1 pl-14 text-center text-[12px] text-muted">{xName}</div>
      </div>
      <p className="mt-3 text-[12.5px] leading-relaxed text-muted">
        The lime ring marks {chosenLabel}. Blue is positive, terracotta negative, grey near zero. The 80% view is a reading aid for this chart, not a pass mark; the audit&apos;s own rule is stated in the finding.
      </p>
    </figure>
  );
}

export function MonthlyReturns({ data }: { data: { year: number; month: number; return: number }[] }) {
  const years = [...new Set(data.map((d) => d.year))].sort();
  const lim = Math.max(...data.map((d) => Math.abs(d.return)), 0.001);
  const yearly = (y: number) => data.filter((d) => d.year === y).reduce((a, d) => a * (1 + d.return), 1) - 1;
  const by = new Map(data.map((d) => [`${d.year}-${d.month}`, d.return]));
  return (
    <figure className="min-w-0">
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <span className="text-[14px] font-semibold text-ink">Monthly returns</span>
        <DivergingKey lim={lim} format={(v) => pct(v, 1)} />
      </figcaption>
      <div className="scroll-x overflow-x-auto" tabIndex={0} role="region" aria-label="Monthly returns table">
        <table className="w-full min-w-[720px] table-fixed border-separate text-[12px]" style={{ borderSpacing: 2 }}>
          <thead>
            <tr className="text-muted">
              <th scope="col" className="w-12 text-left font-normal">Year</th>
              {MON.map((m) => <th key={m} scope="col" className="font-normal">{m}</th>)}
              <th scope="col" className="w-20 text-right font-normal">Full year</th>
            </tr>
          </thead>
          <tbody>
            {years.map((y) => (
              <tr key={y}>
                <th scope="row" className="fig text-left font-normal text-muted">{y}</th>
                {MON.map((m, i) => {
                  const v = by.get(`${y}-${i + 1}`);
                  return (
                    <td key={m} className="num h-7 rounded-[3px] text-center transition-shadow hover:shadow-[0_0_0_1.5px_var(--ink)]" style={{ background: v != null ? divColor(v, lim) : "transparent" }} title={v != null ? `${m} ${y}: ${pct(v)}` : undefined}>
                      {v != null ? (v * 100).toFixed(1) : ""}
                    </td>
                  );
                })}
                <td className="num text-right font-medium">{pct(yearly(y), 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[12.5px] leading-relaxed text-muted">Values in %. Blue is a gain, terracotta a loss. Blank months are outside the data. The full-year figure compounds the months shown.</p>
    </figure>
  );
}

/* ------------------------------------------------------ overfitting plots */

/** Each point is one CSCV split: the winner's Sharpe on the half used to pick it against its
 * Sharpe on the other half. The line is the engine's fitted degradation slope. */
export function SelectionScatter({ is, oos, slope, intercept }: { is: number[]; oos: number[]; slope: number | null; intercept: number | null }) {
  const data = is.map((x, i) => ({ x, y: oos[i] }));
  const lo = Math.min(...is);
  const hi = Math.max(...is);
  const fit = slope != null && intercept != null ? [{ x: lo, y: intercept + slope * lo }, { x: hi, y: intercept + slope * hi }] : null;
  const f = (v: unknown) => num(v as number, 3);
  return (
    <ChartFrame title="Selected variant: in-sample against out-of-sample" height={280}
      legend={[{ label: "One split", color: BAR, shape: "dot" }, ...(fit ? [{ label: "Fitted degradation", color: C1 }] : [])]}
      caption="Per-period Sharpe of the best in-sample variant on each split. Points below zero lost money out of sample; a falling line means better-looking picks did worse later."
      table={{ head: ["Split", "In-sample", "Out-of-sample"], rows: data.map((d, i) => [i + 1, f(d.x), f(d.y)]) }}>
      <ScatterChart margin={MARGIN}>
        <CartesianGrid stroke={GRID} />
        <XAxis type="number" dataKey="x" name="In-sample" domain={["auto", "auto"]} tickFormatter={(v) => num(v, 2)} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} label={{ value: "In-sample Sharpe (per period)", position: "insideBottom", offset: -10 }} />
        <YAxis {...yAxis} type="number" dataKey="y" name="Out-of-sample" domain={["auto", "auto"]} tickFormatter={(v) => num(v, 2)} width={52} />
        <ReferenceLine y={0} stroke="var(--muted)" strokeDasharray="3 3" />
        <Tooltip {...tipStyle} cursor={{ stroke: "var(--line-strong)", strokeDasharray: "3 3" }} formatter={f} />
        <Scatter data={data} fill={BAR} fillOpacity={0.6} {...DRAW} />
        {fit && <Scatter data={fit} line={{ stroke: C1, strokeWidth: 2 }} shape={() => <g />} legendType="none" tooltipType="none" isAnimationActive={false} />}
      </ScatterChart>
    </ChartFrame>
  );
}

/** Categorical slots in fixed order (validated: dark passes all checks; light needs the legend and table view). */
export const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"];

export function GrowthCompareChart({ series, caption }: { series: { name: string; points: Point[] }[]; caption: string }) {
  const data = useMemo(() => {
    const m = new Map<string, Record<string, number | string | null>>();
    series.forEach((s, i) => {
      for (const p of s.points) m.set(p.t, { ...(m.get(p.t) ?? { t: p.t }), [`s${i}`]: p.v });
    });
    return [...m.values()].sort((x, y) => (String(x.t) < String(y.t) ? -1 : 1)) as ({ t: string } & Record<string, number | null>)[];
  }, [series]);
  const { view, control } = useRange(data);
  // Audits differ in dates and frequency, so points are placed by time rather than by row.
  const rows = view.map((d) => ({ ...d, x: Date.parse(d.t) }));
  const { ticks, tickFormatter } = timeAxis(view);
  return (
    <ChartFrame title="Growth of 1" caption={caption} height={360} controls={control} legend={series.map((s, i) => ({ label: s.name, color: SERIES[i] }))}
      table={{ head: ["Date", ...series.map((s) => s.name)], rows: view.map((d) => [d.t.slice(0, 10), ...series.map((_, i) => (d[`s${i}`] == null ? "—" : num(d[`s${i}`] as number, 3)))]) }}>
      <LineChart data={rows} margin={MARGIN}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="x" type="number" scale="time" domain={["dataMin", "dataMax"]} ticks={ticks.map((d) => Date.parse(d))} tickFormatter={(v) => tickFormatter(new Date(Number(v)).toISOString())} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} />
        <YAxis {...yAxis} domain={["auto", "auto"]} tickFormatter={(v) => num(v, 2)} width={56} />
        <Tooltip {...tipStyle} formatter={(v) => num(v as number, 3)} labelFormatter={(v) => new Date(Number(v)).toISOString().slice(0, 10)} />
        <ReferenceLine y={1} stroke={CTX} strokeDasharray="3 3" />
        {series.map((s, i) => (
          <Line key={i} type="linear" dataKey={`s${i}`} name={s.name} stroke={SERIES[i]} strokeWidth={2} dot={false} {...DRAW} connectNulls />
        ))}
      </LineChart>
    </ChartFrame>
  );
}

export function IcByYearChart({ data }: { data: { year: number; n: number; rank_ic: number | null }[] }) {
  const rows = data.filter((d) => d.rank_ic != null);
  return (
    <ChartFrame
      title="Rank IC by calendar year"
      caption="Rank IC within each calendar year (years with at least 10 rows or dates); for a panel, the mean of that year's per-date ICs. Measured on the same rows as the headline skill."
      table={{ head: ["Year", "Rows", "Rank IC"], rows: rows.map((d) => [d.year, d.n, num(d.rank_ic, 3)]) }}
    >
      <BarChart data={rows} margin={MARGIN}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="year" label={{ value: "Year", position: "insideBottom", offset: -10 }} />
        <YAxis {...yAxis} width={56} tickFormatter={(v) => num(v as number, 3)} />
        <ReferenceLine y={0} stroke="var(--muted)" />
        <Tooltip {...tipStyle} cursor={{ fill: "var(--panel2)" }} formatter={(v) => num(v as number, 3)} labelFormatter={(l) => `${l}`} />
        <Bar dataKey="rank_ic" name="Rank IC" radius={[3, 3, 0, 0]} {...DRAW}>
          {rows.map((d) => <Cell key={d.year} fill={(d.rank_ic ?? 0) >= 0 ? BAR : NEG} />)}
        </Bar>
      </BarChart>
    </ChartFrame>
  );
}
