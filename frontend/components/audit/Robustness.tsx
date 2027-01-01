"use client";

import { useState } from "react";
import type { AuditResult, TrialGridResult } from "@/lib/api";
import { int, money, num, pct } from "@/lib/format";
import { CostCurve, Heatmap, Histogram, SelectionScatter, SeriesChart, WalkForwardChart } from "../charts";
import { BarRows, FoldTimeline, IntervalPlot, ProbabilityMeter } from "../plots";
import { Card, KV, MetricBand, NotAssessed, Note, Segmented, Stat, Table } from "../ui";
import { FindingLine, LabLayout, finite, findingFor, words, type R } from "./shared";

type Obj = Record<string, unknown>;

function TrialGridInfo({ g }: { g: TrialGridResult }) {
  const sel = g.selected;
  return (
    <div className="mt-5 border-t border-line pt-4">
      <h3 className="mb-1 text-[14px] font-semibold text-ink">Uploaded variant grid</h3>
      <KV cols={2} rows={[
        ["Variants × complete dates", `${int(g.n_variants)} × ${int(g.n_observations)}`],
        ["Variants with positive Sharpe", pct(g.fraction_positive_sharpe, 0)],
        ["Annualised Sharpe (min / median / max)", `${num(g.trial_sharpe_annualised.min)} / ${num(g.trial_sharpe_annualised.median)} / ${num(g.trial_sharpe_annualised.max)}`],
        ["Audited variant", sel ? (sel.found ? `${sel.name} · ${pct(sel.rank_percentile, 0)} percentile${sel.is_best ? " (best in grid)" : ""}` : `${sel.name} · not found in grid`) : "not specified"],
        ["Closest variant to the audited returns", g.closest_variant ? `${g.closest_variant.name} (correlation ${num(g.closest_variant.correlation)})` : "—"],
      ]} />
      {g.dsr_reason && <div className="mt-3"><Note>{g.dsr_reason}</Note></div>}
    </div>
  );
}

