"use client";

import { Download, FlaskConical, Maximize2, Play, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { ScoreRing } from "@/components/motion";
import { useSampleRun } from "@/components/SampleRunner";
import { ErrorBox } from "@/components/ui";
import { num, OUTCOME_CLS, pct, SEVERITY_META, SEVERITY_ORDER, WORKFLOW_LABEL } from "@/lib/format";
import type { SeverityKey } from "@/lib/api";
import { EASE } from "@/lib/landing";
import { CopyButton } from "./CopyButton";
import { chartValues, fmtChart, MiniChart, type GallerySeries } from "./MiniChart";
import { PillTabs } from "./Tabs";

export interface GallerySample {
  id: string;
  title: string;
  description: string;
  kind: string;
  workflow: string;
  category: "strategy" | "portfolio" | "trades" | "returns" | "ml";
  filename: string;
  has_membership: boolean;
  config: Record<string, unknown>;
  synthetic: boolean;
  outcome_label: string;
  outcome_reason: string;
  composite: number | null;
  coverage: number;
  counts: Record<SeverityKey, number>;
  stats: { total_return: number; sharpe: number; max_drawdown: number } | null;
  findings: { title: string; severity: SeverityKey }[];
  series: GallerySeries | null;
}

interface Gallery { engine_version: string; note: string; samples: GallerySample[] }

const FILTERS = [
  ["all", "All"], ["strategy", "Strategies"], ["portfolio", "Portfolios"], ["trades", "Trades"], ["returns", "Returns"], ["ml", "ML signals"],
] as const;
type Filter = (typeof FILTERS)[number][0];

const short = (t: string) => t.replace(/^Synthetic: /, "");

function Stats({ s }: { s: GallerySample }) {
  const items: [string, string][] = s.stats
    ? [["Total return", pct(s.stats.total_return, 1)], ["Sharpe", num(s.stats.sharpe)], ["Max drawdown", pct(s.stats.max_drawdown, 1)]]
    : [["Coverage", pct(s.coverage, 0)], ["Concerns", String((s.counts.critical ?? 0) + (s.counts.high ?? 0) + (s.counts.moderate ?? 0))], ["Checks", String(SEVERITY_ORDER.reduce((a, k) => a + (s.counts[k] ?? 0), 0))]];
  return (
    <dl className="grid grid-cols-3 gap-2">
      {items.map(([k, v]) => (
        <div key={k} className="min-w-0"><dt className="truncate text-[11.5px] text-subtle">{k}</dt><dd className="num mt-0.5 text-[14px] font-medium text-ink">{v}</dd></div>
      ))}
    </dl>
  );
}

export function SampleGallery() {
  const [data, setData] = useState<Gallery | null>(null);
  const [loadErr, setLoadErr] = useState(false);
  const [filter, setFilter] = useState<Filter>("all");
  const [open, setOpen] = useState<GallerySample | null>(null);
  const { run, busy, error } = useSampleRun();

  useEffect(() => {
    fetch("/gallery.json").then((r) => (r.ok ? r.json() : Promise.reject())).then(setData).catch(() => setLoadErr(true));
  }, []);

  if (loadErr) return <ErrorBox>The sample gallery could not be loaded. Reload the page to try again.</ErrorBox>;
  if (!data) return <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="ba-skeleton h-72 rounded-2xl" />)}</div>;

  const shown = data.samples.filter((s) => filter === "all" || s.category === filter);
  return (
    <div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <PillTabs id="gallery" label="Filter samples" size="sm" value={filter} onChange={setFilter}
          items={FILTERS.map(([v, l]) => ({ value: v, label: l }))} />
        <p className="text-[12.5px] text-subtle">Precomputed by engine <span className="num">v{data.engine_version}</span>. Running one repeats it live.</p>
      </div>
      {error && <div className="mt-4"><ErrorBox>{error}</ErrorBox></div>}
      <div id="gallery-panel" role="tabpanel" aria-labelledby={`gallery-tab-${filter}`} className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <AnimatePresence mode="popLayout" initial={false}>
          {shown.map((s) => (
            <motion.article layout key={s.id} data-sample={s.id} initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.97 }}
              transition={{ duration: 0.3, ease: EASE }}
              className="flex flex-col rounded-2xl border border-line bg-panel p-5 transition-colors hover:border-line-strong">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-[12px] text-muted">{WORKFLOW_LABEL[s.workflow] ?? s.workflow}</span>
                <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-moderate/10 px-2 py-0.5 text-[11.5px] font-medium text-moderate"><FlaskConical className="size-3" strokeWidth={2} aria-hidden />Synthetic</span>
              </div>
              <h3 className="mt-3 text-[15.5px] font-medium tracking-[-0.01em] text-ink">{short(s.title)}</h3>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <span className={`rounded-full px-2.5 py-0.5 text-[12px] font-medium ${OUTCOME_CLS[s.outcome_label] ?? ""}`}>{s.outcome_label}</span>
                {s.composite !== null && <span className="num text-[12.5px] text-muted">{s.composite} / 100</span>}
              </div>
              <div className="mt-4 h-14">
                {s.series ? <MiniChart series={s.series} /> : <p className="flex h-full items-center rounded-lg border border-dashed border-line px-3 text-[12.5px] text-subtle">No chart: this audit found no usable predictions to plot.</p>}
              </div>
              {s.series && <p className="mt-1.5 text-[11.5px] text-subtle">{s.series.label}{s.series.kind === "equity" ? " (growth of 1)" : ""}, {s.series.start.slice(0, 4)} to {s.series.end.slice(0, 4)}</p>}
              <div className="mt-4 border-t border-line pt-4"><Stats s={s} /></div>
              <div className="mt-5 flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => run(s.id)} disabled={busy !== null}
                  className="inline-flex h-9 items-center gap-2 rounded-full bg-ink px-4 text-[13px] font-medium text-bg transition-opacity hover:opacity-90 disabled:opacity-50">
                  <Play className="size-3.5" strokeWidth={2} aria-hidden />{busy === s.id ? "Starting…" : "Run autopsy"}
                </button>
                <button type="button" onClick={() => setOpen(s)} aria-haspopup="dialog"
                  className="inline-flex h-9 items-center gap-2 rounded-full border border-line-strong px-3.5 text-[13px] text-ink transition-colors hover:bg-panel2">
                  <Maximize2 className="size-3.5" strokeWidth={1.75} aria-hidden />Inspect<span className="sr-only"> {short(s.title)}</span>
                </button>
              </div>
            </motion.article>
          ))}
        </AnimatePresence>
      </div>
      <p className="mt-4 text-[12.5px] text-subtle">{data.note}</p>
      <InspectDialog sample={open} onClose={() => setOpen(null)} onRun={run} busy={busy} error={error} />
    </div>
  );
}

