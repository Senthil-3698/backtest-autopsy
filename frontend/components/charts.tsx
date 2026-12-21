"use client";

import { ChartLine, Table2 } from "lucide-react";
import { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Hist, Point } from "@/lib/api";
import { num, pct } from "@/lib/format";

const C1 = "var(--chart-1)";
const CTX = "var(--chart-ctx)";
const NEG = "var(--chart-neg)";
const GRID = "var(--chart-grid)";

const tipStyle = {
  contentStyle: { background: "var(--panel)", border: "1px solid var(--line)", borderRadius: 10, fontSize: 12.5, color: "var(--ink)", padding: "8px 12px", boxShadow: "0 8px 24px rgb(0 0 0 / 0.08)" },
  labelStyle: { color: "var(--muted)", marginBottom: 4 },
  itemStyle: { color: "var(--ink)", padding: 0 },
};

const yearTick = (t: string) => String(t).slice(0, 4);

/** One tick at the first point of each calendar year (thinned to at most ~12 ticks). */
function yearTicks(data: { t: string }[]): string[] {
  const firsts: string[] = [];
  let last = "";
  for (const d of data) {
    const y = d.t.slice(0, 4);
    if (y !== last) {
      firsts.push(d.t);
      last = y;
    }
  }
  const step = Math.ceil(firsts.length / 12);
  return firsts.filter((_, i) => i % step === 0);
}

function merge(a: Point[], b?: Point[]) {
  const m = new Map<string, { t: string; a?: number | null; b?: number | null }>();
  for (const p of a) m.set(p.t, { t: p.t, a: p.v });
  for (const p of b ?? []) m.set(p.t, { ...(m.get(p.t) ?? { t: p.t }), b: p.v });
  return [...m.values()].sort((x, y) => (x.t < y.t ? -1 : 1));
}

