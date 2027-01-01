"use client";

import { WORKFLOW_LABEL, int, num } from "@/lib/format";
import { Card, KV, MetricBand, Note, Table } from "../ui";
import type { R } from "./shared";

export function DataTab({ r }: { r: R }) {
  const dq = r.data_quality;
  const m = r.meta;
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Card title="Data quality">
        <div className="mb-5"><MetricBand items={[{ label: "Quality score", value: num(dq.score, 1), hint: "out of 100" }, { label: "Rows analysed", value: `${int(dq.rows_usable)} / ${int(dq.rows_received)}` }, { label: "Excluded", value: int(dq.rows_excluded), tone: dq.rows_excluded ? "neg" : undefined }]} /></div>
        {Object.keys(dq.issue_counts).length > 0 && <Table head={["Issue", "Count"]} align={["l", "r"]} rows={Object.entries(dq.issue_counts).map(([k, v]) => [k.replaceAll("_", " "), int(v)])} />}
        {[...dq.assumptions, ...dq.derived_fields.map((d) => `Derived: ${d}`)].map((a) => <Note key={a}><span className="mt-1 block">• {a}</span></Note>)}
        {(m.ingestion?.warnings?.length ?? 0) > 0 && (
          <div className="mt-5 border-t border-line pt-4">
            <div className="text-[13px] font-medium text-ink">{m.ingestion?.source_label ? `Imported from ${m.ingestion.source_label}` : "File reading notes"}</div>
            <ul className="mt-2 space-y-1.5">
              {m.ingestion!.warnings.map((w) => <li key={w} className="text-[12.5px] leading-relaxed text-muted">• {w}</li>)}
            </ul>
          </div>
        )}
      </Card>
      <Card title="Reproducibility">
        <KV cols={1} rows={[["Analysis ID", m.analysis_id ?? "—"], ["Workflow", WORKFLOW_LABEL[m.workflow] ?? m.workflow], ["Verification level", m.verification_level.replaceAll("_", " ")],
          ["Built-in synthetic sample", m.synthetic ? "yes" : "no"], ["Data origin declared by the user", m.synthetic ? "not applicable" : m.config.declared_synthetic === true ? "synthetic" : m.config.declared_synthetic === false ? "not synthetic" : "not stated"],
          ["Engine version", m.engine_version], ["Generated (UTC)", m.generated_at.slice(0, 19)], ["Random seed", String(m.seed)],
          ["Dataset SHA-256", <span key="d" className="break-all text-[12px]">{m.dataset_fingerprint_sha256}</span>], ["Config SHA-256", <span key="c" className="break-all text-[12px]">{m.config_hash_sha256}</span>]]} />
        <Note><span className="mt-4 block">Re-running the same file with the same configuration and engine version reproduces every number in this audit.</span></Note>
        {m.result_reused && <Note><span className="mt-2 block">{m.result_reused.note} Original run generated {m.result_reused.original_generated_at?.slice(0, 19).replace("T", " ")} UTC.</span></Note>}
      </Card>
      {dq.issues.length > 0 && (
        <Card title="Row-level issues" subtitle={dq.issues_truncated ? "First 500 shown" : undefined} className="lg:col-span-2">
          <div className="max-h-80 overflow-auto">
            <Table head={["Row", "Field", "Issue", "Blocking"]} rows={dq.issues.map((i) => [i.row ?? "dataset", i.field ?? "—", i.message, i.blocking ? "excluded" : "kept"])} />
          </div>
        </Card>
      )}
      <Card title="Limitations and unverifiable claims" className="lg:col-span-2">
        <ul className="list-disc space-y-1 pl-5 text-[13px]">{r.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        {r.unable_to_assess.length > 0 && (
          <div className="mt-5"><Table head={["Check not performed", "Reason"]} rows={r.unable_to_assess.map((u) => [u.title, u.reason])} /></div>
        )}
      </Card>
      <Card title="Configuration" className="lg:col-span-2">
        <pre tabIndex={0} aria-label="Audit configuration" role="region" className="num max-h-72 overflow-auto rounded-md border border-line bg-bg2 p-4 text-[12px]">{JSON.stringify(m.config, null, 2)}</pre>
      </Card>
      <Card title="Scoring methodology" className="lg:col-span-2">
        <pre className="whitespace-pre-wrap text-[12px] text-muted">{r.scores.methodology?.trim()}</pre>
      </Card>
    </div>
  );
}

