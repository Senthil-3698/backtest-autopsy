"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo, ThemeToggle } from "@/components/AppShell";
import { AuditView, type TabId } from "@/components/AuditView";
import { ErrorBox } from "@/components/ui";
import { api, type AuditResult } from "@/lib/api";

export default function Shared() {
  const { token } = useParams<{ token: string }>();
  const [d, setD] = useState<{ name: string; result: AuditResult } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState<TabId>("summary");
  useEffect(() => {
    api.shared(token).then(setD).catch((e: Error) => setErr(e.message));
  }, [token]);
  return (
    <div className="min-h-screen">
      <header className="flex h-12 items-center justify-between border-b border-line bg-panel px-4"><Logo /><ThemeToggle /></header>
      <main className="mx-auto max-w-[1400px] p-4 lg:p-6">
        {err && <ErrorBox>{err}</ErrorBox>}
        {d && (
          <>
            <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-widest text-muted">Shared Strategy Integrity Report · read-only</div>
                <h1 className="text-xl font-semibold">{d.name}</h1>
              </div>
              <a href={`/api/v1/shared/${token}/report.pdf`} className="rounded border border-line px-3 py-2 text-[13px] font-semibold hover:bg-panel2">Download PDF</a>
            </div>
            <AuditView r={d.result} tab={tab} onTab={setTab} />
          </>
        )}
        {!d && !err && <div className="text-[13px] text-muted">Loading…</div>}
      </main>
    </div>
  );
}
