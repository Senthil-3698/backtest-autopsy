"use client";

import { CircleCheck, FolderOpen, Monitor, Moon, Sun, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { AccessKeyCard } from "@/components/AccessKeyCard";
import { PageHeader } from "@/components/PageHeader";
import { Button, ConfirmDialog, DemoBadge, EmptyState, ErrorBox, IconButton, KV, LoadingBlock, Table, type ConfirmRequest } from "@/components/ui";
import { api, type DatasetInfo } from "@/lib/api";
import { dateTime, int } from "@/lib/format";
import { useAudits } from "@/lib/useAudits";

type Meta = Awaited<ReturnType<typeof api.meta>>;
const SECTIONS = [["appearance", "Appearance"], ["access", "Access key and devices"], ["files", "Uploaded files"], ["retention", "Data retention"], ["delete", "Delete data"]] as const;

function Section({ id, title, body, children }: { id: string; title: string; body?: ReactNode; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-h`} className="scroll-mt-20 rounded-[var(--radius-card)] border border-line bg-panel">
      <header className="border-b border-line px-4 py-3.5 sm:px-6"><h2 id={`${id}-h`} className="text-[15px] font-semibold text-ink">{title}</h2>{body && <p className="mt-0.5 text-[13px] text-muted">{body}</p>}</header>
      <div className="p-4 sm:p-6">{children}</div>
    </section>
  );
}

function ThemePicker() {
  const [saved, setSaved] = useState<string | null>(null);
  useEffect(() => setSaved(document.documentElement.dataset.theme ?? "dark"), []);
  const pick = (t: string) => {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("ba-theme", t); } catch { /* storage blocked: the choice lasts for this page */ }
    setSaved(t);
  };
  return (
    <fieldset>
      <legend className="mb-3 text-[13px] text-muted">Saved in this browser.</legend>
      <div className="grid max-w-md grid-cols-2 gap-3">
        {[["dark", "Dark", Moon, "#090D13", "#151C27", "#C7FF55"], ["light", "Light", Sun, "#F1F3F5", "#FFFFFF", "#4B7A00"]].map(([t, label, I, bg, panel, line]) => {
          const Icon = I as typeof Monitor;
          const on = saved === t;
          return (
            <label key={t as string} className={`relative cursor-pointer overflow-hidden rounded-md border has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent ${on ? "border-accent" : "border-line-strong hover:border-subtle"}`}>
              <input type="radio" name="theme" className="absolute inset-0 z-10 m-0 size-full cursor-pointer appearance-none opacity-0" checked={on} onChange={() => pick(t as string)} />
              <span className="block p-3" style={{ background: bg as string }} aria-hidden>
                <span className="block rounded-[3px] p-2.5" style={{ background: panel as string }}>
                  <svg viewBox="0 0 120 34" className="block w-full"><path d="M0 30 L18 25 L32 27 L50 17 L66 20 L84 9 L100 13 L120 3" fill="none" stroke={line as string} strokeWidth="2" /></svg>
                </span>
              </span>
              <span className={`flex items-center gap-2 border-t border-line px-3 py-2.5 text-[13px] ${on ? "font-medium text-ink" : "text-muted"}`}><Icon className="size-4" strokeWidth={1.75} aria-hidden />{label as string}{on && <CircleCheck className="ml-auto size-4 text-accent" strokeWidth={2} aria-hidden />}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export default function Settings() {
  const { reload } = useAudits();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [ds, setDs] = useState<DatasetInfo[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<ConfirmRequest | null>(null);
  const load = useCallback(() => {
    api.meta().then(setMeta).catch((e: Error) => setErr(e.message));
    api.datasets().then(setDs).catch((e: Error) => setErr(e.message));
  }, []);
  useEffect(load, [load]);
  const changed = () => { load(); void reload(); };

  const act = (fn: () => Promise<unknown>, done: string) => async () => {
    setErr(null);
    setMsg(null);
    try {
      await fn();
      setMsg(done);
    } catch (e) {
      setErr((e as Error).message);
    }
    changed();
  };
  const delDs = (d: DatasetInfo) => setConfirm({
    title: "Delete this file?", confirm: "Delete file and audits", run: act(() => api.deleteDataset(d.id), `${d.name} has been deleted.`),
    body: <><span className="font-medium text-ink">{d.name}</span> and every audit, report and share link based on it will be permanently deleted.</>,
  });
  const delAll = () => setConfirm({
    title: "Delete all of your data?", confirm: "Delete everything", run: act(() => api.deleteAll(), "All of your data has been deleted."),
    body: "All of your uploaded files, audits, reports and share links will be permanently deleted from the server. This cannot be undone.",
  });

  return (
    <>
      <PageHeader title="Settings" subtitle="Appearance, access on other devices, data retention and deletion." />
      <div className="grid gap-6 lg:grid-cols-[200px_minmax(0,1fr)]">
        <nav aria-label="Settings sections" className="min-w-0 lg:sticky lg:top-20 lg:self-start">
          <ul className="flex gap-1 overflow-x-auto text-[13px] [scrollbar-width:none] lg:flex-col">
            {SECTIONS.map(([id, label]) => <li key={id}><a href={`#${id}`} className="block whitespace-nowrap rounded-md px-3 py-2 text-muted hover:bg-panel2 hover:text-ink">{label}</a></li>)}
          </ul>
        </nav>
        <div className="min-w-0 max-w-4xl space-y-5">
          {err && <ErrorBox>{err}</ErrorBox>}
          {msg && <div role="status" className="flex items-center gap-2.5 rounded-[var(--radius-card)] border border-ok/35 bg-ok/8 px-4 py-3 text-[13.5px] text-ok"><CircleCheck className="size-4 shrink-0" strokeWidth={1.75} aria-hidden />{msg}</div>}
          <Section id="appearance" title="Appearance"><ThemePicker /></Section>
          <Section id="access" title="Access on another device"><AccessKeyCard onChanged={changed} /></Section>
          <Section id="files" title="Uploaded files" body="Deleting a file also deletes the audits based on it.">
            {!ds ? !err && <LoadingBlock label="Loading files" rows={2} /> : ds.length === 0 ? <EmptyState icon={FolderOpen} title="No files stored" body="Files you upload appear here until they expire or you delete them." /> : (
              <Table label="Uploaded files" head={["File", "Kind", "Rows", "SHA-256", "Uploaded", "Raw file expires", <span key="d" className="sr-only">Delete</span>]} align={["l", "l", "r", "l", "l", "l", "r"]}
                rows={ds.map((d) => [d.synthetic ? <span key="n" className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">{d.name}<DemoBadge /></span> : d.name, d.kind.replaceAll("_", " "), int(d.n_rows), <span key="h" className="fig text-[12px] text-muted">{d.sha256.slice(0, 10)}…</span>, dateTime(d.created_at),
                  d.file_available ? dateTime(d.expires_at) : "already deleted", <IconButton key="x" label={`Delete ${d.name}`} icon={Trash2} tone="danger" onClick={() => delDs(d)} />])} />
            )}
          </Section>
          <Section id="retention" title="Data retention">
            {meta && <KV cols={2} rows={[["Processing", "Server-side (disclosed)"], ["Raw files deleted after", `${meta.retention_days} days`], ["Audit results deleted after", `${meta.result_retention_days} days`], ["Upload limit", `${meta.max_upload_mb} MB, ${int(meta.max_rows)} rows`], ["Engine version", meta.engine_version]]} />}
            <p className="mt-4 text-[13px] leading-relaxed text-muted">{meta?.processing} Your data is linked to a private key stored in this browser&apos;s cookies. Clearing cookies removes your access to it unless you have saved your access key. The site counts page visits as anonymous daily totals: no visitor, address or device is recorded. Feedback sent from a report is stored without your audit, browser or address attached, so it cannot be deleted on request later. It is removed after a year.</p>
          </Section>
          <section id="delete" aria-labelledby="delete-h" className="flex scroll-mt-20 flex-col gap-4 rounded-[var(--radius-card)] border border-critical/40 bg-panel p-4 sm:flex-row sm:items-center sm:justify-between sm:p-6">
            <div><h2 id="delete-h" className="text-[15px] font-semibold text-ink">Delete everything</h2><p className="mt-1 max-w-xl text-[13px] leading-relaxed text-muted">Removes every file, audit, report and share link associated with this browser from the server. Feedback you sent is not linked to you, so it is not included.</p></div>
            <Button variant="danger" icon={Trash2} onClick={delAll}>Delete all my data</Button>
          </section>
        </div>
      </div>
      <ConfirmDialog request={confirm} onClose={() => setConfirm(null)} />
    </>
  );
}
