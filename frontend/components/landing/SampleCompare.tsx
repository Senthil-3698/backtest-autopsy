"use client";

import { FlaskConical } from "lucide-react";
import { useState } from "react";
import { SEVERITY_META, SEVERITY_ORDER, WORKFLOW_LABEL, num, pct } from "@/lib/format";
import { useGallery } from "@/lib/useGallery";
import { ScoreRing } from "../motion";
import { OutcomeBadge, SeverityBadge, Skeleton, inputCls } from "../ui";
import { MiniChart } from "./MiniChart";
import { short, type GallerySample } from "./SampleGallery";

const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
const BAR: Record<string, string> = { critical: "bg-critical", high: "bg-high", moderate: "bg-moderate", low: "bg-low", none_detected: "bg-ok", unable_to_assess: "ba-hatch" };

function Side({ s, options, onPick, label }: { s: GallerySample; options: GallerySample[]; onPick: (id: string) => void; label: string }) {
  const total = SEVERITY_ORDER.reduce((a, k) => a + (s.counts[k] ?? 0), 0) || 1;
  return (
    <div className="min-w-0 p-4 sm:p-6">
      <select aria-label={label} value={s.id} onChange={(e) => onPick(e.target.value)} className={`${inputCls} font-medium`}>{options.map((o) => <option key={o.id} value={o.id}>{cap(short(o.title))}</option>)}</select>
      <p className="mt-2 text-[12.5px] text-muted">{WORKFLOW_LABEL[s.workflow] ?? s.workflow}</p>
      <div className="mt-4 h-[96px]">{s.series ? <MiniChart series={s.series} height={96} /> : <p className="flex h-full items-center rounded-md border border-dashed border-line-strong px-4 text-[13px] text-muted">No equity or IC curve exists for this audit.</p>}</div>
      <p className="mt-2 text-[12px] text-muted">{s.series ? `${s.series.label}${s.series.kind === "equity" ? ", growth of 1" : ""}` : "\u00a0"}</p>
      <dl className="mt-4 grid grid-cols-3 gap-3 border-y border-line py-3.5">
        {(s.stats ? [["Total return", pct(s.stats.total_return, 1)], ["Sharpe", num(s.stats.sharpe)], ["Max drawdown", pct(s.stats.max_drawdown, 1)]] : [["Total return", "n/a"], ["Sharpe", "n/a"], ["Max drawdown", "n/a"]]).map(([k, v]) => <div key={k} className="min-w-0"><dt className="truncate text-[12px] text-muted">{k}</dt><dd className="fig mt-0.5 text-[16px] font-medium text-ink">{v}</dd></div>)}
      </dl>
      <div className="mt-5 flex min-h-[84px] items-center gap-4">
        <ScoreRing key={s.id} score={s.composite} outcome={s.outcome_label} size={76} stroke={6} compact />
        <div className="min-w-0"><OutcomeBadge label={s.outcome_label} /><p className="mt-1.5 text-[13px] leading-snug text-muted">{s.outcome_reason}</p></div>
      </div>
      <div className="mt-5 flex h-2.5 gap-[2px]" role="img" aria-label={SEVERITY_ORDER.filter((k) => s.counts[k]).map((k) => `${s.counts[k]} ${SEVERITY_META[k].short}`).join(", ")}>
        {SEVERITY_ORDER.filter((k) => s.counts[k]).map((k) => <span key={k} className={BAR[k]} style={{ width: `${(s.counts[k] / total) * 100}%` }} />)}
      </div>
      <ul className="mt-4 space-y-2.5">
        {s.findings.map((f) => <li key={f.title} className="flex items-start justify-between gap-3 text-[13px] text-ink"><span className="min-w-0 pt-0.5">{f.title}</span><SeverityBadge s={f.severity} /></li>)}
        {!s.findings.length && <li className="text-[13px] text-muted">No moderate or higher concern within the tested scope.</li>}
      </ul>
    </div>
  );
}

/** Any two of the nine precomputed sample audits next to each other. */
export function SampleCompare() {
  const g = useGallery();
  const [a, setA] = useState("high-turnover");
  const [b, setB] = useState("robust-trend");
  const all = Object.values(g);
  if (!g[a] || !g[b]) return <Skeleton className="h-[520px]" />;
  return (
    <div className="overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel">
      <div className="grid divide-y divide-line md:grid-cols-2 md:divide-x md:divide-y-0">
        <Side s={g[a]} options={all} onPick={setA} label="First audit" />
        <Side s={g[b]} options={all} onPick={setB} label="Second audit" />
      </div>
      <p className="flex items-center gap-2 border-t border-line bg-bg2 px-4 py-2.5 text-[12.5px] text-muted sm:px-6"><FlaskConical className="size-3.5 shrink-0 text-moderate" strokeWidth={2} aria-hidden />Real engine output on synthetic data. None of it is market or investment performance.</p>
    </div>
  );
}
