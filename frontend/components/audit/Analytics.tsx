"use client";

import { int, money, num, pct } from "@/lib/format";
import { Histogram, MonthlyReturns, PerformanceChart, SeriesChart } from "../charts";
import { BarRows } from "../plots";
import { Card, KV, NotAssessed, Note } from "../ui";
import { MembershipCard, PortfolioCard, RankingCard } from "./portfolio";
import { FindingLine, LabLayout, findingFor, type R } from "./shared";
import { Headline } from "./Summary";

export function Analytics({ r, onOpen }: { r: R; onOpen: (id: string) => void }) {
  const ts = r.performance?.timeseries ?? {};
  const tr = r.performance?.trades;
  const bh = r.performance?.buy_and_hold;
  const st = r.strategy;
  const window = String((r.meta.config as Record<string, unknown>).rolling_window);
  const bm = r.risk?.benchmark;
  return (
    <LabLayout id="analytics" r={r} onOpen={onOpen}>
      <div className="space-y-5">
        <Headline r={r} full />
        {r.charts.equity && <Card><PerformanceChart equity={r.charts.equity} benchmark={r.charts.benchmark_equity} drawdown={r.charts.drawdown} benchLabel={r.charts.benchmark_label} /></Card>}
        {r.charts.monthly_returns && r.charts.monthly_returns.length > 0 && <Card><MonthlyReturns data={r.charts.monthly_returns} /></Card>}
        <div className="grid gap-5 lg:grid-cols-2">
          {r.charts.rolling_sharpe && r.charts.rolling_sharpe.length > 0 && <Card><SeriesChart title="Rolling Sharpe ratio" data={r.charts.rolling_sharpe} ylabel="Sharpe" caption={`Annualised over a trailing window of ${window} periods. Gaps are windows with no variation.`} /></Card>}
          {r.charts.return_histogram && <Card><Histogram title="Distribution of period returns" hist={r.charts.return_histogram} xlabel="Period return (%)" /></Card>}
        </div>
        <Card title="Benchmark comparison" subtitle={r.risk?.benchmark_source}>
          {bm && bm.benchmark_total_return != null ? (
            <>
              <BarRows format={(v) => pct(v, 1)} rows={[{ label: "Strategy", value: ts.total_return as number, color: "var(--chart-1)", strong: true }, { label: r.charts.benchmark_label ?? "Benchmark", value: bm.benchmark_total_return, color: "var(--chart-ctx)" }]} />
              <p className="mt-2 text-[12.5px] text-muted">Total return over the period.{bm.beta != null && <> Beta {num(bm.beta)}, correlation {num(bm.correlation)}, annualised alpha {pct(bm.alpha_annualized)}.</>}{bh?.sharpe != null && <> Buy-and-hold Sharpe {num(bh.sharpe)}, maximum drawdown {pct(bh.max_drawdown)}.</>}</p>
            </>
          ) : <NotAssessed reason="No benchmark was supplied, so the return cannot be compared with simply holding the market." />}
          <FindingLine f={findingFor(r, "benchmark")} onOpen={onOpen} />
        </Card>
        {st && (
          <Card title="Strategy configuration">
            <KV cols={2} rows={[["Strategy", st.name], ["Parameters", Object.entries(st.params).map(([k, v]) => `${k}=${v}`).join(", ")], ["Execution", st.execution],
              ["Short selling", st.allow_short ? (r.ranking ? "long top, short bottom" : "allowed") : "long only"], [r.ranking ? "Gross exposure" : "Position fraction", num(st.position_fraction)],
              ["Open position at end", r.ranking ? `${r.ranking.contributions.filter((x) => x.open_at_end).length} positions` : st.open_positions_at_end != null ? `${st.open_positions_at_end} of ${st.symbols?.length ?? 0} sleeves` : st.open_position ? String(st.open_position.direction) : "none"]]} />
            <div className="mt-4"><Note>{st.description} {st.notes.join(" ")}</Note></div>
          </Card>
        )}
        {(r.portfolio || r.ranking || r.membership) && (
          <div className="grid gap-5 lg:grid-cols-2">
            {r.portfolio && <PortfolioCard p={r.portfolio} />}
            {r.ranking && <RankingCard k={r.ranking} />}
            {r.membership && <MembershipCard m={r.membership} />}
          </div>
        )}
        {tr && tr.n_trades && r.charts.trade_pnl_histogram && r.charts.trade_pnl_histogram.counts.length > 0 ? (
          <Card><Histogram title="Distribution of trade P&L" hist={r.charts.trade_pnl_histogram} xlabel="Net P&L per trade (currency)" scale={1} unit="" digits={0} tailBelow={0} caption="One count per closed trade. Losing trades are drawn in red." /></Card>
        ) : null}
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <Card title="Time-series performance" subtitle="From the equity / return series">
            <KV rows={[["Total return", pct(ts.total_return)], ["CAGR", pct(ts.cagr)], ["Arithmetic mean (annualised)", pct(ts.arithmetic_mean_annualized)], ["Geometric mean / period", pct(ts.geometric_mean_period, 4)],
              ["Annualised volatility", pct(ts.annualized_volatility)], ["Sharpe ratio", num(ts.sharpe)], ["Sortino ratio", num(ts.sortino)], ["Calmar ratio", num(ts.calmar)],
              ["Downside deviation (ann.)", pct(ts.downside_deviation_annualized)], ["Skewness", num(ts.skewness)], ["Excess kurtosis", num(ts.excess_kurtosis)],
              ["Best period", pct(ts.best_period)], ["Worst period", pct(ts.worst_period)], ["Positive periods", pct(ts.positive_periods_fraction, 1)],
              ["Exposure", pct(ts.exposure_fraction ?? tr?.exposure_fraction, 1)], ["Turnover (×/year)", num(ts.turnover_annual ?? tr?.turnover_annual)],
              ["Observations", int(ts.observations)], ["Frequency", String(ts.frequency ?? "—")], ["Periods per year", num(ts.periods_per_year, 0)], ["Years", num(ts.years)]]} cols={1} />
          </Card>
          <Card title="Trade-level statistics" subtitle="From closed trades; not comparable to time-series metrics">
            {tr && tr.n_trades ? (
              <KV cols={1} rows={[["Trades", int(tr.n_trades)], ["Win rate", pct(tr.win_rate, 1)], ["Loss rate", pct(tr.loss_rate, 1)], ["Breakeven trades", int(tr.breakeven_trades)],
                ["Profit factor", tr.profit_factor == null ? "undefined (no losses)" : num(tr.profit_factor)], ["Expectancy / trade", money(tr.expectancy)], ["Average win", money(tr.average_win)],
                ["Average loss", money(tr.average_loss)], ["Payoff ratio", num(tr.payoff_ratio)], ["Best trade", money(tr.best_trade)], ["Worst trade", money(tr.worst_trade)],
                ["Max consecutive wins", int(tr.max_consecutive_wins)], ["Max consecutive losses", int(tr.max_consecutive_losses)], ["Average holding (days)", num(tr.average_holding_days)],
                ["Long trades / net", `${int(tr.long_trades)} / ${money(tr.long_net_profit)}`], ["Short trades / net", `${int(tr.short_trades)} / ${money(tr.short_net_profit)}`],
                ["Total commission", money(tr.total_commission)], ["Total slippage", money(tr.total_slippage)]]} />
            ) : <NotAssessed title="Not available" reason="No closed trades available for this workflow." />}
          </Card>
        </div>
      </div>
    </LabLayout>
  );
}
