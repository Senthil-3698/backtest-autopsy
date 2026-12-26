"use client";

import { Brain, CandlestickChart, Database, FileSpreadsheet, LineChart, Lock, Play, Timer, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useSampleRun } from "@/components/SampleRunner";
import { Button, ErrorBox, inputCls } from "@/components/ui";
import type { Kind } from "@/lib/api";
import { int } from "@/lib/format";
import { FORMATS, WORKFLOWS } from "@/lib/landing";
import { useSiteFacts } from "@/lib/useSiteFacts";
import { TabList } from "./TabList";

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
    <div className="overflow-hidden rounded-[var(--radius-card)] border border-line-strong bg-panel text-left">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-bg2 px-3 py-2.5 sm:px-4">
        <TabList id="launcher" label="Evidence type" value={kind} onChange={setKind}
          items={WORKFLOWS.map((w) => {
            const Icon = ICON[w.kind];
            return { value: w.kind, label: <><Icon className="hidden size-3.5 sm:block" strokeWidth={1.75} aria-hidden /><span className="sm:hidden">{w.tiny}</span><span className="hidden sm:inline">{w.short}</span></> };
          })} />
        <span className="hidden items-center gap-1.5 text-[12.5px] text-muted md:inline-flex"><Lock className="size-3.5" strokeWidth={1.75} aria-hidden />Processed on our server, never sent to AI services</span>
      </div>
      <div id="launcher-panel" role="tabpanel" aria-labelledby={`launcher-tab-${kind}`}>
        <div key={kind} className="ba-fade grid gap-6 p-5 sm:p-6 md:grid-cols-[minmax(0,1fr)_300px] md:gap-10">
          <div className="min-w-0">
            <h3 className="text-[17px] font-semibold text-ink">{wf.label}</h3>
            <p className="mt-2 text-[14px] leading-relaxed text-muted">{wf.accepts}</p>
            <p className="mt-2 text-[14px] leading-relaxed text-muted">{wf.recalculated}</p>
          </div>
          <div className="min-w-0">
            {wf.formats.length > 1 ? (
              <label className="block text-[13px] font-medium text-ink">File format
                <select value={fmt} onChange={(e) => setFormat(e.target.value)} className={`${inputCls} mt-1.5 font-normal`}>{wf.formats.map((f) => <option key={f} value={f}>{FORMATS[f].label}</option>)}</select>
              </label>
            ) : <div className="text-[13px] font-medium text-ink">File format<div className="mt-1.5 flex h-9 items-center rounded-md border border-line bg-bg2 px-3 text-[13.5px] font-normal text-muted">{FORMATS.generic.label}</div></div>}
            <p className="mt-2 text-[12.5px] leading-snug text-muted" aria-live="polite">{FORMATS[fmt].help}{fmt !== "generic" && " The format is recognised automatically when you upload."}</p>
          </div>
        </div>
        <div className="flex flex-col gap-4 border-t border-line px-5 py-4 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
          <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-[12.5px] text-muted" aria-label="Upload limits reported by the server">
            {meta ? (
              <>
                <li className="inline-flex items-center gap-1.5"><Database className="size-3.5" strokeWidth={1.75} aria-hidden /><span className="num">{meta.max_upload_mb} MB and {int(meta.max_rows)} rows per file</span></li>
                <li className="inline-flex items-center gap-1.5"><Timer className="size-3.5" strokeWidth={1.75} aria-hidden /><span className="num">Files kept {meta.retention_days} days, results {meta.result_retention_days} days</span></li>
              </>
            ) : <li>{loading ? "Loading the server\u2019s upload limits…" : "The upload limits could not be loaded; the upload page shows them."}</li>}
          </ul>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <Button variant="ghost" size="lg" icon={Play} onClick={() => run(wf.sample)} disabled={busy !== null}>{busy ? "Starting the sample…" : <span>Try the synthetic<span className="sr-only"> {wf.sampleLabel}</span> sample</span>}</Button>
            {uploadsOff ? <span className="inline-flex h-11 items-center justify-center rounded-md bg-panel2 px-5 text-[14px] text-muted">Uploads are off on this demo</span>
              : <Button size="lg" href={`/autopsy/new?kind=${wf.kind}`}>Run your first autopsy</Button>}
          </div>
        </div>
        {error && <div className="px-5 pb-5 sm:px-6"><ErrorBox>{error}</ErrorBox></div>}
      </div>
    </div>
  );
}
