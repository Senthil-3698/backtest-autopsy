"use client";

import type { ReactNode } from "react";
import type { AnalysisDetail, AuditResult } from "@/lib/api";
import { WORKFLOW_LABEL, date, dateTime, int, num, pct } from "@/lib/format";
import { EvidenceGate, splitMetrics, sortFindings, words } from "./audit/shared";
import { Mark } from "./glyphs";
import { OutcomeBadge, SeverityBadge } from "./ui";

/** Section names as printed in the PDF (backend/backtest_autopsy/report). */
const COMMON_HEAD = ["Executive summary", "Strategy identification", "Dataset information", "Data quality assessment"];
const COMMON_TAIL = ["Limitations and unverifiable claims", "Overall integrity assessment", "Technical methodology", "Reproducibility information"];
const MIDDLE = ["Performance verification", "Risk analysis", "Transaction cost stress testing", "Drawdown analysis", "Robustness testing", "Bias diagnostics and all findings", "Parameter stability", "Benchmark comparison"];
const MIDDLE_ML = ["Predictive skill", "Label overlap", "Train/test comparison", "Cross-validation leakage probe", "Feature screen", "Bias diagnostics and all findings", "Model and training procedure", "Benchmark comparison"];
export const reportSections = (ml: boolean) => [...COMMON_HEAD, ...(ml ? MIDDLE_ML : MIDDLE), ...COMMON_TAIL];

function Rows({ items }: { items: [string, ReactNode][] }) {
  return <dl className="divide-y divide-line border-y border-line">{items.map(([k, v]) => <div key={k} className="flex justify-between gap-6 py-1.5"><dt className="text-muted">{k}</dt><dd className="num min-w-0 break-words text-right text-ink">{v}</dd></div>)}</dl>;
}

function Section({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="mt-8">
      <h3 className="mb-3 flex items-baseline gap-3 border-b border-line-strong pb-1.5 text-[14.5px] font-semibold text-ink"><span className="fig text-[13px] font-normal text-muted">{n}</span>{title}</h3>
      {children}
    </section>
  );
}

/** On-screen excerpt of the PDF, built from the same stored result the PDF is rendered from. */
export function ReportPreview({ a, r }: { a: AnalysisDetail; r: AuditResult }) {
  const sc = r.scores;
  const q = r.data_quality;
  const ts = r.performance?.timeseries ?? {};
  const top = sortFindings(r.findings).filter((f) => ["critical", "high", "moderate"].includes(f.severity)).slice(0, 5);
  const shaky = r.performance?.annualisation?.stable === false ? " (unstable)" : "";
  const { shown } = splitMetrics([
    { label: "Total return", raw: ts.total_return, value: pct(ts.total_return) }, { label: `CAGR${shaky}`, raw: ts.cagr, value: pct(ts.cagr) }, { label: `Sharpe ratio${shaky}`, raw: ts.sharpe, value: num(ts.sharpe) },
    { label: r.risk?.open_loss ? "Realised drawdown (closed trades)" : "Maximum drawdown", raw: ts.max_drawdown, value: pct(ts.max_drawdown) }, { label: "Drawdown with open trades (or worse)", raw: r.risk?.open_loss?.drawdown_including_open, value: pct(r.risk?.open_loss?.drawdown_including_open) }, { label: "Closed trades", raw: r.performance?.trades?.n_trades, value: int(r.performance?.trades?.n_trades) },
    { label: "Rank IC", raw: r.ml?.skill.rank_ic, value: num(r.ml?.skill.rank_ic, 3) }, { label: "p-value", raw: r.ml?.skill.p_value, value: num(r.ml?.skill.p_value, 3) },
  ]);
  return (
    <article className="text-[13px] leading-relaxed text-muted" aria-label={`Preview of the report for ${a.name}`}>
      <header className="border-b-2 border-ink pb-5">
        <div className="flex items-center gap-2 text-[12.5px] font-semibold text-ink"><Mark className="size-5" />Backtest Autopsy</div>
        <p className="mt-7 text-[13px]">Strategy Integrity Report</p>
        <h2 className="mt-1 text-[24px] font-semibold leading-tight tracking-[-0.02em] text-ink">{a.name}</h2>
        <p className="mt-2">{WORKFLOW_LABEL[a.workflow] ?? a.workflow}, completed {dateTime(a.finished_at)}{r.meta.synthetic && <span className="mt-1 block font-medium text-moderate">Synthetic demonstration data, not real performance.</span>}</p>
      </header>
      <Section n={1} title="Executive summary">
        <EvidenceGate r={r} />
        <div className="mb-3 flex flex-wrap items-center gap-3"><OutcomeBadge label={sc.outcome_label} large /><span>Score <span className="fig text-ink">{sc.composite ?? "—"}</span> of 100, coverage <span className="fig text-ink">{pct(sc.coverage, 0)}</span></span></div>
        <p className="text-ink">{sc.outcome_reason}</p>
        {sc.notice && <p className="mt-2 text-ink"><span className="font-medium text-moderate">Not checked. </span>{sc.notice}</p>}
        {top.length > 0 && <ul className="mt-4 space-y-3">{top.map((f) => <li key={f.check_id} className="grid gap-x-3 gap-y-1 sm:grid-cols-[104px_minmax(0,1fr)]"><span><SeverityBadge s={f.severity} /></span><span><span className="font-medium text-ink">{f.title}.</span> {f.plain_english}</span></li>)}</ul>}
      </Section>
      <Section n={3} title="Dataset information">
        <Rows items={[["File", r.meta.dataset_name ?? "—"], ["Rows received", int(q.rows_received)], ["Rows used", int(q.rows_usable)], ["Rows excluded", int(q.rows_excluded)], ["Data-quality score", num(q.score, 1)]]} />
      </Section>
      {shown.length > 0 && <Section n={5} title={r.ml ? "Predictive skill" : "Performance verification"}><Rows items={shown.map((m) => [m.label, m.value])} />{r.performance?.annualisation?.note && <p className="mt-2">{r.performance.annualisation.note}</p>}</Section>}
      {r.limitations.length > 0 && <Section n={13} title="Limitations and unverifiable claims"><ul className="list-disc space-y-1.5 pl-5">{r.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Section>}
      <Section n={16} title="Reproducibility information">
        <Rows items={[["Engine version", r.meta.engine_version], ["Generated", date(r.meta.generated_at)], ["Verification level", words(r.meta.verification_level)], ["Random seed", String(r.meta.seed)], ["Dataset SHA-256", r.meta.dataset_fingerprint_sha256 ?? "—"], ["Configuration hash", r.meta.config_hash_sha256]]} />
      </Section>
      <p className="mt-8 border-t border-line pt-4 text-[12px]">{r.meta.disclaimer}</p>
    </article>
  );
}
