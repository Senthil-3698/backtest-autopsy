"use client";

import { Download, Eye } from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo, ThemeToggle } from "@/components/AppShell";
import { AuditView, type TabId } from "@/components/audit/AuditView";
import { PageHeader } from "@/components/PageHeader";
import { AuditName, Button, ErrorBox, LoadingBlock } from "@/components/ui";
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
      <header className="sticky top-0 z-20 border-b border-line bg-bg2"><div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between px-4 sm:px-6 lg:px-8"><Logo /><ThemeToggle /></div></header>
      <main id="main" className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
        {err && (
          <div>
            <PageHeader title="Shared report unavailable" subtitle="The link may have been revoked or may have expired." />
            <ErrorBox>{err}</ErrorBox>
            <Button href="/" variant="ghost" className="mt-5">Go to Backtest Autopsy</Button>
          </div>
        )}
        {d && (
          <>
            <PageHeader title={<AuditName name={d.name} synthetic={!!d.result.meta.synthetic} />}
              eyebrow={<span className="inline-flex items-center gap-2"><Eye className="size-4" strokeWidth={1.75} aria-hidden />Shared Strategy Integrity Report, read-only</span>}
              actions={<Button icon={Download} href={`/api/v1/shared/${token}/report.pdf`} download>Download PDF</Button>} />
            <AuditView r={d.result} tab={tab} onTab={setTab} />
          </>
        )}
        {!d && !err && <LoadingBlock label="Loading report" rows={6} />}
      </main>
    </div>
  );
}
