"use client";

import { useCallback, useEffect, useState } from "react";
import { AccessKeyCard } from "@/components/AccessKeyCard";
import { ThemeToggle } from "@/components/AppShell";
import { PageHeader } from "@/components/PageHeader";
import { CircleCheck, Trash2 } from "lucide-react";
import { Button, Card, EmptyState, ErrorBox, KV, Table, DemoBadge } from "@/components/ui";
import { api, type DatasetInfo } from "@/lib/api";
import { dateTime, int } from "@/lib/format";

type Meta = Awaited<ReturnType<typeof api.meta>>;

export default function Settings() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [ds, setDs] = useState<DatasetInfo[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => {
    api.meta().then(setMeta).catch((e: Error) => setErr(e.message));
    api.datasets().then(setDs).catch((e: Error) => setErr(e.message));
  }, []);
  useEffect(load, [load]);

  const delDs = async (id: string) => {
    if (!window.confirm("Permanently delete this file and every audit and share link based on it?")) return;
    await api.deleteDataset(id).catch((e: Error) => setErr(e.message));
    load();
  };
  const delAll = async () => {
    if (!window.confirm("Permanently delete ALL of your uploaded files, audits, reports and share links? This cannot be undone.")) return;
    try {
      await api.deleteAll();
      setMsg("All of your data has been deleted.");
      load();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  return (
    <>
      <PageHeader title="Settings" subtitle="Appearance, access on other devices, data retention and deletion." />
      {err && <ErrorBox>{err}</ErrorBox>}
      {msg && <div role="status" className="mb-6 flex items-center gap-2.5 rounded-xl border border-ok/30 bg-ok/8 px-4 py-3 text-[13.5px] text-ok"><CircleCheck className="size-4 shrink-0" strokeWidth={1.75} aria-hidden />{msg}</div>}
      <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
        <Card title="Appearance"><div className="flex items-center justify-between gap-3 text-[13.5px] text-muted">Theme <ThemeToggle withLabel /></div></Card>
        <Card title="Data handling">
          {meta && (
            <KV cols={1} rows={[["Processing", "Server-side (disclosed)"], ["Raw files deleted after", `${meta.retention_days} days`], ["Audit results deleted after", `${meta.result_retention_days} days`],
              ["Upload limit", `${meta.max_upload_mb} MB · ${int(meta.max_rows)} rows`], ["Engine version", meta.engine_version]]} />
          )}
          <p className="mt-4 text-[13px] leading-relaxed text-muted">{meta?.processing} Your data is linked to a private key stored in this browser&apos;s cookies. Clearing cookies removes your access to it unless you have saved your access key (below).</p>
        </Card>
        <AccessKeyCard onChanged={load} />
        <Card title="Uploaded files" className="lg:col-span-2">
          {ds && ds.length === 0 ? <EmptyState title="No files stored" body="Files you upload appear here until they expire or you delete them." /> : (
            <Table head={["File", "Kind", "Rows", "SHA-256", "Uploaded", "Raw file expires", ""]} align={["l", "l", "r", "l", "l", "l", "l"]}
              rows={(ds ?? []).map((d) => [d.synthetic ? <span key="n" className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">{d.name}<DemoBadge /></span> : d.name, d.kind, int(d.n_rows), <span key="h" className="num text-[12px]">{d.sha256.slice(0, 16)}…</span>, dateTime(d.created_at),
                d.file_available ? dateTime(d.expires_at) : "already deleted", <button key="x" type="button" onClick={() => delDs(d.id)} aria-label={`Delete ${d.name}`} title="Delete" className="inline-flex size-8 items-center justify-center rounded-lg text-subtle hover:bg-critical/8 hover:text-critical"><Trash2 className="size-4" strokeWidth={1.75} aria-hidden /></button>])} />
          )}
        </Card>
        <Card title="Delete everything" className="lg:col-span-2">
          <p className="mb-5 text-[13.5px] leading-relaxed text-muted">Removes every file, audit, report and share link associated with this browser from the server.</p>
          <Button variant="danger" icon={Trash2} onClick={delAll}>Delete all my data</Button>
        </Card>
      </div>
    </>
  );
}
