"use client";

import { useState } from "react";
import type { DelistingStress, MembershipResult, RankingResult } from "@/lib/api";
import { int, money, num, pct } from "@/lib/format";
import { SeriesChart } from "../charts";
import { BarRows } from "../plots";
import { Card, KV, Note, Table } from "../ui";
import type { R } from "./shared";

export function MembershipCard({ m }: { m: MembershipResult }) {
  const f = m.file;
  const cov = m.coverage;
  const out = m.outside;
  return (
    <Card title="Point-in-time index membership" subtitle={`${int(f.n_symbols)} symbols, ${int(f.n_periods)} membership periods in your file`} className="lg:col-span-2">
      {m.note ? <Note>{m.note}</Note> : (
        <div className="grid gap-6 md:grid-cols-2">
          <div>
            <div className="mb-1 text-[12.5px] font-medium">Survivorship coverage</div>
            {cov?.available ? (
              <><BarRows format={(v) => pct(v, 0)} max={1} rows={[{ label: "Members that left", value: cov.coverage_leavers }, { label: "Members that stayed", value: cov.coverage_stayers }]} />
              <KV cols={1} rows={[["Members during your data's dates", int(cov.n_members)], ["Left the index (leavers) / stayed", `${int(cov.n_leavers)} / ${int(cov.n_stayers)}`],
                ["Coverage of leavers' member-days", pct(cov.coverage_leavers, 0)], ["Coverage of stayers' member-days", pct(cov.coverage_stayers, 0)],
                ["Leaver ÷ stayer coverage", num(cov.ratio, 2)], ["Members never in your data", int(cov.members_never_in_data)]]} /></>
            ) : <Note>Not assessed: {cov?.reason}</Note>}
            {(cov?.leavers_never_in_data?.length ?? 0) > 0 && <Note><span className="mt-4 block">Leavers missing from your data: {cov!.leavers_never_in_data!.join(", ")}.</span></Note>}
          </div>
          <div>
            <div className="mb-1 text-[12.5px] font-medium">Use outside membership</div>
            {out?.available ? (
              <>
                <KV cols={1} rows={[[`${(out.what ?? "").charAt(0).toUpperCase()}${(out.what ?? "").slice(1)} checked`, int(out.n)], ["Outside membership", `${int(out.n_outside)} (${pct(out.share_outside, 1)})`], ["Symbols not in the membership file", int(out.n_unknown_symbol)]]} />
                {(out.top_outside_symbols?.length ?? 0) > 0 && <Note><span className="mt-4 block">Most often: {out.top_outside_symbols!.map((d) => `${d.symbol} (${d.count})`).join(", ")}.</span></Note>}
              </>
            ) : <Note>Not assessed: {out?.reason}</Note>}
            {m.skill_members_only?.rank_ic != null && <Note><span className="mt-4 block">Mean rank IC using index members only: <b className="num">{num(m.skill_members_only.rank_ic, 3)}</b> (p = {num(m.skill_members_only.p_value, 4)}).</span></Note>}
          </div>
        </div>
      )}
      {m.enforced && <Note><span className="mt-4 block">Membership is enforced in this audit: on each decision date only symbols that were index members could be selected.</span></Note>}
      <Note><span className="mt-4 block">{f.convention} {f.rows_excluded > 0 ? `${int(f.rows_excluded)} invalid row(s) in the file were excluded. ` : ""}{f.periods_merged > 0 ? `${int(f.periods_merged)} overlapping period(s) were merged.` : ""}</span></Note>
    </Card>
  );
}

