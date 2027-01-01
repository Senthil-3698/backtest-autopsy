"use client";

import { TriangleAlert } from "lucide-react";
import type { AuditResult } from "@/lib/api";
import { SEVERITY_META, SEVERITY_ORDER, int, money, num, pct } from "@/lib/format";
import { PerformanceChart } from "../charts";
import { ScoreRing } from "../motion";
import { Card, MetricBand, Note, OutcomeBadge, Table } from "../ui";
import { EvidenceGate, MissingMetrics, SeverityIcon, drawdownMetric, finite, isNeg, openDrawdownMetric, sortFindings, splitMetrics, words, type R } from "./shared";
import { worstInflation } from "./SignalLab";

const SEV_BAR: Record<string, string> = { critical: "bg-critical", high: "bg-high", moderate: "bg-moderate", low: "bg-low", none_detected: "bg-ok", unable_to_assess: "ba-hatch" };

export function Summary({ r, onOpen }: { r: R; onOpen: (id: string) => void }) {
  const sc = r.scores;
  const top = sortFindings(r.findings).filter((f) => f.severity === "critical" || f.severity === "high");
  const total = r.findings.length || 1;
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Card title="Integrity assessment">
          <EvidenceGate r={r} />
          <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
            <ScoreRing score={sc.composite} outcome={sc.outcome_label} size={sc.evidence?.headline ? 84 : 116} stroke={sc.evidence?.headline ? 5 : 8} muted={!!sc.evidence?.headline} />
            <div className="min-w-0 flex-1 basis-48">
              <OutcomeBadge label={sc.outcome_label} large />
              <p className="mt-3 text-[14px] leading-relaxed text-ink">{sc.outcome_reason}</p>
              {sc.notice && <p role="note" className="mt-3 flex gap-2 text-[13px] leading-snug text-ink"><TriangleAlert className="mt-px size-4 shrink-0 text-moderate" strokeWidth={1.75} aria-hidden /><span>{sc.notice}</span></p>}
            </div>
          </div>
          <div className="mt-6">
            <div className="flex items-baseline justify-between gap-3 text-[13px]"><span className="font-medium text-ink">{r.findings.length} checks</span><span className="text-muted">Evidence coverage <span className="fig text-ink">{pct(sc.coverage, 0)}</span></span></div>
            <div className="mt-2 flex h-3 gap-[2px]" aria-hidden>
              {SEVERITY_ORDER.filter((s) => sc.counts[s]).map((s) => <span key={s} className={`ba-bar first:rounded-l-[2px] last:rounded-r-[2px] ${SEV_BAR[s]}`} style={{ width: `${(sc.counts[s] / total) * 100}%` }} />)}
            </div>
            <ul className="mt-3 grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
              {SEVERITY_ORDER.map((s) => (
                <li key={s} className="flex items-center gap-2 text-[13px] text-muted"><SeverityIcon s={s} />{SEVERITY_META[s].short}<span className="fig ml-auto text-ink">{sc.counts[s] ?? 0}</span></li>
              ))}
            </ul>
          </div>
          <p className="mt-5 border-t border-line pt-4 text-[12.5px] leading-relaxed text-muted">{sc.evidence?.headline && "With insufficient evidence the score only summarises the checks that could run; it does not qualify the backtest. "}The composite score runs from 0 to 100 and is rounded to 5. Labels describe the quality of the supplied backtest evidence. They are not a forecast of future returns.</p>
        </Card>
        <Card title="Dimension scores" subtitle="Mean of assessed checks. Checks that could not run lower coverage, not the score.">
          <ul className="flex h-full flex-col justify-between">
            {sc.dimensions.map((d) => (
              <li key={d.dimension} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 py-2 text-[13.5px] sm:grid-cols-[176px_minmax(0,1fr)_40px_88px]">
                <span className="text-ink">{d.label}</span>
                <span className="fig text-right text-ink sm:order-3">{d.score ?? "—"}</span>
                <span className="col-span-2 h-2 rounded-[2px] bg-panel2 sm:order-2 sm:col-span-1" aria-hidden>
                  {d.score != null ? <span className="ba-bar block h-2 rounded-[2px]" style={{ width: `${Math.max(d.score, 2)}%`, background: d.score >= 80 ? "var(--ok)" : d.score >= 55 ? "var(--high)" : "var(--critical)" }} /> : <span className="ba-hatch block h-2 rounded-[2px]" />}
                </span>
                <span className="col-span-2 text-[12.5px] text-muted sm:order-4 sm:col-span-1 sm:text-right">{d.score == null ? "Not assessed" : <><span className="num">{d.assessed} of {d.checks}</span> run</>}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {r.ml ? <MlHeadline r={r} /> : <Headline r={r} />}

      {top.length > 0 && (
        <Card title={<span className="inline-flex items-center gap-2"><TriangleAlert className="size-4 text-high" strokeWidth={1.75} aria-hidden />Key concerns</span>} subtitle="Critical and high findings. Open one to see its evidence." flush>
          <ul className="divide-y divide-line">
            {top.map((f) => (
              <li key={f.check_id}>
                <button type="button" onClick={() => onOpen(f.check_id)} className="flex w-full items-start gap-3 px-4 py-3.5 text-left transition-colors hover:bg-panel2/60 sm:px-5">
                  <SeverityIcon s={f.severity} className="mt-0.5 size-4" />
                  <span className="min-w-0"><span className="text-[14px] font-medium text-ink">{f.title}</span> <span className="text-[12.5px] text-muted">{f.severity_label}</span><span className="mt-0.5 block max-w-[90ch] text-[13px] leading-relaxed text-muted">{f.plain_english}</span></span>
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {r.verification && r.verification.length > 0 && (
        <Card title="Claimed vs recalculated">
          <Table head={["Metric", "Claimed", "Recalculated", "Difference", "Status"]} align={["l", "r", "r", "r", "l"]}
            rows={r.verification.map((v) => [words(v.metric), num(v.claimed, 4), num(v.recalculated, 4), num(v.difference, 4),
              <span key="s" className={v.status === "consistent" ? "text-ok" : v.status === "inconsistent" ? "text-critical" : "text-muted"}>{v.status}</span>])} />
        </Card>
      )}
      {r.live_check && <LiveCheck r={r} />}
      {r.charts.equity && <Card><PerformanceChart equity={r.charts.equity} benchmark={r.charts.benchmark_equity} drawdown={r.charts.drawdown} benchLabel={r.charts.benchmark_label} /></Card>}
    </div>
  );
}

/** Headline performance figures. Anything the engine could not compute is named, not shown as a dash. */
function LiveCheck({ r }: { r: R }) {
  const lc = r.live_check!;
  const f = r.findings.find((x) => x.check_id === "live_check");
  const cash = (v?: number) => (v == null ? "—" : v.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
  return (
    <Card title="Live Check" subtitle={lc.available ? `Your account against the backtest, ${lc.from} to ${lc.to}` : "Your account against the backtest"}>
      {f && <p className="mb-4 flex items-start gap-2 text-[13.5px] leading-relaxed text-ink"><SeverityIcon s={f.severity} />{f.plain_english}</p>}
      {lc.available && lc.gap ? (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Table label="Profit gap" head={["Profit at your account's size", "Amount"]} align={["l", "r"]} rows={[
            ["Backtest", cash(lc.expected_net)], ["Trades you missed", cash(lc.gap.missed_trades)], ["Trades the backtest did not make", cash(lc.gap.extra_trades)],
            ["Different prices", cash(lc.gap.price_differences)], ["Different sizes", cash(lc.gap.size_differences)], ["Different costs", cash(lc.gap.cost_differences)],
            ["Your account", cash(lc.live_net)],
          ]} />
          <Table label="Trade matching" head={["Trades", ""]} align={["l", "r"]} rows={[
            ["In the backtest", int(lc.backtest_trades)], ["Taken by your account", int(lc.matched)], ["Missed", int(lc.missed)], ["Not in the backtest", int(lc.extra)],
            ["Typical entry slippage (bps, positive is worse)", num(lc.median_entry_slippage_bps, 1)], ["Typical exit slippage (bps)", num(lc.median_exit_slippage_bps, 1)],
          ]} />
        </div>
      ) : <Note>{lc.reason}</Note>}
      <div className="mt-3"><Note>Trades match when they open within {lc.tolerance_minutes} minutes in the same symbol and direction. This shows whether your account follows the backtest, not whether the strategy still works.</Note></div>
    </Card>
  );
}

export function Headline({ r, full = false }: { r: AuditResult; full?: boolean }) {
  const ts = r.performance?.timeseries ?? {};
  const tr = r.performance?.trades;
  const ann = r.performance?.annualisation;
  const shaky = ann != null && !ann.stable;
  const annual = shaky ? "unstable" : full ? "annualised" : undefined;
  const { shown, missing } = splitMetrics([
    { label: "Total return", raw: ts.total_return, value: pct(ts.total_return), tone: isNeg(ts.total_return), hint: tr?.net_profit != null ? `net P&L ${money(tr.net_profit)}` : undefined },
    { label: "CAGR", raw: ts.cagr, value: pct(ts.cagr), tone: shaky ? "muted" as const : isNeg(ts.cagr), hint: annual },
    { label: "Volatility", raw: ts.annualized_volatility, value: pct(ts.annualized_volatility), tone: shaky ? "muted" as const : undefined, hint: annual },
    { label: "Sharpe", raw: ts.sharpe, value: num(ts.sharpe), tone: shaky ? "muted" as const : undefined, hint: annual },
    { label: "Sortino", raw: ts.sortino, value: num(ts.sortino), tone: shaky ? "muted" as const : undefined, hint: shaky ? "unstable" : undefined },
    ...(full ? [{ label: "Calmar", raw: ts.calmar, value: num(ts.calmar), tone: shaky ? "muted" as const : undefined, hint: shaky ? "unstable" : undefined }] : []),
    drawdownMetric(r),
    ...openDrawdownMetric(r),
    ...(full ? [{ label: "Profit factor", raw: tr?.profit_factor, value: num(tr?.profit_factor), hint: "closed trades" }, { label: "Win rate", raw: tr?.win_rate, value: pct(tr?.win_rate, 1), hint: "closed trades" }] : []),
    { label: "Trades", raw: tr?.n_trades, value: int(tr?.n_trades) },
  ]);
  return (
    <section aria-label="Headline metrics">
      <h2 className="mb-2.5 text-[14px] font-semibold text-ink">Headline metrics (recalculated)</h2>
      <MetricBand items={shown} min={full ? 118 : 128} />
      <MissingMetrics names={missing} />
      {ann?.note && <p role="note" className="mt-2 flex gap-2 text-[13px] leading-snug text-ink"><TriangleAlert className="mt-px size-4 shrink-0 text-moderate" strokeWidth={1.75} aria-hidden /><span>{ann.note}</span></p>}
      {r.performance?.basis && <div className="mt-2"><Note>{r.performance.basis}</Note></div>}
    </section>
  );
}

function MlHeadline({ r }: { r: R }) {
  const ml = r.ml!;
  const sk = ml.skill;
  const sp = ml.split;
  const unit = ml.panel ? "dates" : "rows";
  const { shown, missing } = splitMetrics([
    { label: ml.panel ? "Mean rank IC" : "Rank IC", raw: sk.available ? sk.rank_ic : null, value: num(sk.rank_ic, 3), hint: `${sk.out_of_sample ? "test" : "all"} ${unit}`, tone: (finite(sk.rank_ic) ?? 1) <= 0 ? "neg" : undefined },
    { label: "p-value", raw: sk.available ? sk.p_value : null, value: num(sk.p_value, 3), hint: ml.panel ? "Newey-West" : "overlap-adjusted" },
    { label: "Train → test IC", raw: sp.available ? sp.test_ic : null, value: `${num(sp.train_ic, 2)} → ${num(sp.test_ic, 2)}` },
    { label: "Label uniqueness", raw: ml.label_overlap.average_uniqueness, value: num(ml.label_overlap.average_uniqueness, 2), hint: `effective n ${num(ml.label_overlap.effective_n, 0)} of ${int(ml.panel ? ml.n_dates : ml.n_rows)} ${unit}` },
    { label: "CV inflation", raw: ml.cv_probe.available ? worstInflation(ml.cv_probe) : null, value: num(worstInflation(ml.cv_probe), 3), hint: "shuffled − purged" },
    ml.panel ? { label: "Symbols", raw: ml.n_symbols, value: int(ml.n_symbols), hint: `${int(ml.n_dates)} dates` } : { label: "Features", raw: ml.n_features, value: int(ml.n_features) },
  ]);
  return (
    <section aria-label="Headline signal statistics">
      <h2 className="mb-2.5 text-[14px] font-semibold text-ink">Headline signal statistics (recalculated from your predictions and labels)</h2>
      <MetricBand items={shown} min={150} />
      <MissingMetrics names={missing} />
      <div className="mt-2"><Note>Predictions are audited as supplied; the model and its training procedure are not visible. Skill is measured on test rows when your file marks a train/test split.</Note></div>
    </section>
  );
}