export function Robustness({ r, onOpen }: { r: R; onOpen: (id: string) => void }) {
  const rb = r.robustness ?? {};
  const ov = r.overfitting;
  const bs = rb.bootstrap_sharpe ?? {};
  const pbo = ov?.pbo as Obj | null | undefined;
  const wf = rb.walk_forward as Obj | null | undefined;
  const rc = rb.rolling_consistency ?? {};
  const pp = rb.price_perturbation as Record<string, number> | undefined;
  const ss = rb.split_sample as Obj | undefined;
  const sc = rb.since_change;
  const reg = rb.regimes;
  const trl = ov?.min_track_record_context;
  const cp = rb.change_point;
  const rt = rb.rolling_trades;
  const frac = finite(ss?.fraction) ?? 0.7;
  const splits = (ss?.sensitivity as Record<string, number | string | boolean | null>[] | undefined) ?? [];
  const regimes = [...(reg?.volatility_regimes ?? []), ...(reg?.trend_regimes ?? [])];
  const isS = (pbo?.is_sharpe_of_selected as number[] | undefined) ?? [];
  const oosS = (pbo?.oos_sharpe_of_selected as number[] | undefined) ?? [];
  const seen = r.findings.filter((f) => ["pbo", "deflated_sharpe", "walk_forward", "parameter_sensitivity", "bootstrap_sharpe", "cost_sensitivity", "regime_dependence", "stability_split", "since_change"].includes(f.check_id) && f.limitations);
  return (
    <LabLayout id="robustness" r={r} onOpen={onOpen}>
      <div className="space-y-5">
        <Card title="Statistical confidence" subtitle="Each scale runs from 0 to 1. The vertical tick is the reference point named below it.">
          <div className="grid gap-x-8 gap-y-6 md:grid-cols-3">
            <ProbabilityMeter label="Probabilistic Sharpe ratio" value={finite(ov?.psr)} format={(v) => num(v, 3)} refs={[{ v: 0.95, label: "95% confidence" }]}
              help={<>Confidence that the true Sharpe is above zero, before allowing for how many variants were tried. Tick at 0.95.</>} />
            <ProbabilityMeter label="Deflated Sharpe ratio" value={finite(ov?.dsr?.dsr)} format={(v) => num(v, 3)} refs={[{ v: 0.95, label: "95% confidence" }]}
              help={ov?.dsr ? <>The same confidence after deflating for {int(ov.dsr.n_trials)} trials. Tick at 0.95.</> : <>Needs the number of variants tried and the variance of their Sharpe ratios. It is never imputed.</>} />
            <ProbabilityMeter label="Backtest overfitting (PBO)" value={finite(pbo?.pbo)} format={(v) => pct(v, 1)} refs={[{ v: 0.5, label: "coin flip" }]}
              help={pbo ? <>Share of splits in which the best in-sample variant finished in the lower half out of sample. Tick at 50%: picking the winner told you nothing.</> : <>{ov?.pbo_reason ?? "Needs the returns of every variant tried."}</>} />
          </div>
        </Card>

        <Card title="Overfitting: PBO (CSCV)" subtitle={pbo ? `Probability of Backtest Overfitting · ${String(pbo.n_variants)} variants, ${String(pbo.n_blocks)} blocks, ${String(pbo.n_combinations)} splits` : "Probability of Backtest Overfitting"}>
          {pbo ? (
            <>
              <div className="grid gap-x-8 gap-y-6 2xl:grid-cols-2">
                {isS.length > 0 && isS.length === oosS.length && <SelectionScatter is={isS} oos={oosS} slope={finite(pbo.degradation_slope)} intercept={finite(pbo.degradation_intercept)} />}
                {r.charts.pbo_lambda_histogram && <Histogram title="Out-of-sample rank of the selected variant" hist={r.charts.pbo_lambda_histogram} height={280} scale={1} unit="" xlabel="Logit of relative rank (λ)" tailBelow={0} marks={[{ x: 0, label: "median rank" }]} caption="Splits left of the line, in red, put the in-sample winner in the lower half out of sample. PBO is their share." />}
              </div>
              <div className="mt-4"><KV cols={2} rows={[["Probability of overfitting", pct(pbo.pbo, 1)], ["P(OOS Sharpe < 0 | selected)", pct(pbo.prob_oos_loss, 1)], ["IS→OOS degradation slope", num(pbo.degradation_slope, 3)], ["Mean OOS rank percentile", pct(pbo.mean_oos_rank_percentile, 0)]]} /></div>
            </>
          ) : <NotAssessed reason={ov?.pbo_reason} />}
          {ov?.trial_grid && <TrialGridInfo g={ov.trial_grid} />}
          <FindingLine f={findingFor(r, "pbo")} onOpen={onOpen} />
        </Card>

        <ParameterStability r={r} onOpen={onOpen} />

        <Card title="Walk-forward validation" subtitle="Parameters are re-chosen on the past, then tested on the next unseen period">
          {wf && wf.available === true ? (
            <>
              {wf.source === "uploaded trial grid" && <div className="mb-4"><Note>Re-selection over the uploaded grid: at each fold the best variant on past data is applied to the next, unseen period. This tests the selection process that produced the grid, not the audited return series itself.</Note></div>}
              <div className="mb-6 grid grid-cols-1 gap-5 sm:grid-cols-3">
                <Stat label="Mean in-sample Sharpe" value={num(wf.mean_is_sharpe)} />
                <Stat label="Out-of-sample Sharpe" value={num(wf.oos_sharpe)} />
                <Stat label="Efficiency (OOS / IS)" value={num(wf.efficiency)} />
              </div>
              <div className="grid gap-x-8 gap-y-6 2xl:grid-cols-2">
                <FoldTimeline folds={(wf.folds as Record<string, string | number>[]).map((f) => ({ fold: Number(f.fold), trainStart: String(f.train_start), trainEnd: String(f.train_end), testStart: String(f.test_start), testEnd: String(f.test_end) }))} />
                {r.charts.walk_forward && <WalkForwardChart data={r.charts.walk_forward} />}
              </div>
              <div className="mt-5"><Table label="Walk-forward folds" head={["Fold", "Train", "Test", "Selected", "IS Sharpe", "OOS Sharpe"]} align={["l", "l", "l", "l", "r", "r"]}
                rows={(wf.folds as Obj[]).map((f) => [String(f.fold), `${f.train_start} → ${f.train_end}`, `${f.test_start} → ${f.test_end}`, String(f.selected_variant), num(f.is_sharpe), num(f.oos_sharpe)])} /></div>
            </>
          ) : <NotAssessed reason={(wf?.reason as string) ?? "Walk-forward needs a parameter grid, or the returns of every variant tried, so that re-selection can be repeated at each fold."} />}
          <FindingLine f={findingFor(r, "walk_forward")} onOpen={onOpen} />
        </Card>

        <Card title="Sharpe ratio under resampling" subtitle="Stationary block bootstrap: history is re-drawn in blocks so that short-term dependence survives">
          {bs.available && finite(bs.lower) != null && finite(bs.upper) != null ? (
            <>
              <IntervalPlot label="95% interval" format={(v) => num(v)} outer={[bs.lower as number, bs.upper as number]} refs={[{ v: 0, label: "Zero skill" }]} marks={[{ v: (finite(bs.point) ?? finite(r.performance?.timeseries?.sharpe) ?? 0), label: "Measured Sharpe" }]} />
              <div className="mt-4 border-t border-line pt-3"><KV cols={2} rows={[["Share of resamples with Sharpe ≤ 0", pct(bs.prob_below_zero, 1)], ["Mean block length", num(bs.mean_block_length, 1)], [`Min. track record (obs, 95%)${trl?.informative === false ? ", not informative" : trl?.informative ? ", conditional" : ""}`, int(ov?.min_track_record_length)], ["Rolling windows with positive Sharpe", pct(rc.fraction_windows_positive_sharpe, 0)]]} /></div>
              {trl?.note && <div className="mt-3"><Note>Minimum track record: {trl.note}</Note></div>}
            </>
          ) : <NotAssessed reason={String(bs.reason ?? "The series is too short to resample.")} />}
          <FindingLine f={findingFor(r, "bootstrap_sharpe")} onOpen={onOpen} />
        </Card>

        <CostSurvival r={r} onOpen={onOpen} />

        <Card title="Market regimes" subtitle="Regimes from market data lagged one period">
          {reg?.available ? (
            <div className="grid gap-x-8 gap-y-5 2xl:grid-cols-2">
              <div><h3 className="mb-1 text-[13px] font-medium text-ink">Sharpe ratio by regime</h3><BarRows format={(v) => num(v)} rows={regimes.map((x) => ({ label: words(String(x.regime)), value: finite(x.sharpe) }))} /><Note>A dash means the strategy had no return variation in that regime.</Note></div>
              <Table label="Regimes" head={["Regime", "Obs", "Ann. mean return", "Sharpe", "Total return"]} align={["l", "r", "r", "r", "r"]}
                rows={regimes.map((x) => [words(String(x.regime)), int(x.observations), pct(x.mean_return_annualized), num(x.sharpe), pct(x.total_return)])} />
            </div>
          ) : <NotAssessed reason={reg?.reason ?? "Not available."} />}
          <FindingLine f={findingFor(r, "regime_dependence")} onOpen={onOpen} />
        </Card>

        {rb.subperiods && rb.subperiods.length > 0 && (
          <Card title="Calendar-year subperiods">
            <div className="grid gap-x-8 gap-y-5 2xl:grid-cols-2">
              <div><h3 className="mb-1 text-[13px] font-medium text-ink">Return by year</h3><BarRows format={(v) => pct(v, 1)} labelWidth="4rem" rows={rb.subperiods.map((s) => ({ label: String(s.period), value: finite(s.total_return) }))} /></div>
              <Table label="Subperiods" head={["Year", "Obs", "Return", "Sharpe", "Max DD", "Volatility"]} align={["l", "r", "r", "r", "r", "r"]}
                rows={rb.subperiods.map((s) => [String(s.period), int(s.observations), pct(s.total_return), num(s.sharpe), pct(s.max_drawdown), pct(s.volatility)])} />
            </div>
          </Card>
        )}

        <Card title="Before and after your last change" subtitle={sc ? `Changed on ${sc.last_changed}, as you told us` : "Results the rules could not have been fitted to"}>
          {sc?.available && sc.before && sc.after ? (
            <Table label="Before and after the last change" head={["", "Up to the change", "After it"]} align={["l", "r", "r"]} rows={[
              ["Period", `${sc.before.start} to ${sc.before.end}`, `${sc.after.start} to ${sc.after.end}`],
              ["Sharpe (annualised)", num(sc.before.sharpe), num(sc.after.sharpe)],
              ["Total return", pct(sc.before.total_return), pct(sc.after.total_return)],
              ["Max drawdown", pct(sc.before.max_drawdown), pct(sc.after.max_drawdown)],
              ...(sc.trades_before != null ? [["Trades opened", int(sc.trades_before), int(sc.trades_after)]] : []),
            ]} />
          ) : <NotAssessed reason={sc?.reason ?? "No date was given. Start a new audit and say when you last changed the strategy."} />}
          <FindingLine f={findingFor(r, "since_change")} onOpen={onOpen} />
        </Card>

        {r.charts.rolling_expectancy && r.charts.rolling_expectancy.length > 1 && (
          <div className="grid gap-5 lg:grid-cols-2">
            <Card><SeriesChart title="Rolling expectancy" data={r.charts.rolling_expectancy} ylabel="Net P&L per trade" caption={`Mean net P&L of the last ${int(rt?.window)} closed trades.`} /></Card>
            {r.charts.rolling_profit_factor && r.charts.rolling_profit_factor.length > 1 && <Card><SeriesChart title="Rolling profit factor" data={r.charts.rolling_profit_factor} ylabel="Profit factor" zero={false} caption={`Gross profit over gross loss of the last ${int(rt?.window)} closed trades; 1 is break-even. Undefined without a losing trade.`} /></Card>}
          </div>
        )}

        <div className="grid items-start gap-5 lg:grid-cols-2">
          {ss && ss.available === true && (
            <Card title="Early vs late period">
              <BarRows format={(v) => num(v)} rows={[{ label: `First ${pct(frac, 0)}, Sharpe`, value: finite((ss.first_period as Obj).sharpe) }, { label: `Last ${pct(1 - frac, 0)}, Sharpe`, value: finite((ss.second_period as Obj).sharpe) }]} />
              <div className="mt-3"><KV cols={1} rows={[["Ratio, late over early", num(ss.sharpe_ratio_second_over_first)]]} /></div>
              {splits.length > 0 && (
                <div className="mt-4"><Table label="Other split points" head={["Earlier part", "Split date", "Sharpe early", "Sharpe late"]} align={["l", "l", "r", "r"]}
                  rows={splits.map((s) => [`${pct(s.fraction, 0)}${s.selected ? " (selected)" : ""}`, String(s.split_date), num(s.sharpe_early), num(s.sharpe_late)])} /></div>
              )}
              <div className="mt-3 space-y-2"><Note>{String(ss.note)}</Note>{splits.length > 0 && <Note>{String(ss.sensitivity_note)}</Note>}</div>
            </Card>
          )}
          {(cp?.available || rt) && (
            <Card title="When did the average result change?">
              {cp?.available && <><KV cols={1} rows={[["Most likely change after", String(cp.last_before)], ["p-value (CUSUM)", (cp.p_value ?? 1) < 0.001 ? "< 0.001" : num(cp.p_value, 3)]]} /><div className="mt-3"><Note>{cp.note}</Note></div></>}
              {rt?.available ? <div className="mt-4"><KV cols={1} rows={[[`Lowest ${int(rt.window)}-trade expectancy`, money(rt.expectancy_min)], ["Latest expectancy", money(rt.expectancy_last)], ["Windows with positive expectancy", pct(rt.share_positive_expectancy, 0)], ["Latest profit factor", num(rt.profit_factor_last)]]} /><div className="mt-3"><Note>{rt.note}</Note></div></div>
                : rt ? <div className="mt-4"><NotAssessed title="Rolling trade results not calculated" reason={`${rt.reason}.`} /></div> : null}
            </Card>
          )}
          {rb.execution_delay && (
            <Card title="Execution perturbation">
              <BarRows format={(v) => num(v)} rows={[{ label: "Next-bar fills, Sharpe", value: finite(rb.execution_delay.sharpe_base) }, { label: "One extra bar of delay, Sharpe", value: finite(rb.execution_delay.sharpe_one_bar_delay) }]} />
              <div className="mt-3"><KV cols={1} rows={[["Total return with delay", pct(rb.execution_delay.total_return_one_bar_delay)]]} /></div>
              <div className="mt-3"><Note>A strategy whose edge vanishes with one bar of delay depends on fill timing that may not be achievable.</Note></div>
            </Card>
          )}
          {pp && (pp as Obj).available === true && (
            <Card title="Fill-price perturbation" subtitle={`Every fill moved at random, σ = ${num(pp.noise_bps, 1)} bps`}>
              <IntervalPlot label="90% of simulations, net profit" format={money} outer={[pp.net_profit_p05, pp.net_profit_p95]} marks={[{ v: pp.net_profit_actual, label: "Actual" }, { v: pp.net_profit_p50, label: "Median", tone: "muted" }]} />
              <div className="mt-3"><KV cols={1} rows={[["P(net loss)", pct(pp.prob_loss, 1)]]} /></div>
            </Card>
          )}
        </div>

        {seen.length > 0 && (
          <Card title="Assumptions and limits of these tests">
            <dl className="grid gap-x-8 gap-y-3 text-[13px] leading-relaxed md:grid-cols-2">
              {seen.map((f) => <div key={f.check_id}><dt className="font-medium text-ink">{f.title}</dt><dd className="mt-0.5 text-muted">{f.limitations}</dd></div>)}
            </dl>
          </Card>
        )}
      </div>
    </LabLayout>
  );
}

