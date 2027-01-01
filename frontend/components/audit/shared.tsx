"use client";

import { CircleAlert, ChevronRight, PanelRightClose, PanelRightOpen, Scale } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import type { AuditResult, Finding, SeverityKey, ThresholdBasis } from "@/lib/api";
import { BASIS_LABEL, SEVERITY_ORDER, WORKFLOW_LABEL, date, pct } from "@/lib/format";
import { LAB_CHECKS } from "@/lib/investigate";
import { LabGlyph, type LabId } from "../glyphs";
import { ScoreRing } from "../motion";
import { OutcomeBadge, SEVERITY_ICON, SeverityBadge, type Metric } from "../ui";

export type R = AuditResult;
export const finite = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);
export const isNeg = (x: unknown): "neg" | undefined => ((finite(x) ?? 0) < 0 ? "neg" : undefined);
export const words = (s: string) => s.replaceAll("_", " ");

export function sortFindings(fs: Finding[]) {
  return [...fs].sort((a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity));
}
export const findingFor = (r: R, id: string) => r.findings.find((f) => f.check_id === id);

const SEV_TEXT: Record<SeverityKey, string> = { critical: "text-critical", high: "text-high", moderate: "text-moderate", low: "text-low", none_detected: "text-ok", unable_to_assess: "text-na" };
export function SeverityIcon({ s, className = "size-4" }: { s: SeverityKey; className?: string }) {
  const Icon = SEVERITY_ICON[s];
  return <Icon className={`shrink-0 ${SEV_TEXT[s]} ${className}`} strokeWidth={1.9} aria-hidden />;
}

/** Splits headline figures into those the engine could compute and the names of those it could not. */
export function splitMetrics(items: (Metric & { raw: unknown })[]) {
  return {
    shown: items.filter((m) => finite(m.raw) != null).map(({ raw: _raw, ...m }) => m),
    missing: items.filter((m) => finite(m.raw) == null).map((m) => m.label),
  };
}

/** Drawdown of closed trades and of trades still open are different measurements, so they are never named alike. */
export const drawdownMetric = (r: R) => {
  const v = r.performance?.timeseries.max_drawdown;
  return { label: r.risk?.open_loss ? "Realised drawdown" : "Max drawdown", raw: v, value: pct(v), tone: "neg" as const, hint: r.risk?.open_loss ? "closed trades only" : undefined };
};
export const openDrawdownMetric = (r: R): (Metric & { raw: unknown })[] => {
  const ol = r.risk?.open_loss;
  if (!ol) return [];
  return [{ label: "Drawdown with open trades", raw: ol.drawdown_including_open, value: pct(ol.drawdown_including_open), tone: "neg", hint: `or worse: ${ol.observed_by?.label || "lower-bound estimate"}` }];
};

