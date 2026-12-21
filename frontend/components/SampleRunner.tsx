"use client";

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

export function RunSampleButton({ id, children, variant = "ghost" }: { id: string; children: React.ReactNode; variant?: "primary" | "ghost" }) {
  const { run, busy, error } = useSampleRun();
  return (
    <span className="inline-flex flex-col gap-2">
      <Button variant={variant} onClick={() => run(id)} disabled={busy !== null}>{busy ? "Starting…" : children}</Button>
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
  if (!samples) return <div className="text-[13px] text-muted">Loading synthetic samples…</div>;
  return (
    <div className="space-y-3">
      {error && <ErrorBox>{error}</ErrorBox>}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {samples.map((s) => (
          <div key={s.id} className="flex flex-col rounded-md border border-line bg-panel p-4">
            <div className="text-[10px] font-semibold uppercase tracking-widest text-high">Synthetic · {s.kind === "ohlcv" ? "OHLCV + strategy" : s.kind === "trades" ? "Trade history" : s.kind === "signals" ? "ML signals" : "Return series"}</div>
            <div className="mt-1 text-sm font-semibold">{s.title.replace(/^Synthetic: /, "")}</div>
            <p className="mt-1 flex-1 text-[12.5px] text-muted">{s.description}</p>
            <p className="mt-2 text-[12px]"><span className="text-muted">What the audit should reveal:</span> {s.expected_story}</p>
            <div className="mt-3 flex items-center gap-3">
              <Button onClick={() => run(s.id)} disabled={busy !== null}>{busy === s.id ? "Starting…" : "Run autopsy"}</Button>
              <a href={`/api/v1/samples/${s.id}/csv`} className="text-[12px] text-muted underline-offset-2 hover:text-ink hover:underline">Download CSV</a>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
