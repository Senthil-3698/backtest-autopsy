"use client";

import { ArrowRight } from "lucide-react";
import type { ReactNode } from "react";
import type { DatasetInfo, Kind, MembershipReport, StrategyInfo, TrialGridUpload } from "@/lib/api";
import { int } from "@/lib/format";
import { gridSize, type Cfg, type Tri, type Weighting } from "@/lib/wizard";
import { Button, ErrorBox, Field, KV, Note, Table, fileCls, inputCls } from "../ui";
import { StepFooter } from "./steps";

export interface SideFile<T> { up: T | null; busy: boolean; err: string | null; send: (f: File | null) => void }
export type MembershipUp = { dataset: DatasetInfo; report: MembershipReport };

function Group({ title, body, children }: { title: string; body?: ReactNode; children: ReactNode }) {
  return (
    <section className="grid gap-x-8 gap-y-4 border-t border-line py-6 first:border-0 first:pt-0 lg:grid-cols-[220px_minmax(0,1fr)]">
      <div><h3 className="text-[14px] font-semibold text-ink">{title}</h3>{body && <div className="mt-1 text-[12.5px] leading-relaxed text-muted">{body}</div>}</div>
      <div className="min-w-0 space-y-4">{children}</div>
    </section>
  );
}
const G = ({ children }: { children: ReactNode }) => <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-3">{children}</div>;

const CLAIMS = [["sharpe", "Claimed Sharpe"], ["cagr", "Claimed CAGR (%)"], ["total_return", "Claimed total return (%)"], ["max_drawdown", "Claimed max DD (%, negative)"], ["win_rate", "Claimed win rate (%)"], ["profit_factor", "Claimed profit factor"]];

