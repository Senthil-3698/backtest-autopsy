"use client";

import { Brain, CandlestickChart, Download, FileSpreadsheet, FlaskConical, LineChart, Play, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Sample } from "@/lib/api";
import { Button, ErrorBox } from "./ui";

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

export function SampleGrid() {
  const [samples, setSamples] = useState<Sample[] | null>(null);
  const [loadErr, setLoadErr] = useState<string | null>(null);
  const { run, busy, error } = useSampleRun();
  useEffect(() => {
    api.samples().then(setSamples).catch((e: Error) => setLoadErr(e.message));
  }, []);
  if (loadErr) return <ErrorBox>Sample datasets are unavailable because the analysis API could not be reached ({loadErr}).</ErrorBox>;
  if (!samples) return <div className="text-[13.5px] text-muted">Loading synthetic samples…</div>;
  return (
    <div className="space-y-4">
      {error && <ErrorBox>{error}</ErrorBox>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {samples.map((s) => {
          const [Icon, kind] = KIND[s.kind] ?? KIND.returns;
          return (
            <article key={s.id} data-sample={s.id} className="flex flex-col rounded-[var(--radius-card)] border border-line bg-panel p-5 shadow-[var(--shadow-card)] sm:p-6">
              <div className="flex items-center justify-between gap-3 text-[12.5px] text-muted">
                <span className="inline-flex items-center gap-2"><Icon className="size-4 text-accent" strokeWidth={1.75} aria-hidden />{kind}</span>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-moderate/10 px-2.5 py-1 text-[11.5px] font-medium leading-none text-moderate">
                  <FlaskConical className="size-3" strokeWidth={2} aria-hidden /> Synthetic
                </span>
              </div>
              <h3 className="mt-4 text-[15.5px] font-medium tracking-[-0.01em] text-ink">{s.title.replace(/^Synthetic: /, "")}</h3>
              <p className="mt-2 flex-1 text-[13.5px] leading-relaxed text-muted">{s.description}</p>
              <div className="mt-4 rounded-lg bg-panel2 px-3.5 py-3 text-[13px] leading-relaxed">
                <div className="text-[12px] text-muted">What the audit should reveal</div>
                <p className="mt-1 text-ink">{s.expected_story}</p>
              </div>
              <div className="mt-5 flex flex-wrap items-center gap-2">
                <Button icon={Play} onClick={() => run(s.id)} disabled={busy !== null}>{busy === s.id ? "Starting…" : "Run autopsy"}</Button>
                <a href={`/api/v1/samples/${s.id}/csv`} aria-label={`Download the ${s.title.replace(/^Synthetic: /, "")} CSV`} className="inline-flex h-9 items-center gap-2 rounded-lg px-3 text-[13px] text-muted hover:bg-panel2 hover:text-ink">
                  <Download className="size-4" strokeWidth={1.75} aria-hidden /> CSV
                </a>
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
