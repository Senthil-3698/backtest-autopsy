"use client";

import { ArrowDown, ArrowUp, Files, GitCompareArrows, Plus, Search, SearchX, Trash2, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { MeterCell, StatusCell, coverageText } from "@/components/AuditRow";
import { PageHeader } from "@/components/PageHeader";
import { AuditName, Button, ConfirmDialog, EmptyState, ErrorBox, IconButton, LoadingBlock, OutcomeBadge, inputCls, type ConfirmRequest } from "@/components/ui";
import { api, type AnalysisSummary } from "@/lib/api";
import { OUTCOME_CLS, WORKFLOW_LABEL, dateTime } from "@/lib/format";
import { isActive, plainName, useAudits } from "@/lib/useAudits";

type SortKey = "name" | "workflow" | "status" | "outcome_label" | "composite_score" | "coverage" | "n_concerns" | "created_at";
const COLS: { key: SortKey; label: string; right?: boolean }[] = [
  { key: "name", label: "Audit" }, { key: "workflow", label: "Workflow" }, { key: "status", label: "Status" }, { key: "outcome_label", label: "Verdict" },
  { key: "composite_score", label: "Score", right: true }, { key: "coverage", label: "Coverage", right: true }, { key: "n_concerns", label: "Concerns", right: true }, { key: "created_at", label: "Created" },
];
const EMPTY = { q: "", workflow: "", status: "", verdict: "", source: "", from: "", to: "" };
const VERDICT_RANK = Object.keys(OUTCOME_CLS);

function matches(a: AnalysisSummary, f: typeof EMPTY) {
  // Dates are compared in the visitor's own time zone, the one the Created column uses.
  const t = new Date(a.created_at).getTime();
  return (!f.q || a.name.toLowerCase().includes(f.q.trim().toLowerCase()))
    && (!f.workflow || a.workflow === f.workflow)
    && (!f.status || (f.status === "running" ? isActive(a) : a.status === f.status))
    && (!f.verdict || a.outcome_label === f.verdict)
    && (!f.source || a.synthetic === (f.source === "demo"))
    && (!f.from || t >= new Date(`${f.from}T00:00:00`).getTime())
    && (!f.to || t <= new Date(`${f.to}T23:59:59.999`).getTime());
}

function compare(a: AnalysisSummary, b: AnalysisSummary, key: SortKey, dir: 1 | -1) {
  const val = (x: AnalysisSummary) => (key === "name" ? plainName(x.name).toLowerCase() : key === "outcome_label" ? (x.outcome_label ? VERDICT_RANK.indexOf(x.outcome_label) : null) : x[key]);
  const [x, y] = [val(a), val(b)];
  if (x == null || y == null) return x == null && y == null ? 0 : x == null ? 1 : -1; // missing values last, either way round
  return (x < y ? -1 : x > y ? 1 : 0) * dir;
}

export default function Audits() {
  const { list, error, reload } = useAudits();
  const [err, setErr] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [f, setF] = useState(EMPTY);
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "created_at", dir: -1 });
  const [confirm, setConfirm] = useState<ConfirmRequest | null>(null);
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= 4 ? p : [...p, id]));
  const rows = useMemo(() => (list ?? []).filter((a) => matches(a, f)).sort((a, b) => compare(a, b, sort.key, sort.dir)), [list, f, sort]);
  const filtered = Object.values(f).some(Boolean);
  const set = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const chosen = picked.map((id) => list?.find((a) => a.id === id)).filter((a): a is AnalysisSummary => !!a);

  const del = (a: AnalysisSummary) => setConfirm({
    title: "Delete this audit?", confirm: "Delete audit",
    body: <><span className="font-medium text-ink">{plainName(a.name)}</span> and its report will be deleted. The uploaded file is kept until you delete it in Settings or it expires.</>,
    run: async () => {
      try {
        await api.deleteAnalysis(a.id);
        setPicked((p) => p.filter((x) => x !== a.id));
        await reload();
      } catch (e) {
        setErr((e as Error).message);
      }
    },
  });

  const select = (k: keyof typeof EMPTY, label: string, options: [string, string][]) => (
    <select aria-label={label} value={f[k]} onChange={set(k)} className={`${inputCls} ${f[k] ? "!border-accent" : ""}`}>
      <option value="">{label}: any</option>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );

  return (
    <>
      <PageHeader title="My Audits" subtitle="Every analysis run from this browser. Tick two to four completed audits to compare them." actions={<Button href="/autopsy/new" icon={Plus}>New autopsy</Button>} />
      {(err ?? error) && <div className="mb-5"><ErrorBox>{err ?? error}</ErrorBox></div>}
      {!list ? !error && <LoadingBlock label="Loading audits" rows={6} /> : list.length === 0 ? (
        <div className="rounded-[var(--radius-card)] border border-line bg-panel"><EmptyState icon={Files} title="No audits yet" body="Your completed and running audits will appear here." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} /></div>
      ) : (
        <div className="rounded-[var(--radius-card)] border border-line bg-panel">
          <div className="grid gap-2 border-b border-line p-3 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-[minmax(220px,1.6fr)_repeat(4,minmax(0,1fr))_auto_auto]" role="search" aria-label="Filter audits">
            <span className="relative sm:col-span-2 lg:col-span-4 2xl:col-span-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 size-4 text-subtle" strokeWidth={1.75} aria-hidden />
              <input type="search" value={f.q} onChange={set("q")} placeholder="Search by name" aria-label="Search audits by name" className={`${inputCls} pl-9`} />
            </span>
            {select("workflow", "Workflow", Object.entries(WORKFLOW_LABEL))}
            {select("status", "Status", [["completed", "Completed"], ["running", "In progress"], ["failed", "Failed"]])}
            {select("verdict", "Verdict", VERDICT_RANK.map((v) => [v, v]))}
            {select("source", "Data", [["own", "My data"], ["demo", "Demo samples"]])}
            <label className="flex items-center gap-2 text-[12.5px] text-muted"><span className="shrink-0">From</span><input type="date" value={f.from} max={f.to || undefined} onChange={set("from")} className={inputCls} /></label>
            <label className="flex items-center gap-2 text-[12.5px] text-muted"><span className="shrink-0">To</span><input type="date" value={f.to} min={f.from || undefined} onChange={set("to")} className={inputCls} /></label>
          </div>
          <div className="flex min-h-11 items-center justify-between gap-3 border-b border-line px-4 text-[12.5px] text-muted">
            <span role="status"><span className="num text-ink">{rows.length}</span> of <span className="num">{list.length}</span> audits</span>
            {filtered && <button type="button" onClick={() => setF(EMPTY)} className="inline-flex items-center gap-1 hover:text-ink"><X className="size-3.5" strokeWidth={2} aria-hidden />Clear filters</button>}
          </div>
          {rows.length === 0 ? <EmptyState icon={SearchX} title="No audit matches these filters" body="Loosen or clear the filters to see more." action={<Button variant="ghost" onClick={() => setF(EMPTY)}>Clear filters</Button>} /> : (
            <div className="scroll-x relative overflow-x-auto" tabIndex={0} role="region" aria-label="Audits (scrolls sideways on small screens)">
              <table className="w-full text-[13px]">
                <thead>
                  <tr className="border-b border-line-strong text-left text-[12px] text-muted">
                    <th scope="col" className="w-10 py-2 pl-4"><span className="sr-only">Select</span></th>
                    {COLS.map((c) => {
                      const on = sort.key === c.key;
                      const Arrow = sort.dir === 1 ? ArrowUp : ArrowDown;
                      return (
                        <th key={c.key} scope="col" aria-sort={on ? (sort.dir === 1 ? "ascending" : "descending") : undefined} className={`whitespace-nowrap py-1 pr-4 font-medium ${c.right ? "text-right" : ""}`}>
                          <button type="button" onClick={() => setSort({ key: c.key, dir: on ? (sort.dir === 1 ? -1 : 1) : c.right || c.key === "created_at" ? -1 : 1 })} className={`inline-flex h-7 items-center gap-1 hover:text-ink ${on ? "text-ink" : ""}`}>
                            {c.label}{on && <Arrow className="size-3" strokeWidth={2.25} aria-hidden />}
                          </button>
                        </th>
                      );
                    })}
                    <th scope="col" className="w-12"><span className="sr-only">Delete</span></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((a) => {
                    const on = picked.includes(a.id);
                    return (
                      <tr key={a.id} className={`border-b border-line transition-colors last:border-0 ${on ? "bg-accent-soft" : "hover:bg-panel2/60"}`}>
                        <td className="py-2.5 pl-4 pr-3"><input type="checkbox" className="block" aria-label={`Select ${a.name} for comparison`} disabled={a.status !== "completed" || (!on && picked.length >= 4)} checked={on} onChange={() => toggle(a.id)} /></td>
                        <td className="min-w-56 py-2.5 pr-4"><Link href={`/audits/${a.id}`} className="font-medium text-ink hover:text-accent"><AuditName name={a.name} synthetic={a.synthetic} /></Link></td>
                        <td className="whitespace-nowrap py-2.5 pr-4 text-muted">{WORKFLOW_LABEL[a.workflow] ?? a.workflow}</td>
                        <td className="whitespace-nowrap py-2.5 pr-4"><StatusCell a={a} /></td>
                        <td className="py-2.5 pr-4"><OutcomeBadge label={a.outcome_label} /></td>
                        <td className="py-2.5 pr-4 text-right"><MeterCell value={a.composite_score} /></td>
                        <td className="num py-2.5 pr-4 text-right">{coverageText(a.coverage)}</td>
                        <td className="num py-2.5 pr-4 text-right">{a.n_concerns ?? "—"}</td>
                        <td className="whitespace-nowrap py-2.5 pr-4 text-muted">{dateTime(a.created_at)}</td>
                        <td className="py-1 pr-2"><IconButton label={`Delete ${a.name}`} icon={Trash2} tone="danger" onClick={() => del(a)} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
      <AnimatePresence>
        {picked.length > 0 && (
          <motion.div initial={{ y: 24, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 24, opacity: 0 }} transition={{ duration: 0.2 }} role="region" aria-label="Comparison selection"
            className="sticky bottom-4 z-20 mx-auto mt-5 flex w-full max-w-3xl flex-wrap items-center justify-between gap-3 rounded-[var(--radius-card)] border border-line-strong bg-raise px-4 py-3 shadow-[var(--shadow-pop)]">
            <ul className="flex min-w-0 flex-1 flex-wrap gap-1.5">
              {chosen.map((a) => <li key={a.id} className="inline-flex max-w-52 items-center gap-1 rounded border border-line-strong bg-panel py-1 pl-2 pr-1 text-[12.5px]"><span className="truncate">{plainName(a.name)}</span><button type="button" onClick={() => toggle(a.id)} aria-label={`Remove ${plainName(a.name)}`} className="rounded p-0.5 text-subtle hover:text-ink"><X className="size-3" strokeWidth={2.25} aria-hidden /></button></li>)}
            </ul>
            <span className="flex items-center gap-2">
              {picked.length < 2 && <span className="text-[12.5px] text-muted">Pick at least one more</span>}
              <Button icon={GitCompareArrows} href={picked.length >= 2 ? `/compare?ids=${picked.join(",")}` : undefined} disabled={picked.length < 2}>Compare ({picked.length})</Button>
            </span>
          </motion.div>
        )}
      </AnimatePresence>
      <ConfirmDialog request={confirm} onClose={() => setConfirm(null)} />
    </>
  );
}