function ParameterStability({ r, onOpen }: { r: AuditResult; onOpen: (id: string) => void }) {
  const grid = r.robustness?.parameter_grid;
  const ps = r.robustness?.parameter_stability as Obj | null | undefined;
  const tg = r.overfitting?.trial_grid;
  const best = ps?.best_params as Record<string, number> | undefined;
  const centre = typeof ps?.centre_variant === "string";
  return (
    <Card title="Parameter stability" subtitle="A result worth trusting sits in a broad region of similar settings, not on a single peak">
      {grid?.available && grid.heatmap ? (
        <>
          {centre && <div className="mb-4"><Note>Centre of the neighbourhood: <code>{String(ps!.centre_variant)}</code> ({String(ps!.centre_source)}).</Note></div>}
          {ps && ps.available === true && (
            <div className="mb-6"><MetricBand min={136} items={[
              { label: "Combinations", value: int(ps.n_combinations) },
              { label: "Positive Sharpe", value: pct(ps.fraction_positive_sharpe, 0) },
              { label: "Median / best Sharpe", value: `${num(ps.median_sharpe)} / ${num(ps.best_sharpe)}` },
              { label: "Neighbour retention", value: pct(ps.neighbour_retention, 0), hint: "mean Sharpe of adjacent settings ÷ audited" },
              ...(finite(ps.chosen_rank_percentile) != null ? [{ label: "Audited setting", value: pct(ps.chosen_rank_percentile, 0), hint: "percentile within the grid" }] : []),
            ]} /></div>
          )}
          <Heatmap cells={grid.heatmap.cells} xName={grid.heatmap.x} yName={grid.heatmap.y} valueLabel="Annualised Sharpe" chosen={grid.heatmap.chosen ?? r.strategy?.params} chosenLabel={centre ? "the centre setting named above" : undefined} />
          {best && <div className="mt-2"><Note>Best single setting: <code>{Object.entries(best).map(([k, v]) => `${k}=${v}`).join(", ")}</code>.</Note></div>}
          {grid.heatmap.aggregation && <div className="mt-2"><Note>{grid.heatmap.aggregation}</Note></div>}
        </>
      ) : grid && !grid.available && tg ? (
        <NotAssessed reason={<>{grid.reason} Name variants like <code>fast=10|slow=50</code> to enable this.</>} />
      ) : <NotAssessed reason={grid?.reason ?? (ps?.reason as string) ?? "No parameter grid was supplied, so nearby settings cannot be compared."} />}
      <FindingLine f={findingFor(r, "parameter_sensitivity")} onOpen={onOpen} />
    </Card>
  );
}

