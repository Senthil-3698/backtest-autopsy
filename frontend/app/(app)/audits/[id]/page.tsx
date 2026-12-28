"use client";

import { Copy, Download, Link2, Unlink } from "lucide-react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { AuditView, TABS, type TabId } from "@/components/audit/AuditView";
import { FeedbackBox } from "@/components/audit/FeedbackBox";
import { RunTracker } from "@/components/audit/RunTracker";
import { SamplePrompt } from "@/components/audit/SamplePrompt";
import { PageHeader } from "@/components/PageHeader";
import { AuditName, Button, Dialog, ErrorBox, LoadingBlock } from "@/components/ui";
import { api, ApiError, type AnalysisDetail } from "@/lib/api";
import { WORKFLOW_LABEL, dateTime } from "@/lib/format";
import { useAudits } from "@/lib/useAudits";

// The server's workflow name, mapped to the upload page's evidence type.
const WORKFLOW_KIND: Record<string, string> = { trade_audit: "trades", strategy_audit: "ohlcv", returns_audit: "returns", ml_signal_audit: "signals" };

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
  const [copied, setCopied] = useState(false);
  const { reload } = useAudits();

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    let polls = 0;
    let failures = 0;
    // Poll quickly at first, then back off to every 5 s so many waiting visitors do not flood a
    // small server. A few transient failures (a restart, a proxy timeout) are retried before an
    // error is shown; a 4xx such as "not found" is shown at once.
    const poll = async () => {
      try {
        const d = await api.analysis(id);
        if (stop) return;
        failures = 0;
        setA(d);
        polls += 1;
        // The sidebar, audit switcher and lists hold their own copy of the status.
        if (polls > 1 && (d.status === "completed" || d.status === "failed")) void reload();
        if (d.status === "queued" || d.status === "running") timer = setTimeout(poll, Math.min(5000, 1000 + 250 * polls));
      } catch (e) {
        if (stop) return;
        const status = e instanceof ApiError ? e.status : 0;
        failures += 1;
        if ((status === 0 || status >= 500) && failures <= 5) timer = setTimeout(poll, 3000 * failures);
        else setErr((e as Error).message);
      }
    };
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [id, reload]);

  const onTab = (t: TabId) => router.replace(`/audits/${id}?tab=${t}`, { scroll: false });
  const copy = async (url: string) => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setCopied(false); // Clipboard blocked: the link stays visible for manual copying.
    }
  };
  const doShare = async () => {
    setShareErr(null);
    try {
      const s = await api.share(id);
      setShare(s);
      await copy(s.url);
    } catch (e) {
      setShareErr((e as Error).message);
    }
  };
  const revoke = async () => {
    try {
      await api.revokeShare(id);
      setShare(null);
    } catch (e) {
      setShare(null);
      setShareErr((e as Error).message);
    }
  };

  if (err)
    return (
      <div>
        <PageHeader title="Audit unavailable" subtitle="This audit could not be opened. It may have been deleted, it may have expired, or it belongs to another browser." />
        <ErrorBox>{err}</ErrorBox>
        <div className="mt-5 flex flex-wrap gap-2"><Button variant="ghost" href="/audits">All audits</Button><Button variant="ghost" href="/autopsy/new">New audit</Button></div>
      </div>
    );
  if (!a) return <LoadingBlock label="Loading audit" rows={5} />;
  const done = a.status === "completed" && a.result;
  return (
    <>
      <PageHeader
        title={<AuditName name={a.name} synthetic={a.synthetic} />}
        subtitle={`${WORKFLOW_LABEL[a.workflow] ?? a.workflow} · started ${dateTime(a.created_at)}${a.finished_at ? ` · finished ${dateTime(a.finished_at)}` : ""}`}
        actions={done ? (
          <>
            <Button variant="ghost" icon={Link2} onClick={doShare}>Create share link</Button>
            <Button icon={Download} href={`/api/v1/analyses/${a.id}/report.pdf`} download>Download PDF report</Button>
          </>
        ) : undefined}
      />
      <Dialog open={share !== null} onClose={() => setShare(null)} title="Share link created" width={520}
        footer={<><Button variant="danger" icon={Unlink} onClick={revoke}>Revoke all links</Button><Button icon={Copy} onClick={() => share && copy(share.url)}>{copied ? "Copied" : "Copy link"}</Button></>}>
        {share && (
          <div className="space-y-3 text-[13.5px] leading-relaxed text-muted">
            <p>Anyone with this read-only link can open the report until {dateTime(share.expires_at)}. Raw data is never exposed through share links.</p>
            <p className="fig break-all rounded-md border border-line bg-bg2 px-3 py-2.5 text-[12.5px] text-ink">{share.url}</p>
          </div>
        )}
      </Dialog>
      {shareErr && <div className="mb-6"><ErrorBox>{shareErr}</ErrorBox></div>}
      {(a.status === "queued" || a.status === "running") && <RunTracker a={a} />}
      {a.status === "failed" && (
        <>
          <ErrorBox>The analysis failed: {a.error}</ErrorBox>
          <div className="mt-5 flex flex-wrap gap-2"><Button href={`/autopsy/new?kind=${WORKFLOW_KIND[a.workflow] ?? "trades"}`}>Try another file</Button><Button variant="ghost" href="/audits">All audits</Button></div>
        </>
      )}
      {done && a.result && <>{a.synthetic && <SamplePrompt />}<AuditView r={a.result} tab={tab} onTab={onTab} /><FeedbackBox key={a.id} id={a.id} alreadySent={a.feedback_sent} /></>}
    </>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<LoadingBlock label="Loading audit" rows={5} />}>
      <AuditPage />
    </Suspense>
  );
}
