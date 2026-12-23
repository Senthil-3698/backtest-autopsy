"use client";

import { Brain, CandlestickChart, Check, FileSpreadsheet, LineChart, Lock, Play, RotateCcw, ShieldCheck, Upload, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { SampleGrid } from "@/components/SampleRunner";
import { Button, Card, ErrorBox, KV, Note, Table } from "@/components/ui";
import { api, type DatasetInfo, type Kind, type MembershipReport, type Preview, type StrategyInfo, type TrialGridUpload } from "@/lib/api";
import { int, num } from "@/lib/format";

type Report = Awaited<ReturnType<typeof api.validate>>["report"];
type Tri = "unknown" | "yes" | "no";

const KIND_ICON: Record<Kind, LucideIcon> = { trades: FileSpreadsheet, ohlcv: CandlestickChart, returns: LineChart, signals: Brain };
const KIND_LABEL: Record<Kind, string> = { trades: "Trade history", ohlcv: "OHLCV price bars + strategy", returns: "Return series", signals: "ML signals" };
const KIND_HELP: Record<Kind, string> = {
  trades: "One row per closed trade: entry/exit time, prices, quantity, side, P&L, costs.",
  ohlcv: "One row per bar: date, open, high, low, close, optional volume and adjusted close. Add a symbol column for a portfolio: up to 50 symbols as equal-capital sleeves, or up to 500 for a cross-sectional ranking strategy (top N by momentum, low volatility or reversal).",
  returns: "One row per period: date and strategy return (decimal or %), optional benchmark return.",
  signals: "One row per date, or per date and symbol for a cross-sectional panel: realised label (e.g. forward return), optional prediction, label end date, train/test marker, features.",
};
const FIELD_LABEL: Record<string, string> = {
  trade_id: "Trade ID", symbol: "Symbol", entry_time: "Entry time", exit_time: "Exit time", entry_price: "Entry price", exit_price: "Exit price", quantity: "Quantity",
  direction: "Direction / side", gross_pnl: "Gross P&L", net_pnl: "Net P&L", commission: "Commission", slippage: "Slippage", strategy: "Strategy name",
  timestamp: "Date / time", open: "Open", high: "High", low: "Low", close: "Close", adj_close: "Adjusted close", delisting_return: "Delisting return (last bar)", volume: "Volume", return: "Return", benchmark: "Benchmark return",
  label: "Label (realised target)", prediction: "Model prediction", label_end: "Label end date", split: "Train / test marker",
};

function Step({ n, title, active, done, children }: { n: number; title: string; active: boolean; done: boolean; children: React.ReactNode }) {
  return (
    <section className={`rounded-[var(--radius-card)] border bg-panel shadow-[var(--shadow-card)] transition-colors ${active ? "border-accent/50" : "border-line"}`} aria-current={active ? "step" : undefined}>
      <header className="flex items-center gap-3 px-5 py-4 sm:px-6">
        <span className={`num flex size-7 shrink-0 items-center justify-center rounded-full text-[12.5px] font-medium ${done ? "bg-ok/12 text-ok" : active ? "bg-accent text-accent-ink" : "bg-panel2 text-muted"}`}>
          {done ? <Check className="size-4" strokeWidth={2} aria-label="Done" /> : n}
        </span>
        <h2 className={`text-[15px] font-medium tracking-[-0.01em] ${active || done ? "text-ink" : "text-muted"}`}>{title}</h2>
      </header>
      {(active || done) && <div className="border-t border-line px-5 py-5 sm:px-6 sm:py-6">{children}</div>}
    </section>
  );
}

const inputCls = "h-10 w-full rounded-lg border border-line-strong bg-panel px-3 text-[13.5px] text-ink transition-colors placeholder:text-subtle hover:border-subtle focus:border-accent focus:outline-none focus-visible:outline-none focus:ring-2 focus:ring-accent/20 disabled:opacity-50";
function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block min-w-0 text-[13px]">
      <span className="mb-1.5 block font-medium text-ink">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-[12.5px] leading-snug text-muted">{hint}</span>}
    </label>
  );
}

function numOrNull(s: string): number | null {
  if (s.trim() === "") return null;
  const v = Number(s);
  return Number.isFinite(v) ? v : null;
}

