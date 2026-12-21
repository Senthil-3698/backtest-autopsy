"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { SampleGrid } from "@/components/SampleRunner";
import { Button, Card, EmptyState, ErrorBox, OutcomeBadge, Stat, Table } from "@/components/ui";
import { api, type AnalysisSummary, type Stats } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime, num } from "@/lib/format";

export default function Overview() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [list, setList] = useState<AnalysisSummary[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    Promise.all([api.stats(), api.analyses()]).then(([s, l]) => { setStats(s); setList(l); }).catch((e: Error) => setErr(e.message));
  }, []);
  return (
    <>
      <PageHeader title="Overview" subtitle="Your audits in this browser. Data is tied to this browser's private key and is not visible to anyone else." actions={<Button href="/autopsy/new">New autopsy</Button>} />
      {err && <ErrorBox>Could not reach the analysis API: {err}</ErrorBox>}
      {stats && (
        <div className="mb-4 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-5">
          {[
            ["Total audits", stats.total_audits],
            ["Strategies analysed", stats.strategies_analyzed],
            ["Average data quality", stats.average_data_quality == null ? "—" : `${num(stats.average_data_quality, 1)} / 100`],
            ["Major findings", stats.major_findings],
            ["Datasets stored", stats.datasets],
          ].map(([l, v]) => (
            <div key={l as string} className="bg-panel p-4"><Stat label={l as string} value={v as string} /></div>
          ))}
        </div>
      )}
      {stats && Object.keys(stats.outcomes).length > 0 && (
        <Card title="Outcome distribution" className="mb-4">
          <div className="flex flex-wrap gap-3">{Object.entries(stats.outcomes).map(([k, v]) => <span key={k} className="flex items-center gap-2 text-[13px]"><OutcomeBadge label={k} /> <span className="num">{v}</span></span>)}</div>
          <p className="mt-2 text-[11px] text-muted">“Major findings” counts critical, high and moderate concerns across completed audits.</p>
        </Card>
      )}
      <Card title="Recent audits" actions={<Link href="/audits" className="text-[12px] text-muted hover:text-ink">View all</Link>} className="mb-6">
        {list && list.length === 0 ? (
          <EmptyState title="No audits yet" body="Upload a trade history, price data or return series, or run one of the synthetic samples below to see a complete audit." action={<Button href="/autopsy/new">Start an autopsy</Button>} />
        ) : (
          <Table head={["Audit", "Workflow", "Status", "Outcome", "Score", "Created"]} align={["l", "l", "l", "l", "r", "l"]}
            rows={(list ?? []).slice(0, 8).map((a) => [<Link key="n" href={`/audits/${a.id}`} className="font-medium hover:text-accent">{a.name}{a.synthetic ? " (synthetic)" : ""}</Link>, WORKFLOW_LABEL[a.workflow] ?? a.workflow, a.status, <OutcomeBadge key="o" label={a.outcome_label} />, a.composite_score ?? "—", dateTime(a.created_at)])} />
        )}
      </Card>
      <h2 className="mb-3 text-[13px] font-semibold">Synthetic demonstration datasets</h2>
      <SampleGrid />
    </>
  );
}
