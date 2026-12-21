"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { GrowthCompareChart, SERIES } from "@/components/charts";
import { PageHeader } from "@/components/PageHeader";
import { Button, Card, EmptyState, ErrorBox, Note, OutcomeBadge, SeverityBadge, SyntheticBanner, Table } from "@/components/ui";
import { api, type Comparison } from "@/lib/api";
import { WORKFLOW_LABEL, int, num, pct } from "@/lib/format";

function fmt(v: number | null | undefined, f: string) {
  if (v == null) return "—";
  if (f === "pct") return pct(v);
  if (f === "bps") return `${num(v, 1)}`;
  if (f === "int") return int(v);
  return num(v);
}

function Swatch({ i }: { i: number }) {
  return <span aria-hidden className="mr-1.5 inline-block h-2.5 w-2.5 rounded-sm align-middle" style={{ background: SERIES[i] }} />;
}

function CompareView() {
  const params = useSearchParams();
  const ids = (params.get("ids") ?? "").split(",").filter(Boolean);
  const [data, setData] = useState<Comparison | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const key = ids.join(",");
  useEffect(() => {
    if (ids.length < 2) return;
    api.compare(ids).then(setData).catch((e: Error) => setErr(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  if (ids.length < 2) {
    return (
      <Card>
        <EmptyState title="Choose audits to compare" body="Select two to four completed audits in My Audits, then press Compare." action={<Button href="/audits">Go to My Audits</Button>} />
      </Card>
    );
  }
  if (err) return <ErrorBox>{err}</ErrorBox>;
  if (!data) return <div className="text-[13px] text-muted">Loading comparison…</div>;
  const A = data.analyses;
  const head = (extra: string) => [extra, ...A.map((a, i) => <span key={a.id}><Swatch i={i} />{a.name}</span>)];
  return (
    <div className="space-y-6">
      {A.some((a) => a.synthetic) && <SyntheticBanner />}
      <Card title="Outcome">
        <Table head={head("")} align={["l", ...A.map(() => "l" as const)]} rows={[
          ["Workflow", ...A.map((a) => WORKFLOW_LABEL[a.workflow] ?? a.workflow)],
          ["Outcome", ...A.map((a) => <OutcomeBadge key={a.id} label={a.outcome_label} />)],
          ["Composite score", ...A.map((a) => (a.composite == null ? "—" : String(a.composite)))],
          ["Evidence coverage", ...A.map((a) => pct(a.coverage, 0))],
          ["Why", ...A.map((a) => <span key={a.id} className="inline-block min-w-[14rem] whitespace-normal text-[12.5px] text-muted">{a.outcome_reason}</span>)],
          ["Open", ...A.map((a) => <Link key={a.id} href={`/audits/${a.id}`} className="text-accent hover:underline">Full audit</Link>)],
        ]} />
        <div className="mt-4 space-y-1.5">{data.notes.map((n) => <Note key={n}>• {n}</Note>)}</div>
      </Card>
      <Card title="Growth of 1">
        <GrowthCompareChart series={A.map((a) => ({ name: a.name, points: a.growth }))} caption={data.growth_basis} />
      </Card>
      <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
        <Card title="Key metrics" subtitle="Copied from each audit; nothing is recalculated for the comparison.">
          <Table head={head("Metric")} align={["l", ...A.map(() => "r" as const)]}
            rows={data.metrics.map((m) => [m.label, ...A.map((a) => fmt(a.metrics[m.key], m.format))])} />
        </Card>
        <Card title="Integrity dimensions" subtitle="0 to 100; — means no check in that dimension could run.">
          <Table head={head("Dimension")} align={["l", ...A.map(() => "r" as const)]}
            rows={data.dimensions.map((d) => [d.label, ...A.map((a) => (a.dimensions[d.key] == null ? "—" : String(a.dimensions[d.key])))])} />
        </Card>
      </div>
      <Card title="Findings by check" subtitle="'Not run' means the check does not exist in that audit's workflow.">
        <Table head={head("Check")} align={["l", ...A.map(() => "l" as const)]}
          rows={data.checks.map((c) => [c.title, ...A.map((a) => (c.severity[a.id] ? <SeverityBadge key={a.id} s={c.severity[a.id]!} /> : <span key={a.id} className="text-[12px] text-muted">not run</span>))])} />
      </Card>
      <Card title="Reproducibility">
        <Table head={head("")} align={["l", ...A.map(() => "l" as const)]} rows={[
          ["Dataset SHA-256", ...A.map((a) => <span key={a.id} className="num text-[12px]">{a.dataset_sha256?.slice(0, 16) ?? "—"}…</span>)],
          ["Config hash", ...A.map((a) => <span key={a.id} className="num text-[12px]">{a.config_hash?.slice(0, 16) ?? "—"}…</span>)],
          ["Engine version", ...A.map((a) => a.engine_version ?? "—")],
          ["Seed", ...A.map((a) => (a.seed == null ? "—" : String(a.seed)))],
        ]} />
      </Card>
    </div>
  );
}

export default function ComparePage() {
  return (
    <>
      <PageHeader title="Compare audits" subtitle="Side by side: outcome, metrics, integrity dimensions and every finding." />
      <Suspense fallback={<div className="text-[13px] text-muted">Loading…</div>}>
        <CompareView />
      </Suspense>
    </>
  );
}