/** Stated before the score when the evidence cannot support a conclusion, whatever the checks that ran said. */
export function EvidenceGate({ r, compact = false }: { r: R; compact?: boolean }) {
  const ev = r.scores.evidence;
  if (!ev?.headline) return null;
  if (compact) return <p className="px-4 py-3 text-[12.5px] leading-snug text-ink"><span className="font-semibold text-critical">{ev.headline}. </span>{ev.reasons.join(" ")}</p>;
  return (
    <div role="note" className="mb-5 rounded-md border border-critical/50 bg-critical/10 px-4 py-3.5">
      <p className="flex items-start gap-2 text-[16px] font-semibold leading-snug text-ink"><CircleAlert className="mt-0.5 size-4.5 shrink-0 text-critical" strokeWidth={2} aria-hidden />{ev.headline}</p>
      <ul className="mt-2 space-y-1 text-[13px] leading-snug text-ink">{ev.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
    </div>
  );
}

export function MissingMetrics({ names, why }: { names: string[]; why?: string }) {
  if (!names.length) return null;
  return <p className="mt-2 text-[12.5px] text-muted">Not calculable from this dataset: {names.join(", ")}.{why ? ` ${why}` : ""}</p>;
}

/** The engine's own verdict on the chart above it. */
export function FindingLine({ f, onOpen }: { f?: Finding; onOpen: (id: string) => void }) {
  if (!f) return null;
  return (
    <button type="button" onClick={() => onOpen(f.check_id)} className="group mt-5 flex w-full flex-col gap-2 rounded-md border border-line bg-bg2 px-3.5 py-3 text-left transition-colors hover:border-line-strong sm:flex-row sm:items-start sm:gap-4">
      <SeverityBadge s={f.severity} scope={f.scope} />
      <span className="min-w-0 flex-1 text-[13px] leading-relaxed text-muted"><span className="font-medium text-ink">{f.title}.</span> {f.plain_english}</span>
      <span className="inline-flex shrink-0 items-center gap-0.5 text-[12.5px] text-muted group-hover:text-ink">Evidence<ChevronRight className="size-3.5" strokeWidth={1.75} aria-hidden /></span>
    </button>
  );
}

export function BasisLine({ b }: { b: ThresholdBasis }) {
  const src = b.references.map((r) => r.citation.slice(0, r.citation.indexOf(")") + 1)).join("; ");
  return (
    <p className="flex gap-2 text-[13px] leading-relaxed text-muted">
      <Scale className="mt-0.5 size-4 shrink-0 text-subtle" strokeWidth={1.75} aria-hidden />
      <span>
        <span className="font-medium text-ink">{BASIS_LABEL[b.basis]}.</span> {b.rule}
        {src && <> Sources: {src}.</>}{" "}
        <Link href="/docs#calibration" className="text-accent underline underline-offset-2">How thresholds are set</Link>
      </span>
    </p>
  );
}

export const LAB_META: Record<LabId, { title: string; asks: string }> = {
  analytics: { title: "Strategy Analytics", asks: "What did the strategy actually earn once every figure is recalculated from the raw rows?" },
  risk: { title: "Risk Laboratory", asks: "How bad does it get, how long does it last, and how few periods carry the result?" },
  robustness: { title: "Robustness Laboratory", asks: "Would the result survive different parameters, unseen data, resampled history and higher costs?" },
  bias: { title: "Bias Diagnostics", asks: "What could make this backtest look better than trading would have been?" },
  ml: { title: "Signal Laboratory", asks: "Do the predictions carry skill that remains when leakage and overlapping labels are removed?" },
  data: { title: "Data & Reproducibility", asks: "What went in, what was excluded, and can someone else rebuild this audit?" },
};

export function LabHeader({ id, r }: { id: LabId; r: R }) {
  const m = LAB_META[id];
  const ids = LAB_CHECKS[id];
  const fs = ids ? r.findings.filter((f) => ids.includes(f.check_id)) : id === "bias" ? r.findings : [];
  const n = (pred: (s: SeverityKey) => boolean) => fs.filter((f) => pred(f.severity)).length;
  const tally: [SeverityKey, number, string][] = [
    ["high", n((s) => s === "critical" || s === "high" || s === "moderate"), "moderate or higher"],
    ["low", n((s) => s === "low"), "low"],
    ["none_detected", n((s) => s === "none_detected"), "no issue detected"],
    ["unable_to_assess", n((s) => s === "unable_to_assess"), "unable to assess"],
  ];
  return (
    <header className="relative overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel">
      <div className="ba-grid absolute inset-y-0 right-0 hidden w-1/2 opacity-60 [mask-image:linear-gradient(90deg,transparent,black)] md:block" aria-hidden />
      <LabGlyph id={id} className="absolute -bottom-7 right-6 hidden size-36 text-line-strong xl:block [&_*]:[stroke-width:.5]" />
      <div className="relative flex items-start gap-4 p-4 sm:p-5">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-md border border-line-strong bg-bg2 text-ink"><LabGlyph id={id} className="size-6" /></span>
        <div className="min-w-0">
          <h2 className="text-[18px] font-semibold tracking-[-0.01em] text-ink">{m.title}</h2>
          <p className="mt-0.5 max-w-xl text-[13.5px] leading-relaxed text-muted">{m.asks}</p>
          {fs.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-[12.5px] text-muted">
              {tally.filter(([, c]) => c > 0).map(([s, c, l]) => <li key={s} className="inline-flex items-center gap-1.5"><SeverityIcon s={s} className="size-3.5" /><span className="num font-medium text-ink">{c}</span> {l}</li>)}
            </ul>
          )}
        </div>
      </div>
    </header>
  );
}

