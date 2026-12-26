"use client";

import { ArrowRight, Download, Files, FlaskConical, Plus } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { MeterCell, StatusCell, coverageText } from "@/components/AuditRow";
import { LabGlyph, type LabId } from "@/components/glyphs";
import { PageHeader } from "@/components/PageHeader";
import { SampleGrid } from "@/components/SampleRunner";
import { AuditName, Button, Callout, Card, EmptyState, ErrorBox, MetricBand, OutcomeBadge, SectionLabel, Skeleton, Table } from "@/components/ui";
import { api, type Stats } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime, num } from "@/lib/format";
import { defaultAudit, plainName, useAudits } from "@/lib/useAudits";

const OUTCOMES: [string, string][] = [
  ["Strong Evidence", "bg-ok"], ["Conditional Evidence", "bg-low"], ["Weak Evidence", "bg-moderate"], ["High Integrity Concerns", "bg-critical"], ["Insufficient Evidence", "ba-hatch border border-line-strong"],
];
const LABS: [LabId, string, string][] = [
  ["analytics", "Strategy Analytics", "Equity, returns, benchmark and trades"], ["risk", "Risk Laboratory", "Tail loss, drawdown and concentration"],
  ["robustness", "Robustness Laboratory", "Overfitting, walk-forward and parameters"], ["bias", "Bias Diagnostics", "Every finding with its evidence"],
];

