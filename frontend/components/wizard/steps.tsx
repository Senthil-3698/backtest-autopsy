"use client";

import { ArrowRight, Check, CircleAlert, FileUp, LoaderCircle, ShieldCheck, TriangleAlert, Upload } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import type { AuditResult, DatasetInfo, Kind, Preview } from "@/lib/api";
import { int, num } from "@/lib/format";
import { FORMATS } from "@/lib/landing";
import { FIELD_LABEL, KINDS, KIND_LABEL } from "@/lib/wizard";
import { Button, Callout, ErrorBox, MetricBand, Note, Progress, Table, inputCls } from "../ui";

export type Report = AuditResult["data_quality"] & { span: { start: string | null; end: string | null } };
export interface Limits { mb: number; rows: number; days: number }

export function StepFooter({ children }: { children: ReactNode }) {
  return <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-line pt-5">{children}</div>;
}

/* 1 ---------------------------------------------------------------- evidence */

export function EvidenceStep({ kind, onKind, onNext }: { kind: Kind; onKind: (k: Kind) => void; onNext: () => void }) {
  return (
    <>
      <div className="grid gap-3 md:grid-cols-2" role="radiogroup" aria-label="Evidence type">
        {KINDS.map(({ kind: k, label, icon: Icon, help, tests }) => {
          const on = kind === k;
          return (
            <label key={k} className={`group relative flex cursor-pointer gap-4 rounded-[var(--radius-card)] border p-4 transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent sm:p-5 ${on ? "border-accent bg-accent-soft" : "border-line bg-bg2 hover:border-line-strong"}`}>
              <input type="radio" name="kind" value={k} checked={on} onChange={() => onKind(k)} className="absolute inset-0 z-10 m-0 size-full cursor-pointer appearance-none opacity-0" aria-label={label} />
              <span className={`flex size-10 shrink-0 items-center justify-center rounded-md border bg-panel ${on ? "border-accent text-accent" : "border-line-strong text-muted"}`}><Icon className="size-5" strokeWidth={1.5} aria-hidden /></span>
              <span className="min-w-0">
                <span className="block pr-6 text-[15px] font-semibold text-ink">{label}</span>
                <span className="mt-1 block text-[13px] leading-relaxed text-muted">{help}</span>
                <span className="mt-2.5 block text-[12.5px] leading-relaxed text-muted"><span className="font-medium text-ink">Unlocks:</span> {tests}</span>
              </span>
              {on && <Check className="absolute right-4 top-4 size-4 text-accent" strokeWidth={2.25} aria-hidden />}
            </label>
          );
        })}
      </div>
      <StepFooter><Button onClick={onNext} icon={ArrowRight}>Continue to upload</Button></StepFooter>
    </>
  );
}

/* 2 ------------------------------------------------------------------ upload */

export interface UploadState { file: File; sent: number }