export function PortfolioCard({ p }: { p: NonNullable<R["portfolio"]> }) {
  const early = p.sleeves.filter((x) => x.ends_early).length;
  const excluded = Object.entries(p.excluded_symbols);
  return (
    <Card title="Portfolio sleeves" subtitle={`${p.n_symbols} symbols · ${p.allocation}`} className="lg:col-span-2">
      <Table head={["Symbol", "First bar", "Last bar", "Bars", "Trades", "Net P&L", "Share of capital", "Sharpe", "Max DD", "History"]} align={["l", "l", "l", "r", "r", "r", "r", "r", "r", "l"]}
        rows={p.sleeves.map((x) => [x.symbol, x.first_bar.slice(0, 10), x.last_bar.slice(0, 10), int(x.bars), int(x.n_trades), money(x.net_pnl), pct(x.contribution, 2), num(x.sharpe), pct(x.max_drawdown),
          [x.starts_late ? "starts late" : "", x.ends_early ? "ends early" : "", x.delisting_return != null ? `delisting ${pct(x.delisting_return, 0)}${x.delisting_pnl ? `, P&L ${money(x.delisting_pnl)}` : ", no open position"}` : ""].filter(Boolean).join(", ") || "full"])} />
      <Note><span className="mt-4 block">Share of capital = sleeve net P&L divided by total starting capital, so the column sums to the portfolio&apos;s net return. {early > 0 && `${early} symbol(s) end early. `}{p.end_of_data_valuation}</span></Note>
      {excluded.length > 0 && <Note><span className="mt-1 block">Excluded: {excluded.map(([k, v]) => `${k} (${v})`).join("; ")}.</span></Note>}
    </Card>
  );
}

export function DelistingStressBlock({ d }: { d: DelistingStress }) {
  if (!d.available) return null;
  return (
    <div>
      <Note><span className="mb-4 block"><span className="font-medium text-ink">Hypothetical.</span> {d.affected_symbols?.length} symbol(s) stop trading with a position open and no delisting return in your file ({d.affected_symbols?.join(", ")}). {d.note}</span></Note>
      <div className="mb-5"><h3 className="mb-1 text-[13px] font-medium text-ink">Total return under each assumption</h3>
        <BarRows format={(v) => pct(v, 1)} rows={(d.scenarios ?? []).map((s) => ({ key: `${s.assumed_return}`, label: s.assumed_return == null ? "As supplied" : `Delisting at ${pct(s.assumed_return, 0)}`, value: s.total_return, strong: s.assumed_return == null, color: s.assumed_return == null ? "var(--chart-1)" : undefined }))} /></div>
      <Table head={["Assumed delisting return", "Source", "Total return", "CAGR", "Sharpe", "Max DD"]} align={["l", "l", "r", "r", "r", "r"]}
        rows={(d.scenarios ?? []).map((s) => [s.assumed_return == null ? "none (as supplied)" : pct(s.assumed_return, 0), s.source, pct(s.total_return), pct(s.cagr), num(s.sharpe), pct(s.max_drawdown)])} />
    </div>
  );
}