export default function Overview() {
  const { list, error } = useAudits();
  const [stats, setStats] = useState<Stats | null>(null);
  const [err, setErr] = useState<string | null>(null);
  // Counts change when an audit finishes, so refresh them with the list.
  useEffect(() => { api.stats().then(setStats).catch((e: Error) => setErr(e.message)); }, [list]);
  const o = stats?.outcomes ?? {};
  const failed = err ?? error;
  const graded = OUTCOMES.reduce((a, [k]) => a + (o[k] ?? 0), 0);
  const latest = list && defaultAudit(list);
  const count = (label: string, v: number, hint?: string) => ({ label, value: String(v), hint });
  return (
    <>
      <PageHeader title="Research Overview" subtitle="Every audit run with this browser's private key. Nobody else can see them." actions={<Button href="/autopsy/new" icon={Plus}>New autopsy</Button>} />
      {failed && <div className="mb-5"><ErrorBox>Could not reach the analysis API: {failed}</ErrorBox></div>}
      <div className="space-y-5">
        {stats ? (
          <MetricBand min={150} items={[count("Total audits", stats.total_audits), count("Completed audits", stats.completed_audits), count("Strong evidence", o["Strong Evidence"] ?? 0), count("Conditional evidence", o["Conditional Evidence"] ?? 0),
            count("Weak evidence", o["Weak Evidence"] ?? 0), count("High integrity concerns", o["High Integrity Concerns"] ?? 0)]} />
        ) : !failed && <Skeleton className="h-[86px]" />}

        {list && list.length > 0 && list.every((a) => a.synthetic) && (
          <Callout icon={FlaskConical} tone="demo" title="Everything here so far is a demo." action={<Button size="sm" variant="ghost" href="/autopsy/new" icon={Plus}>Audit your own data</Button>}>
            These audits ran on built-in synthetic samples, not on real data, and only this browser can see them.
          </Callout>
        )}

        <div className="grid items-start gap-5 2xl:grid-cols-[minmax(0,1fr)_340px]">
          <Card title="Recent audits" actions={<Link href="/audits" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-ink">All audits <ArrowRight className="size-3.5" strokeWidth={1.75} aria-hidden /></Link>}>
            {!list ? (!failed && <Skeleton className="h-60" />) : list.length === 0 ? (
              <EmptyState icon={Files} title="No audits yet" body="Upload a trade history, price data or a return series. If you have no file to hand, run one of the synthetic samples below to see a complete audit." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} />
            ) : (
              <Table label="Recent audits" head={["Audit", "Workflow", "Status", "Verdict", "Score", "Coverage", "Created", "Report"]} align={["l", "l", "l", "l", "r", "r", "l", "l"]}
                rows={list.slice(0, 8).map((a) => [<Link key="n" href={`/audits/${a.id}`} className="font-medium text-ink hover:text-accent"><AuditName name={a.name} synthetic={a.synthetic} /></Link>, <span key="w" className="text-muted">{WORKFLOW_LABEL[a.workflow] ?? a.workflow}</span>, <StatusCell key="s" a={a} />,
                  <OutcomeBadge key="o" label={a.outcome_label} />, <MeterCell key="c" value={a.composite_score} />, coverageText(a.coverage), <span key="t" className="text-muted">{dateTime(a.created_at)}</span>,
                  a.status === "completed" ? <a key="p" href={`/api/v1/analyses/${a.id}/report.pdf`} aria-label={`Download the PDF report for ${plainName(a.name)}`} className="inline-flex items-center gap-1.5 text-muted hover:text-ink"><Download className="size-3.5" strokeWidth={1.75} aria-hidden />PDF</a> : ""])} />
            )}
          </Card>
          <div className="grid gap-5 md:grid-cols-2 2xl:grid-cols-1">
            <Card title="Verdicts" subtitle={stats ? `${graded} graded ${graded === 1 ? "audit" : "audits"}, demo runs included` : undefined}>
              {graded > 0 && <div className="mb-4 flex h-3 gap-[2px]" aria-hidden>{OUTCOMES.filter(([k]) => o[k]).map(([k, c]) => <span key={k} className={`ba-bar first:rounded-l-[2px] last:rounded-r-[2px] ${c}`} style={{ width: `${(o[k] / graded) * 100}%` }} />)}</div>}
              <ul className="space-y-2 text-[13px]">
                {OUTCOMES.map(([k, c]) => <li key={k} className="flex items-center gap-2.5 text-muted"><span className={`size-2.5 rounded-[2px] ${c}`} aria-hidden />{k}<span className="fig ml-auto text-ink">{o[k] ?? 0}</span></li>)}
              </ul>
              {stats && (
                <dl className="mt-4 space-y-2 border-t border-line pt-4 text-[13px]">
                  {[["Major findings", String(stats.major_findings)], ["Average data quality", stats.average_data_quality == null ? "—" : `${num(stats.average_data_quality, 1)} / 100`], ["Strategies analysed", String(stats.strategies_analyzed)], ["Datasets stored", String(stats.datasets)]].map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-3"><dt className="text-muted">{k}</dt><dd className="fig text-ink">{v}</dd></div>
                  ))}
                </dl>
              )}
              <p className="mt-3 text-[12px] leading-relaxed text-subtle">Major findings are critical, high and moderate concerns across completed audits.</p>
            </Card>
            <Card title="Laboratories" subtitle={latest ? `Open on ${plainName(latest.name)}` : "They open on your latest completed audit"} flush>
              <ul className="divide-y divide-line">
                {LABS.map(([id, label, body]) => (
                  <li key={id}>
                    <Link href={`/lab/${id}`} className="group flex items-center gap-3 px-4 py-3 transition-colors hover:bg-panel2/60 sm:px-5">
                      <LabGlyph id={id} className="size-5 text-muted group-hover:text-ink" />
                      <span className="min-w-0 flex-1"><span className="block text-[13.5px] font-medium text-ink">{label}</span><span className="block text-[12.5px] text-muted">{body}</span></span>
                      <ArrowRight className="size-4 text-subtle transition-transform group-hover:translate-x-0.5" strokeWidth={1.75} aria-hidden />
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>

        <section className="pt-5">
          <SectionLabel icon={FlaskConical}>Synthetic demonstration datasets</SectionLabel>
          <p className="mb-4 mt-1 max-w-3xl text-[13px] leading-relaxed text-muted">Generated data that shows one weakness each, or none. The verdicts are the engine&apos;s own. Runs are marked “Demo · synthetic” in your audits and are visible only to you. None of it is real market or investment performance.</p>
          <SampleGrid />
        </section>
      </div>
    </>
  );
}