export default function NewAutopsy() {
  const router = useRouter();
  const [kind, setKind] = useState<Kind>("trades");
  const [file, setFile] = useState<File | null>(null);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ds, setDs] = useState<DatasetInfo | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string | null>>({});
  const [report, setReport] = useState<Report | null>(null);
  const [limits, setLimits] = useState<{ mb: number; rows: number; days: number } | null>(null);
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  // configuration
  const [name, setName] = useState("");
  const [capital, setCapital] = useState("100000");
  const [rf, setRf] = useState("0");
  const [ppy, setPpy] = useState("");
  const [comm, setComm] = useState("0");
  const [slip, setSlip] = useState("0");
  const [fixed, setFixed] = useState("0");
  const [varLevel, setVarLevel] = useState("0.95");
  const [window_, setWindow] = useState("63");
  const [sims, setSims] = useState("1000");
  const [seed, setSeed] = useState("20261221");
  const [nTrials, setNTrials] = useState("");
  const [trialVar, setTrialVar] = useState("");
  const [delisted, setDelisted] = useState<Tri>("unknown");
  const [adjusted, setAdjusted] = useState<Tri>("unknown");
  const [claimed, setClaimed] = useState<Record<string, string>>({});
  const [strat, setStrat] = useState("sma_crossover");
  const [params, setParams] = useState<Record<string, string>>({});
  const [grid, setGrid] = useState<Record<string, string>>({});
  const [allowShort, setAllowShort] = useState(false);
  const [weighting, setWeighting] = useState<"equal" | "inverse_volatility" | "rank">("equal");
  const [volLookback, setVolLookback] = useState("63");
  const [fraction, setFraction] = useState("1");
  const [benchFile, setBenchFile] = useState<File | null>(null);
  const [gridUp, setGridUp] = useState<TrialGridUpload | null>(null);
  const [gridBusy, setGridBusy] = useState(false);
  const [gridErr, setGridErr] = useState<string | null>(null);
  const [selectedTrial, setSelectedTrial] = useState("");
  const [demo, setDemo] = useState(false);
  const [memUp, setMemUp] = useState<{ dataset: DatasetInfo; report: MembershipReport } | null>(null);
  const [memBusy, setMemBusy] = useState(false);
  const [memErr, setMemErr] = useState<string | null>(null);
  const [horizon, setHorizon] = useState("1");
  const [folds, setFolds] = useState("5");
  const isMl = kind === "signals";

  // The landing page's launcher links here as /autopsy/new?kind=<workflow>.
  useEffect(() => {
    const k = new URLSearchParams(window.location.search).get("kind");
    if (k && k in KIND_LABEL) setKind(k as Kind);
  }, []);

  useEffect(() => {
    api.meta().then((m) => {
      setLimits({ mb: m.max_upload_mb, rows: m.max_rows, days: m.retention_days });
      setDemo(!!m.demo_mode);
    }).catch(() => undefined);
    api.strategies().then(setStrategies).catch(() => undefined);
  }, []);
  const spec = strategies.find((s) => s.name === strat);
  const isRanking = spec?.kind === "ranking";
  useEffect(() => {
    if (!spec) return;
    setParams(Object.fromEntries(Object.entries(spec.defaults).map(([k, v]) => [k, String(v)])));
    setGrid({});
  }, [spec]);

  const step = !preview ? 1 : !report ? 2 : 3;

  // The server rejects oversized files too; checking here answers at once instead of after the upload.
  const sizeError = (f: File): string | null =>
    limits && f.size > limits.mb * 1024 * 1024 ? `File is ${(f.size / 1048576).toFixed(1)} MB; the limit is ${limits.mb} MB.` : null;

  const upload = async (f: File) => {
    setErr(null);
    const tooBig = sizeError(f);
    if (tooBig) {
      setErr(tooBig);
      return;
    }
    if (!/\.(csv|tsv|txt|htm|html)$/i.test(f.name)) {
      setErr("Please upload a .csv, .tsv or .txt file, or a MetaTrader 5 .htm report.");
      return;
    }
    setFile(f);
    setBusy(true);
    try {
      const r = await api.upload(f, kind);
      setDs(r.dataset);
      setPreview(r.preview);
      setMapping(r.preview.mapping);
      setName(f.name.replace(/\.(csv|tsv|txt|htm|html)$/i, ""));
      setReport(null);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const validate = async () => {
    if (!ds) return;
    setBusy(true);
    setErr(null);
    try {
      const r = await api.validate(ds.id, kind, mapping);
      setReport(r.report);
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
    setErr(null);
    setGridUp(null);
    setSelectedTrial("");
    setGridErr(null);
    setMemUp(null);
    setMemErr(null);
  };

  const missingRequired = preview ? preview.required[kind].filter((f) => !mapping[f]) : [];
  const pnlProblem = kind === "trades" && preview && !mapping.net_pnl && !mapping.gross_pnl && !(mapping.entry_price && mapping.exit_price && mapping.quantity);

  const config = useMemo(() => {
    const c: Record<string, unknown> = {
      initial_capital: numOrNull(capital) ?? 100000,
      risk_free_rate: (numOrNull(rf) ?? 0) / 100,
      periods_per_year: numOrNull(ppy),
      costs: { commission_bps: numOrNull(comm) ?? 0, slippage_bps: numOrNull(slip) ?? 0, fixed_per_trade: numOrNull(fixed) ?? 0 },
      var_level: numOrNull(varLevel) ?? 0.95,
      rolling_window: Math.round(numOrNull(window_) ?? 63),
      n_simulations: Math.round(numOrNull(sims) ?? 1000),
      seed: Math.round(numOrNull(seed) ?? 0),
      n_trials_tested: numOrNull(nTrials),
      selected_trial: kind !== "ohlcv" && gridUp && selectedTrial ? selectedTrial : null,
      trial_sharpe_variance: numOrNull(trialVar),
      universe_includes_delisted: delisted === "unknown" ? null : delisted === "yes",
      prices_adjusted: adjusted === "unknown" ? null : adjusted === "yes",
      claimed: Object.fromEntries(Object.entries(claimed).map(([k, v]) => {
        const x = numOrNull(v);
        if (x == null) return [k, null];
        return [k, ["total_return", "cagr", "max_drawdown", "win_rate"].includes(k) ? x / 100 : x];
      })),
    };
    if (isMl) {
      c.label_horizon = Math.round(numOrNull(horizon) ?? 1);
      c.cv_folds = Math.round(numOrNull(folds) ?? 5);
      c.selected_trial = null;
      c.claimed = {};
    }
    if (kind === "ohlcv") {
      const g = Object.fromEntries(Object.entries(grid).map(([k, v]) => [k, v.split(/[,\s]+/).map(Number).filter((x) => Number.isFinite(x) && v.trim() !== "")]).filter(([, v]) => (v as number[]).length > 0));
      c.strategy = {
        name: strat,
        params: Object.fromEntries(Object.entries(params).map(([k, v]) => [k, Number(v)])),
        allow_short: allowShort,
        position_fraction: numOrNull(fraction) ?? 1,
        param_grid: Object.keys(g).length ? g : null,
        ...(isRanking ? { weighting, vol_lookback: Math.round(numOrNull(volLookback) ?? 63) } : {}),
      };
    }
    return c;
  }, [capital, rf, ppy, comm, slip, fixed, varLevel, window_, sims, seed, nTrials, trialVar, delisted, adjusted, claimed, kind, strat, params, grid, allowShort, fraction, weighting, volLookback, isRanking, gridUp, selectedTrial, isMl, horizon, folds]);

  const gridSize = Object.values(grid).map((v) => v.split(/[,\s]+/).filter((x) => x.trim() !== "").length).filter((n) => n > 0).reduce((a, b) => a * b, 1);

  const uploadGrid = async (f: File | null) => {
    setGridUp(null);
    setSelectedTrial("");
    setGridErr(null);
    if (!f) return;
    const tooBig = sizeError(f);
    if (tooBig) { setGridErr(tooBig); return; }
    setGridBusy(true);
    try {
      setGridUp(await api.uploadTrialGrid(f));
    } catch (e) {
      setGridErr((e as Error).message);
    } finally {
      setGridBusy(false);
    }
  };

  const uploadMembership = async (f: File | null) => {
    setMemUp(null);
    setMemErr(null);
    if (!f) return;
    const tooBig = sizeError(f);
    if (tooBig) { setMemErr(tooBig); return; }
    setMemBusy(true);
    try {
      setMemUp(await api.uploadMembership(f));
    } catch (e) {
      setMemErr((e as Error).message);
    } finally {
      setMemBusy(false);
    }
  };
  const multiSymbol = !!mapping.symbol;

  const run = async () => {
    if (!ds) return;
    setBusy(true);
    setErr(null);
    try {
      let benchId: string | null = null;
      if (benchFile && !isMl) {
        const tooBig = sizeError(benchFile);
        if (tooBig) throw new Error(`Benchmark file: ${tooBig}`);
        const b = await api.upload(benchFile, "returns");
        benchId = b.dataset.id;
      }
      const a = await api.createAnalysis({ dataset_id: ds.id, kind, name: name || "Untitled audit", mapping, config, benchmark_dataset_id: benchId,
        trial_dataset_id: kind !== "ohlcv" && !isMl && gridUp ? gridUp.dataset.id : null,
        membership_dataset_id: (kind === "ohlcv" || isMl) && multiSymbol && memUp ? memUp.dataset.id : null });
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
            <a className="text-accent hover:underline" href="https://github.com/Senthil-3698/backtest-autopsy#run-locally" target="_blank" rel="noopener noreferrer">setup instructions</a>.
          </p>
        </Card>
        <div className="mt-4"><SampleGrid /></div>
      </>
    );
  }

  return (
    <>
      <PageHeader title="New Autopsy" subtitle="Upload data, confirm the column mapping, review data quality, configure assumptions, run." />
      <div className="mb-6 flex items-start gap-3 rounded-xl border border-line bg-panel px-4 py-3.5 text-[13px] leading-relaxed text-muted">
        <Lock className="mt-0.5 size-4 shrink-0 text-accent" strokeWidth={1.75} aria-hidden />
        <span><span className="font-medium text-ink">Privacy.</span> Your file is transmitted to the Backtest Autopsy server for analysis. It is visible only to this browser, never shared with third parties or AI services, and its raw contents are deleted {limits ? `after ${limits.days} ${limits.days === 1 ? "day" : "days"}` : "automatically after a retention period"} or when you delete it in Settings.</span>
      </div>
      {err && <div className="mb-4"><ErrorBox>{err}</ErrorBox></div>}
      <div className="space-y-4">
        <Step n={1} title="Choose workflow and upload" active={step === 1} done={step > 1}>
          {step === 1 ? (
            <>
              <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4" role="radiogroup" aria-label="Workflow">
                {(Object.keys(KIND_LABEL) as Kind[]).map((k) => {
                  const Icon = KIND_ICON[k];
                  const on = kind === k;
                  return (
                    <button key={k} type="button" role="radio" aria-checked={on} onClick={() => setKind(k)}
                      className={`flex flex-col rounded-xl border p-4 text-left transition-colors ${on ? "border-accent bg-accent-soft" : "border-line hover:border-line-strong hover:bg-panel2/50"}`}>
                      <Icon className={`size-5 ${on ? "text-accent" : "text-subtle"}`} strokeWidth={1.5} aria-hidden />
                      <div className="mt-3 text-[14px] font-medium text-ink">{KIND_LABEL[k]}</div>
                      <div className="mt-1 text-[12.5px] leading-relaxed text-muted">{KIND_HELP[k]}</div>
                    </button>
                  );
                })}
              </div>
              <div
                onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files[0]; if (f) upload(f); }}
                className={`flex flex-col items-center justify-center rounded-xl border border-dashed px-6 py-12 text-center transition-colors ${drag ? "border-accent bg-accent-soft" : "border-line-strong bg-panel2/40"}`}
              >
                <span className="flex size-11 items-center justify-center rounded-full bg-panel text-accent shadow-[var(--shadow-card)]"><Upload className="size-5" strokeWidth={1.5} aria-hidden /></span>
                <div className="mt-4 text-[15px] font-medium text-ink">{busy ? `Uploading ${file?.name}…` : "Drag and drop a CSV file here"}</div>
                <div className="mt-1 text-[13px] text-muted">or</div>
                <Button variant="ghost" className="mt-3" onClick={() => inputRef.current?.click()} disabled={busy}>Choose file</Button>
                <input ref={inputRef} type="file" accept=".csv,.tsv,.txt,.htm,.html,text/csv,text/plain,text/html" className="sr-only" aria-label="Upload file" onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} />
                <div className="mt-4 text-[12.5px] text-subtle">CSV, TSV, TXT or MetaTrader 5 report{limits ? ` · up to ${limits.mb} MB and ${int(limits.rows)} rows` : ""} · any common delimiter</div>
                <div className="mt-1.5 text-[12.5px] text-subtle">Trade exports from TradingView (List of trades), QuantConnect (Download Trades) and MetaTrader 5 (Strategy Tester report, .htm) are read automatically.</div>
              </div>
            </>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-2 text-[13px]">
              <span><b>{ds?.name}</b> · {KIND_LABEL[kind]} · {int(ds?.n_rows)} rows · SHA-256 <span className="num text-[12px] text-muted">{ds?.sha256.slice(0, 16)}…</span></span>
              <Button variant="ghost" icon={RotateCcw} onClick={reset}>Start over</Button>
            </div>
          )}
        </Step>

        <Step n={2} title="Map columns and check data quality" active={step === 2} done={step > 2}>
          {preview && (
            <div className="space-y-4">
              {preview.source_label && (
                <div className="rounded-xl border border-ok/30 bg-ok/8 px-4 py-3 text-[13px] text-ink">
                  <div className="flex items-center gap-2 font-medium text-ok"><Check className="size-4" strokeWidth={2} aria-hidden />Recognised: {preview.source_label}</div>
                  <p className="mt-1 text-muted">Columns were mapped from the platform's format. Review the notes below; nothing was removed without being counted.</p>
                  <ul className="mt-2 space-y-1">{preview.warnings.map((w) => <li key={w} className="text-[12.5px] leading-relaxed text-muted">• {w}</li>)}</ul>
                </div>
              )}
              {preview.detected_kind !== kind && (
                <div className="rounded-xl border border-high/30 bg-high/8 px-4 py-3 text-[13px] text-high">
                  This file looks more like a {KIND_LABEL[preview.detected_kind].toLowerCase()} file. Check the workflow, or start over and pick “{KIND_LABEL[preview.detected_kind]}”.
                </div>
              )}
              <div className="text-[13px] text-muted">{preview.delimiter === "html" ? "Read from an HTML report" : <>Detected delimiter “{preview.delimiter === "\t" ? "tab" : preview.delimiter}”</>}, encoding {preview.encoding}. Suggested mappings show a confidence score; correct anything that is wrong.</div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {preview.fields[kind].map((f) => {
                  const req = preview.required[kind].includes(f);
                  const conf = preview.confidence[f] ?? 0;
                  return (
                    <Field key={f} label={`${FIELD_LABEL[f] ?? f}${req ? " *" : ""}`} hint={mapping[f] && mapping[f] === preview.mapping[f] && conf > 0 ? `auto-mapped · confidence ${Math.round(conf * 100)}%` : undefined}>
                      <select className={inputCls} value={mapping[f] ?? ""} disabled={step > 2} onChange={(e) => { setMapping({ ...mapping, [f]: e.target.value || null }); setReport(null); }}>
                        <option value="">Not mapped</option>
                        {preview.columns.map((c) => <option key={c} value={c}>{c}</option>)}
                      </select>
                    </Field>
                  );
                })}
              </div>
              <div>
                <div className="mb-1.5 text-[13px] text-muted">Preview (first {preview.rows.length} of {int(preview.n_rows)} rows)</div>
                <div className="scroll-x max-h-64 overflow-auto rounded-lg border border-line">
                  <table className="w-full text-[12.5px]">
                    <thead className="sticky top-0 bg-panel2"><tr>{preview.columns.map((c) => <th key={c} className="whitespace-nowrap px-3 py-2 text-left font-medium">{c}{Object.entries(mapping).filter(([, v]) => v === c).map(([k]) => <span key={k} className="ml-1.5 rounded-full bg-accent-soft px-1.5 py-0.5 text-[11px] text-accent">{k}</span>)}</th>)}</tr></thead>
                    <tbody>{preview.rows.map((r, i) => <tr key={i} className="border-t border-line/60">{preview.columns.map((c) => <td key={c} className="num whitespace-nowrap px-3 py-1.5">{r[c]}</td>)}</tr>)}</tbody>
                  </table>
                </div>
              </div>
              {step === 2 && (
                <div className="flex flex-wrap items-center gap-3">
                  <Button icon={ShieldCheck} onClick={validate} disabled={busy || missingRequired.length > 0 || !!pnlProblem}>{busy ? "Validating…" : "Validate data"}</Button>
                  {missingRequired.length > 0 && <span className="text-[13px] text-critical">Map required fields: {missingRequired.map((f) => FIELD_LABEL[f]).join(", ")}</span>}
                  {pnlProblem && <span className="text-[13px] text-critical">Map a P&L column, or entry price, exit price and quantity.</span>}
                </div>
              )}
            </div>
          )}
        </Step>

        {report && (
          <Card title="Data-quality report" subtitle="Rows with blocking problems are excluded and listed. Nothing is dropped silently.">
            <div className="grid gap-5 lg:grid-cols-2">
              <KV cols={1} rows={[["Quality score", `${num(report.score, 1)} / 100`], ["Rows received", int(report.rows_received)], ["Rows usable", int(report.rows_usable)], ["Rows excluded", int(report.rows_excluded)],
                ["Period", `${report.span.start?.slice(0, 10) ?? "—"} to ${report.span.end?.slice(0, 10) ?? "—"}`]]} />
              <div>
                {Object.keys(report.issue_counts).length ? <Table head={["Issue", "Rows"]} align={["l", "r"]} rows={Object.entries(report.issue_counts).map(([k, v]) => [k.replaceAll("_", " "), int(v)])} /> : <Note>No issues found.</Note>}
                {[...report.assumptions, ...report.derived_fields.map((d) => `Derived: ${d}`)].map((a) => <Note key={a}><span className="mt-1 block">• {a}</span></Note>)}
              </div>
            </div>
            {report.issues.length > 0 && (
              <details className="mt-4 text-[13px]">
                <summary className="cursor-pointer text-muted">Show row-level issues ({report.issues.length}{report.issues_truncated ? "+" : ""})</summary>
                <div className="mt-2 max-h-56 overflow-auto"><Table head={["Row", "Field", "Issue", "Handling"]} rows={report.issues.map((i) => [i.row ?? "dataset", i.field ?? "—", i.message, i.blocking ? "excluded" : "kept"])} /></div>
              </details>
            )}
            {report.rows_usable === 0 && <div className="mt-3"><ErrorBox>No usable rows. Fix the mapping or the file before continuing.</ErrorBox></div>}
          </Card>
        )}

        <Step n={3} title="Configure the audit" active={step === 3} done={false}>
          {report && report.rows_usable > 0 && (
            <div className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Field label="Audit name"><input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} maxLength={200} /></Field>
                {isMl ? (
                  <>
                    <Field label="Label horizon (rows)" hint="Rows each label spans when no label end date is mapped (1–2520)"><input className={inputCls} inputMode="numeric" value={horizon} onChange={(e) => setHorizon(e.target.value)} /></Field>
                    <Field label="Cross-validation folds" hint="For the leakage probe (3–20)"><input className={inputCls} inputMode="numeric" value={folds} onChange={(e) => setFolds(e.target.value)} /></Field>
                    <Field label="Bootstrap resamples" hint="For the IC confidence interval"><input className={inputCls} inputMode="numeric" value={sims} onChange={(e) => setSims(e.target.value)} /></Field>
                  </>
                ) : (<>
                <Field label="Initial capital" hint="Base for returns and drawdowns"><input className={inputCls} inputMode="decimal" value={capital} onChange={(e) => setCapital(e.target.value)} /></Field>
                <Field label="Risk-free rate (% per year)"><input className={inputCls} inputMode="decimal" value={rf} onChange={(e) => setRf(e.target.value)} /></Field>
                <Field label="Periods per year" hint="Blank = infer from timestamps"><input className={inputCls} inputMode="decimal" value={ppy} onChange={(e) => setPpy(e.target.value)} placeholder="auto" /></Field>
                </>)}
              </div>
              {(kind === "ohlcv" || isMl) && multiSymbol && (
                <div className="rounded-xl border border-line p-4 sm:p-5">
                  <div className="text-[14px] font-medium text-ink">Index membership history (optional)</div>
                  <p className="mt-1 text-[13px] text-muted">
                    Upload which stocks were in the index or investable universe, and when: one row per membership period with a symbol, the date it was added and, if it left, the date it was removed (blank if still a member).
                    The audit then checks whether stocks that later left the index are missing from your data (survivorship), and whether any stock was used before it joined (universe look-ahead).
                  </p>
                  <div className="mt-3 max-w-md">
                    <Field label="Membership CSV" hint={memBusy ? "Validating…" : "Columns like symbol, date_added, date_removed"}>
                      <input type="file" accept=".csv,.tsv,.txt" aria-label="Membership CSV" disabled={memBusy}
                        className="block w-full text-[13px] text-muted file:mr-3 file:h-9 file:cursor-pointer file:rounded-lg file:border file:border-line-strong file:bg-panel file:px-3.5 file:text-[13px] file:font-medium file:text-ink hover:file:bg-panel2"
                        onChange={(e) => uploadMembership(e.target.files?.[0] ?? null)} />
                    </Field>
                  </div>
                  {memErr && <div className="mt-2"><ErrorBox>{memErr}</ErrorBox></div>}
                  {memUp && (
                    <div className="mt-4 text-[13px]">
                      <KV cols={2} rows={[["Symbols", int(memUp.report.n_symbols)], ["Membership periods", int(memUp.report.n_periods)], ["Rows excluded", int(memUp.report.rows_excluded)], ["Overlapping periods merged", int(memUp.report.periods_merged)]]} />
                      {Object.entries(memUp.report.issue_counts).map(([k, v]) => <Note key={k}><span className="mt-1 block">• {k.replaceAll("_", " ")}: {int(v)} row(s) excluded</span></Note>)}
                      <Note><span className="mt-1 block">{memUp.report.convention}</span></Note>
                    </div>
                  )}
                </div>
              )}
              {isMl && (
                <Note>
                  Every numeric column you did not map is treated as a feature that was known at its row&apos;s date. The audit cannot verify that; a feature that mirrors the label is flagged.
                  Mark held-out rows with a train/test column so skill is measured out of sample.
                </Note>
              )}

              {kind === "ohlcv" && (
                <div className="rounded-xl border border-line p-4 sm:p-5">
                  <div className="mb-4 text-[14px] font-medium text-ink">Strategy</div>
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                    <Field label="Strategy" hint={spec?.description}>
                      <select className={inputCls} value={strat} onChange={(e) => setStrat(e.target.value)}>
                        <optgroup label="Per-symbol signals">
                          {strategies.filter((s) => s.kind !== "ranking").map((s) => <option key={s.name} value={s.name}>{s.name.replaceAll("_", " ")}</option>)}
                        </optgroup>
                        <optgroup label="Cross-sectional ranking (multi-symbol files)">
                          {strategies.filter((s) => s.kind === "ranking").map((s) => <option key={s.name} value={s.name}>{s.name.replace("xs_", "ranking: ").replaceAll("_", " ")}</option>)}
                        </optgroup>
                      </select>
                    </Field>
                    <Field label={isRanking ? "Gross exposure" : "Position fraction"} hint={isRanking ? "Share of equity across all positions (0–1)" : "Share of equity per position (0–1)"}><input className={inputCls} inputMode="decimal" value={fraction} onChange={(e) => setFraction(e.target.value)} /></Field>
                    <label className="flex items-center gap-2 pt-7 text-[13px]"><input type="checkbox" checked={allowShort} onChange={(e) => setAllowShort(e.target.checked)} /> {isRanking ? "Long top N, short bottom N" : "Allow short positions"}</label>
                  </div>
                  {isRanking && (
                    <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                      <Field label="Position weighting" hint={weighting === "equal" ? "Each selected stock gets the same share" : weighting === "rank" ? "Best of N gets N parts, next N − 1, … last 1" : "Calmer stocks get more: 1 / volatility of daily log returns"}>
                        <select className={inputCls} value={weighting} onChange={(e) => setWeighting(e.target.value as typeof weighting)}>
                          <option value="equal">Equal</option>
                          <option value="inverse_volatility">Inverse volatility</option>
                          <option value="rank">Linear in rank</option>
                        </select>
                      </Field>
                      {weighting === "inverse_volatility" && (
                        <Field label="Volatility lookback (bars)" hint="Window ending at the decision close"><input className={inputCls} inputMode="numeric" value={volLookback} onChange={(e) => setVolLookback(e.target.value)} /></Field>
                      )}
                    </div>
                  )}
                  {isRanking && (
                    <Note><span className="mt-4 block">
                      {multiSymbol
                        ? "On the last bar of each rebalance month, eligible symbols are ranked by score at the close and the top N are bought at the next bar's open with the weighting chosen above. top_n is the number of positions per side; rebalance_months = 1 (monthly), 3 (quarterly) or 12 (yearly); lookback and skip are in bars. Upload an index membership file above to allow only members on each date."
                        : "Ranking strategies choose between stocks, so they need a file with a symbol column mapped. Go back and map the symbol column, or pick a per-symbol strategy."}
                    </span></Note>
                  )}
                  <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                    {Object.keys(params).map((k) => (
                      <div key={k} className="space-y-1">
                        <Field label={`${k}${spec?.integer_params.includes(k) ? " (integer)" : ""}`}><input className={inputCls} inputMode="decimal" value={params[k]} onChange={(e) => setParams({ ...params, [k]: e.target.value })} /></Field>
                        <Field label={`Grid values for ${k}`} hint="Optional, comma-separated"><input className={inputCls} value={grid[k] ?? ""} onChange={(e) => setGrid({ ...grid, [k]: e.target.value })} placeholder="e.g. 10, 20, 50" /></Field>
                      </div>
                    ))}
                  </div>
                  <Note><span className="mt-4 block">A parameter grid enables parameter stability, walk-forward re-optimisation, PBO and the Deflated Sharpe Ratio. Grid size: <b className="num">{gridSize > 1 ? gridSize : 0}</b> combinations (limit {isRanking ? 100 : 400}; invalid combinations such as fast ≥ slow are skipped). Signals use bar close t and fill at bar t+1 open.</span></Note>
                </div>
              )}

              {!isMl && (<>
              <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
                {kind === "ohlcv" && (
                  <>
                    <Field label="Commission (bps/side)"><input className={inputCls} inputMode="decimal" value={comm} onChange={(e) => setComm(e.target.value)} /></Field>
                    <Field label="Slippage (bps/side)"><input className={inputCls} inputMode="decimal" value={slip} onChange={(e) => setSlip(e.target.value)} /></Field>
                    <Field label="Fixed cost per fill"><input className={inputCls} inputMode="decimal" value={fixed} onChange={(e) => setFixed(e.target.value)} /></Field>
                  </>
                )}
                <Field label="VaR confidence"><select className={inputCls} value={varLevel} onChange={(e) => setVarLevel(e.target.value)}><option value="0.95">95%</option><option value="0.975">97.5%</option><option value="0.99">99%</option></select></Field>
                <Field label="Rolling window (periods)"><input className={inputCls} inputMode="numeric" value={window_} onChange={(e) => setWindow(e.target.value)} /></Field>
                <Field label="Simulations"><input className={inputCls} inputMode="numeric" value={sims} onChange={(e) => setSims(e.target.value)} /></Field>
              </div>
              {kind !== "ohlcv" && <Note>Trade and return audits use the costs already recorded in your data. The cost stress test adds extra cost on top of them.</Note>}

              {kind !== "ohlcv" && (
                <div className="rounded-xl border border-line p-4 sm:p-5">
                  <div className="text-[14px] font-medium text-ink">Variant grid from your backtester (optional)</div>
                  <p className="mt-1 text-[13px] text-muted">
                    Upload the returns of <b className="text-ink">every</b> parameter set or variant you tried, so the audit can measure selection bias with PBO (CSCV) and the Deflated Sharpe Ratio.
                    Layout: a date column, then one column of periodic returns per variant. A long layout (date, variant, return) also works.
                    Name variants with their parameter values, such as <code>fast=10|slow=50</code>, to also get parameter stability and a heatmap. Walk-forward re-selection runs on any grid.
                  </p>
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <Field label="Trial grid CSV" hint={gridBusy ? "Validating…" : "Up to 2,000 variants"}>
                      <input type="file" accept=".csv,.tsv,.txt" aria-label="Trial grid CSV" disabled={gridBusy}
                        className="block w-full text-[13px] text-muted file:mr-3 file:h-9 file:cursor-pointer file:rounded-lg file:border file:border-line-strong file:bg-panel file:px-3.5 file:text-[13px] file:font-medium file:text-ink hover:file:bg-panel2"
                        onChange={(e) => uploadGrid(e.target.files?.[0] ?? null)} />
                    </Field>
                    {gridUp && (
                      <Field label="Which variant is the strategy being audited?" hint="Used to rank it within the grid">
                        <select className={inputCls} value={selectedTrial} onChange={(e) => setSelectedTrial(e.target.value)}>
                          <option value="">Not specified</option>
                          {gridUp.all_variants.map((v) => <option key={v} value={v}>{v}</option>)}
                        </select>
                      </Field>
                    )}
                  </div>
                  {gridErr && <div className="mt-2"><ErrorBox>{gridErr}</ErrorBox></div>}
                  {gridUp && (
                    <div className="mt-4 text-[13px]">
                      <KV cols={2} rows={[["Usable variants", int(gridUp.summary.n_variants)], ["Complete dates", int(gridUp.summary.n_observations)],
                        ["Period", `${gridUp.summary.start?.slice(0, 10) ?? "—"} to ${gridUp.summary.end?.slice(0, 10) ?? "—"}`], ["Rows excluded", int(gridUp.report.rows_excluded)]]} />
                      {Object.keys(gridUp.report.issue_counts).length > 0 && (
                        <div className="mt-2"><Table head={["Issue", "Rows"]} align={["l", "r"]} rows={Object.entries(gridUp.report.issue_counts).map(([k, v]) => [k.replaceAll("_", " "), int(v)])} /></div>
                      )}
                      {Object.entries(gridUp.summary.excluded_variants).map(([v, why]) => <Note key={v}><span className="mt-1 block">• Variant “{v}” excluded: {why}</span></Note>)}
                      {gridUp.report.assumptions.map((a) => <Note key={a}><span className="mt-1 block">• {a}</span></Note>)}
                    </div>
                  )}
                </div>
              )}

              <details className="rounded-xl border border-line p-4 sm:p-5" open>
                <summary className="cursor-pointer text-[14px] font-medium text-ink">Claims to verify and research context</summary>
                <div className="mt-3 grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
                  {[["sharpe", "Claimed Sharpe"], ["cagr", "Claimed CAGR (%)"], ["total_return", "Claimed total return (%)"], ["max_drawdown", "Claimed max DD (%, negative)"], ["win_rate", "Claimed win rate (%)"], ["profit_factor", "Claimed profit factor"]].map(([k, l]) => (
                    <Field key={k} label={l}><input className={inputCls} inputMode="decimal" value={claimed[k] ?? ""} onChange={(e) => setClaimed({ ...claimed, [k]: e.target.value })} /></Field>
                  ))}
                </div>
                <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <Field label="Strategy variants tried before this one" hint={gridUp ? "The larger of this and the grid's variant count is used" : "Needed for the Deflated Sharpe Ratio"}><input className={inputCls} inputMode="numeric" value={nTrials} onChange={(e) => setNTrials(e.target.value)} /></Field>
                  <Field label="Variance of trial Sharpe ratios (per period)" hint={gridUp ? "Measured from the grid when its frequency matches" : "Needed with the count above"}><input className={inputCls} inputMode="decimal" value={trialVar} onChange={(e) => setTrialVar(e.target.value)} /></Field>
                  <Field label="Universe includes delisted assets?"><select className={inputCls} value={delisted} onChange={(e) => setDelisted(e.target.value as Tri)}><option value="unknown">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></Field>
                  <Field label="Prices adjusted for splits/dividends?"><select className={inputCls} value={adjusted} onChange={(e) => setAdjusted(e.target.value as Tri)}><option value="unknown">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></Field>
                </div>
                <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <Field label="Random seed" hint="Recorded for reproducibility"><input className={inputCls} inputMode="numeric" value={seed} onChange={(e) => setSeed(e.target.value)} /></Field>
                  <Field label="Benchmark returns file (optional)" hint="CSV with date and return columns">
                    <input type="file" accept=".csv,.tsv,.txt" className="block w-full text-[13px] text-muted file:mr-3 file:h-9 file:cursor-pointer file:rounded-lg file:border file:border-line-strong file:bg-panel file:px-3.5 file:text-[13px] file:font-medium file:text-ink hover:file:bg-panel2" onChange={(e) => setBenchFile(e.target.files?.[0] ?? null)} />
                  </Field>
                </div>
                <Note><span className="mt-4 block">Leave anything you don&apos;t know blank. Missing context is reported as “Unable to assess”; it is never guessed.</span></Note>
              </details>
              </>)}
              {isMl && (
                <Field label="Random seed" hint="Recorded for reproducibility"><input className={inputCls + " max-w-xs"} inputMode="numeric" value={seed} onChange={(e) => setSeed(e.target.value)} /></Field>
              )}

              <div className="flex items-center gap-3">
                <Button icon={Play} size="lg" onClick={run} disabled={busy || (kind === "ohlcv" && (!spec || (isRanking && !multiSymbol)))}>{busy ? "Starting…" : "Run autopsy"}</Button>
                <Button variant="ghost" onClick={() => setReport(null)}>Back to mapping</Button>
              </div>
            </div>
          )}
        </Step>
      </div>
    </>
  );
}
