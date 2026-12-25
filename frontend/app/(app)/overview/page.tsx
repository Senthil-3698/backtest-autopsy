"use client";

import { ArrowRight, Files, FlaskConical, Plus } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { CountUp } from "@/components/motion";
import { PageHeader } from "@/components/PageHeader";
import { SampleGrid } from "@/components/SampleRunner";
import { Button, Card, EmptyState, ErrorBox, OutcomeBadge, SectionLabel, Stat, Table, AuditName } from "@/components/ui";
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
      <PageHeader title="Overview" subtitle="Your audits in this browser. Data is tied to this browser's private key and is not visible to anyone else." actions={<Button href="/autopsy/new" icon={Plus}>New autopsy</Button>} />
      {err && <div className="mb-6"><ErrorBox>Could not reach the analysis API: {err}</ErrorBox></div>}
      {stats && (
        <div className="mb-6 grid grid-cols-2 gap-px overflow-hidden rounded-[var(--radius-card)] border border-line bg-line shadow-[var(--shadow-card)] sm:grid-cols-3 lg:grid-cols-5">
          {[
            ["Total audits", <CountUp key="a" value={stats.total_audits} />],
            ["Strategies analysed", <CountUp key="s" value={stats.strategies_analyzed} />],
            ["Average data quality", stats.average_data_quality == null ? "—" : <CountUp key="q" value={stats.average_data_quality} format={(v) => `${num(v, 1)} / 100`} />],
            ["Major findings", <CountUp key="m" value={stats.major_findings} />],
            ["Datasets stored", <CountUp key="d" value={stats.datasets} />],
          ].map(([l, v]) => (
            <div key={l as string} className="ba-lift bg-panel p-5 sm:p-6"><Stat label={l as string} value={v} /></div>
          ))}
        </div>
      )}
      {stats && Object.keys(stats.outcomes).length > 0 && (
        <Card title="Outcome distribution" className="mb-6">
          <div className="flex flex-wrap gap-x-6 gap-y-3">{Object.entries(stats.outcomes).map(([k, v]) => <span key={k} className="flex items-center gap-2 text-[13px]"><OutcomeBadge label={k} /> <span className="num">{v}</span></span>)}</div>
          <p className="mt-4 text-[12.5px] text-muted">“Major findings” counts critical, high and moderate concerns across completed audits.</p>
        </Card>
      )}
      {list && list.length > 0 && list.every((a) => a.synthetic) && (
        <div className="mb-6 flex flex-col gap-4 rounded-[var(--radius-card)] border border-line bg-panel p-5 shadow-[var(--shadow-card)] sm:flex-row sm:items-center sm:justify-between sm:p-6">
          <div className="flex items-start gap-3">
            <FlaskConical className="mt-0.5 size-5 shrink-0 text-moderate" strokeWidth={1.75} aria-hidden />
            <div>
              <div className="text-[14.5px] font-medium text-ink">Everything here so far is a demo</div>
              <p className="mt-1 text-[13px] text-muted">These audits ran on built-in synthetic samples, not on real data, and only this browser can see them. Upload your own trade history, price data or return series to audit your strategy.</p>
            </div>
          </div>
          <Button href="/autopsy/new" icon={Plus}>Audit your own data</Button>
        </div>
      )}
      <Card title="Recent audits" actions={<Link href="/audits" className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-[13px] text-muted hover:bg-panel2 hover:text-ink">View all <ArrowRight className="size-3.5" strokeWidth={1.75} aria-hidden /></Link>} className="mb-10">
        {list && list.length === 0 ? (
          <EmptyState icon={Files} title="No audits yet" body="Upload a trade history, price data or return series, or run one of the synthetic samples below to see a complete audit." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} />
        ) : (
          <Table head={["Audit", "Workflow", "Status", "Outcome", "Score", "Created"]} align={["l", "l", "l", "l", "r", "l"]}
            rows={(list ?? []).slice(0, 8).map((a) => [<Link key="n" href={`/audits/${a.id}`} className="font-medium text-ink hover:text-accent"><AuditName name={a.name} synthetic={a.synthetic} /></Link>, WORKFLOW_LABEL[a.workflow] ?? a.workflow, a.status, <OutcomeBadge key="o" label={a.outcome_label} />, a.composite_score ?? "—", dateTime(a.created_at)])} />
        )}
      </Card>
      <div className="mb-4">
        <SectionLabel icon={FlaskConical}>Synthetic demonstration datasets</SectionLabel>
        <p className="mt-1.5 text-[13px] text-muted">No file to hand? Run a demo to see what a full report looks like. Demo runs are marked “Demo · synthetic” in your audits and are visible only to you.</p>
      </div>
      <SampleGrid />
    </>
  );
}
