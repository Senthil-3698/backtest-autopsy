"use client";

import { GitCompareArrows } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { GrowthCompareChart, SERIES } from "@/components/charts";
import { ScoreRing } from "@/components/motion";
import { PageHeader } from "@/components/PageHeader";
import { AuditName, Button, Card, EmptyState, ErrorBox, LoadingBlock, Note, OutcomeBadge, SeverityBadge, SyntheticBanner, Table } from "@/components/ui";
import { api, type Comparison } from "@/lib/api";
import { WORKFLOW_LABEL, int, num, pct } from "@/lib/format";
import { plainName } from "@/lib/useAudits";

function fmt(v: number | null | undefined, f: string) {
  if (v == null) return "—";
  if (f === "pct") return pct(v);
  if (f === "bps") return num(v, 1);
  if (f === "int") return int(v);
  return num(v);
}

function CompareView() {
  const params = useSearchParams();
  const key = params.get("ids") ?? "";
  const enough = key.split(",").filter(Boolean).length >= 2;
  const [data, setData] = useState<Comparison | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [onlyDiff, setOnlyDiff] = useState(false);
  useEffect(() => {
    if (!enough) return;
    api.compare(key.split(",").filter(Boolean)).then(setData).catch((e: Error) => setErr(e.message));
  }, [key, enough]);

  if (!enough) {
    return (
      <Card>
        <EmptyState icon={GitCompareArrows} title="Choose audits to compare" body="Select two to four completed audits in My Audits, then press Compare." action={<Button href="/audits">Go to My Audits</Button>} />
      </Card>
    );
  }
  if (err) return <ErrorBox>{err}</ErrorBox>;
  if (!data) return <LoadingBlock label="Loading comparison" rows={6} />;
  const A = data.analyses;
  const swatch = (i: number) => <span aria-hidden className="mr-2 inline-block size-2.5 shrink-0 rounded-[2px]" style={{ background: SERIES[i] }} />;
  const head = (extra: string) => [extra, ...A.map((a, i) => <span key={a.id} className="inline-flex items-center">{swatch(i)}{plainName(a.name)}</span>)];
  const rightCols: ("l" | "r")[] = ["l", ...A.map(() => "r" as const)];
  const leftCols: ("l" | "r")[] = ["l", ...A.map(() => "l" as const)];
  const checks = onlyDiff ? data.checks.filter((c) => new Set(A.map((a) => c.severity[a.id] ?? "")).size > 1) : data.checks;
  return (
    <div className="space-y-5">
      {A.some((a) => a.synthetic) && <SyntheticBanner />}
      <section aria-label="Outcome" className={`grid gap-4 md:grid-cols-2 ${A.length === 3 ? "xl:grid-cols-3" : A.length === 4 ? "xl:grid-cols-4" : ""}`}>
        {A.map((a, i) => (
          <article key={a.id} className="flex flex-col overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel">
            <span className="h-1" style={{ background: SERIES[i] }} aria-hidden />
            <div className="flex flex-1 flex-col p-4 sm:p-5">
              <h2 className="text-[15px] font-semibold leading-snug text-ink"><AuditName name={a.name} synthetic={a.synthetic} /></h2>
              <p className="mt-1 text-[12.5px] text-muted">{WORKFLOW_LABEL[a.workflow] ?? a.workflow}</p>
              <div className="my-4 flex items-center gap-4">
                <ScoreRing score={a.composite} outcome={a.outcome_label ?? undefined} size={72} stroke={6} compact />
                <div><OutcomeBadge label={a.outcome_label} /><p className="mt-2 text-[12.5px] text-muted">Coverage <span className="fig text-ink">{pct(a.coverage, 0)}</span></p></div>
              </div>
              <p className="text-[13px] leading-relaxed text-muted">{a.outcome_reason}</p>
              <Link href={`/audits/${a.id}`} className="mt-auto pt-4 text-[13px] font-medium text-accent hover:underline">Open full audit</Link>
            </div>
          </article>
        ))}
      </section>
      <div className="space-y-1">{data.notes.map((n) => <Note key={n}>• {n}</Note>)}</div>
      <Card>
        <GrowthCompareChart series={A.map((a) => ({ name: a.name, points: a.growth }))} caption={data.growth_basis} />
      </Card>
      <div className="grid gap-5 xl:grid-cols-2">
        <Card title="Key metrics" subtitle="Copied from each audit; nothing is recalculated for the comparison.">
          <Table label="Key metrics" head={head("Metric")} align={rightCols} rows={data.metrics.map((m) => [m.label, ...A.map((a) => fmt(a.metrics[m.key], m.format))])} />
        </Card>
        <Card title="Integrity dimensions" subtitle="0 to 100. A dash means no check in that dimension could run.">
          <ul className="divide-y divide-line">
            {data.dimensions.map((d) => (
              <li key={d.key} className="grid gap-x-5 gap-y-2 py-3 first:pt-0 sm:grid-cols-[150px_minmax(0,1fr)]">
                <span className="text-[13px] font-medium text-ink">{d.label}</span>
                <ul className="space-y-1.5">
                  {A.map((a, i) => {
                    const v = a.dimensions[d.key];
                    return (
                      <li key={a.id} className="grid grid-cols-[minmax(0,1fr)_2.5rem] items-center gap-3" aria-label={`${plainName(a.name)}: ${v ?? "not assessed"}`}>
                        <span className="block h-2 rounded-[2px] bg-panel2" aria-hidden>{v == null ? <span className="ba-hatch block h-2 rounded-[2px]" /> : <span className="ba-bar block h-2 rounded-[2px]" style={{ width: `${Math.max(v, 1)}%`, background: SERIES[i] }} />}</span>
                        <span className="fig text-right text-[12.5px] text-ink">{v ?? "—"}</span>
                      </li>
                    );
                  })}
                </ul>
              </li>
            ))}
          </ul>
        </Card>
      </div>
      <Card title="Findings by check" subtitle="'Not run' means the check does not exist in that audit's workflow."
        actions={<label className="flex items-center gap-2 text-[13px] text-muted"><input type="checkbox" checked={onlyDiff} onChange={(e) => setOnlyDiff(e.target.checked)} />Only differences</label>}>
        {checks.length ? (
          <Table label="Findings by check" head={head("Check")} align={leftCols}
            rows={checks.map((c) => [c.title, ...A.map((a) => (c.severity[a.id] ? <SeverityBadge key={a.id} s={c.severity[a.id]!} /> : <span key={a.id} className="text-[12px] text-muted">not run</span>))])} />
        ) : <Note>Every check returned the same severity in all of these audits.</Note>}
      </Card>
      <Card title="Reproducibility">
        <Table label="Reproducibility" head={head("Fingerprint")} align={leftCols} rows={[
          ["Dataset SHA-256", ...A.map((a) => <span key={a.id} className="fig text-[12px]">{a.dataset_sha256?.slice(0, 16) ?? "—"}…</span>)],
          ["Config hash", ...A.map((a) => <span key={a.id} className="fig text-[12px]">{a.config_hash?.slice(0, 16) ?? "—"}…</span>)],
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
      <Suspense fallback={<LoadingBlock label="Loading comparison" rows={6} />}><CompareView /></Suspense>
    </>
  );
}