export function UploadStep({ kind, limits, state, onFile, onBack }: { kind: Kind; limits: Limits | null; state: UploadState | null; onFile: (f: File) => void; onBack: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const busy = state !== null;
  const k = KINDS.find((x) => x.kind === kind)!;
  return (
    <>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div onDragOver={(e) => { e.preventDefault(); if (!busy) setDrag(true); }} onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files[0]; if (f && !busy) onFile(f); }}
          className={`ba-grid relative flex min-h-[320px] flex-col items-center justify-center rounded-[var(--radius-card)] border border-dashed px-6 py-10 text-center transition-colors ${drag ? "border-accent bg-accent-soft" : "border-line-strong bg-bg2"}`}>
          {busy ? (
            <div className="w-full max-w-sm rounded-md border border-line bg-panel p-5 text-left" role="status">
              <div className="flex items-center gap-2.5"><LoaderCircle className="size-4 shrink-0 animate-spin text-accent" strokeWidth={2} aria-hidden /><span className="truncate text-[14px] font-medium text-ink">{state.file.name}</span></div>
              <div className="mt-4"><Progress value={state.sent} label={state.sent < 1 ? `Uploading, ${Math.round(state.sent * 100)}% of ${(state.file.size / 1048576).toFixed(1)} MB sent` : "Sent. The server is reading the file and suggesting a mapping."} /></div>
            </div>
          ) : (
            <>
              <span className="flex size-12 items-center justify-center rounded-md border border-line-strong bg-panel text-accent"><FileUp className="size-5" strokeWidth={1.5} aria-hidden /></span>
              <p className="mt-4 text-[17px] font-semibold text-ink">{drag ? "Drop to upload" : "Drag and drop your file here"}</p>
              <p className="mt-1 text-[13px] text-muted">{k.label}: CSV, TSV or TXT with a header row{kind === "trades" && ", or an MT5 .htm report"}</p>
              <Button className="mt-5" icon={Upload} onClick={() => input.current?.click()}>Choose file</Button>
            </>
          )}
          <input ref={input} type="file" disabled={busy} accept=".csv,.tsv,.txt,.htm,.html,text/csv,text/plain,text/html" className="sr-only" tabIndex={-1} aria-label="Upload file" onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />
        </div>
        <div className="space-y-5 text-[13px]">
          <section>
            <h3 className="font-semibold text-ink">What the server accepts</h3>
            <dl className="mt-2 divide-y divide-line border-y border-line">
              {[["File size", limits ? `up to ${limits.mb} MB` : "loading"], ["Rows", limits ? `up to ${int(limits.rows)}` : "loading"], ["Delimiter", "comma, semicolon, tab, pipe"], ["Raw file deleted", limits ? `after ${limits.days} ${limits.days === 1 ? "day" : "days"}` : "loading"]].map(([a, b]) => <div key={a} className="flex justify-between gap-3 py-2"><dt className="text-muted">{a}</dt><dd className="num text-right text-ink">{b}</dd></div>)}
            </dl>
          </section>
          {kind === "trades" && (
            <section>
              <h3 className="font-semibold text-ink">Recognised automatically</h3>
              <ul className="mt-2 space-y-2.5">
                {["tradingview", "quantconnect", "metatrader5"].map((f) => <li key={f}><span className="font-medium text-ink">{FORMATS[f].label}</span><span className="block text-[12.5px] leading-relaxed text-muted">{FORMATS[f].help}</span></li>)}
              </ul>
            </section>
          )}
          <p className="leading-relaxed text-muted"><span className="font-medium text-ink">Privacy.</span> Your file is sent to the Backtest Autopsy server for analysis. It is visible only to this browser and is never shared with third parties or AI services. You can delete it at any time in Settings.</p>
        </div>
      </div>
      <StepFooter><Button variant="ghost" onClick={onBack} disabled={busy}>Back</Button></StepFooter>
    </>
  );
}

/* 3 ----------------------------------------------------------------- mapping */

function Confidence({ value }: { value: number }) {
  const lit = value >= 0.85 ? 3 : value >= 0.6 ? 2 : 1;
  return (
    <span className="inline-flex items-center gap-2 text-[12.5px] text-muted">
      <span className="flex items-end gap-[2px]" aria-hidden>{[1, 2, 3].map((i) => <span key={i} className={`w-1 rounded-[1px] ${i <= lit ? (lit === 3 ? "bg-ok" : lit === 2 ? "bg-high" : "bg-critical") : "bg-line-strong"}`} style={{ height: 4 + i * 3 }} />)}</span>
      <span className="num">{Math.round(value * 100)}%</span>
    </span>
  );
}

