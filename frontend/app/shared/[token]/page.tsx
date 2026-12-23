"use client";

import { Download, Eye } from "lucide-react";
import Link from "next/link";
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
      <header className="sticky top-0 z-20 border-b border-line bg-panel/90 backdrop-blur"><div className="mx-auto flex h-16 max-w-[1320px] items-center justify-between px-4 sm:px-6 lg:px-10"><Logo /><ThemeToggle /></div></header>
      <main className="mx-auto max-w-[1320px] px-4 py-6 sm:px-6 sm:py-8 lg:px-10 lg:py-10">
        {err && (
          <div>
            <h1 className="mb-2 text-[26px] font-medium leading-tight tracking-[-0.025em]">Shared report unavailable</h1>
            <p className="mb-5 text-[14px] text-muted">The link may have been revoked or may have expired.</p>
            <ErrorBox>{err}</ErrorBox>
            <Link href="/" className="mt-5 inline-flex h-9 items-center rounded-lg border border-line-strong bg-panel px-4 text-[13.5px] font-medium hover:bg-panel2">Go to Backtest Autopsy</Link>
          </div>
        )}
        {d && (
          <>
            <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <div className="mb-2 inline-flex items-center gap-2 text-[13px] text-muted"><Eye className="size-4" strokeWidth={1.75} aria-hidden />Shared Strategy Integrity Report · read-only</div>
                <h1 className="text-[26px] font-medium leading-tight tracking-[-0.025em] sm:text-[30px]">{d.name}</h1>
              </div>
              <a href={`/api/v1/shared/${token}/report.pdf`} className="inline-flex h-9 items-center gap-2 rounded-lg border border-line-strong bg-panel px-4 text-[13.5px] font-medium hover:bg-panel2"><Download className="size-4" strokeWidth={1.75} aria-hidden />Download PDF</a>
            </div>
            <AuditView r={d.result} tab={tab} onTab={setTab} />
          </>
        )}
        {!d && !err && <div className="text-[13px] text-muted">Loading…</div>}
      </main>
    </div>
  );
}
