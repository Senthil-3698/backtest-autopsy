"use client";

import { Files, GitCompareArrows, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { Button, Card, EmptyState, ErrorBox, OutcomeBadge, Table, AuditName } from "@/components/ui";
import { api, type AnalysisSummary } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime, pct } from "@/lib/format";

export default function Audits() {
  const [list, setList] = useState<AnalysisSummary[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= 4 ? p : [...p, id]));
  const load = useCallback(() => api.analyses().then(setList).catch((e: Error) => setErr(e.message)), []);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (!list?.some((a) => a.status === "queued" || a.status === "running")) return;
    const t = setTimeout(load, 3000);
    return () => clearTimeout(t);
  }, [list, load]);
  const del = async (id: string) => {
    if (!window.confirm("Delete this audit and its report? The uploaded file is kept until you delete it in Settings or it expires.")) return;
    try {
      await api.deleteAnalysis(id);
      load();
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  return (
    <>
      <PageHeader title="My Audits" subtitle="Every analysis run from this browser, newest first. Tick two to four completed audits to compare them."
        actions={<div className="flex gap-2">
          <Button variant="ghost" icon={GitCompareArrows} href={picked.length >= 2 ? `/compare?ids=${picked.join(",")}` : undefined} disabled={picked.length < 2}>Compare{picked.length ? ` (${picked.length})` : ""}</Button>
          <Button href="/autopsy/new" icon={Plus}>New autopsy</Button>
        </div>} />
      {err && <div className="mb-6"><ErrorBox>{err}</ErrorBox></div>}
      <Card>
        {list && list.length === 0 ? (
          <EmptyState icon={Files} title="No audits yet" body="Your completed and running audits will appear here." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} />
        ) : (
          <Table head={["", "Audit", "Workflow", "Status", "Outcome", "Score", "Coverage", "Concerns", "Created", ""]} align={["l", "l", "l", "l", "l", "r", "r", "r", "l", "l"]}
            rows={(list ?? []).map((a) => [
              <input key="c" type="checkbox" aria-label={`Select ${a.name} for comparison`} disabled={a.status !== "completed" || (!picked.includes(a.id) && picked.length >= 4)}
                checked={picked.includes(a.id)} onChange={() => toggle(a.id)} />,
              <Link key="n" href={`/audits/${a.id}`} className="font-medium text-ink hover:text-accent"><AuditName name={a.name} synthetic={a.synthetic} /></Link>,
              WORKFLOW_LABEL[a.workflow] ?? a.workflow,
              a.status === "failed" ? <span key="s" className="text-critical" title={a.error ?? ""}>failed</span> : a.status === "completed" ? "completed" : `${a.stage} (${Math.round(a.progress * 100)}%)`,
              <OutcomeBadge key="o" label={a.outcome_label} />,
              a.composite_score ?? "—",
              pct(a.coverage, 0),
              a.n_concerns ?? "—",
              dateTime(a.created_at),
              <button key="d" type="button" onClick={() => del(a.id)} aria-label={`Delete ${a.name}`} title="Delete" className="inline-flex size-8 items-center justify-center rounded-lg text-subtle hover:bg-critical/8 hover:text-critical"><Trash2 className="size-4" strokeWidth={1.75} aria-hidden /></button>,
            ])} />
        )}
      </Card>
    </>
  );
}