export function MappingStep({ kind, preview, mapping, onMap, onSwitch, onValidate, onBack, busy }: { kind: Kind; preview: Preview; mapping: Record<string, string | null>; onMap: (m: Record<string, string | null>) => void; onSwitch: (k: Kind) => void; onValidate: () => void; onBack: () => void; busy: boolean }) {
  const missing = preview.required[kind].filter((f) => !mapping[f]);
  const noPnl = kind === "trades" && !mapping.net_pnl && !mapping.gross_pnl && !(mapping.entry_price && mapping.exit_price && mapping.quantity);
  const owner = new Map(Object.entries(mapping).filter(([, v]) => v).map(([k, v]) => [v as string, k]));
  const fields = [...preview.fields[kind]].sort((a, b) => Number(preview.required[kind].includes(b)) - Number(preview.required[kind].includes(a)));
  return (
    <>
      <div className="space-y-4">
        {preview.source_label && (
          <Callout icon={Check} tone="ok" title={<>Recognised: {preview.source_label}</>}>
            <span className="block">Columns were mapped from the platform&apos;s format. Nothing was removed without being counted:</span>
            <span className="mt-1 block space-y-0.5">{preview.warnings.map((w) => <span key={w} className="block text-[12.5px]">• {w}</span>)}</span>
          </Callout>
        )}
        {preview.detected_kind !== kind && (
          <Callout icon={TriangleAlert} tone="warn" title="Is this the right evidence type?" action={<Button size="sm" variant="ghost" onClick={() => onSwitch(preview.detected_kind)} disabled={busy}>Read it as {KIND_LABEL[preview.detected_kind].toLowerCase()}</Button>}>
            This file looks more like a {KIND_LABEL[preview.detected_kind].toLowerCase()} file than a {KIND_LABEL[kind].toLowerCase()} file.
          </Callout>
        )}
        <p className="text-[13px] text-muted">{preview.delimiter === "html" ? "Read from an HTML report" : <>Detected delimiter “{preview.delimiter === "\t" ? "tab" : preview.delimiter}”</>}, encoding {preview.encoding}. Check each match and correct anything that is wrong.</p>
        <div className="overflow-hidden rounded-[var(--radius-card)] border border-line">
          <div className="hidden grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_120px_minmax(0,1.1fr)] gap-4 border-b border-line-strong bg-bg2 px-4 py-2 text-[12px] font-medium text-muted md:grid" aria-hidden>
            <span>Audit field</span><span>Column in your file</span><span>Confidence</span><span>First values</span>
          </div>
          <ul className="divide-y divide-line">
            {fields.map((f) => {
              const req = preview.required[kind].includes(f);
              const col = mapping[f];
              const auto = col && col === preview.mapping[f] && (preview.confidence[f] ?? 0) > 0;
              return (
                <li key={f} className="grid items-center gap-x-4 gap-y-1.5 px-4 py-2.5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_120px_minmax(0,1.1fr)]">
                  <label htmlFor={`map-${f}`} className="text-[13.5px] font-medium text-ink">{FIELD_LABEL[f] ?? f}{req && <span className="ml-2 text-[12px] font-normal text-muted">required</span>}</label>
                  <select id={`map-${f}`} className={`${inputCls} ${req && !col ? "!border-critical" : ""}`} value={col ?? ""} disabled={busy} onChange={(e) => onMap({ ...mapping, [f]: e.target.value || null })}>
                    <option value="">Not mapped</option>
                    {preview.columns.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <span>{auto ? <Confidence value={preview.confidence[f]} /> : <span className="text-[12.5px] text-subtle">{col ? "Set by you" : "—"}</span>}</span>
                  <span className="fig truncate text-[12.5px] text-muted">{col ? preview.rows.slice(0, 3).map((r) => r[col]).filter(Boolean).join(" · ") || "empty" : ""}</span>
                </li>
              );
            })}
          </ul>
        </div>
        <section>
          <h3 className="mb-2 text-[13px] font-semibold text-ink">Preview <span className="font-normal text-muted">first {preview.rows.length} of {int(preview.n_rows)} rows</span></h3>
          <div className="scroll-x max-h-64 overflow-auto rounded-[var(--radius-card)] border border-line" tabIndex={0} role="region" aria-label="File preview">
            <table className="w-full text-[12.5px]">
              <thead className="sticky top-0 bg-panel2"><tr>{preview.columns.map((c) => <th key={c} scope="col" className="whitespace-nowrap px-3 py-2 text-left font-medium">{c}{owner.has(c) && <span className="ml-1.5 rounded bg-accent-soft px-1.5 py-0.5 text-[11.5px] font-normal text-accent">{FIELD_LABEL[owner.get(c)!] ?? owner.get(c)}</span>}</th>)}</tr></thead>
              <tbody>{preview.rows.map((r, i) => <tr key={i} className="border-t border-line">{preview.columns.map((c) => <td key={c} className="num whitespace-nowrap px-3 py-1.5">{r[c]}</td>)}</tr>)}</tbody>
            </table>
          </div>
        </section>
      </div>
      <StepFooter>
        <Button icon={ShieldCheck} onClick={onValidate} disabled={busy || missing.length > 0 || noPnl}>{busy ? "Validating…" : "Validate data"}</Button>
        <Button variant="ghost" onClick={onBack} disabled={busy}>Use another file</Button>
        {missing.length > 0 && <span className="text-[13px] text-critical">Map the required fields: {missing.map((f) => FIELD_LABEL[f] ?? f).join(", ")}</span>}
        {noPnl && <span className="text-[13px] text-critical">Map a P&L column, or entry price, exit price and quantity.</span>}
      </StepFooter>
    </>
  );
}

/* 4 ----------------------------------------------------------------- quality */

const DATE_CODES = ["invalid_timestamp", "unsorted", "exit_before_entry", "zero_duration", "label_end_before_timestamp"];
const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

export function QualityStep({ ds, report, onNext, onBack }: { ds: DatasetInfo; report: Report; onNext: () => void; onBack: () => void }) {
  const c = report.issue_counts;
  const count = (pred: (code: string) => boolean) => sum(Object.entries(c).filter(([k]) => pred(k)).map(([, v]) => v));
  const kept = report.issues.filter((i) => !i.blocking).length;
  const flag = (n: number) => (n > 0 ? "neg" as const : undefined);
  const dup = count((k) => k.startsWith("duplicate"));
  const dates = count((k) => DATE_CODES.includes(k));
  const missing = sum(Object.values(report.missing_by_field));
  const usable = report.rows_received ? (report.rows_usable / report.rows_received) * 100 : 0;
  return (
    <>
      <h3 className="text-[15px] font-semibold text-ink">Data-quality report</h3>
      <p className="mb-4 mt-0.5 text-[13px] text-muted">Rows with blocking problems are excluded and listed. Nothing is dropped silently.</p>
      <MetricBand min={130} items={[
        { label: "Valid rows", value: int(report.rows_usable), hint: `of ${int(report.rows_received)} received` }, { label: "Invalid rows", value: int(report.rows_excluded), hint: "excluded from the audit", tone: flag(report.rows_excluded) },
        { label: "Duplicates", value: int(dup) }, { label: "Missing values", value: int(missing), hint: "across mapped fields" }, { label: "Date problems", value: int(dates) }, { label: "Quality score", value: num(report.score, 1), hint: "out of 100" },
      ]} />
      <div className="mt-3 flex h-2 overflow-hidden rounded-[2px] bg-critical" role="img" aria-label={`${usable.toFixed(1)}% of rows are usable`}><span className="ba-bar bg-ok" style={{ width: `${usable}%` }} /></div>
      <div className="mt-6 grid gap-x-8 gap-y-6 lg:grid-cols-2">
        <section>
          <h4 className="mb-1 text-[13px] font-semibold text-ink">Problems by type</h4>
          {Object.keys(c).length ? <Table label="Problems by type" head={["Issue", "Rows"]} align={["l", "r"]} rows={Object.entries(c).map(([k, v]) => [k.replaceAll("_", " "), int(v)])} /> : <Note>No problems found in the checks that ran on this file.</Note>}
        </section>
        <section>
          <h4 className="mb-1 text-[13px] font-semibold text-ink">File and assumptions</h4>
          <dl className="divide-y divide-line text-[13px]">
            {[["File", ds.name], ["Period", `${report.span.start?.slice(0, 10) ?? "—"} to ${report.span.end?.slice(0, 10) ?? "—"}`], ["SHA-256", `${ds.sha256.slice(0, 20)}…`]].map(([k, v]) => <div key={k} className="flex justify-between gap-4 py-2"><dt className="text-muted">{k}</dt><dd className="num min-w-0 break-all text-right text-ink">{v}</dd></div>)}
          </dl>
          {[...report.assumptions, ...report.derived_fields.map((d) => `Derived: ${d}`)].map((a) => <Note key={a}>• {a}</Note>)}
        </section>
      </div>
      {report.issues.length > 0 && (
        <details className="mt-5 rounded-md border border-line px-4 py-3 text-[13px]">
          <summary className="cursor-pointer text-ink">Row-level detail <span className="text-muted">{report.issues.length}{report.issues_truncated ? "+" : ""} entries, {kept} kept with a warning</span></summary>
          <div className="mt-3 max-h-72 overflow-auto"><Table label="Row-level issues" head={["Row", "Field", "Issue", "Handling"]} rows={report.issues.map((i) => [i.row ?? "dataset", i.field ?? "—", i.message, <span key="h" className={i.blocking ? "text-critical" : "text-muted"}>{i.blocking ? "excluded" : "kept"}</span>])} /></div>
        </details>
      )}
      {report.rows_usable === 0 && <div className="mt-4"><ErrorBox>No usable rows. Fix the mapping or the file before continuing.</ErrorBox></div>}
      <StepFooter>
        <Button icon={ArrowRight} onClick={onNext} disabled={report.rows_usable === 0}>Continue to configuration</Button>
        <Button variant="ghost" onClick={onBack}>Back to mapping</Button>
        {report.rows_excluded > 0 && report.rows_usable > 0 && <span className="inline-flex items-center gap-1.5 text-[13px] text-muted"><CircleAlert className="size-4 text-high" strokeWidth={1.75} aria-hidden />The audit will run on {int(report.rows_usable)} rows and disclose the rest.</span>}
      </StepFooter>
    </>
  );
}
