"use client";

import { Check, Play, RotateCcw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { SampleGrid } from "@/components/SampleRunner";
import { Button, Card, ErrorBox, KV, Note } from "@/components/ui";
import { ConfigureStep, type MembershipUp } from "@/components/wizard/ConfigureStep";
import { EvidenceStep, MappingStep, QualityStep, StepFooter, UploadStep, type Limits, type Report, type UploadState } from "@/components/wizard/steps";
import { api, type DatasetInfo, type Kind, type Preview, type StrategyInfo, type TrialGridUpload } from "@/lib/api";
import { int } from "@/lib/format";
import { DEFAULT_CFG, KIND_LABEL, buildConfig, gridSize, type Cfg } from "@/lib/wizard";

const STEPS = ["Evidence", "Upload", "Map columns", "Data quality", "Configure", "Run"] as const;
const HEAD = ["What evidence do you have?", "Upload your dataset", "Match your columns", "Check the data", "Configure the audit", "Review and run"];

function useSideFile<T>(send: (f: File) => Promise<T>, tooBig: (f: File) => string | null) {
  const [up, setUp] = useState<T | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const go = async (f: File | null) => {
    setUp(null);
    setErr(null);
    if (!f) return;
    const big = tooBig(f);
    if (big) return setErr(big);
    setBusy(true);
    try {
      setUp(await send(f));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return { up, busy, err, send: go, clear: () => { setUp(null); setErr(null); } };
}

export default function NewAutopsy() {
  const router = useRouter();
  const [far, setFar] = useState(0); // furthest step opened, so going back keeps the ticks honest
  const [step, setStep] = useState(0);
  const [kind, setKind] = useState<Kind>("trades");
  const [sending, setSending] = useState<UploadState | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ds, setDs] = useState<DatasetInfo | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string | null>>({});
  const [report, setReport] = useState<Report | null>(null);
  const [limits, setLimits] = useState<Limits | null>(null);
  const [demo, setDemo] = useState(false);
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [cfg, setCfg] = useState<Cfg>(DEFAULT_CFG);
  const [benchFile, setBenchFile] = useState<File | null>(null);
  const [liveFile, setLiveFile] = useState<File | null>(null);
  const head = useRef<HTMLHeadingElement>(null);

  // The server rejects oversized files too; checking here answers at once instead of after the upload.
  const sizeError = (f: File): string | null =>
    limits && f.size > limits.mb * 1024 * 1024 ? `File is ${(f.size / 1048576).toFixed(1)} MB; the limit is ${limits.mb} MB.` : null;
  const membership = useSideFile<MembershipUp>(api.uploadMembership, sizeError);
  const trialGrid = useSideFile<TrialGridUpload>(api.uploadTrialGrid, sizeError);

  // The landing page links here as /autopsy/new?kind=<workflow>: the evidence type is then settled.
  useEffect(() => {
    const k = new URLSearchParams(window.location.search).get("kind");
    if (k && k in KIND_LABEL) {
      setKind(k as Kind);
      setStep(1);
    }
    api.meta().then((m) => {
      setLimits({ mb: m.max_upload_mb, rows: m.max_rows, days: m.retention_days });
      setDemo(!!m.demo_mode);
    }).catch(() => undefined);
    api.strategies().then((list) => {
      setStrategies(list);
      const s = list.find((x) => x.name === DEFAULT_CFG.strat);
      if (s) setCfg((c) => ({ ...c, params: Object.fromEntries(Object.entries(s.defaults).map(([k2, v]) => [k2, String(v)])) }));
    }).catch(() => undefined);
  }, []);

  const go = (n: number) => {
    setErr(null);
    setStep(n);
    // Move focus with the step so keyboard and screen-reader users start at its heading.
    requestAnimationFrame(() => { head.current?.focus({ preventScroll: true }); window.scrollTo({ top: 0 }); });
  };

  const upload = async (f: File, as: Kind = kind) => {
    setErr(null);
    const big = sizeError(f);
    if (big) return setErr(big);
    if (!/\.(csv|tsv|txt|htm|html)$/i.test(f.name)) return setErr("Please upload a .csv, .tsv or .txt file, or a MetaTrader 5 .htm report.");
    setKind(as);
    setFile(f);
    setSending({ file: f, sent: 0 });
    try {
      const r = await api.upload(f, as, (sent) => setSending({ file: f, sent }));
      setDs(r.dataset);
      setPreview(r.preview);
      setMapping(r.preview.mapping);
      setReport(null);
      setCfg((c) => ({ ...c, name: f.name.replace(/\.(csv|tsv|txt|htm|html)$/i, ""), selectedTrial: "" }));
      membership.clear();
      trialGrid.clear();
      setLiveFile(null);
      go(2);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSending(null);
    }
  };

  const validate = async () => {
    if (!ds) return;
    setBusy(true);
    setErr(null);
    try {
      setReport((await api.validate(ds.id, kind, mapping)).report);
      go(3);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const reset = () => {
    setPreview(null);
    setReport(null);
    setDs(null);
    setFile(null);
    setBenchFile(null);
    setLiveFile(null);
    membership.clear();
    trialGrid.clear();
    go(0);
  };

  const isMl = kind === "signals";
  const multiSymbol = !!mapping.symbol;
  const isRanking = strategies.find((s) => s.name === cfg.strat)?.kind === "ranking";
  const useGrid = kind !== "ohlcv" && !isMl && trialGrid.up;
  const useMembers = (kind === "ohlcv" || isMl) && multiSymbol && membership.up;

  const run = async () => {
    if (!ds) return;
    setBusy(true);
    setErr(null);
    try {
      let benchId: string | null = null;
      if (benchFile && !isMl) {
        const big = sizeError(benchFile);
        if (big) throw new Error(`Benchmark file: ${big}`);
        benchId = (await api.upload(benchFile, "returns")).dataset.id;
      }
      let liveId: string | null = null;
      if (liveFile && kind === "trades") {
        const big = sizeError(liveFile);
        if (big) throw new Error(`Live account file: ${big}`);
        liveId = (await api.upload(liveFile, "trades")).dataset.id;
      }
      const a = await api.createAnalysis({
        live_dataset_id: liveId,
        dataset_id: ds.id, kind, name: cfg.name || "Untitled audit", mapping, benchmark_dataset_id: benchId,
        config: buildConfig(cfg, kind, { isRanking, hasTrialGrid: !!trialGrid.up }),
        trial_dataset_id: useGrid ? trialGrid.up!.dataset.id : null,
        membership_dataset_id: useMembers ? membership.up!.dataset.id : null,
      });
      router.push(`/audits/${a.id}`);
    } catch (e) {
      setErr((e as Error).message);
      setBusy(false);
    }
  };

  if (demo) {
    return (
      <>
        <PageHeader title="New Autopsy" subtitle="Public demo: synthetic samples only." />
        <Card title="Uploads are switched off on this public demo">
          <p className="text-[13px] leading-relaxed text-muted">
            This shared server never stores visitor data, so file uploads are disabled. You can run any of the synthetic sample audits below; each is labelled synthetic throughout.
            To audit your own trade history, price data or returns, run Backtest Autopsy on your own machine or server. It is open source:{" "}
            <a className="text-accent underline underline-offset-2" href="https://github.com/Senthil-3698/backtest-autopsy#run-locally" target="_blank" rel="noopener noreferrer">setup instructions</a>.
          </p>
        </Card>
        <div className="mt-4"><SampleGrid /></div>
      </>
    );
  }

  // How far the visitor has got: completed steps can be reopened from the rail.
  if (step > far) setFar(step);
  const reached = !preview ? (step >= 1 ? 1 : 0) : !report ? 2 : report.rows_usable === 0 ? 3 : 5;
  const claims = Object.values(cfg.claimed).filter((v) => v.trim()).length;
  return (
    <>
      <PageHeader title="New Autopsy" subtitle="Six steps from file to verdict. Nothing runs until the last one." actions={ds ? <Button variant="ghost" icon={RotateCcw} onClick={reset} disabled={busy}>Start over</Button> : undefined} />
      <div className="grid gap-5 lg:grid-cols-[200px_minmax(0,1fr)]">
        <ol className="flex gap-1.5 lg:sticky lg:top-20 lg:flex-col lg:gap-0 lg:self-start" aria-label="Steps">
          {STEPS.map((s, i) => {
            const on = i === step;
            const done = i < step || (i <= reached && i < far && i !== step);
            const can = i <= reached && !on && !busy && !sending;
            return (
              <li key={s} className="relative flex-1 lg:flex-none lg:pb-2" aria-current={on ? "step" : undefined}>
                {i < STEPS.length - 1 && <span className={`absolute left-[21px] top-9 hidden h-[calc(100%-2.25rem)] w-px lg:block ${i < step ? "bg-accent" : "bg-line-strong"}`} aria-hidden />}
                <button type="button" disabled={!can} onClick={() => go(i)}
                  className={`flex w-full flex-col gap-1.5 rounded-md py-1.5 text-left lg:flex-row lg:items-center lg:gap-3 lg:px-2 ${can ? "lg:hover:bg-panel2/60" : ""}`}>
                  <span className={`h-1 w-full rounded-sm lg:hidden ${on || i < step ? "bg-accent" : "bg-line-strong"}`} aria-hidden />
                  <span className={`num hidden size-[27px] shrink-0 items-center justify-center rounded border text-[12.5px] font-medium lg:flex ${on ? "border-accent bg-accent text-accent-ink" : done ? "border-accent text-accent" : "border-line-strong text-muted"}`} aria-hidden>{done && !on ? <Check className="size-3.5" strokeWidth={2.5} /> : i + 1}</span>
                  <span className={`text-[13px] max-lg:sr-only sm:max-lg:not-sr-only ${on ? "font-medium text-ink" : "text-muted"}`}><span className="sr-only">{`Step ${i + 1}: `}</span>{s}{done && <span className="sr-only">, done</span>}</span>
                </button>
              </li>
            );
          })}
        </ol>

        <section className="min-w-0 rounded-[var(--radius-card)] border border-line bg-panel" aria-labelledby="step-title">
          <header className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-line px-4 py-3.5 sm:px-6">
            <h2 id="step-title" ref={head} tabIndex={-1} className="text-[17px] font-semibold text-ink outline-none">{HEAD[step]}</h2>
            <span className="min-w-0 truncate text-[12.5px] text-muted">{ds && step > 1 ? <>{ds.name} · {KIND_LABEL[kind]} · <span className="num">{int(ds.n_rows)}</span> rows</> : `Step ${step + 1} of ${STEPS.length}`}</span>
          </header>
          <div key={step} className="ba-page p-4 sm:p-6">
            {err && <div className="mb-5"><ErrorBox>{err}</ErrorBox></div>}
            {step === 0 && <EvidenceStep kind={kind} onKind={(k) => { setKind(k); if (k !== kind) { setPreview(null); setReport(null); setDs(null); } }} onNext={() => go(1)} />}
            {step === 1 && <UploadStep kind={kind} limits={limits} state={sending} onFile={(f) => upload(f)} onBack={() => go(0)} />}
            {step === 2 && preview && <MappingStep kind={kind} preview={preview} mapping={mapping} busy={busy || !!sending} onMap={(m) => { setMapping(m); setReport(null); }} onSwitch={(k) => { if (file) void upload(file, k); }} onValidate={validate} onBack={() => go(1)} />}
            {step === 3 && report && ds && <QualityStep ds={ds} report={report} onNext={() => go(4)} onBack={() => go(2)} />}
            {step === 4 && <ConfigureStep kind={kind} cfg={cfg} set={(p) => setCfg((c) => ({ ...c, ...p }))} strategies={strategies} multiSymbol={multiSymbol} membership={membership} trialGrid={trialGrid} liveFile={liveFile} onLive={setLiveFile} benchFile={benchFile} onBench={setBenchFile} onNext={() => go(5)} onBack={() => go(3)} />}
            {step === 5 && ds && report && (
              <>
                <KV cols={2} rows={[
                  ["Audit name", cfg.name || "Untitled audit"], ["Evidence", KIND_LABEL[kind]], ["File", ds.name], ["Rows analysed", `${int(report.rows_usable)} of ${int(report.rows_received)}`],
                  ["Period", `${report.span.start?.slice(0, 10) ?? "—"} to ${report.span.end?.slice(0, 10) ?? "—"}`], ["Random seed", cfg.seed],
                  ...((kind === "ohlcv" ? [["Strategy", `${cfg.strat.replaceAll("_", " ")} (${Object.entries(cfg.params).map(([k, v]) => `${k}=${v}`).join(", ")})`], ["Parameter grid", gridSize(cfg.grid) ? `${gridSize(cfg.grid)} combinations` : "none"], ["Costs per side", `${cfg.comm || 0} + ${cfg.slip || 0} bps, ${cfg.fixed || 0} fixed`]] : []) as [string, string][]),
                  ...((isMl ? [["Label horizon", `${cfg.horizon} rows`], ["Cross-validation folds", cfg.folds]] : [["Initial capital", int(Number(cfg.capital))], ["Risk-free rate", `${cfg.rf || 0}% per year`], ["Benchmark", benchFile?.name ?? "none supplied"], ...(kind === "trades" ? [["Live account file", liveFile?.name ?? "none supplied"]] : []), ["Claims to verify", claims ? String(claims) : "none"]]) as [string, string][]),
                  ...((useGrid ? [["Variant grid", `${int(trialGrid.up!.summary.n_variants)} variants`]] : []) as [string, string][]),
                  ...((useMembers ? [["Index membership", `${int(membership.up!.report.n_symbols)} symbols`]] : []) as [string, string][]),
                ]} />
                <div className="mt-4"><Note>The audit runs on the server and you can leave the page while it does. Strategy audits with a parameter grid re-simulate every variant and take longer.</Note></div>
                <StepFooter>
                  <Button icon={Play} size="lg" onClick={run} disabled={busy}>{busy ? "Starting…" : "Run autopsy"}</Button>
                  <Button variant="ghost" size="lg" onClick={() => go(4)} disabled={busy}>Back to configuration</Button>
                </StepFooter>
              </>
            )}
          </div>
        </section>
      </div>
    </>
  );
}
