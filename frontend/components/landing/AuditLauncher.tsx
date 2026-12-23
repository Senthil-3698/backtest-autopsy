"use client";

import { ArrowRight, Brain, CandlestickChart, Database, FileSpreadsheet, FlaskConical, LineChart, Lock, Play, Timer, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";
import { useSampleRun } from "@/components/SampleRunner";
import { ErrorBox } from "@/components/ui";
import type { Kind } from "@/lib/api";
import { int } from "@/lib/format";
import { EASE, FORMATS, WORKFLOWS } from "@/lib/landing";
import { useSiteFacts } from "@/lib/useSiteFacts";
import { PillTabs } from "./Tabs";

const ICON: Record<Kind, LucideIcon> = { trades: FileSpreadsheet, ohlcv: CandlestickChart, returns: LineChart, signals: Brain };

/** Starts a real audit: the primary action opens the upload wizard on the chosen workflow, the
 * secondary one runs that workflow's labelled synthetic sample on the server. */
export function AuditLauncher() {
  const [kind, setKind] = useState<Kind>("trades");
  const [format, setFormat] = useState("generic");
  const { meta, loading } = useSiteFacts();
  const { run, busy, error } = useSampleRun();
  const wf = WORKFLOWS.find((w) => w.kind === kind) ?? WORKFLOWS[0];
  const fmt = wf.formats.includes(format) ? format : "generic";
  const uploadsOff = meta?.demo_mode === true;

  return (
    <div id="launch" className="scroll-mt-24 rounded-[22px] border border-line bg-panel/80 p-2 shadow-[0_30px_80px_-40px_rgb(0_0_0/0.6)] backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-2 px-2 pb-2 pt-1">
        <PillTabs id="launcher" label="Evidence type" value={kind} onChange={(v) => setKind(v)}
          items={WORKFLOWS.map((w) => {
            const Icon = ICON[w.kind];
            return { value: w.kind, label: <><Icon className="hidden size-3.5 sm:block" strokeWidth={1.75} aria-hidden /><span className="sm:hidden">{w.tiny}</span><span className="hidden sm:inline">{w.short}</span></> };
          })} />
        <span className="hidden items-center gap-1.5 px-2 text-[12px] text-subtle md:inline-flex"><Lock className="size-3" strokeWidth={2} aria-hidden />Processed on our server, never sent to AI services</span>
      </div>

      <div id="launcher-panel" role="tabpanel" aria-labelledby={`launcher-tab-${kind}`} className="rounded-[16px] border border-line bg-bg/60 p-4 sm:p-5">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={kind} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.22, ease: EASE }}
            className="grid gap-5 md:grid-cols-[1fr_minmax(0,280px)] md:gap-8">
            <div className="min-w-0">
              <h2 className="text-[15px] font-medium text-ink">{wf.label}</h2>
              <p className="mt-1.5 text-[13.5px] leading-relaxed text-muted">{wf.accepts}</p>
              <p className="mt-2 text-[13.5px] leading-relaxed text-muted">{wf.recalculated}</p>
            </div>
            <div className="min-w-0">
              {wf.formats.length > 1 ? (
                <label className="block text-[12.5px] font-medium text-ink">
                  File format
                  <select value={fmt} onChange={(e) => setFormat(e.target.value)}
                    className="mt-1.5 h-10 w-full rounded-xl border border-[color-mix(in_srgb,var(--ink)_28%,transparent)] bg-panel px-3 text-[13.5px] font-normal text-ink">
                    {wf.formats.map((f) => <option key={f} value={f}>{FORMATS[f].label}</option>)}
                  </select>
                </label>
              ) : (
                <div className="text-[12.5px] font-medium text-ink">File format<div className="mt-1.5 flex h-10 items-center rounded-xl border border-line bg-panel px-3 text-[13.5px] font-normal text-muted">{FORMATS.generic.label}</div></div>
              )}
              <p className="mt-2 text-[12.5px] leading-snug text-muted" aria-live="polite">{FORMATS[fmt].help}{fmt !== "generic" && " The format is recognised automatically when you upload."}</p>
            </div>
          </motion.div>
        </AnimatePresence>

        <div className="mt-5 flex flex-col gap-4 border-t border-line pt-4 lg:flex-row lg:items-center lg:justify-between">
          <ul className="flex flex-wrap gap-x-4 gap-y-1.5 text-[12.5px] text-muted" aria-label="Upload limits reported by the server">
            {meta ? (
              <>
                <li className="inline-flex items-center gap-1.5"><Database className="size-3.5 text-subtle" strokeWidth={1.75} aria-hidden /><span className="num">{meta.max_upload_mb} MB and {int(meta.max_rows)} rows per file</span></li>
                <li className="inline-flex items-center gap-1.5"><Timer className="size-3.5 text-subtle" strokeWidth={1.75} aria-hidden /><span className="num">Files kept {meta.retention_days} days, results {meta.result_retention_days} days</span></li>
              </>
            ) : loading ? (
              <li className="text-subtle">Loading the server&apos;s upload limits…</li>
            ) : (
              <li className="text-subtle">The upload limits could not be loaded; the upload page shows them.</li>
            )}
          </ul>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <button type="button" onClick={() => run(wf.sample)} disabled={busy !== null}
              className="inline-flex h-11 items-center justify-center gap-2 whitespace-nowrap rounded-full border border-line-strong px-4 text-[13.5px] font-medium text-ink transition-colors hover:bg-panel2 disabled:opacity-50">
              {busy ? <FlaskConical className="size-4 animate-pulse" strokeWidth={1.75} aria-hidden /> : <Play className="size-4" strokeWidth={1.75} aria-hidden />}
              <span>{busy ? "Starting the sample…" : <>Try the synthetic<span className="sr-only"> {wf.sampleLabel}</span> sample</>}</span>
            </button>
            {uploadsOff ? (
              <span className="inline-flex h-11 items-center justify-center rounded-full bg-panel2 px-5 text-[13.5px] text-muted">Uploads are off on this demo</span>
            ) : (
              <Link href={`/autopsy/new?kind=${wf.kind}`} className="group inline-flex h-11 items-center justify-center gap-2 whitespace-nowrap rounded-full bg-ink px-5 text-[14px] font-medium text-bg transition-opacity hover:opacity-90">
                Run your first autopsy <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" strokeWidth={2} aria-hidden />
              </Link>
            )}
          </div>
        </div>
        {error && <div className="mt-3"><ErrorBox>{error}</ErrorBox></div>}
      </div>
    </div>
  );
}