export function RankingCard({ k }: { k: RankingResult }) {
  const [showAll, setShowAll] = useState(false);
  const rows = [...k.contributions].sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution));
  const shown = showAll ? rows : rows.slice(0, 15).concat(rows.slice(15).filter((x) => x.ends_early));
  const ic = k.score_ic;
  let acc = 0;
  const cum = (ic.series ?? []).map((p) => ({ t: p.date, v: (acc += p.ic) }));
  const eff = k.membership_effect;
  const excluded = Object.entries(k.excluded_symbols);
  const list = (xs: string[]) => (xs.length ? xs.slice(0, 8).join(", ") + (xs.length > 8 ? ` +${xs.length - 8}` : "") : "—");
  return (
    <>
      <Card title="Ranking portfolio" subtitle={`${k.n_symbols} symbols · ${k.schedule}`} className="lg:col-span-2">
        <KV cols={3} rows={[["Positions per rebalance", int(k.positions_per_rebalance)], ["Rebalances", `${int(k.n_rebalances)} (${int(k.n_invested_rebalances)} invested)`],
          ["Median eligible symbols", num(k.median_eligible, 0)], ["Index membership", k.membership_enforced ? "enforced: members only" : "not supplied: every symbol eligible"],
          ["Traded per rebalance", k.mean_traded_share_per_rebalance == null ? "—" : `${pct(k.mean_traded_share_per_rebalance, 1)} of equity`], ["Cost per rebalance", money(k.mean_cost_per_rebalance)],
          ["Orders that could not fill", int(k.unfilled_orders)], ["Converted at end of data", int(k.delisting_conversions)],
          ["Score rank IC", ic.available ? `${num(ic.mean_ic, 3)} (t = ${num(ic.t_stat)}, ${int(ic.n_periods)} periods)` : "not assessed"]]} />
        <Note><span className="mt-4 block">{k.construction} {k.end_of_data_valuation}</span></Note>
        {!ic.available && <Note><span className="mt-1 block">Score IC: {ic.reason}</span></Note>}
        {excluded.length > 0 && <Note><span className="mt-1 block">Excluded: {excluded.map(([s, v]) => `${s} (${v})`).join("; ")}.</span></Note>}
        {eff && (
          <div className="mt-4">
            <div className="text-[14px] font-medium text-ink">Effect of index membership</div>
            <Note><span className="mb-4 block">{eff.note}</span></Note>
            <Table head={["Universe", "Total return", "CAGR", "Sharpe"]} align={["l", "r", "r", "r"]}
              rows={[["Index members only (audited)", pct(eff.members_only.total_return), pct(eff.members_only.cagr), num(eff.members_only.sharpe)],
                ["Any symbol in the file", pct(eff.file_universe.total_return), pct(eff.file_universe.cagr), num(eff.file_universe.sharpe)]]} />
          </div>
        )}
      </Card>
      {cum.length > 0 && (
        <Card className="lg:col-span-2"><SeriesChart title="Cumulative rank IC of the ranking score" data={cum} ylabel="Cumulative IC"
          caption={`Running sum of each rebalance period's Spearman rank correlation between the score and the return to the next decision date. ${ic.method ?? ""}`} /></Card>
      )}
      <Card title="Contributions by symbol" subtitle={`Share of starting capital; ${showAll ? "all" : `largest ${Math.min(15, rows.length)} plus every symbol that ends early`}`} className="lg:col-span-2"
        actions={rows.length > 15 ? <button type="button" className="text-[12px] text-muted underline-offset-2 hover:text-ink hover:underline" onClick={() => setShowAll(!showAll)}>{showAll ? "Show fewer" : `Show all ${rows.length}`}</button> : undefined}>
        <Table head={["Symbol", "First bar", "Last bar", "Times selected", "Time held", "Trades", "Net P&L", "Share of capital", "History"]} align={["l", "l", "l", "r", "r", "r", "r", "r", "l"]}
          rows={shown.map((x) => [x.symbol, x.first_bar.slice(0, 10), x.last_bar.slice(0, 10), int(x.times_selected), pct(x.exposure, 0), int(x.n_trades), money(x.net_pnl), pct(x.contribution, 2),
            [x.starts_late ? "starts late" : "", x.ends_early ? "ends early" : "", x.delisting_return != null ? `delisting ${pct(x.delisting_return, 0)}` : "", x.open_at_end ? "held at end" : ""].filter(Boolean).join(", ") || "full"])} />
        <Note><span className="mt-4 block">Net P&L includes open positions marked at the last close, so the share-of-capital column sums to the portfolio&apos;s net return.</span></Note>
      </Card>
      <Card title="Recent rebalances" subtitle={`Last ${Math.min(12, k.rebalances.length)} of ${k.n_rebalances}${k.rebalances_truncated ? " (older ones omitted from the report)" : ""}`} className="lg:col-span-2">
        <Table head={["Decision", "Fill", "Eligible", "Long", "Short", "Traded / equity", "Cost"]} align={["l", "l", "r", "l", "l", "r", "r"]}
          rows={k.rebalances.slice(-12).reverse().map((r) => [r.decision_date.slice(0, 10), r.fill_date.slice(0, 10), int(r.n_eligible), r.invested ? list(r.long) : "cash (too few eligible)", list(r.short),
            pct(r.traded_share_of_equity, 1), money(r.cost)])} />
      </Card>
    </>
  );
}