/** Laboratory page: main analysis plus a context rail that can be hidden to widen the charts. */
export function LabLayout({ id, r, onOpen, children }: { id: LabId; r: R; onOpen: (id: string) => void; children: ReactNode }) {
  const [rail, setRail] = useState(true);
  useEffect(() => { try { setRail(localStorage.getItem("ba-rail") !== "hidden"); } catch { /* storage blocked */ } }, []);
  const flip = () => setRail((v) => {
    try { localStorage.setItem("ba-rail", v ? "hidden" : "shown"); } catch { /* storage blocked */ }
    return !v;
  });
  const Icon = rail ? PanelRightClose : PanelRightOpen;
  return (
    <div className="space-y-5">
      <LabHeader id={id} r={r} />
      <div className="hidden justify-end xl:-mt-2 xl:flex">
        <button type="button" onClick={flip} aria-expanded={rail} className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[12.5px] text-muted hover:bg-panel2 hover:text-ink">
          <Icon className="size-4" strokeWidth={1.75} aria-hidden />{rail ? "Hide context" : "Show context"}
        </button>
      </div>
      <div className={rail ? "grid gap-5 xl:grid-cols-[minmax(0,1fr)_288px] xl:!mt-2" : "xl:!mt-2"}>
        <div className="min-w-0">{children}</div>
        <div className={rail ? "" : "xl:hidden"}><ContextRail id={id} r={r} onOpen={onOpen} /></div>
      </div>
    </div>
  );
}

function ContextRail({ id, r, onOpen }: { id: LabId; r: R; onOpen: (id: string) => void }) {
  const ids = LAB_CHECKS[id] ?? [];
  const fs = sortFindings(r.findings.filter((f) => ids.includes(f.check_id)));
  const m = r.meta;
  const span = r.performance?.timeseries;
  return (
    <aside aria-label="Audit context" className="mt-5 divide-y divide-line rounded-[var(--radius-card)] border border-line bg-panel xl:sticky xl:top-[4.5rem] xl:mt-0 xl:max-h-[calc(100vh-6rem)] xl:overflow-y-auto">
      <div className="flex items-center gap-4 p-4">
        <ScoreRing score={r.scores.composite} outcome={r.scores.outcome_label} size={68} stroke={5} compact muted={!!r.scores.evidence?.headline} />
        <div className="min-w-0"><OutcomeBadge label={r.scores.outcome_label} /><p className="mt-1.5 text-[12px] leading-snug text-muted">Verdict of the whole audit, <span className="num">{Math.round(r.scores.coverage * 100)}%</span> coverage</p></div>
      </div>
      <EvidenceGate r={r} compact />
      {r.scores.notice && <p className="px-4 py-3 text-[12.5px] leading-snug text-ink"><span className="font-medium text-moderate">Not checked. </span>{r.scores.notice}</p>}
      {fs.length > 0 && (
        <div className="p-2">
          <h3 className="px-2 pb-1 pt-2 text-[12.5px] font-medium text-muted">Findings behind this page</h3>
          <ul>
            {fs.map((f) => (
              <li key={f.check_id}>
                <button type="button" onClick={() => onOpen(f.check_id)} className="flex w-full items-start gap-2.5 rounded-md px-2 py-2 text-left text-[13px] leading-snug text-ink hover:bg-panel2">
                  <SeverityIcon s={f.severity} className="mt-px size-4" /><span className="min-w-0">{f.title}<span className="block text-[12px] text-muted">{f.severity_label}</span></span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <dl className="space-y-2 p-4 text-[12.5px]">
        {([["Workflow", WORKFLOW_LABEL[m.workflow] ?? m.workflow], ["Period", `${date(String(span?.start ?? r.ml?.start ?? ""))} to ${date(String(span?.end ?? r.ml?.end ?? ""))}`], ["Verification", words(m.verification_level)],
          ["Dataset", `${m.dataset_fingerprint_sha256?.slice(0, 12) ?? "—"}…`], ["Config", `${m.config_hash_sha256.slice(0, 12)}…`], ["Engine / seed", `${m.engine_version} / ${m.seed}`]] as [string, string][]).map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-3"><dt className="shrink-0 text-muted">{k}</dt><dd className="fig min-w-0 text-right text-ink">{v}</dd></div>
        ))}
      </dl>
    </aside>
  );
}
