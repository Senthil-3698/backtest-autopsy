"use client";

import { int, money, num, pct } from "@/lib/format";
import { CostCurve, DrawdownChart, Histogram, SeriesChart } from "../charts";
import { BarRows, IntervalPlot, type BarRow } from "../plots";
import { Card, KV, MetricBand, NotAssessed, Note } from "../ui";
import { DelistingStressBlock } from "./portfolio";
import { FindingLine, LabLayout, MissingMetrics, drawdownMetric, finite, findingFor, openDrawdownMetric, splitMetrics, type R } from "./shared";

export function Risk({ r, onOpen }: { r: R; onOpen: (id: string) => void }) {
  const t = r.risk?.tails ?? {};
  const ts = r.performance?.timeseries ?? {};
  const pc = r.risk?.period_concentration ?? {};
  const bm = r.risk?.benchmark;
  const tc = r.risk?.trade_concentration as Record<string, unknown> | null | undefined;
  const mc = r.robustness?.monte_carlo as Record<string, unknown> | undefined;
  const q = mc?.available === true ? (mc.permutation_mdd_quantiles as Record<string, number>) : null;
  const level = finite(t.level) ?? 0.95;
  const lv = pct(level, level * 100 % 1 ? 1 : 0);
  const { shown, missing } = splitMetrics([
    { label: `VaR ${lv}`, raw: t.historical_var, value: pct(t.historical_var), hint: "loss size, one period" },
    { label: `Expected shortfall ${lv}`, raw: t.historical_es, value: pct(t.historical_es), hint: "loss size, mean beyond VaR" },
    drawdownMetric(r),
    ...openDrawdownMetric(r),
    { label: "Longest drawdown", raw: ts.max_drawdown_duration_periods, value: int(ts.max_drawdown_duration_periods), hint: "periods below a previous peak" },
    { label: "Worst period", raw: ts.worst_period, value: pct(ts.worst_period), tone: "neg" as const },
    { label: "Beta", raw: bm?.beta, value: num(bm?.beta), hint: "to the benchmark" },
  ]);
  const VAR = "var(--series-1)";
  const ES = "var(--series-2)";
  const tail: BarRow[] = [
    { label: `Historical VaR ${lv}`, value: finite(t.historical_var), color: VAR, note: "observed returns only" },
    { label: `Historical ES ${lv}`, value: finite(t.historical_es), color: ES },
    { label: "Gaussian VaR (model)", value: finite(t.gaussian_var), color: VAR, note: "assumes normal returns" },
    { label: "Gaussian ES (model)", value: finite(t.gaussian_es), color: ES },
    { label: "Cornish–Fisher VaR", value: finite(t.cornish_fisher_var), color: VAR, note: "adjusts for skew and kurtosis" },
    { label: "Historical VaR 99%", value: finite(t.historical_var_99), color: VAR },
    { label: "Historical ES 99%", value: finite(t.historical_es_99), color: ES },
  ];
  const removed = tc && finite(tc.top5pct_trades_count) != null ? `${int(tc.top5pct_trades_count)} of ${int(tc.n_trades)} removed (${pct((tc.top5pct_trades_count as number) / (tc.n_trades as number), 1)})` : undefined;
  const ds = r.portfolio?.delisting_stress ?? r.ranking?.delisting_stress;
  const bySymbol = Object.entries((tc?.pnl_by_symbol as Record<string, number>) ?? {}).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  return (
    <LabLayout id="risk" r={r} onOpen={onOpen}>
      <div className="space-y-5">
        <div><MetricBand items={shown} min={140} /><MissingMetrics names={missing} /><div className="mt-2"><Note>VaR and expected shortfall are loss sizes, so a positive figure is a loss. Drawdowns are changes from a running peak, so they are zero or negative.</Note></div></div>

        <div className="grid gap-5 2xl:grid-cols-2">
          {r.charts.return_histogram && (
            <Card>
              <Histogram title="Distribution of period returns" hist={r.charts.return_histogram} xlabel="Period return (%)" height={320}
                tailBelow={finite(t.historical_var) != null ? -(t.historical_var as number) * 100 : undefined}
                marks={[...(finite(t.historical_var) != null ? [{ x: -(t.historical_var as number) * 100, label: `VaR ${lv}` }] : []), ...(finite(t.historical_es) != null ? [{ x: -(t.historical_es as number) * 100, label: `ES ${lv}` }] : [])]}
                caption="Red bins hold the losses beyond historical value at risk. Expected shortfall is the average of those losses." />
            </Card>
          )}
          <Card title="Tail risk" subtitle="Loss in one period, as a share of equity">
            <BarRows rows={tail} format={(v) => pct(v)} />
            <div className="mt-4"><KV cols={2} rows={[["Jarque–Bera p-value", num(t.p_value, 4)], ["Normality rejected (5%)", t.reject_normal_5pct == null ? "—" : t.reject_normal_5pct ? "yes" : "no"], ["Moves beyond 3σ", pct(t.fraction_beyond_3sd, 2)], ["Expected if normal", pct(t.normal_expected_beyond_3sd, 2)]]} /></div>
            <div className="mt-3"><Note>Model-based VaR assumes a distribution; historical VaR uses only observed returns. Tail estimates from short samples are imprecise.</Note></div>
            <FindingLine f={findingFor(r, "tail_risk")} onOpen={onOpen} />
          </Card>
        </div>

        <Card>
          {r.charts.drawdown && <DrawdownChart data={r.charts.drawdown} deepest={finite(ts.max_drawdown)} />}
          <div className="mt-4"><KV cols={2} rows={[[drawdownMetric(r).label, pct(ts.max_drawdown)], ["Average drawdown", pct(ts.average_drawdown)], ["Drawdown episodes", int(ts.drawdown_episodes)],
            ["Longest drawdown (periods)", int(ts.max_drawdown_duration_periods)], ["Recovery of deepest (periods)", ts.max_drawdown_recovery_periods == null ? "not recovered" : int(ts.max_drawdown_recovery_periods)], ["In drawdown at the end", ts.currently_in_drawdown == null ? "—" : ts.currently_in_drawdown ? "yes" : "no"]]} /></div>
          <FindingLine f={findingFor(r, "drawdown")} onOpen={onOpen} />
          <FindingLine f={findingFor(r, "open_loss")} onOpen={onOpen} />
          <FindingLine f={findingFor(r, "averaging_down")} onOpen={onOpen} />
          <FindingLine f={findingFor(r, "loss_sizing")} onOpen={onOpen} />
        </Card>

        <Card title="Profit concentration" subtitle="What is left of the result when its best periods or trades are removed">
          <div className="grid gap-x-8 gap-y-5 lg:grid-cols-2">
            <div>
              <h3 className="mb-1 text-[13px] font-medium text-ink">Total return</h3>
              <BarRows format={(v) => pct(v, 1)} rows={[{ label: "As backtested", value: finite(ts.total_return), color: "var(--chart-1)", strong: true }, { label: "Without the best year", value: finite(pc.return_without_best_year), note: pc.best_year ? String(pc.best_year) : undefined }, { label: "Without the best 10% of months", value: finite(pc.return_without_top10pct_months) }]} />
            </div>
            {tc && finite(tc.net_without_top5pct_trades) != null ? (
              <div>
                <h3 className="mb-1 text-[13px] font-medium text-ink">Net P&amp;L of closed trades</h3>
                <BarRows format={money} rows={[{ label: "All trades", value: (tc.net_without_top5pct_trades as number) + (finite(tc.top5pct_trades_pnl) ?? 0), color: "var(--chart-1)", strong: true }, { label: "Without the best 5% of trades", value: finite(tc.net_without_top5pct_trades), note: removed }]} />
                {bySymbol.length > 1 && <div className="mt-4"><h3 className="mb-1 text-[13px] font-medium text-ink">Contribution by symbol</h3><BarRows format={money} rows={bySymbol.slice(0, 8).map(([k, v]) => ({ label: k, value: v }))} />{bySymbol.length > 8 && <Note>Largest 8 of {bySymbol.length} symbols by absolute P&L.</Note>}</div>}
              </div>
            ) : <NotAssessed reason="Trade concentration needs closed trades, which this workflow does not have." />}
          </div>
          <div className="mt-4"><KV cols={3} rows={[["Positive months", pct(pc.positive_months_fraction, 0)], ["Positive years", pct(pc.positive_years_fraction, 0)], ["Best month", pct(pc.best_month)], ["Worst month", pct(pc.worst_month)],
            ...(tc && tc.n_symbols != null ? ([["Symbols traded", int(tc.n_symbols)], ["Symbol Herfindahl", num(tc.symbol_herfindahl, 3)]] as [string, string][]) : [])]} /></div>
          <FindingLine f={findingFor(r, "trade_concentration")} onOpen={onOpen} />
        </Card>

        <Card title="Monte Carlo on trade sequence" subtitle={q ? `${String(mc!.n_simulations)} simulations · seed ${String(mc!.seed)}` : undefined}>
          {q ? (
            <>
              <IntervalPlot label="90% of reordered histories" format={(v) => pct(v, 1)} outer={[q["0.05"], q["0.95"]]} inner={q["0.25"] != null && q["0.75"] != null ? [q["0.25"], q["0.75"]] : undefined}
                marks={[{ v: mc!.actual_max_drawdown as number, label: "Historical max drawdown" }, { v: q["0.5"], label: "Median reordering", tone: "muted" }]} />
              <div className="mt-4 border-t border-line pt-3"><KV cols={2} rows={[["Bootstrap P(net loss)", pct(mc!.bootstrap_prob_loss, 1)], ["5th percentile max drawdown", pct(q["0.05"])]]} /></div>
              <div className="mt-3"><Note>Permutation keeps every trade but reorders them: total P&L is unchanged and only the path varies. The bootstrap resamples trades independently, which assumes trades are i.i.d.</Note></div>
            </>
          ) : <NotAssessed reason={`${String(mc?.reason ?? "This workflow has no closed trades to reorder").replace(/\.$/, "")}.`} />}
        </Card>

        <div className="grid items-start gap-5 lg:grid-cols-2">
          <Card title="Benchmark relationship" subtitle={r.risk?.benchmark_source}>
            {bm && bm.beta != null ? (
              <KV cols={1} rows={[["Beta", num(bm.beta)], ["Correlation", num(bm.correlation)], ["Alpha (annualised)", pct(bm.alpha_annualized)], ["Tracking error", pct(bm.tracking_error)],
                ["Information ratio", num(bm.information_ratio)], ["Benchmark total return", pct(bm.benchmark_total_return)]]} />
            ) : <NotAssessed reason="No benchmark was supplied, so market exposure cannot be separated from skill. Add a benchmark return series to enable this." />}
          </Card>
          {r.charts.rolling_volatility && <Card><SeriesChart title="Rolling annualised volatility" data={r.charts.rolling_volatility} ylabel="Volatility" percent zero={false} caption={`Window: ${String((r.meta.config as Record<string, unknown>).rolling_window)} periods.`} /></Card>}
        </div>

        <Card title="Transaction-cost sensitivity" subtitle={r.costs?.available ? "Full scenario table in the Robustness Laboratory" : undefined}>
          {r.costs?.available && r.charts.cost_curve ? <CostCurve data={r.charts.cost_curve} breakEven={r.costs.break_even_extra_bps_per_side} metric="net_profit" /> : <NotAssessed reason={r.costs?.reason ?? "Costs cannot be re-priced for this workflow."} />}
          <FindingLine f={findingFor(r, "costs_declared")} onOpen={onOpen} />
        </Card>

        <Card title="Delisting stress">
          {ds?.available ? <DelistingStressBlock d={ds} /> : <NotAssessed title="Not run" reason={ds?.reason ?? "This test applies to multi-symbol portfolios in which a held symbol stops trading."} />}
        </Card>
      </div>
    </LabLayout>
  );
}
