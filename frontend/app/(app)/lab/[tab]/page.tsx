"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { FlaskConical, Plus } from "lucide-react";
import { Button, EmptyState, ErrorBox } from "@/components/ui";
import { api } from "@/lib/api";

const TITLES: Record<string, { title: string; body: string }> = {
  analytics: { title: "Strategy Analytics", body: "Time-series and trade-level performance, equity curves and monthly returns for your latest audit of your own data, or your latest demo run if you have not uploaded any." },
  risk: { title: "Risk Laboratory", body: "Tail risk, VaR/ES, drawdowns, concentration, Monte Carlo and benchmark exposure for your latest audit of your own data, or your latest demo run if you have not uploaded any." },
  robustness: { title: "Robustness Laboratory", body: "Cost survival, bootstrap intervals, walk-forward, parameter stability, PBO and regimes for your latest audit of your own data, or your latest demo run if you have not uploaded any." },
  bias: { title: "Bias Diagnostics", body: "Every evidence-based finding, from look-ahead to survivorship, for your latest audit of your own data, or your latest demo run if you have not uploaded any." },
};

export default function Lab() {
  const { tab } = useParams<{ tab: string }>();
  const router = useRouter();
  const [none, setNone] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const meta = TITLES[tab] ?? TITLES.analytics;
  useEffect(() => {
    api.analyses().then((l) => {
      // Prefer the visitor's own data; fall back to a demo run only if they have not uploaded anything yet.
      const latest = l.find((a) => a.status === "completed" && !a.synthetic) ?? l.find((a) => a.status === "completed");
      if (latest) router.replace(`/audits/${latest.id}?tab=${tab in TITLES ? tab : "analytics"}`);
      else setNone(true);
    }).catch((e: Error) => setErr(e.message));
  }, [tab, router]);
  return (
    <>
      <PageHeader title={meta.title} subtitle={meta.body} />
      {err && <ErrorBox>{err}</ErrorBox>}
      {none ? (
        <EmptyState icon={FlaskConical} title="No completed audit yet" body="This laboratory opens your most recent completed audit. Run an autopsy on your own data or on a synthetic sample first." action={<Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button>} />
      ) : !err && <div className="text-[13px] text-muted">Opening your most recent audit…</div>}
    </>
  );
}
