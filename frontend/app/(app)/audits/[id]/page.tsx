"use client";

import { Download, Link2, LoaderCircle } from "lucide-react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { AuditView, TABS, type TabId } from "@/components/AuditView";
import { PageHeader } from "@/components/PageHeader";
import { Button, Card, ErrorBox, Progress } from "@/components/ui";
import { api, type AnalysisDetail } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime } from "@/lib/format";

function AuditPage() {
  const { id } = useParams<{ id: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const tabParam = sp.get("tab");
  const tab: TabId = TABS.some((t) => t.id === tabParam) ? (tabParam as TabId) : "summary";
  const [a, setA] = useState<AnalysisDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [share, setShare] = useState<{ url: string; expires_at: string } | null>(null);
  const [shareErr, setShareErr] = useState<string | null>(null);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const d = await api.analysis(id);
        if (stop) return;
        setA(d);
        if (d.status === "queued" || d.status === "running") timer = setTimeout(poll, 1000);
      } catch (e) {
        if (!stop) setErr((e as Error).message);
      }
    };
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [id]);

  const onTab = (t: TabId) => router.replace(`/audits/${id}?tab=${t}`, { scroll: false });
  const doShare = async () => {
    setShareErr(null);
    try {
      const s = await api.share(id);
      setShare(s);
      await navigator.clipboard?.writeText(s.url).catch(() => undefined);
    } catch (e) {
      setShareErr((e as Error).message);
    }
  };
  const revoke = async () => {
    await api.revokeShare(id);
    setShare(null);
  };

  if (err) return <ErrorBox>{err}</ErrorBox>;
  if (!a) return <div className="flex items-center gap-2 text-[13.5px] text-muted"><LoaderCircle className="size-4 animate-spin" strokeWidth={1.75} aria-hidden />Loading audit…</div>;
  const done = a.status === "completed" && a.result;
  return (
    <>
      <PageHeader
        title={a.name}
        subtitle={`${WORKFLOW_LABEL[a.workflow] ?? a.workflow} · started ${dateTime(a.created_at)}${a.finished_at ? ` · finished ${dateTime(a.finished_at)}` : ""}`}
        actions={done ? (
          <>
            <Button variant="ghost" icon={Download} onClick={() => { window.location.href = `/api/v1/analyses/${a.id}/report.pdf`; }}>Download PDF report</Button>
            <Button variant="ghost" icon={Link2} onClick={doShare}>Create share link</Button>
          </>
        ) : undefined}
      />
      {share && (
        <div className="mb-6 rounded-xl border border-line bg-panel px-4 py-3.5 text-[13px] leading-relaxed">
          Read-only link (copied if your browser allowed it), valid until {dateTime(share.expires_at)}:{" "}
          <span className="num break-all text-accent">{share.url}</span>. Raw data is never exposed through share links.{" "}
          <button type="button" className="text-muted underline hover:text-critical" onClick={revoke}>Revoke all links</button>
        </div>
      )}
      {shareErr && <div className="mb-6"><ErrorBox>{shareErr}</ErrorBox></div>}
      {(a.status === "queued" || a.status === "running") && (
        <Card title="Analysis in progress" icon={LoaderCircle}>
          <Progress value={a.progress} label={`Stage: ${a.stage}`} />
          <p className="mt-4 text-[13px] text-muted">Your file is being processed on the server. Strategy audits with a parameter grid re-simulate every variant and can take longer.</p>
        </Card>
      )}
      {a.status === "failed" && <ErrorBox>The analysis failed: {a.error}</ErrorBox>}
      {done && a.result && <AuditView r={a.result} tab={tab} onTab={onTab} />}
    </>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<div className="text-[13px] text-muted">Loading…</div>}>
      <AuditPage />
    </Suspense>
  );
}