export function ConfigureStep({ kind, cfg, set, strategies, multiSymbol, membership, trialGrid, liveFile, onLive, benchFile, onBench, onNext, onBack }: {
  kind: Kind; cfg: Cfg; set: (p: Partial<Cfg>) => void; strategies: StrategyInfo[]; multiSymbol: boolean;
  membership: SideFile<MembershipUp>; trialGrid: SideFile<TrialGridUpload>; liveFile: File | null; onLive: (f: File | null) => void; benchFile: File | null; onBench: (f: File | null) => void; onNext: () => void; onBack: () => void;
}) {
  const isMl = kind === "signals";
  const spec = strategies.find((s) => s.name === cfg.strat);
  const isRanking = spec?.kind === "ranking";
  const text = (k: keyof Cfg, mode: "decimal" | "numeric" = "decimal", placeholder?: string) => (
    <input className={inputCls} inputMode={mode} value={cfg[k] as string} placeholder={placeholder} onChange={(e) => set({ [k]: e.target.value })} />
  );
  const tri = (k: "delisted" | "adjusted" | "synthetic") => (
    <select className={inputCls} value={cfg[k]} onChange={(e) => set({ [k]: e.target.value as Tri })}><option value="unknown">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select>
  );
  const seed = <Field label="Random seed" hint="Recorded for reproducibility">{text("seed", "numeric")}</Field>;
  const blocked = kind === "ohlcv" && (!spec || (isRanking && !multiSymbol));
  return (
    <>
      <div>
        <Group title="Basics">
          <G>
            <Field label="Audit name"><input className={inputCls} value={cfg.name} onChange={(e) => set({ name: e.target.value })} maxLength={200} /></Field>
            <Field label="Is this synthetic (invented) data?" hint="Your statement is printed in the report. We cannot check it">{tri("synthetic")}</Field>
            {isMl ? (
              <>
                <Field label="Label horizon (rows)" hint="Rows each label spans when no label end date is mapped (1–2520)">{text("horizon", "numeric")}</Field>
                <Field label="Cross-validation folds" hint="For the leakage probe (3–20)">{text("folds", "numeric")}</Field>
                <Field label="Bootstrap resamples" hint="For the IC confidence interval">{text("sims", "numeric")}</Field>
                {seed}
              </>
            ) : (
              <>
                <Field label="Initial capital" hint="Base for returns and drawdowns">{text("capital")}</Field>
                <Field label="Risk-free rate (% per year)">{text("rf")}</Field>
                <Field label="Periods per year" hint="Blank = infer from timestamps">{text("ppy", "decimal", "auto")}</Field>
              </>
            )}
          </G>
          {isMl && <Note>Every numeric column you did not map is treated as a feature that was known at its row&apos;s date. The audit cannot verify that; a feature that mirrors the label is flagged. Mark held-out rows with a train/test column so skill is measured out of sample.</Note>}
        </Group>

        {kind === "ohlcv" && (
          <Group title="Strategy" body="Signals use bar close t and fill at the open of bar t+1.">
            <G>
              <Field label="Strategy" hint={spec?.description}>
                <select className={inputCls} value={cfg.strat} onChange={(e) => {
                  const s = strategies.find((x) => x.name === e.target.value);
                  set({ strat: e.target.value, grid: {}, params: Object.fromEntries(Object.entries(s?.defaults ?? {}).map(([k, v]) => [k, String(v)])) });
                }}>
                  <optgroup label="Per-symbol signals">{strategies.filter((s) => s.kind !== "ranking").map((s) => <option key={s.name} value={s.name}>{s.name.replaceAll("_", " ")}</option>)}</optgroup>
                  <optgroup label="Cross-sectional ranking (multi-symbol files)">{strategies.filter((s) => s.kind === "ranking").map((s) => <option key={s.name} value={s.name}>{s.name.replace("xs_", "ranking: ").replaceAll("_", " ")}</option>)}</optgroup>
                </select>
              </Field>
              <Field label={isRanking ? "Gross exposure" : "Position fraction"} hint={isRanking ? "Share of equity across all positions (0–1)" : "Share of equity per position (0–1)"}>{text("fraction")}</Field>
              <label className="flex items-center gap-2.5 text-[13px] sm:pt-7"><input type="checkbox" checked={cfg.allowShort} onChange={(e) => set({ allowShort: e.target.checked })} />{isRanking ? "Long top N, short bottom N" : "Allow short positions"}</label>
              {isRanking && (
                <Field label="Position weighting" hint={cfg.weighting === "equal" ? "Each selected stock gets the same share" : cfg.weighting === "rank" ? "Best of N gets N parts, next N − 1, … last 1" : "Calmer stocks get more: 1 / volatility of daily log returns"}>
                  <select className={inputCls} value={cfg.weighting} onChange={(e) => set({ weighting: e.target.value as Weighting })}><option value="equal">Equal</option><option value="inverse_volatility">Inverse volatility</option><option value="rank">Linear in rank</option></select>
                </Field>
              )}
              {isRanking && cfg.weighting === "inverse_volatility" && <Field label="Volatility lookback (bars)" hint="Window ending at the decision close">{text("volLookback", "numeric")}</Field>}
            </G>
            {isRanking && <Note>{multiSymbol
              ? "On the last bar of each rebalance month, eligible symbols are ranked by score at the close and the top N are bought at the next bar's open with the weighting chosen above. top_n is the number of positions per side; rebalance_months = 1 (monthly), 3 (quarterly) or 12 (yearly); lookback and skip are in bars. Upload an index membership file below to allow only members on each date."
              : "Ranking strategies choose between stocks, so they need a file with a symbol column mapped. Go back and map the symbol column, or pick a per-symbol strategy."}</Note>}
            <div className="overflow-hidden rounded-md border border-line">
              <div className="hidden grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,2fr)] gap-4 border-b border-line-strong bg-bg2 px-4 py-2 text-[12px] font-medium text-muted sm:grid" aria-hidden><span>Parameter</span><span>Audited value</span><span>Grid values to compare (optional)</span></div>
              <ul className="divide-y divide-line">
                {Object.keys(cfg.params).map((k) => (
                  <li key={k} className="grid items-center gap-x-4 gap-y-2 px-4 py-2.5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,2fr)]">
                    <span className="fig text-[13px] text-ink">{k}{spec?.integer_params.includes(k) && <span className="ml-2 font-sans text-[12px] text-muted">integer</span>}</span>
                    <input className={inputCls} aria-label={k} inputMode="decimal" value={cfg.params[k]} onChange={(e) => set({ params: { ...cfg.params, [k]: e.target.value } })} />
                    <input className={inputCls} aria-label={`Grid values for ${k}`} value={cfg.grid[k] ?? ""} onChange={(e) => set({ grid: { ...cfg.grid, [k]: e.target.value } })} placeholder="e.g. 10, 20, 50" />
                  </li>
                ))}
              </ul>
            </div>
            <Note>A parameter grid enables parameter stability, walk-forward re-optimisation, PBO and the Deflated Sharpe Ratio. Grid size: <b className="num text-ink">{gridSize(cfg.grid)}</b> combinations (limit {isRanking ? 100 : 400}; invalid combinations such as fast ≥ slow are skipped).</Note>
          </Group>
        )}

        {(kind === "ohlcv" || isMl) && multiSymbol && (
          <Group title="Index membership history" body="Optional. Tests survivorship and whether any stock was used before it joined.">
            <p className="text-[13px] leading-relaxed text-muted">Upload which stocks were in the index or investable universe, and when: one row per membership period with a symbol, the date it was added and, if it left, the date it was removed (blank if still a member).</p>
            <div className="max-w-md"><Field label="Membership CSV" hint={membership.busy ? "Validating…" : "Columns like symbol, date_added, date_removed"}><input type="file" accept=".csv,.tsv,.txt" aria-label="Membership CSV" disabled={membership.busy} className={fileCls} onChange={(e) => membership.send(e.target.files?.[0] ?? null)} /></Field></div>
            {membership.err && <ErrorBox>{membership.err}</ErrorBox>}
            {membership.up && (
              <div>
                <KV cols={2} rows={[["Symbols", int(membership.up.report.n_symbols)], ["Membership periods", int(membership.up.report.n_periods)], ["Rows excluded", int(membership.up.report.rows_excluded)], ["Overlapping periods merged", int(membership.up.report.periods_merged)]]} />
                <div className="mt-2 space-y-1">{Object.entries(membership.up.report.issue_counts).map(([k, v]) => <Note key={k}>• {k.replaceAll("_", " ")}: {int(v)} row(s) excluded</Note>)}<Note>{membership.up.report.convention}</Note></div>
              </div>
            )}
          </Group>
        )}

        {kind === "trades" && (
          <Group title="Live Check" body="Optional. Has a real or demo account been running this strategy? See whether it follows the backtest.">
            <p className="text-[13px] leading-relaxed text-muted">Upload the account&apos;s trade history. The backtest must cover the same dates, so run it again up to today first. We compare which trades were taken, at what prices and costs. This does not show whether the strategy still works.</p>
            <div className="max-w-md"><Field label="Live account trades" hint={liveFile ? `Selected: ${liveFile.name}` : "Same formats as the backtest file, at least 20 trades in shared dates"}><input type="file" accept=".csv,.tsv,.txt,.htm,.html" aria-label="Live account trades" className={fileCls} onChange={(e) => onLive(e.target.files?.[0] ?? null)} /></Field></div>
          </Group>
        )}

        {!isMl && (
          <>
            <Group title="Costs and benchmark" body={kind === "ohlcv" ? "Applied to every simulated fill." : "Trade and return audits use the costs already recorded in your data. The cost stress test adds extra cost on top of them."}>
              <G>
                {kind === "ohlcv" && (
                  <>
                    <Field label="Commission (bps/side)">{text("comm")}</Field>
                    <Field label="Slippage (bps/side)">{text("slip")}</Field>
                    <Field label="Fixed cost per fill">{text("fixed")}</Field>
                  </>
                )}
                <Field label="Benchmark returns file (optional)" hint={benchFile ? `Selected: ${benchFile.name}` : "CSV with date and return columns"}><input type="file" accept=".csv,.tsv,.txt" className={fileCls} onChange={(e) => onBench(e.target.files?.[0] ?? null)} /></Field>
              </G>
            </Group>
            <Group title="Risk and simulation">
              <G>
                <Field label="VaR confidence"><select className={inputCls} value={cfg.varLevel} onChange={(e) => set({ varLevel: e.target.value })}><option value="0.95">95%</option><option value="0.975">97.5%</option><option value="0.99">99%</option></select></Field>
                <Field label="Rolling window (periods)">{text("window", "numeric")}</Field>
                <Field label="Simulations">{text("sims", "numeric")}</Field>
                {kind !== "ohlcv" && <Field label="Early / late split" hint="For the stability check. Other splits are shown beside it"><select className={inputCls} value={cfg.split} onChange={(e) => set({ split: e.target.value })}><option value="0.5">50 / 50</option><option value="0.6">60 / 40</option><option value="0.7">70 / 30</option><option value="0.8">80 / 20</option></select></Field>}
                {seed}
              </G>
            </Group>
            {kind !== "ohlcv" && (
              <Group title="Variant grid from your backtester" body="Optional. Measures selection bias with PBO (CSCV) and the Deflated Sharpe Ratio.">
                <p className="text-[13px] leading-relaxed text-muted">Upload the returns of <b className="font-medium text-ink">every</b> parameter set or variant you tried: a date column, then one column of periodic returns per variant. A long layout (date, variant, return) also works. Name variants with their parameter values, such as <code>fast=10|slow=50</code>, to also get parameter stability and a heatmap. Walk-forward re-selection runs on any grid.</p>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Trial grid CSV" hint={trialGrid.busy ? "Validating…" : "Up to 2,000 variants"}><input type="file" accept=".csv,.tsv,.txt" aria-label="Trial grid CSV" disabled={trialGrid.busy} className={fileCls} onChange={(e) => trialGrid.send(e.target.files?.[0] ?? null)} /></Field>
                  {trialGrid.up && (
                    <Field label="Which variant is the strategy being audited?" hint="Used to rank it within the grid">
                      <select className={inputCls} value={cfg.selectedTrial} onChange={(e) => set({ selectedTrial: e.target.value })}><option value="">Not specified</option>{trialGrid.up.all_variants.map((v) => <option key={v} value={v}>{v}</option>)}</select>
                    </Field>
                  )}
                </div>
                {trialGrid.err && <ErrorBox>{trialGrid.err}</ErrorBox>}
                {trialGrid.up && (
                  <div className="space-y-2">
                    <KV cols={2} rows={[["Usable variants", int(trialGrid.up.summary.n_variants)], ["Complete dates", int(trialGrid.up.summary.n_observations)],
                      ["Period", `${trialGrid.up.summary.start?.slice(0, 10) ?? "—"} to ${trialGrid.up.summary.end?.slice(0, 10) ?? "—"}`], ["Rows excluded", int(trialGrid.up.report.rows_excluded)]]} />
                    {Object.keys(trialGrid.up.report.issue_counts).length > 0 && <Table head={["Issue", "Rows"]} align={["l", "r"]} rows={Object.entries(trialGrid.up.report.issue_counts).map(([k, v]) => [k.replaceAll("_", " "), int(v)])} />}
                    {Object.entries(trialGrid.up.summary.excluded_variants).map(([v, why]) => <Note key={v}>• Variant “{v}” excluded: {why}</Note>)}
                    {trialGrid.up.report.assumptions.map((a) => <Note key={a}>• {a}</Note>)}
                  </div>
                )}
              </Group>
            )}
            <Group title="Claims to verify" body="Figures you were quoted. Each is compared with the recalculated value.">
              <G>{CLAIMS.map(([k, l]) => <Field key={k} label={l}><input className={inputCls} inputMode="decimal" value={cfg.claimed[k] ?? ""} onChange={(e) => set({ claimed: { ...cfg.claimed, [k]: e.target.value } })} /></Field>)}</G>
            </Group>
            <Group title="Research context" body="Leave anything you don't know blank. Missing context is reported as “Unable to assess”; it is never guessed.">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="When did you last change this strategy?" hint="Results after this date are compared with results up to it"><input type="date" className={inputCls} value={cfg.lastChanged} onChange={(e) => set({ lastChanged: e.target.value })} /></Field>
                <Field label="Strategy variants tried before this one" hint={trialGrid.up ? "The larger of this and the grid's variant count is used" : "Needed for the Deflated Sharpe Ratio"}>{text("nTrials", "numeric")}</Field>
                <Field label="Variance of trial Sharpe ratios (per period)" hint={trialGrid.up ? "Measured from the grid when its frequency matches" : "Needed with the count above"}>{text("trialVar")}</Field>
                <Field label="Universe includes delisted assets?">{tri("delisted")}</Field>
                <Field label="Prices adjusted for splits/dividends?">{tri("adjusted")}</Field>
              </div>
            </Group>
          </>
        )}
      </div>
      <StepFooter>
        <Button icon={ArrowRight} onClick={onNext} disabled={blocked || membership.busy || trialGrid.busy}>Review audit</Button>
        <Button variant="ghost" onClick={onBack}>Back to data quality</Button>
        {blocked && <span className="text-[13px] text-critical">{spec ? "This ranking strategy needs a symbol column. Map one, or pick a per-symbol strategy." : "The strategy list has not loaded. Reload the page to try again."}</span>}
      </StepFooter>
    </>
  );
}
