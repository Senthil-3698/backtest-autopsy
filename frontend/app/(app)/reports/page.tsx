"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { Download, FileText, Plus } from "lucide-react";
import { Button, Card, EmptyState, ErrorBox, OutcomeBadge, Table, AuditName } from "@/components/ui";
import { api, type AnalysisSummary } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime } from "@/lib/format";

export default function Reports() {
  const [list, setList] = useState<AnalysisSummary[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.analyses().then((l) => setList(l.filter((a) => a.status === "completed"))).catch((e: Error) => setErr(e.message));
  }, []);
  return (
    <>
      <PageHeader title="Reports" subtitle="Strategy Integrity Reports for completed audits. Each PDF has 16 sections, including methodology and reproducibility information." />
      {err && <ErrorBox>{err}</ErrorBox>}
      <Card>
        {list && list.length === 0 ? (
          <EmptyState icon={FileText} title="No reports yet" body="A report is generated for every completed audit." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} />
        ) : (
          <Table head={["Report", "Workflow", "Outcome", "Score", "Completed", "PDF"]} align={["l", "l", "l", "r", "l", "l"]}
            rows={(list ?? []).map((a) => [
              <Link key="n" href={`/audits/${a.id}`} className="font-medium text-ink hover:text-accent"><AuditName name={a.name} synthetic={a.synthetic} /></Link>,
              WORKFLOW_LABEL[a.workflow] ?? a.workflow,
              <OutcomeBadge key="o" label={a.outcome_label} />,
              a.composite_score ?? "—",
              dateTime(a.finished_at),
              <a key="p" href={`/api/v1/analyses/${a.id}/report.pdf`} className="inline-flex items-center gap-1.5 font-medium text-accent hover:opacity-80"><Download className="size-3.5" strokeWidth={1.75} aria-hidden />PDF</a>,
            ])} />
        )}
      </Card>
    </>
  );
}