function InspectDialog({ sample, onClose, onRun, busy, error }: { sample: GallerySample | null; onClose: () => void; onRun: (id: string) => void; busy: string | null; error: string | null }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (sample && !d.open) d.showModal();
    if (!sample && d.open) d.close();
  }, [sample]);

  const s = sample;
  const config = s ? JSON.stringify(s.config, null, 2) : "";
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }} aria-labelledby="inspect-title"
      className="m-auto max-h-[min(92dvh,900px)] w-[min(100vw-1.5rem,880px)] overflow-hidden rounded-2xl border border-line bg-panel p-0 text-ink shadow-2xl backdrop:bg-black/60 backdrop:backdrop-blur-sm">
      {s && (
        <div className="flex max-h-[min(92dvh,900px)] flex-col">
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4 sm:px-6">
            <div className="min-w-0">
              <p className="text-[12px] text-muted">{WORKFLOW_LABEL[s.workflow] ?? s.workflow}</p>
              <h2 id="inspect-title" className="mt-0.5 text-[18px] font-medium tracking-[-0.015em]">{short(s.title)}</h2>
            </div>
            <button type="button" onClick={onClose} aria-label="Close" className="inline-flex size-9 shrink-0 items-center justify-center rounded-full text-muted hover:bg-panel2 hover:text-ink">
              <X className="size-4.5" strokeWidth={1.75} aria-hidden />
            </button>
          </div>
          <div className="overflow-y-auto px-5 py-5 sm:px-6">
            <p className="flex items-start gap-2 rounded-xl border border-moderate/30 bg-moderate/8 px-3.5 py-2.5 text-[13px] text-ink">
              <FlaskConical className="mt-0.5 size-4 shrink-0 text-moderate" strokeWidth={1.75} aria-hidden />
              <span><b className="font-medium">Synthetic data.</b> Generated to demonstrate the audit. It does not represent real market or investment performance.</span>
            </p>
            <p className="mt-4 text-[13.5px] leading-relaxed text-muted">{s.description}</p>

            <div className="mt-5 grid gap-5 md:grid-cols-[auto_1fr]">
              <div className="flex items-center gap-4 md:flex-col md:items-start">
                <ScoreRing score={s.composite} outcome={s.outcome_label} size={112} stroke={8} />
                <div>
                  <span className={`inline-block rounded-full px-2.5 py-0.5 text-[12px] font-medium ${OUTCOME_CLS[s.outcome_label] ?? ""}`}>{s.outcome_label}</span>
                  <p className="mt-1.5 max-w-[16rem] text-[12.5px] leading-snug text-muted">{s.outcome_reason}</p>
                  <p className="num mt-1 text-[12px] text-subtle">Coverage {pct(s.coverage, 0)}</p>
                </div>
              </div>
              <div className="min-w-0">
                {s.series ? (
                  <figure>
                    <figcaption className="text-[12.5px] text-muted">{s.series.label}{s.series.kind === "equity" ? " (growth of 1)" : ""}, {s.series.start} to {s.series.end}. {s.series.dates.length} of {s.series.n_source} chart points. Hover to read values.</figcaption>
                    <MiniChart series={s.series} height={150} interactive className="mt-14" />
                    <details className="mt-3 text-[12.5px]">
                      <summary className="cursor-pointer text-muted hover:text-ink">Show as a table</summary>
                      <div className="mt-2 max-h-48 overflow-y-auto rounded-lg border border-line">
                        <table className="w-full text-left">
                          <thead className="sticky top-0 bg-panel2 text-muted"><tr><th className="px-3 py-1.5 font-medium">Date</th><th className="px-3 py-1.5 text-right font-medium">{s.series.kind === "equity" ? "Growth of 1" : "Cumulative IC"}</th></tr></thead>
                          <tbody>{chartValues(s.series).map((v, i) => <tr key={i} className="border-t border-line"><td className="num px-3 py-1">{s.series!.dates[i]}</td><td className="num px-3 py-1 text-right">{fmtChart(s.series!, v)}</td></tr>)}</tbody>
                        </table>
                      </div>
                    </details>
                  </figure>
                ) : <p className="text-[13px] text-muted">No equity or IC series: the leaky signal&apos;s audit is about its features and labels, see the findings.</p>}
              </div>
            </div>

            <div className="mt-6 grid gap-5 md:grid-cols-2">
              <div>
                <h3 className="text-[13px] font-medium">Findings by severity</h3>
                <ul className="mt-2 flex flex-wrap gap-1.5">
                  {SEVERITY_ORDER.filter((k) => s.counts[k]).map((k) => (
                    <li key={k} className={`num rounded-full px-2.5 py-0.5 text-[12px] ${SEVERITY_META[k].cls}`}>{s.counts[k]} {SEVERITY_META[k].short}</li>
                  ))}
                </ul>
                {s.findings.length > 0 ? (
                  <ul className="mt-3 divide-y divide-line border-y border-line">
                    {s.findings.map((f) => (
                      <li key={f.title} className="flex items-center justify-between gap-3 py-2 text-[13px]">
                        <span className="min-w-0 text-ink">{f.title}</span>
                        <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11.5px] ${SEVERITY_META[f.severity].cls}`}>{SEVERITY_META[f.severity].short}</span>
                      </li>
                    ))}
                  </ul>
                ) : <p className="mt-3 text-[13px] text-muted">No moderate or higher concerns. The low concerns and every other check are in the full report.</p>}
              </div>
              <div className="min-w-0">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-[13px] font-medium">Audit configuration</h3>
                  <CopyButton text={config} label="Copy JSON" />
                </div>
                <pre className="code mt-2 max-h-56 overflow-auto rounded-xl border border-line bg-bg p-3 text-[12px] leading-relaxed text-muted" tabIndex={0} aria-label="Configuration JSON">{config}</pre>
              </div>
            </div>
          </div>
          {error && <div className="px-5 pt-3 sm:px-6"><ErrorBox>{error}</ErrorBox></div>}
          <div className="flex flex-col-reverse gap-2 border-t border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-end sm:px-6">
            <a href={`/api/v1/samples/${s.id}/csv`} className="inline-flex h-10 items-center justify-center gap-2 rounded-full border border-line-strong px-4 text-[13px] text-ink hover:bg-panel2">
              <Download className="size-4" strokeWidth={1.75} aria-hidden />{s.filename}
            </a>
            {s.has_membership && (
              <a href={`/api/v1/samples/${s.id}/membership.csv`} className="inline-flex h-10 items-center justify-center gap-2 rounded-full border border-line-strong px-4 text-[13px] text-ink hover:bg-panel2">
                <Download className="size-4" strokeWidth={1.75} aria-hidden />Membership file
              </a>
            )}
            <button type="button" onClick={() => onRun(s.id)} disabled={busy !== null}
              className="inline-flex h-10 items-center justify-center gap-2 rounded-full bg-ink px-5 text-[13.5px] font-medium text-bg hover:opacity-90 disabled:opacity-50">
              <Play className="size-4" strokeWidth={2} aria-hidden />{busy === s.id ? "Starting…" : "Run this audit live"}
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