function CostSurvival({ r, onOpen }: { r: AuditResult; onOpen: (id: string) => void }) {
  const c = r.costs;
  const [metric, setMetric] = useState<"net_profit" | "sharpe">("net_profit");
  return (
    <Card title="Transaction-cost survival" actions={c?.available ? <Segmented label="Metric" value={metric} onChange={setMetric} items={[{ value: "net_profit", label: "Net profit" }, { value: "sharpe", label: "Sharpe" }]} /> : undefined}>
      {c?.available ? (
        <>
          <div className="grid gap-x-8 gap-y-6 2xl:grid-cols-2">
            {r.charts.cost_curve && <CostCurve data={r.charts.cost_curve} breakEven={c.break_even_extra_bps_per_side} metric={metric} />}
            <div>
              <Stat label="Break-even extra cost" value={c.break_even_extra_bps_per_side == null ? "not reached" : `${num(c.break_even_extra_bps_per_side, 1)} bps/side`} />
              <div className="mt-4"><Table label="Cost scenarios" head={["Scenario", "Net profit", "CAGR", "Sharpe", "Max DD"]} align={["l", "r", "r", "r", "r"]}
                rows={(c.scenarios ?? []).map((s) => [words(String(s.scenario)), money(s.net_profit), pct(s.cagr), num(s.sharpe), pct(s.max_drawdown)])} /></div>
            </div>
          </div>
          <div className="mt-4 space-y-1">
            {c.square_root_impact_bps_median != null && <Note>Indicative square-root market impact for these order sizes: median {num(c.square_root_impact_bps_median)} bps, 95th percentile {num(c.square_root_impact_bps_p95)} bps. {c.impact_note}</Note>}
            <Note>{c.assumption}</Note>
            {r.performance?.annualisation?.stable === false && <Note>CAGR and Sharpe are unstable here. {r.performance.annualisation.note}</Note>}
          </div>
        </>
      ) : <NotAssessed title="Not performed" reason={c?.reason} />}
      <FindingLine f={findingFor(r, "cost_sensitivity")} onOpen={onOpen} />
    </Card>
  );
}
