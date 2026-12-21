"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { Button, Card, EmptyState, ErrorBox, OutcomeBadge, Table } from "@/components/ui";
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
          <EmptyState title="No reports yet" body="A report is generated for every completed audit." action={<Button href="/autopsy/new">Start an autopsy</Button>} />
        ) : (
          <Table head={["Report", "Workflow", "Outcome", "Score", "Completed", "PDF"]} align={["l", "l", "l", "r", "l", "l"]}
            rows={(list ?? []).map((a) => [
              <Link key="n" href={`/audits/${a.id}`} className="font-medium hover:text-accent">{a.name}{a.synthetic ? " (synthetic)" : ""}</Link>,
              WORKFLOW_LABEL[a.workflow] ?? a.workflow,
              <OutcomeBadge key="o" label={a.outcome_label} />,
              a.composite_score ?? "—",
              dateTime(a.finished_at),
              <a key="p" href={`/api/v1/analyses/${a.id}/report.pdf`} className="text-accent hover:underline">Download</a>,
            ])} />
        )}
      </Card>
    </>
  );
}
