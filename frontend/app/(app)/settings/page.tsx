"use client";

import { useCallback, useEffect, useState } from "react";
import { ThemeToggle } from "@/components/AppShell";
import { PageHeader } from "@/components/PageHeader";
import { Button, Card, EmptyState, ErrorBox, KV, Table } from "@/components/ui";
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
      <PageHeader title="Settings" subtitle="Appearance, data retention and deletion." />
      {err && <ErrorBox>{err}</ErrorBox>}
      {msg && <div className="mb-3 rounded border border-ok/40 bg-ok/10 px-3 py-2 text-[13px] text-ok">{msg}</div>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Appearance"><div className="flex items-center gap-3 text-[13px]">Theme <ThemeToggle /></div></Card>
        <Card title="Data handling">
          {meta && (
            <KV cols={1} rows={[["Processing", "Server-side (disclosed)"], ["Raw files deleted after", `${meta.retention_days} days`], ["Audit results deleted after", `${meta.result_retention_days} days`],
              ["Upload limit", `${meta.max_upload_mb} MB · ${int(meta.max_rows)} rows`], ["Engine version", meta.engine_version]]} />
          )}
          <p className="mt-2 text-xs text-muted">{meta?.processing} Your data is linked to a private key stored in this browser&apos;s cookies. Clearing cookies removes your access to it.</p>
        </Card>
        <Card title="Uploaded files" className="lg:col-span-2">
          {ds && ds.length === 0 ? <EmptyState title="No files stored" body="Files you upload appear here until they expire or you delete them." /> : (
            <Table head={["File", "Kind", "Rows", "SHA-256", "Uploaded", "Raw file expires", ""]} align={["l", "l", "r", "l", "l", "l", "l"]}
              rows={(ds ?? []).map((d) => [d.name + (d.synthetic ? " (synthetic)" : ""), d.kind, int(d.n_rows), <span key="h" className="num text-[11px]">{d.sha256.slice(0, 16)}…</span>, dateTime(d.created_at),
                d.file_available ? dateTime(d.expires_at) : "already deleted", <button key="x" type="button" onClick={() => delDs(d.id)} className="text-[12px] text-muted hover:text-critical">Delete</button>])} />
          )}
        </Card>
        <Card title="Delete everything" className="lg:col-span-2">
          <p className="mb-3 text-[13px] text-muted">Removes every file, audit, report and share link associated with this browser from the server.</p>
          <Button variant="danger" onClick={delAll}>Delete all my data</Button>
        </Card>
      </div>
    </>
  );
}
