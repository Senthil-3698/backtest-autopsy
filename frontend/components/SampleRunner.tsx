"use client";

import { Brain, CandlestickChart, Download, FileSpreadsheet, FlaskConical, LineChart, Play, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Sample } from "@/lib/api";
import { useGallery } from "@/lib/useGallery";
import { MiniChart } from "./landing/MiniChart";
import { Button, ErrorBox, OutcomeBadge, Skeleton } from "./ui";

export function useSampleRun() {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = async (id: string) => {
    setBusy(id);
    setError(null);
    try {
      const a = await api.runSample(id);
      router.push(`/audits/${a.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start the sample audit.");
      setBusy(null);
    }
  };
  return { run, busy, error };
}

export function RunSampleButton({ id, children, variant = "ghost", size = "md" }: { id: string; children: React.ReactNode; variant?: "primary" | "ghost"; size?: "md" | "lg" }) {
  const { run, busy, error } = useSampleRun();
  return (
    <span className="inline-flex flex-col gap-2">
      <Button variant={variant} size={size} icon={Play} onClick={() => run(id)} disabled={busy !== null}>{busy ? "Starting…" : children}</Button>
      {error && <ErrorBox>{error}</ErrorBox>}
    </span>
  );
}

/** The built-in synthetic datasets, each with a preview of the engine's own result for it. */
export function SampleGrid() {
  const [samples, setSamples] = useState<Sample[] | null>(null);
  const [loadErr, setLoadErr] = useState<string | null>(null);
  const { run, busy, error } = useSampleRun();
  const gallery = useGallery();
  useEffect(() => {
    api.samples().then(setSamples).catch((e: Error) => setLoadErr(e.message));
  }, []);
  if (loadErr) return <ErrorBox>Sample datasets are unavailable because the analysis API could not be reached ({loadErr}).</ErrorBox>;
  if (!samples) return <div role="status" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3"><span className="sr-only">Loading synthetic samples…</span>{[0, 1, 2].map((i) => <Skeleton key={i} className="h-72" />)}</div>;
  return (
    <div className="space-y-4">
      {error && <ErrorBox>{error}</ErrorBox>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {samples.map((s) => {
          const [Icon, kind] = KIND[s.kind] ?? KIND.returns;
          const g = gallery[s.id];
          const title = s.title.replace(/^Synthetic: /, "");
          return (
            <article key={s.id} data-sample={s.id} className="ba-lift flex flex-col rounded-[var(--radius-card)] border border-line bg-panel">
              <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-2.5 text-[12.5px] text-muted">
                <span className="inline-flex items-center gap-2"><Icon className="size-4" strokeWidth={1.75} aria-hidden />{kind}</span>
                <span className="inline-flex items-center gap-1 text-[12px] font-medium text-moderate"><FlaskConical className="size-3" strokeWidth={2} aria-hidden />Synthetic</span>
              </div>
              <div className="flex flex-1 flex-col p-4">
                <h3 className="text-[15.5px] font-semibold text-ink">{title.charAt(0).toUpperCase() + title.slice(1)}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{s.expected_story}</p>
                {g?.series && (
                  <div className="mt-4"><MiniChart series={g.series} height={56} /><p className="mt-1.5 text-[12px] text-subtle">{g.series.label}{g.series.kind === "equity" ? ", growth of 1" : ""}, {g.series.start.slice(0, 4)} to {g.series.end.slice(0, 4)}</p></div>
                )}
                {g && <div className="mt-3 flex flex-wrap items-center gap-2"><OutcomeBadge label={g.outcome_label} />{g.composite != null && <span className="fig text-[12.5px] text-muted">{g.composite} / 100</span>}</div>}
                <details className="mt-3 text-[12.5px] text-muted"><summary className="cursor-pointer hover:text-ink">How this dataset was made</summary><p className="mt-1.5 leading-relaxed">{s.description}</p></details>
                <div className="mt-auto flex flex-wrap items-center gap-2 pt-4">
                  <Button variant="ghost" icon={Play} onClick={() => run(s.id)} disabled={busy !== null}>{busy === s.id ? "Starting…" : "Run autopsy"}</Button>
                  <a href={`/api/v1/samples/${s.id}/csv`} aria-label={`Download the ${title} CSV`} className="inline-flex h-9 items-center gap-2 rounded-md px-3 text-[13px] text-muted hover:bg-panel2 hover:text-ink">
                    <Download className="size-4" strokeWidth={1.75} aria-hidden /> CSV
                  </a>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}

const KIND: Record<string, [LucideIcon, string]> = {
  ohlcv: [CandlestickChart, "Price bars and strategy"],
  trades: [FileSpreadsheet, "Trade history"],
  signals: [Brain, "Machine-learning signals"],
  returns: [LineChart, "Return series"],
};
