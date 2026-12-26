"use client";

import { FlaskConical, Plus } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useEffect } from "react";
import { LAB_META } from "@/components/audit/shared";
import { LabGlyph, type LabId } from "@/components/glyphs";
import { PageHeader } from "@/components/PageHeader";
import { Button, EmptyState, ErrorBox, LoadingBlock } from "@/components/ui";
import { defaultAudit, useAudits } from "@/lib/useAudits";

const TABS: LabId[] = ["analytics", "risk", "robustness", "bias"];

/** Opens a laboratory on the visitor's latest completed audit (their own data before demo runs). */
export default function Lab() {
  const { tab } = useParams<{ tab: string }>();
  const router = useRouter();
  const { list, error } = useAudits();
  const id = (TABS as string[]).includes(tab) ? (tab as LabId) : "analytics";
  const latest = list ? defaultAudit(list) : undefined;
  useEffect(() => { if (latest) router.replace(`/audits/${latest.id}?tab=${id}`); }, [latest, id, router]);
  return (
    <>
      <PageHeader title={<span className="inline-flex items-center gap-3"><LabGlyph id={id} className="size-7" />{LAB_META[id].title}</span>} subtitle={LAB_META[id].asks} />
      {error ? <ErrorBox>{error}</ErrorBox> : list && !latest ? (
        <div className="rounded-[var(--radius-card)] border border-line bg-panel"><EmptyState icon={FlaskConical} title="No completed audit yet" body="This laboratory opens your most recent completed audit. Run an autopsy on your own data or on a synthetic sample first." action={<span className="flex flex-wrap justify-center gap-2"><Button href="/autopsy/new" icon={Plus}>Start an autopsy</Button><Button href="/overview" variant="ghost">See the samples</Button></span>} /></div>
      ) : <LoadingBlock label="Opening your most recent audit" />}
    </>
  );
}