export function ChartFrame({ title, caption, children, height = 240, table }: { title: string; caption?: string; children: React.ReactNode; height?: number; table?: { head: string[]; rows: (string | number)[][] } }) {
  const [showTable, setShowTable] = useState(false);
  return (
    <figure className="min-w-0">
      <figcaption className="mb-4 flex items-center justify-between gap-3">
        <span className="text-[15px] font-medium tracking-[-0.01em] text-ink">{title}</span>
        {table && (
          <button type="button" onClick={() => setShowTable((s) => !s)} className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-[12.5px] text-muted transition-colors hover:bg-panel2 hover:text-ink">
            {showTable ? <ChartLine className="size-3.5" strokeWidth={1.75} aria-hidden /> : <Table2 className="size-3.5" strokeWidth={1.75} aria-hidden />}
            {showTable ? "Show chart" : "Show data table"}
          </button>
        )}
      </figcaption>
      {showTable && table ? (
        <div className="scroll-x max-h-[320px] overflow-auto rounded-lg border border-line">
          <table className="w-full text-[12px]">
            <thead className="sticky top-0 bg-panel2">
              <tr>{table.head.map((h) => <th key={h} className="px-3 py-2 text-left font-medium text-muted">{h}</th>)}</tr>
            </thead>
            <tbody>
              {table.rows.map((r, i) => (
                <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="num px-3 py-1.5">{c}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div style={{ height }} className="w-full">
          <ResponsiveContainer width="100%" height="100%">{children as React.ReactElement}</ResponsiveContainer>
        </div>
      )}
      {caption && <p className="mt-3 text-[12.5px] leading-relaxed text-muted">{caption}</p>}
    </figure>
  );
}

export function EquityChart({ equity, benchmark, benchLabel = "Benchmark" }: { equity: Point[]; benchmark?: Point[]; benchLabel?: string }) {
  const data = useMemo(() => merge(equity, benchmark), [equity, benchmark]);
  return (
    <ChartFrame
      title="Equity curve"
      caption={benchmark ? `Strategy vs ${benchLabel.toLowerCase()} on the same starting capital (currency units).` : "Equity in currency units."}
      table={{ head: ["Date", "Strategy", ...(benchmark ? [benchLabel] : [])], rows: data.map((d) => [d.t.slice(0, 10), num(d.a, 0), ...(benchmark ? [num(d.b, 0)] : [])]) }}
    >
      <LineChart data={data} margin={{ top: 4, right: 8, bottom: 16, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="t" ticks={yearTicks(data)} tickFormatter={yearTick} minTickGap={16} label={{ value: "Date", position: "insideBottom", offset: -10 }} />
        <YAxis tickFormatter={(v) => num(v, 0)} width={72} label={{ value: "Equity", angle: -90, position: "insideLeft", offset: 0 }} />
        <Tooltip {...tipStyle} formatter={(v) => num(v as number, 0)} labelFormatter={(l) => String(l).slice(0, 10)} />
        {benchmark && <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} verticalAlign="top" height={24} />}
        <Line type="linear" dataKey="a" name="Strategy" stroke={C1} strokeWidth={2} dot={false} isAnimationActive={false} connectNulls />
        {benchmark && <Line type="linear" dataKey="b" name={benchLabel} stroke={CTX} strokeWidth={1.5} dot={false} isAnimationActive={false} connectNulls />}
      </LineChart>
    </ChartFrame>
  );
}

export function DrawdownChart({ data }: { data: Point[] }) {
  return (
    <ChartFrame title="Drawdown from running peak" caption="Percentage decline of equity from its previous high." table={{ head: ["Date", "Drawdown"], rows: data.map((d) => [d.t.slice(0, 10), pct(d.v)]) }}>
      <AreaChart data={data} margin={{ top: 4, right: 8, bottom: 16, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="t" ticks={yearTicks(data)} tickFormatter={yearTick} minTickGap={16} label={{ value: "Date", position: "insideBottom", offset: -10 }} />
        <YAxis tickFormatter={(v) => pct(v, 0)} width={56} label={{ value: "Drawdown", angle: -90, position: "insideLeft" }} />
        <Tooltip {...tipStyle} formatter={(v) => pct(v as number)} labelFormatter={(l) => String(l).slice(0, 10)} />
        <Area type="linear" dataKey="v" name="Drawdown" stroke={NEG} fill={NEG} fillOpacity={0.18} strokeWidth={1.5} isAnimationActive={false} />
      </AreaChart>
    </ChartFrame>
  );
}

export function SeriesChart({ title, data, ylabel, caption, percent = false, zero = true }: { title: string; data: Point[]; ylabel: string; caption?: string; percent?: boolean; zero?: boolean }) {
  const f = (v: number) => (percent ? pct(v, 1) : num(v));
  return (
    <ChartFrame title={title} caption={caption} table={{ head: ["Date", ylabel], rows: data.map((d) => [d.t.slice(0, 10), f(d.v ?? NaN)]) }}>
      <LineChart data={data} margin={{ top: 4, right: 8, bottom: 16, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="t" ticks={yearTicks(data)} tickFormatter={yearTick} minTickGap={16} label={{ value: "Date", position: "insideBottom", offset: -10 }} />
        <YAxis tickFormatter={f} width={56} label={{ value: ylabel, angle: -90, position: "insideLeft" }} />
        {zero && <ReferenceLine y={0} stroke="var(--muted)" strokeDasharray="3 3" />}
        <Tooltip {...tipStyle} formatter={(v) => f(v as number)} labelFormatter={(l) => String(l).slice(0, 10)} />
        <Line type="linear" dataKey="v" name={ylabel} stroke={C1} strokeWidth={2} dot={false} isAnimationActive={false} connectNulls={false} />
      </LineChart>
    </ChartFrame>
  );
}

export function Histogram({ title, hist, xlabel, scale = 100, unit = "%", caption }: { title: string; hist: Hist; xlabel: string; scale?: number; unit?: string; caption?: string }) {
  const data = hist.counts.map((c, i) => {
    const lo = hist.edges[i] * scale;
    const hi = hist.edges[i + 1] * scale;
    return { mid: (lo + hi) / 2, label: `${lo.toFixed(2)} to ${hi.toFixed(2)}${unit}`, count: c, neg: hi <= 0 };
  });
  return (
    <ChartFrame title={title} caption={caption} table={{ head: ["Bin", "Count"], rows: data.map((d) => [d.label, d.count]) }}>
      <BarChart data={data} margin={{ top: 4, right: 8, bottom: 16, left: 8 }} barCategoryGap={1}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="mid" tickFormatter={(v) => `${Number(v).toFixed(1)}${unit}`} minTickGap={30} label={{ value: xlabel, position: "insideBottom", offset: -10 }} />
        <YAxis width={48} allowDecimals={false} label={{ value: "Count", angle: -90, position: "insideLeft" }} />
        <Tooltip {...tipStyle} cursor={{ fill: "var(--panel2)" }} labelFormatter={(_, p) => (p?.[0]?.payload as { label: string } | undefined)?.label ?? ""} formatter={(v) => [v as number, "Count"]} />
        <Bar dataKey="count" fill={C1} radius={[3, 3, 0, 0]} isAnimationActive={false} />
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
      <LineChart data={data} margin={{ top: 4, right: 12, bottom: 16, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="bps" type="number" domain={[0, "dataMax"]} label={{ value: "Additional cost per side (bps)", position: "insideBottom", offset: -10 }} />
        <YAxis tickFormatter={f} width={72} label={{ value: label, angle: -90, position: "insideLeft" }} />
        <ReferenceLine y={0} stroke={NEG} strokeDasharray="4 3" />
        {breakEven != null && breakEven > 0 && breakEven <= (data.at(-1)?.bps ?? 0) && metric === "net_profit" && (
          <ReferenceLine x={breakEven} stroke="var(--high)" strokeDasharray="4 3" label={{ value: `break-even ≈ ${breakEven.toFixed(1)} bps`, position: "top", fill: "var(--muted)", fontSize: 11 }} />
        )}
        <Tooltip {...tipStyle} formatter={(v) => f(v as number)} labelFormatter={(l) => `+${l} bps per side`} />
        <Line type="linear" dataKey={metric} name={label} stroke={C1} strokeWidth={2} dot={{ r: 4, fill: C1, stroke: "var(--panel)", strokeWidth: 2 }} isAnimationActive={false} />
      </LineChart>
    </ChartFrame>
  );
}

export function WalkForwardChart({ data }: { data: { fold: number; is_sharpe: number; oos_sharpe: number }[] }) {
  return (
    <ChartFrame
      title="Walk-forward: in-sample vs out-of-sample Sharpe"
      caption="For each fold, parameters were chosen on past data only (in-sample), then evaluated on the next unseen segment."
      table={{ head: ["Fold", "In-sample", "Out-of-sample"], rows: data.map((d) => [d.fold, num(d.is_sharpe), num(d.oos_sharpe)]) }}
    >
      <BarChart data={data} margin={{ top: 4, right: 8, bottom: 16, left: 8 }} barGap={2}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="fold" label={{ value: "Fold", position: "insideBottom", offset: -10 }} />
        <YAxis width={48} label={{ value: "Sharpe", angle: -90, position: "insideLeft" }} />
        <ReferenceLine y={0} stroke="var(--muted)" />
        <Tooltip {...tipStyle} cursor={{ fill: "var(--panel2)" }} formatter={(v) => num(v as number)} labelFormatter={(l) => `Fold ${l}`} />
        <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} verticalAlign="top" height={24} />
        <Bar dataKey="is_sharpe" name="In-sample (selected)" fill={CTX} radius={[3, 3, 0, 0]} isAnimationActive={false} />
        <Bar dataKey="oos_sharpe" name="Out-of-sample" fill={C1} radius={[3, 3, 0, 0]} isAnimationActive={false} />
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

export function Heatmap({ cells, xName, yName, valueLabel, chosen, chosenLabel = "the configured parameter set" }: { cells: { x: number; y: number | null; sharpe: number | null; n?: number }[]; xName: string; yName: string | null; valueLabel: string; chosen?: Record<string, number>; chosenLabel?: string }) {
  const xs = [...new Set(cells.map((c) => c.x))].sort((a, b) => a - b);
  const ys = [...new Set(cells.map((c) => c.y ?? 0))].sort((a, b) => b - a);
  const lim = Math.max(...cells.map((c) => Math.abs(c.sharpe ?? 0)), 0.01);
  const cell = (x: number, y: number) => cells.find((c) => c.x === x && (c.y ?? 0) === y);
  const [hover, setHover] = useState<string | null>(null);
  return (
    <figure>
      <figcaption className="mb-4 text-[15px] font-medium tracking-[-0.01em] text-ink">{valueLabel} across the parameter grid</figcaption>
      <div className="overflow-x-auto">
        <table className="border-separate" style={{ borderSpacing: 2 }}>
          <tbody>
            {ys.map((y) => (
              <tr key={y}>
                <th className="num pr-2 text-right text-[12px] font-normal text-muted">{yName ? y : ""}</th>
                {xs.map((x) => {
                  const c = cell(x, y);
                  const v = c?.sharpe ?? null;
                  const isChosen = chosen && chosen[xName] === x && (yName == null || chosen[yName] === y);
                  const key = `${x}-${y}`;
                  return (
                    <td
                      key={key}
                      tabIndex={0}
                      onMouseEnter={() => setHover(key)}
                      onMouseLeave={() => setHover(null)}
                      onFocus={() => setHover(key)}
                      onBlur={() => setHover(null)}
                      title={`${xName}=${x}${yName ? `, ${yName}=${y}` : ""}: ${c ? `${valueLabel} ${num(v)}` : "not in the grid"}${c?.n && c.n > 1 ? ` (median of ${c.n} variants)` : ""}`}
                      className={`num h-9 min-w-[52px] rounded-[4px] px-1 text-center text-[12px] ${isChosen ? "outline outline-2 outline-ink" : ""} ${hover === key ? "ring-2 ring-accent" : ""}`}
                      style={{ background: divColor(v, lim), color: "var(--ink)" }}
                    >
                      {!c ? "—" : v == null ? "n/a" : v.toFixed(2)}
                    </td>
                  );
                })}
              </tr>
            ))}
            <tr>
              <th />
              {xs.map((x) => <th key={x} className="num pt-1 text-[12px] font-normal text-muted">{x}</th>)}
            </tr>
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[12.5px] leading-relaxed text-muted">
        Columns: {xName}{yName ? `; rows: ${yName}` : ""}. Blue = positive, terracotta = negative, grey ≈ 0. The outlined cell is {chosenLabel}.
      </p>
    </figure>
  );
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function MonthlyReturns({ data }: { data: { year: number; month: number; return: number }[] }) {
  const years = [...new Set(data.map((d) => d.year))].sort();
  const lim = Math.max(...data.map((d) => Math.abs(d.return)), 0.001);
  const yearly = (y: number) => data.filter((d) => d.year === y).reduce((a, d) => a * (1 + d.return), 1) - 1;
  return (
    <figure>
      <figcaption className="mb-4 text-[15px] font-medium tracking-[-0.01em] text-ink">Monthly returns</figcaption>
      <div className="overflow-x-auto">
        <table className="w-full border-separate text-[12px]" style={{ borderSpacing: 2 }}>
          <thead>
            <tr className="text-muted">
              <th className="text-left font-normal">Year</th>
              {MONTHS.map((m) => <th key={m} className="font-normal">{m}</th>)}
              <th className="font-normal">Year</th>
            </tr>
          </thead>
          <tbody>
            {years.map((y) => (
              <tr key={y}>
                <td className="num pr-1 text-muted">{y}</td>
                {MONTHS.map((_, i) => {
                  const d = data.find((x) => x.year === y && x.month === i + 1);
                  return (
                    <td key={i} className="num h-6 rounded-[4px] text-center" style={{ background: d ? divColor(d.return, lim) : "transparent" }} title={d ? `${MONTHS[i]} ${y}: ${pct(d.return)}` : undefined}>
                      {d ? (d.return * 100).toFixed(1) : ""}
                    </td>
                  );
                })}
                <td className="num pl-1 text-right font-medium">{pct(yearly(y), 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[12.5px] leading-relaxed text-muted">Values in %. Blue = gain, terracotta = loss.</p>
    </figure>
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
  return (
    <ChartFrame title="Growth of 1" caption={caption}
      table={{ head: ["Date", ...series.map((s) => s.name)], rows: data.map((d) => [d.t.slice(0, 10), ...series.map((_, i) => (d[`s${i}`] == null ? "—" : num(d[`s${i}`] as number, 3)))]) }}>
      <LineChart data={data} margin={{ top: 4, right: 8, bottom: 16, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="t" ticks={yearTicks(data)} tickFormatter={yearTick} minTickGap={16} label={{ value: "Date", position: "insideBottom", offset: -10 }} />
        <YAxis domain={["auto", "auto"]} tickFormatter={(v) => num(v, 2)} width={56} label={{ value: "Growth of 1", angle: -90, position: "insideLeft" }} />
        <Tooltip {...tipStyle} formatter={(v) => num(v as number, 3)} labelFormatter={(l) => String(l).slice(0, 10)} />
        <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} verticalAlign="top" height={24} />
        <ReferenceLine y={1} stroke={CTX} strokeDasharray="3 3" />
        {series.map((s, i) => (
          <Line key={i} type="linear" dataKey={`s${i}`} name={s.name} stroke={SERIES[i]} strokeWidth={2} dot={false} isAnimationActive={false} connectNulls />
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
      height={220}
    >
      <BarChart data={rows} margin={{ top: 4, right: 8, bottom: 16, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="year" label={{ value: "Year", position: "insideBottom", offset: -10 }} />
        <YAxis width={56} tickFormatter={(v) => num(v as number, 3)} label={{ value: "Rank IC", angle: -90, position: "insideLeft" }} />
        <ReferenceLine y={0} stroke="var(--muted)" />
        <Tooltip {...tipStyle} cursor={{ fill: "var(--panel2)" }} formatter={(v) => num(v as number, 3)} labelFormatter={(l) => `${l}`} />
        <Bar dataKey="rank_ic" name="Rank IC" radius={[3, 3, 0, 0]} isAnimationActive={false}>
          {rows.map((d) => <Cell key={d.year} fill={(d.rank_ic ?? 0) >= 0 ? C1 : NEG} />)}
        </Bar>
      </BarChart>
    </ChartFrame>
  );
}
