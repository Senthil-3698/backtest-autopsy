"use client";

import { ArrowUpRight, Download, FileText, Plus, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { ReportPreview, reportSections } from "@/components/ReportPreview";
import { AuditName, Button, Dialog, EmptyState, ErrorBox, LoadingBlock, OutcomeBadge, inputCls } from "@/components/ui";
import { api, type AnalysisDetail } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime } from "@/lib/format";
import { useAudits } from "@/lib/useAudits";

const pdf = (id: string) => `/api/v1/analyses/${id}/report.pdf`;

export default function Reports() {
  const { list, error } = useAudits();
  const [q, setQ] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState<AnalysisDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const all = list?.filter((a) => a.status === "completed");
  const rows = all?.filter((a) => a.name.toLowerCase().includes(q.trim().toLowerCase()));
  const current = picked ?? all?.[0]?.id ?? null;

  useEffect(() => {
    if (!current) return;
    let stop = false;
    setErr(null);
    setDetail(null);
    api.analysis(current).then((d) => { if (!stop) setDetail(d); }).catch((e: Error) => { if (!stop) setErr(e.message); });
    return () => { stop = true; };
  }, [current]);

  const pick = (id: string) => {
    setPicked(id);
    // Beside the list on wide screens, over it on narrow ones.
    if (!window.matchMedia("(min-width: 1280px)").matches) setOpen(true);
  };

  const body = err ? <ErrorBox>{err}</ErrorBox> : !detail?.result ? <LoadingBlock label="Loading report" rows={6} /> : <ReportPreview a={detail} r={detail.result} />;
  return (
    <>
      <PageHeader title="Reports" subtitle="A Strategy Integrity Report exists for every completed audit. Each PDF has 16 sections, including methodology and reproducibility information." />
      {error && <ErrorBox>{error}</ErrorBox>}
      {!all || !rows ? !error && <LoadingBlock label="Loading reports" rows={5} /> : all.length === 0 ? (
        <div className="rounded-[var(--radius-card)] border border-line bg-panel"><EmptyState icon={FileText} title="No reports yet" body="A report is generated for every completed audit." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} /></div>
      ) : (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(340px,5fr)_minmax(0,7fr)]">
          <section aria-label="Report library" className="rounded-[var(--radius-card)] border border-line bg-panel">
            <div className="relative border-b border-line p-3"><Search className="pointer-events-none absolute left-6 top-5.5 size-4 text-subtle" strokeWidth={1.75} aria-hidden /><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search reports" aria-label="Search reports" className={`${inputCls} pl-9`} /></div>
            {rows.length === 0 && <p className="px-4 py-8 text-center text-[13px] text-muted">No report matches “{q}”.</p>}
            <ul className="divide-y divide-line">
              {rows.map((a) => {
                const on = a.id === current;
                return (
                  <li key={a.id} className={`relative flex items-start gap-3 px-4 py-3.5 transition-colors ${on ? "xl:bg-accent-soft" : "hover:bg-panel2/60"}`}>
                    <button type="button" onClick={() => pick(a.id)} aria-current={on ? "true" : undefined} className="min-w-0 flex-1 text-left">
                      <span className="block text-[14px] font-medium leading-snug text-ink"><AuditName name={a.name} synthetic={a.synthetic} /></span>
                      <span className="mt-1 block text-[12.5px] text-muted">{WORKFLOW_LABEL[a.workflow] ?? a.workflow}, {dateTime(a.finished_at)}</span>
                      <span className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1"><OutcomeBadge label={a.outcome_label} /><span className="text-[12.5px] text-muted">Score <span className="fig text-ink">{a.composite_score ?? "—"}</span></span></span>
                    </button>
                    <a href={pdf(a.id)} aria-label={`Download PDF: ${a.name}`} className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md border border-line-strong px-2.5 text-[12.5px] font-medium text-ink hover:bg-panel2"><Download className="size-3.5" strokeWidth={1.75} aria-hidden />PDF</a>
                  </li>
                );
              })}
            </ul>
          </section>
          <section aria-label="Report preview" className="hidden overflow-hidden rounded-[var(--radius-card)] border border-line bg-bg2 xl:sticky xl:top-[4.5rem] xl:flex xl:max-h-[calc(100vh-6rem)] xl:flex-col">
            <div className="flex items-center justify-between gap-3 border-b border-line bg-panel px-4 py-2.5">
              <span className="text-[13px] font-medium text-ink">Preview <span className="font-normal text-muted">excerpt of the PDF</span></span>
              {current && <span className="flex gap-2"><Button size="sm" variant="ghost" icon={ArrowUpRight} href={`/audits/${current}`}>Open audit</Button><Button size="sm" icon={Download} href={pdf(current)} download>Download PDF</Button></span>}
            </div>
            <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] overflow-y-auto 2xl:grid-cols-[minmax(0,1fr)_210px]" tabIndex={0} role="region" aria-label="Report excerpt">
              <div className="p-5"><div className="mx-auto max-w-[680px] rounded-[2px] border border-line bg-panel px-8 py-9 shadow-[var(--shadow-pop)]">{body}</div></div>
              <Contents ml={!!detail?.result?.ml} className="hidden py-6 pr-5 2xl:block" />
            </div>
          </section>
        </div>
      )}
      <Dialog open={open} onClose={() => setOpen(false)} title="Report preview" width={760} footer={current && <><Button variant="ghost" icon={ArrowUpRight} href={`/audits/${current}`}>Open audit</Button><Button icon={Download} href={pdf(current)} download>Download PDF</Button></>}>
        {body}
        <Contents ml={!!detail?.result?.ml} className="mt-8 border-t border-line pt-5" />
      </Dialog>
    </>
  );
}

function Contents({ ml, className }: { ml: boolean; className: string }) {
  return (
    <aside className={className}>
      <h3 className="text-[12.5px] font-semibold text-ink">In the full PDF</h3>
      <ol className="mt-2 space-y-1.5 text-[12.5px] leading-snug text-muted">{reportSections(ml).map((s, i) => <li key={s} className="flex gap-2.5"><span className="fig w-4 shrink-0 text-right text-subtle">{i + 1}</span>{s}</li>)}</ol>
    </aside>
  );
}
