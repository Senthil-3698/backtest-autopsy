"use client";

import { Brain, ChartLine, ChevronDown, Fingerprint, Gauge, Layers, LayoutGrid, Scale, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ScoreRing } from "./motion";
import type { AuditResult, CvProbe, ThresholdBasis, DelistingStress, Finding, MembershipResult, RankingResult, SeverityKey, TrialGridResult } from "@/lib/api";
import { BASIS_LABEL, SEVERITY_META, SEVERITY_ORDER, WORKFLOW_LABEL, date, int, money, num, pct } from "@/lib/format";
import { CostCurve, DrawdownChart, EquityChart, Heatmap, Histogram, IcByYearChart, MonthlyReturns, SeriesChart, WalkForwardChart } from "./charts";
import { Card, KV, Note, OutcomeBadge, SeverityBadge, Stat, SyntheticBanner, Table } from "./ui";

export const TABS = [
  { id: "summary", label: "Summary", icon: LayoutGrid },
  { id: "ml", label: "Signal Laboratory", icon: Brain },
  { id: "analytics", label: "Strategy Analytics", icon: ChartLine },
  { id: "risk", label: "Risk Laboratory", icon: Gauge },
  { id: "robustness", label: "Robustness Laboratory", icon: Layers },
  { id: "bias", label: "Bias Diagnostics", icon: Scale },
  { id: "data", label: "Data & Reproducibility", icon: Fingerprint },
] as const;
export type TabId = (typeof TABS)[number]["id"];

/** ML-signal audits have no equity curve, so they show the signal tab instead of the performance tabs. */
export function tabsFor(r: AuditResult) {
  const ml = r.meta.workflow === "ml_signal_audit";
  return TABS.filter((t) => (ml ? !["analytics", "risk", "robustness"].includes(t.id) : t.id !== "ml"));
}

type R = AuditResult;
const n = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);

export function FindingCard({ f, open: initial = false }: { f: Finding; open?: boolean }) {
  const [open, setOpen] = useState(initial);
  const ev = Object.entries(f.evidence ?? {});
  return (
    <div className="rounded-[var(--radius-card)] border border-line bg-panel shadow-[var(--shadow-card)]">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
        className="flex w-full flex-col gap-2.5 rounded-[var(--radius-card)] px-5 py-4 text-left transition-colors hover:bg-panel2/50 sm:flex-row sm:items-start sm:gap-4 sm:px-6">
        <span className="shrink-0 sm:w-[168px]"><SeverityBadge s={f.severity} /></span>
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-medium text-ink">{f.title} <span className="font-normal text-subtle">· {f.category}</span></div>
          <div className="mt-1 text-[13.5px] leading-relaxed text-muted">{f.plain_english}</div>
        </div>
        <ChevronDown className={`hidden size-4 shrink-0 text-subtle transition-transform sm:mt-0.5 sm:block ${open ? "rotate-180" : ""}`} strokeWidth={1.75} aria-hidden />
      </button>
      {open && (
        <div className="space-y-3 border-t border-line px-5 py-5 text-[13.5px] leading-relaxed sm:px-6">
          <p><span className="font-medium">Technical.</span> <span className="text-muted">{f.technical}</span></p>
          {f.significance && <p><span className="font-medium">Why it matters.</span> <span className="text-muted">{f.significance}</span></p>}
          {ev.length > 0 && (
            <div>
              <div className="mb-1 font-medium">Evidence</div>
              <dl className="grid gap-x-8 sm:grid-cols-2">
                {ev.map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-3 border-b border-line py-1.5 text-[13px]">
                    <dt className="text-muted">{k.replaceAll("_", " ")}</dt>
                    <dd className="num break-all text-right">{typeof v === "number" ? (Math.abs(v) < 10 && !Number.isInteger(v) ? v.toFixed(4) : v.toLocaleString()) : String(v ?? "—")}</dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
          {f.limitations && <p className="text-muted"><span className="font-medium text-ink">Limitations.</span> {f.limitations}</p>}
          {f.threshold_basis && <BasisLine b={f.threshold_basis} />}
        </div>
      )}
    </div>
  );
}

function BasisLine({ b }: { b: ThresholdBasis }) {
  const src = b.references.map((r) => r.citation.slice(0, r.citation.indexOf(")") + 1)).join("; ");
  return (
    <p className="flex gap-2 text-[13px] text-muted">
      <Scale className="mt-0.5 size-4 shrink-0 text-subtle" strokeWidth={1.75} aria-hidden />
      <span>
        <span className="font-medium text-ink">Threshold basis: {BASIS_LABEL[b.basis].toLowerCase()}.</span> {b.rule}
        {src && <> Sources: {src}.</>}{" "}
        <Link href="/docs#calibration" className="text-accent underline-offset-2 hover:underline">How thresholds are set</Link>
      </span>
    </p>
  );
}

function sortFindings(fs: Finding[]) {
  return [...fs].sort((a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity));
}

function Summary({ r }: { r: R }) {
  const sc = r.scores;
  const ts = r.performance?.timeseries ?? {};
  const top = sortFindings(r.findings).filter((f) => f.severity === "critical" || f.severity === "high");
  return (
    <div className="grid gap-5 lg:grid-cols-3 lg:gap-6">
      <Card title="Integrity assessment" className="lg:col-span-1">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-4">
          <ScoreRing score={sc.composite} outcome={sc.outcome_label} size={104} stroke={8} />
          <div className="min-w-0">
            <OutcomeBadge label={sc.outcome_label} large />
            <div className="mt-2 text-[12px] leading-snug text-subtle">Composite score, 0–100, rounded to 5</div>
          </div>
        </div>
        <p className="mt-4 text-[14px] leading-relaxed text-ink">{sc.outcome_reason}</p>
        <div className="mt-6 border-t border-line pt-5">
          <Stat label="Evidence coverage" value={pct(sc.coverage, 0)} hint="Share of applicable checks that could run" />
        </div>
        <ul className="mt-6 space-y-2 border-t border-line pt-5">
          {SEVERITY_ORDER.map((s) => (
            <li key={s} className="flex items-center justify-between gap-3 text-[13px]">
              <SeverityBadge s={s} />
              <span className="num text-muted">{sc.counts[s] ?? 0}</span>
            </li>
          ))}
        </ul>
        <p className="mt-5 text-[12.5px] leading-relaxed text-subtle">Labels describe the quality of the supplied backtest evidence. They are not a forecast of future returns.</p>
      </Card>
      <Card title="Dimension scores" subtitle="Mean of assessed checks; unassessable checks lower coverage, not the score" className="lg:col-span-2">
        <div className="divide-y divide-line">
          {sc.dimensions.map((d) => (
            <div key={d.dimension} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 py-3 text-[13.5px] first:pt-0 last:pb-0 sm:grid-cols-[200px_minmax(0,1fr)_112px]">
              <span className="text-ink">{d.label}</span>
              <span className="num text-right text-muted sm:order-3">{d.score == null ? "Not assessed" : <><span className="text-ink">{d.score}</span><span className="text-subtle"> · {d.assessed}/{d.checks}</span></>}</span>
              <div className="col-span-2 h-1.5 rounded-full bg-panel2 sm:order-2 sm:col-span-1" aria-hidden>
                {d.score != null && <div className="ba-bar h-1.5 rounded-full" style={{ width: `${Math.max(d.score, 2)}%`, background: d.score >= 80 ? "var(--accent)" : d.score >= 55 ? "var(--high)" : "var(--critical)" }} />}
              </div>
            </div>
          ))}
        </div>
      </Card>
      {r.ml ? <MlHeadline r={r} /> : (
      <Card title="Headline metrics (recalculated)" className="lg:col-span-3">
        <div className="grid grid-cols-2 gap-x-5 gap-y-6 sm:grid-cols-4 lg:grid-cols-7">
          <Stat label="Total return" value={pct(ts.total_return)} tone={n(ts.total_return) != null && (ts.total_return as number) < 0 ? "neg" : undefined} />
          <Stat label="CAGR" value={pct(ts.cagr)} />
          <Stat label="Sharpe" value={num(ts.sharpe)} />
          <Stat label="Sortino" value={num(ts.sortino)} />
          <Stat label="Max drawdown" value={pct(ts.max_drawdown)} tone="neg" />
          <Stat label="Volatility" value={pct(ts.annualized_volatility)} />
          <Stat label="Trades" value={int(r.performance?.trades?.n_trades)} />
        </div>
        {r.performance?.basis && <Note><span className="mt-5 block">{r.performance.basis}</span></Note>}
      </Card>
      )}
      {top.length > 0 && (
        <div className="space-y-3 lg:col-span-3">
          <h3 className="flex items-center gap-2 pt-2 text-[15px] font-medium text-ink"><TriangleAlert className="size-4 text-high" strokeWidth={1.75} aria-hidden />Key concerns</h3>
          {top.map((f) => <FindingCard key={f.check_id} f={f} />)}
        </div>
      )}
      {r.verification && r.verification.length > 0 && (
        <Card title="Claimed vs recalculated" className="lg:col-span-3">
          <Table head={["Metric", "Claimed", "Recalculated", "Difference", "Status"]} align={["l", "r", "r", "r", "l"]}
            rows={r.verification.map((v) => [v.metric.replaceAll("_", " "), num(v.claimed, 4), num(v.recalculated, 4), num(v.difference, 4),
              <span key="s" className={v.status === "consistent" ? "text-ok" : v.status === "inconsistent" ? "text-critical" : "text-muted"}>{v.status}</span>])} />
        </Card>
      )}
      {r.charts.equity && <Card className="lg:col-span-3"><EquityChart equity={r.charts.equity} benchmark={r.charts.benchmark_equity} benchLabel={r.charts.benchmark_label} /></Card>}
    </div>
  );
}

function MlHeadline({ r }: { r: R }) {
  const ml = r.ml!;
  const sk = ml.skill;
  const sp = ml.split;
  return (
    <Card title="Headline signal statistics (recalculated from your predictions and labels)" className="lg:col-span-3">
      <div className="grid grid-cols-2 gap-x-5 gap-y-6 sm:grid-cols-4 lg:grid-cols-6">
        <Stat label={ml.panel ? "Mean rank IC" : "Rank IC"} value={sk.available ? num(sk.rank_ic, 3) : "—"} hint={sk.available ? `${sk.out_of_sample ? "test" : "all"} ${ml.panel ? "dates" : "rows"}` : "no predictions"} tone={sk.available && (sk.rank_ic ?? 0) <= 0 ? "neg" : undefined} />
        <Stat label="p-value" value={sk.available ? num(sk.p_value, 3) : "—"} hint={ml.panel ? "Newey-West" : "overlap-adjusted"} />
        <Stat label="Train → test IC" value={sp.available ? `${num(sp.train_ic, 2)} → ${num(sp.test_ic, 2)}` : "—"} />
        <Stat label="Label uniqueness" value={num(ml.label_overlap.average_uniqueness, 2)} hint={`effective n ${num(ml.label_overlap.effective_n, 0)} of ${int(ml.panel ? ml.n_dates : ml.n_rows)} ${ml.panel ? "dates" : "rows"}`} />
        <Stat label="CV inflation" value={ml.cv_probe.available ? num(worstInflation(ml.cv_probe), 3) : "—"} hint="shuffled − purged" />
        {ml.panel ? <Stat label="Symbols" value={int(ml.n_symbols)} hint={`${int(ml.n_dates)} dates`} /> : <Stat label="Features" value={int(ml.n_features)} />}
      </div>
      <Note><span className="mt-4 block">Predictions are audited as supplied; the model and its training procedure are not visible. Skill is measured on test rows when your file marks a train/test split.</span></Note>
    </Card>
  );
}

function worstInflation(cv: CvProbe): number | null {
  const v = [cv.inflation, cv.excluding_flagged?.available ? cv.excluding_flagged.inflation : null].filter((x): x is number => typeof x === "number");
  return v.length ? Math.max(...v) : null;
}

function ProbeTable({ p, label }: { p: CvProbe; label: string }) {
  const sc = p.schemes!;
  return (
    <div className="mt-2">
      <div className="mb-1 text-[12.5px] font-medium">{label} <span className="font-normal text-muted">· {p.n_features} feature(s), {p.k} folds{p.unit === "dates" ? " of whole dates" : ""}, embargo {p.embargo} {p.unit ?? "rows"}</span></div>
      <Table head={["Validation scheme", "Out-of-fold rank IC", "Folds"]} align={["l", "r", "r"]}
        rows={[["Shuffled k-fold", num(sc.shuffled.rank_ic, 3), int(sc.shuffled.folds)], ["Contiguous k-fold", num(sc.contiguous.rank_ic, 3), int(sc.contiguous.folds)],
          ["Purged + embargoed k-fold", num(sc.purged.rank_ic, 3), int(sc.purged.folds)],
          [<span key="i" className="font-medium">Inflation (shuffled − purged)</span>, <span key="v" className="font-medium">{num(p.inflation, 3)}</span>, ""]]} />
      {p.cpcv?.available && (
        <div className="mt-2 text-[12px]">
          <span className="text-muted">CPCV, {p.cpcv.n_splits} purged splits assembled into {p.cpcv.n_paths} backtest paths. Path rank IC: </span>
          <span className="num">{(p.cpcv.path_rank_ic ?? []).map((v) => num(v, 3)).join(" · ")}</span>
          <span className="text-muted"> (mean {num(p.cpcv.mean, 3)}). </span>
          <span className={p.cpcv.shuffled_above_every_path ? "text-critical" : "text-ok"}>
            {p.cpcv.shuffled_above_every_path ? "Shuffled k-fold beats every honest path." : "Shuffled k-fold stays within the range of honest paths."}
          </span>
        </div>
      )}
    </div>
  );
}

function SignalLab({ r }: { r: R }) {
  const ml = r.ml;
  if (!ml) return <Note>This audit has no ML-signal results.</Note>;
  const sk = ml.skill;
  const sp = ml.split;
  const ov = ml.label_overlap;
  const cv = ml.cv_probe;
  const bs = sk.bootstrap;
  const u = ml.panel ? "dates" : "rows";
  const qs = sk.quantile_spread;
  return (
    <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
      <Card title="Predictive skill" subtitle={sk.available ? `Measured on ${sk.scope}` : undefined}>
        {sk.available && sk.panel ? (
          <>
            <KV cols={1} rows={[["Dates", int(sk.n)], ["Assets per date (mean)", num(sk.mean_assets_per_date, 0)], ["Mean rank IC", num(sk.rank_ic, 3)], ["IC standard deviation", num(sk.ic_std, 3)],
              ["ICIR (per date)", num(sk.icir, 2)], ["Dates with positive IC", pct(sk.positive_ic_share, 1)], ["Newey-West t-statistic", num(sk.t_stat)],
              [`Newey-West p-value (lag ${sk.newey_west_lag})`, num(sk.p_value, 4)], ["p-value ignoring overlap", num(sk.naive?.p_value, 4)],
              ["Bootstrap 95% interval (mean IC)", bs?.available ? `[${num(bs.lower, 3)}, ${num(bs.upper, 3)}]` : "not available"]]} />
            <Note><span className="mt-4 block">IC is the rank correlation between prediction and label across symbols on each date. Newey-West errors allow for overlapping labels making consecutive dates&apos; ICs dependent.</span></Note>
          </>
        ) : sk.available ? (
          <KV cols={1} rows={[["Rows", int(sk.n)], ["Effective sample size", num(sk.effective_n, 1)], ["Rank IC (Spearman)", num(sk.rank_ic, 3)], ["Pearson IC", num(sk.pearson_ic, 3)],
            ["Hit rate (sign agreement)", pct(sk.hit_rate, 1)], ["t-statistic (effective n)", num(sk.t_stat)], ["p-value (effective n)", num(sk.p_value, 4)],
            ["p-value if rows were independent", num(sk.naive?.p_value, 4)],
            ["Bootstrap 95% interval", bs?.available ? `[${num(bs.lower, 3)}, ${num(bs.upper, 3)}]` : "not available"],
            ["Bootstrap mean block length", bs?.available ? num(bs.mean_block_length, 1) : "—"]]} />
        ) : <Note>Not measured: {sk.reason}</Note>}
      </Card>
      <Card title="Label overlap" subtitle={`Spans from the ${ml.label_span_source}`}>
        <KV cols={1} rows={[[ml.panel ? "Dates" : "Rows", int(ml.panel ? ml.n_dates : ml.n_rows)], [`Mean label span (${u})`, num(ov.mean_span, 1)], [`Longest span (${u})`, int(ov.max_span)], ["Mean concurrency", num(ov.mean_concurrency, 2)],
          ["Average uniqueness", num(ov.average_uniqueness, 3)], [`Effective sample size (${u})`, num(ov.effective_n, 1)]]} />
        <Note><span className="mt-4 block">Overlapping labels share the same future returns, so neighbouring {u} are not independent. {ml.panel ? "The panel's significance tests use Newey-West errors with a lag of the longest span minus one." : "Significance tests above use the effective sample size (López de Prado 2018, ch. 4)."}</span></Note>
      </Card>
      {ml.membership && <MembershipCard m={ml.membership} />}
      <Card title="Train / test comparison">
        {sp.available ? (
          <KV cols={1} rows={[["Train rank IC", num(sp.train_ic, 3)], ["Test rank IC", num(sp.test_ic, 3)], ["Retention (test ÷ train)", num(sp.retention, 2)],
            [`Train ${u}`, int(sp.n_train)], [`Test ${u}`, int(sp.n_test)], ["Test strictly after training", sp.test_after_train ? "yes" : "no (interleaved with training rows)"]]} />
        ) : <Note>Not measured: {sp.reason}</Note>}
      </Card>
      <Card title="Cross-validation leakage probe" subtitle={cv.available ? cv.baseline : undefined}>
        {cv.available ? (
          <>
            <ProbeTable p={cv} label="All features" />
            {cv.excluding_flagged?.available && <ProbeTable p={cv.excluding_flagged} label={`Without ${cv.excluding_flagged.excluded?.join(", ")}`} />}
            {cv.sampling && <Note><span className="mt-4 block">{cv.sampling}</span></Note>}
            <Note><span className="mt-4 block">The same transparent baseline is fitted three ways. When shuffled folds score well above purged folds, information leaks between neighbouring rows and random-split validation overstates skill. This measures the data, not your model.</span></Note>
          </>
        ) : <Note>Not performed: {cv.reason}</Note>}
      </Card>
      {qs?.available && (
        <Card title="Quintile spread" subtitle={`${int(qs.n_dates)} dates with at least 10 assets`} className="lg:col-span-2">
          <div className="grid gap-6 md:grid-cols-[1fr_2fr]">
            <KV cols={1} rows={[["Top minus bottom (mean label)", num(qs.mean_spread, 4)], ["Newey-West t-statistic", num(qs.t_stat)], ["Dates with positive spread", pct(qs.hit_rate, 1)]]} />
            <Table head={["Quintile", ...(qs.mean_label_by_quantile ?? []).map((_, i) => (i === 0 ? "1 (lowest)" : i === (qs.n_quantiles ?? 5) - 1 ? `${i + 1} (highest)` : String(i + 1)))]} align={["l", "r", "r", "r", "r", "r"]}
              rows={[["Mean label", ...(qs.mean_label_by_quantile ?? []).map((v) => num(v, 4))]]} />
          </div>
          <Note><span className="mt-4 block">{qs.note}</span></Note>
        </Card>
      )}
      {(r.charts.cumulative_ic?.length ?? 0) > 0 && (
        <Card className="lg:col-span-2"><SeriesChart title="Cumulative rank IC" data={r.charts.cumulative_ic!} ylabel="Cumulative IC" caption="Running sum of each date's cross-sectional rank IC on the rows used for the skill measurement. A steady upward slope means consistent skill; flat or falling stretches show when it stopped working." /></Card>
      )}
      {(r.charts.ic_by_year?.length ?? 0) > 0 && <Card className="lg:col-span-2"><IcByYearChart data={r.charts.ic_by_year!} /></Card>}
      <Card title="Feature screen" subtitle={ml.panel ? "Mean per-date rank correlation of each feature with the label" : "Same-row rank correlation of each feature with the label"} className="lg:col-span-2">
        {ml.feature_screen.length ? (
          <div className="max-h-80 overflow-auto">
            <Table head={["Feature", "Rank correlation with label", ""]} align={["l", "r", "l"]}
              rows={ml.feature_screen.map((d) => [d.feature, num(d.rank_corr_with_label, 3), Math.abs(d.rank_corr_with_label ?? 0) >= 0.8 ? <span key="f" className="text-critical">mirrors the label</span> : ""])} />
          </div>
        ) : <Note>No feature columns supplied.</Note>}
      </Card>
    </div>
  );
}

function MembershipCard({ m }: { m: MembershipResult }) {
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
              <KV cols={1} rows={[["Members during your data's dates", int(cov.n_members)], ["Left the index (leavers) / stayed", `${int(cov.n_leavers)} / ${int(cov.n_stayers)}`],
                ["Coverage of leavers' member-days", pct(cov.coverage_leavers, 0)], ["Coverage of stayers' member-days", pct(cov.coverage_stayers, 0)],
                ["Leaver ÷ stayer coverage", num(cov.ratio, 2)], ["Members never in your data", int(cov.members_never_in_data)]]} />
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

function PortfolioCard({ p }: { p: NonNullable<R["portfolio"]> }) {
  const early = p.sleeves.filter((x) => x.ends_early).length;
  const excluded = Object.entries(p.excluded_symbols);
  return (
    <Card title="Portfolio sleeves" subtitle={`${p.n_symbols} symbols · ${p.allocation}`} className="lg:col-span-2">
      <Table head={["Symbol", "First bar", "Last bar", "Bars", "Trades", "Net P&L", "Share of capital", "Sharpe", "Max DD", "History"]} align={["l", "l", "l", "r", "r", "r", "r", "r", "r", "l"]}
        rows={p.sleeves.map((x) => [x.symbol, x.first_bar.slice(0, 10), x.last_bar.slice(0, 10), int(x.bars), int(x.n_trades), money(x.net_pnl), pct(x.contribution, 2), num(x.sharpe), pct(x.max_drawdown),
          [x.starts_late ? "starts late" : "", x.ends_early ? "ends early" : "", x.delisting_return != null ? `delisting ${pct(x.delisting_return, 0)}${x.delisting_pnl ? `, P&L ${money(x.delisting_pnl)}` : ", no open position"}` : ""].filter(Boolean).join(", ") || "full"])} />
      <Note><span className="mt-4 block">Share of capital = sleeve net P&L divided by total starting capital, so the column sums to the portfolio&apos;s net return. {early > 0 && `${early} symbol(s) end early. `}{p.end_of_data_valuation}</span></Note>
      {excluded.length > 0 && <Note><span className="mt-1 block">Excluded: {excluded.map(([k, v]) => `${k} (${v})`).join("; ")}.</span></Note>}
      {p.delisting_stress && <DelistingStressBlock d={p.delisting_stress} />}
    </Card>
  );
}

function DelistingStressBlock({ d }: { d: DelistingStress }) {
  if (!d.available) return null;
  return (
    <div className="mt-4">
      <div className="text-[14px] font-medium text-ink">Delisting stress test (hypothetical)</div>
      <Note><span className="mb-4 block">{d.affected_symbols?.length} symbol(s) stop trading with a position open and no delisting return in your file ({d.affected_symbols?.join(", ")}). {d.note}</span></Note>
      <Table head={["Assumed delisting return", "Source", "Total return", "CAGR", "Sharpe", "Max DD"]} align={["l", "l", "r", "r", "r", "r"]}
        rows={(d.scenarios ?? []).map((s) => [s.assumed_return == null ? "none (as supplied)" : pct(s.assumed_return, 0), s.source, pct(s.total_return), pct(s.cagr), num(s.sharpe), pct(s.max_drawdown)])} />
    </div>
  );
}

function RankingCard({ k }: { k: RankingResult }) {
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
        <DelistingStressBlock d={k.delisting_stress} />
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

function Analytics({ r }: { r: R }) {
  const ts = r.performance?.timeseries ?? {};
  const tr = r.performance?.trades;
  const st = r.strategy;
  return (
    <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
      {st && (
        <Card title="Strategy configuration" className="lg:col-span-2">
          <KV cols={3} rows={[["Strategy", st.name], ["Parameters", Object.entries(st.params).map(([k, v]) => `${k}=${v}`).join(", ")], ["Execution", st.execution],
            ["Short selling", st.allow_short ? (r.ranking ? "long top, short bottom" : "allowed") : "long only"], [r.ranking ? "Gross exposure" : "Position fraction", num(st.position_fraction)],
            ["Open position at end", r.ranking ? `${r.ranking.contributions.filter((x) => x.open_at_end).length} positions` : st.open_positions_at_end != null ? `${st.open_positions_at_end} of ${st.symbols?.length ?? 0} sleeves` : st.open_position ? String(st.open_position.direction) : "none"]]} />
          <Note><span className="mt-4 block">{st.description} {st.notes.join(" ")}</span></Note>
        </Card>
      )}
      {r.portfolio && <PortfolioCard p={r.portfolio} />}
      {r.ranking && <RankingCard k={r.ranking} />}
      {r.membership && <MembershipCard m={r.membership} />}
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
        ) : <Note>No closed trades available for this workflow.</Note>}
      </Card>
      {r.charts.equity && <Card className="lg:col-span-2"><EquityChart equity={r.charts.equity} benchmark={r.charts.benchmark_equity} benchLabel={r.charts.benchmark_label} /></Card>}
      {r.charts.monthly_returns && r.charts.monthly_returns.length > 0 && <Card className="lg:col-span-2"><MonthlyReturns data={r.charts.monthly_returns} /></Card>}
      {r.charts.trade_pnl_histogram && r.charts.trade_pnl_histogram.counts.length > 0 && (
        <Card className="lg:col-span-2"><Histogram title="Distribution of trade P&L" hist={r.charts.trade_pnl_histogram} xlabel="Net P&L per trade (currency)" scale={1} unit="" /></Card>
      )}
    </div>
  );
}

function Risk({ r }: { r: R }) {
  const t = r.risk?.tails ?? {};
  const ts = r.performance?.timeseries ?? {};
  const pc = r.risk?.period_concentration ?? {};
  const bm = r.risk?.benchmark;
  const tc = r.risk?.trade_concentration as Record<string, unknown> | null | undefined;
  const mc = r.robustness?.monte_carlo as Record<string, unknown> | undefined;
  return (
    <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
      <Card title="Tail risk" subtitle="One-period losses, as positive fractions">
        <KV cols={1} rows={[[`Historical VaR ${pct(t.level, 0)}`, pct(t.historical_var)], [`Historical ES ${pct(t.level, 0)}`, pct(t.historical_es)], ["Historical VaR 99%", pct(t.historical_var_99)],
          ["Historical ES 99%", pct(t.historical_es_99)], ["Gaussian VaR (model)", pct(t.gaussian_var)], ["Gaussian ES (model)", pct(t.gaussian_es)], ["Cornish–Fisher VaR", pct(t.cornish_fisher_var)],
          ["Jarque–Bera p-value", num(t.p_value, 4)], ["Normality rejected (5%)", t.reject_normal_5pct == null ? "—" : t.reject_normal_5pct ? "yes" : "no"],
          ["Share of moves beyond 3σ", pct(t.fraction_beyond_3sd, 2)], ["Expected under normal", pct(t.normal_expected_beyond_3sd, 2)]]} />
        <Note><span className="mt-4 block">Model-based VaR assumes a distribution; historical VaR uses only observed returns. Tail estimates from short samples are imprecise.</span></Note>
      </Card>
      <Card title="Drawdowns and concentration">
        <KV cols={1} rows={[["Max drawdown", pct(ts.max_drawdown)], ["Average drawdown", pct(ts.average_drawdown)], ["Drawdown episodes", int(ts.drawdown_episodes)],
          ["Longest drawdown (periods)", int(ts.max_drawdown_duration_periods)], ["Recovery of deepest (periods)", ts.max_drawdown_recovery_periods == null ? "not recovered" : int(ts.max_drawdown_recovery_periods)],
          ["Positive months", pct(pc.positive_months_fraction, 0)], ["Positive years", pct(pc.positive_years_fraction, 0)], ["Best month", pct(pc.best_month)], ["Worst month", pct(pc.worst_month)],
          ["Return without best 10% of months", pct(pc.return_without_top10pct_months)], ["Return without best year", pct(pc.return_without_best_year)],
          ...(tc && tc.n_symbols != null ? ([["Net P&L without best 5% of trades", money(tc.net_without_top5pct_trades)], ["Symbols traded", int(tc.n_symbols)], ["Symbol Herfindahl", num(tc.symbol_herfindahl, 3)]] as [string, string][]) : [])]} />
      </Card>
      {r.charts.drawdown && <Card className="lg:col-span-2"><DrawdownChart data={r.charts.drawdown} /></Card>}
      {r.charts.rolling_volatility && <Card><SeriesChart title="Rolling annualised volatility" data={r.charts.rolling_volatility} ylabel="Volatility" percent zero={false} caption={`Window: ${String((r.meta.config as Record<string, unknown>).rolling_window)} periods.`} /></Card>}
      {r.charts.return_histogram && <Card><Histogram title="Distribution of period returns" hist={r.charts.return_histogram} xlabel="Period return (%)" /></Card>}
      {mc && mc.available === true && (
        <Card title="Monte Carlo on trade sequence" subtitle={`${String(mc.n_simulations)} simulations · seed ${String(mc.seed)}`} className="lg:col-span-2">
          <div className="grid grid-cols-2 gap-x-5 gap-y-6 sm:grid-cols-4">
            <Stat label="Historical max DD" value={pct(mc.actual_max_drawdown)} tone="neg" />
            <Stat label="Median permuted max DD" value={pct((mc.permutation_mdd_quantiles as Record<string, number>)["0.5"])} />
            <Stat label="5th pct permuted max DD" value={pct((mc.permutation_mdd_quantiles as Record<string, number>)["0.05"])} tone="neg" />
            <Stat label="Bootstrap P(net loss)" value={pct(mc.bootstrap_prob_loss, 1)} />
          </div>
          <Note><span className="mt-4 block">Permutation keeps every trade but reorders them: total P&L is unchanged and only the path varies. The bootstrap resamples trades independently, which assumes trades are i.i.d.</span></Note>
        </Card>
      )}
      <Card title="Benchmark relationship" subtitle={r.risk?.benchmark_source} className="lg:col-span-2">
        {bm && bm.beta != null ? (
          <KV cols={3} rows={[["Beta", num(bm.beta)], ["Correlation", num(bm.correlation)], ["Alpha (annualised)", pct(bm.alpha_annualized)], ["Tracking error", pct(bm.tracking_error)],
            ["Information ratio", num(bm.information_ratio)], ["Benchmark total return", pct(bm.benchmark_total_return)]]} />
        ) : <Note>No benchmark was supplied, so market exposure cannot be separated from skill. Add a benchmark return series to enable this.</Note>}
      </Card>
    </div>
  );
}

function TrialGridInfo({ g }: { g: TrialGridResult }) {
  const sel = g.selected;
  return (
    <div className="mt-3 border-t border-line pt-3">
      <div className="mb-2 text-[14px] font-medium text-ink">Uploaded variant grid</div>
      <KV cols={1} rows={[
        ["Variants × complete dates", `${int(g.n_variants)} × ${int(g.n_observations)}`],
        ["Variants with positive Sharpe", pct(g.fraction_positive_sharpe, 0)],
        ["Annualised Sharpe across variants (min / median / max)", `${num(g.trial_sharpe_annualised.min)} / ${num(g.trial_sharpe_annualised.median)} / ${num(g.trial_sharpe_annualised.max)}`],
        ["Audited variant", sel ? (sel.found ? `${sel.name} · ${pct(sel.rank_percentile, 0)} percentile${sel.is_best ? " (best in grid)" : ""}` : `${sel.name} · not found in grid`) : "not specified"],
        ["Closest variant to the audited returns", g.closest_variant ? `${g.closest_variant.name} (correlation ${num(g.closest_variant.correlation)})` : "—"],
      ]} />
      {g.dsr_reason && <Note><span className="mt-4 block">{g.dsr_reason}</span></Note>}
    </div>
  );
}

function Robustness({ r }: { r: R }) {
  const rb = r.robustness ?? {};
  const c = r.costs;
  const bs = rb.bootstrap_sharpe ?? {};
  const wf = rb.walk_forward as Record<string, unknown> | null | undefined;
  const ps = rb.parameter_stability as Record<string, unknown> | null | undefined;
  const grid = rb.parameter_grid;
  const ov = r.overfitting;
  const pbo = ov?.pbo as Record<string, unknown> | null | undefined;
  const ss = rb.split_sample as Record<string, unknown> | undefined;
  const reg = rb.regimes;
  const [metric, setMetric] = useState<"net_profit" | "sharpe">("net_profit");
  return (
    <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
      <Card title="Transaction-cost survival" className="lg:col-span-2"
        actions={c?.available ? (
          <div role="group" aria-label="Metric" className="inline-flex rounded-lg bg-panel2 p-0.5 text-[12.5px]">
            {(["net_profit", "sharpe"] as const).map((m) => (
              <button key={m} type="button" onClick={() => setMetric(m)} aria-pressed={metric === m} className={`rounded-md px-3 py-1 ${metric === m ? "bg-panel text-ink shadow-sm" : "text-muted hover:text-ink"}`}>{m === "net_profit" ? "Net profit" : "Sharpe"}</button>
            ))}
          </div>
        ) : undefined}>
        {c?.available ? (
          <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
            <div>
              <Stat label="Break-even extra cost" value={c.break_even_extra_bps_per_side == null ? "not reached" : `${num(c.break_even_extra_bps_per_side, 1)} bps/side`} />
              <div className="mt-5"><Table head={["Scenario", "Net profit", "CAGR", "Sharpe", "Max DD"]} align={["l", "r", "r", "r", "r"]}
                rows={(c.scenarios ?? []).map((s) => [String(s.scenario), money(s.net_profit), pct(s.cagr), num(s.sharpe), pct(s.max_drawdown)])} /></div>
              {c.square_root_impact_bps_median != null && <Note><span className="mt-4 block">Indicative square-root market impact for these order sizes: median {num(c.square_root_impact_bps_median)} bps, 95th percentile {num(c.square_root_impact_bps_p95)} bps. {c.impact_note}</span></Note>}
              <Note><span className="mt-4 block">{c.assumption}</span></Note>
            </div>
            {r.charts.cost_curve && <CostCurve data={r.charts.cost_curve} breakEven={c.break_even_extra_bps_per_side} metric={metric} />}
          </div>
        ) : <Note>Not performed: {c?.reason}</Note>}
      </Card>
      <Card title="Statistical reliability">
        <KV cols={1} rows={[["Sharpe 95% CI (stationary bootstrap)", bs.available ? `[${num(bs.lower)}, ${num(bs.upper)}]` : "—"], ["Mean block length", num(bs.mean_block_length, 1)],
          ["Share of resamples with Sharpe ≤ 0", pct(bs.prob_below_zero, 1)], ["Probabilistic Sharpe Ratio (SR* = 0)", num(ov?.psr, 3)], ["Min. track record (obs, 95%)", int(ov?.min_track_record_length)],
          ["Deflated Sharpe Ratio", ov?.dsr ? num(ov.dsr.dsr, 3) : "not assessed"], ["Trials used for DSR", ov?.dsr ? int(ov.dsr.n_trials) : "—"]]} />
      </Card>
      <Card title="Overfitting: PBO (CSCV)">
        {pbo ? (
          <KV cols={1} rows={[["Probability of Backtest Overfitting", pct(pbo.pbo, 1)], ["Variants / blocks / splits", `${String(pbo.n_variants)} / ${String(pbo.n_blocks)} / ${String(pbo.n_combinations)}`],
            ["P(OOS Sharpe < 0 | selected)", pct(pbo.prob_oos_loss, 1)], ["IS→OOS degradation slope", num(pbo.degradation_slope, 3)], ["Mean OOS rank percentile", pct(pbo.mean_oos_rank_percentile, 0)]]} />
        ) : <Note>Not assessed: {ov?.pbo_reason}</Note>}
        {ov?.trial_grid && <TrialGridInfo g={ov.trial_grid} />}
      </Card>
      {wf && wf.available === true && (
        <Card title="Walk-forward validation" className="lg:col-span-2">
          {wf.source === "uploaded trial grid" && <Note><span className="mb-4 block">Re-selection over the uploaded grid: at each fold the best variant on past data is applied to the next, unseen period. This tests the selection process that produced the grid, not the audited return series itself.</span></Note>}
          <div className="mb-5 grid grid-cols-1 gap-5 sm:grid-cols-3">
            <Stat label="Mean in-sample Sharpe" value={num(wf.mean_is_sharpe)} />
            <Stat label="Out-of-sample Sharpe" value={num(wf.oos_sharpe)} />
            <Stat label="Efficiency (OOS / IS)" value={num(wf.efficiency)} />
          </div>
          {r.charts.walk_forward && <WalkForwardChart data={r.charts.walk_forward} />}
          <div className="mt-5"><Table head={["Fold", "Train", "Test", "Selected", "IS Sharpe", "OOS Sharpe"]} align={["l", "l", "l", "l", "r", "r"]}
            rows={(wf.folds as Record<string, unknown>[]).map((f) => [String(f.fold), `${f.train_start} → ${f.train_end}`, `${f.test_start} → ${f.test_end}`, String(f.selected_variant), num(f.is_sharpe), num(f.oos_sharpe)])} /></div>
        </Card>
      )}
      {grid && !grid.available && ov?.trial_grid && (
        <Card title="Parameter stability" className="lg:col-span-2">
          <Note>Not assessed: {grid.reason} Name variants like <code>fast=10|slow=50</code> to enable this.</Note>
        </Card>
      )}
      {grid?.available && grid.heatmap && (
        <Card title="Parameter stability" className="lg:col-span-2">
          {ps && typeof ps.centre_variant === "string" && <Note><span className="mb-4 block">Centre of the neighbourhood: <code>{ps.centre_variant}</code> ({String(ps.centre_source)}).</span></Note>}
          {ps && ps.available === true && (
            <div className="mb-3 grid grid-cols-2 gap-x-5 gap-y-6 sm:grid-cols-4">
              <Stat label="Combinations" value={int(ps.n_combinations)} />
              <Stat label="Positive Sharpe" value={pct(ps.fraction_positive_sharpe, 0)} />
              <Stat label="Median / best Sharpe" value={`${num(ps.median_sharpe)} / ${num(ps.best_sharpe)}`} />
              <Stat label="Neighbour retention" value={pct(ps.neighbour_retention, 0)} />
            </div>
          )}
          <Heatmap cells={grid.heatmap.cells} xName={grid.heatmap.x} yName={grid.heatmap.y} valueLabel="Annualised Sharpe" chosen={grid.heatmap.chosen ?? r.strategy?.params} chosenLabel={typeof ps?.centre_variant === "string" ? "the centre setting named above" : undefined} />
          {grid.heatmap.aggregation && <Note><span className="mt-4 block">{grid.heatmap.aggregation}</span></Note>}
        </Card>
      )}
      {rb.execution_delay && (
        <Card title="Execution perturbation">
          <KV cols={1} rows={[["Sharpe (next-bar fills)", num(rb.execution_delay.sharpe_base)], ["Sharpe (one extra bar of delay)", num(rb.execution_delay.sharpe_one_bar_delay)], ["Total return with delay", pct(rb.execution_delay.total_return_one_bar_delay)]]} />
          <Note><span className="mt-4 block">A strategy whose edge vanishes with one bar of delay depends on fill timing that may not be achievable.</span></Note>
        </Card>
      )}
      {rb.price_perturbation && (rb.price_perturbation as Record<string, unknown>).available === true && (
        <Card title="Fill-price perturbation">
          {(() => { const p = rb.price_perturbation as Record<string, number>; return (
            <KV cols={1} rows={[["Noise (σ, bps per fill)", num(p.noise_bps, 1)], ["Net profit (actual)", money(p.net_profit_actual)], ["5th / 50th / 95th percentile", `${money(p.net_profit_p05)} / ${money(p.net_profit_p50)} / ${money(p.net_profit_p95)}`], ["P(net loss)", pct(p.prob_loss, 1)]]} />
          ); })()}
        </Card>
      )}
      {ss && ss.available === true && (
        <Card title="Early vs late period">
          <KV cols={1} rows={[["First 70% Sharpe", num((ss.first_period as Record<string, number>).sharpe)], ["Last 30% Sharpe", num((ss.second_period as Record<string, number>).sharpe)], ["Ratio", num(ss.sharpe_ratio_second_over_first)]]} />
          <Note><span className="mt-4 block">{String(ss.note)}</span></Note>
        </Card>
      )}
      {rb.subperiods && rb.subperiods.length > 0 && (
        <Card title="Calendar-year subperiods" className="lg:col-span-2">
          <Table head={["Year", "Obs", "Return", "Sharpe", "Max DD", "Volatility"]} align={["l", "r", "r", "r", "r", "r"]}
            rows={rb.subperiods.map((s) => [String(s.period), int(s.observations), pct(s.total_return), num(s.sharpe), pct(s.max_drawdown), pct(s.volatility)])} />
        </Card>
      )}
      <Card title="Market regimes" subtitle="Regimes from market data lagged one period" className="lg:col-span-2">
        {reg?.available ? (
          <Table head={["Regime", "Obs", "Ann. mean return", "Sharpe", "Total return"]} align={["l", "r", "r", "r", "r"]}
            rows={[...(reg.volatility_regimes ?? []), ...(reg.trend_regimes ?? [])].map((x) => [String(x.regime).replaceAll("_", " "), int(x.observations), pct(x.mean_return_annualized), num(x.sharpe), pct(x.total_return)])} />
        ) : <Note>{reg?.reason ?? "Not available."}</Note>}
      </Card>
    </div>
  );
}

function Bias({ r }: { r: R }) {
  const [filter, setFilter] = useState<SeverityKey | "all">("all");
  const fs = sortFindings(r.findings).filter((f) => filter === "all" || f.severity === filter);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter findings by severity">
        <button type="button" onClick={() => setFilter("all")} aria-pressed={filter === "all"} className={`h-8 rounded-full border px-3.5 text-[12.5px] transition-colors ${filter === "all" ? "border-ink bg-ink text-bg" : "border-line text-muted hover:text-ink"}`}>All ({r.findings.length})</button>
        {SEVERITY_ORDER.map((s) => (
          <button key={s} type="button" onClick={() => setFilter(s)} aria-pressed={filter === s} className={`h-8 rounded-full border px-3.5 text-[12.5px] transition-colors ${filter === s ? "border-ink bg-ink text-bg" : "border-line text-muted hover:text-ink"}`}>
            {SEVERITY_META[s].short} ({r.scores.counts[s] ?? 0})
          </button>
        ))}
      </div>
      <Note>Every finding states its evidence and limitations. “No issue detected” always means within the tested scope; it is never proof that a bias is absent.</Note>
      {fs.map((f) => <FindingCard key={f.check_id} f={f} />)}
    </div>
  );
}

function DataTab({ r }: { r: R }) {
  const dq = r.data_quality;
  const m = r.meta;
  return (
    <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
      <Card title="Data quality">
        <div className="mb-5 grid grid-cols-1 gap-5 sm:grid-cols-3">
          <Stat label="Quality score" value={num(dq.score, 1)} />
          <Stat label="Rows analysed" value={`${int(dq.rows_usable)} / ${int(dq.rows_received)}`} />
          <Stat label="Excluded" value={int(dq.rows_excluded)} tone={dq.rows_excluded ? "neg" : undefined} />
        </div>
        {Object.keys(dq.issue_counts).length > 0 && <Table head={["Issue", "Count"]} align={["l", "r"]} rows={Object.entries(dq.issue_counts).map(([k, v]) => [k.replaceAll("_", " "), int(v)])} />}
        {[...dq.assumptions, ...dq.derived_fields.map((d) => `Derived: ${d}`)].map((a) => <Note key={a}><span className="mt-1 block">• {a}</span></Note>)}
        {(m.ingestion?.warnings?.length ?? 0) > 0 && (
          <div className="mt-5 border-t border-line pt-4">
            <div className="text-[13px] font-medium text-ink">{m.ingestion?.source_label ? `Imported from ${m.ingestion.source_label}` : "File reading notes"}</div>
            <ul className="mt-2 space-y-1.5">
              {m.ingestion!.warnings.map((w) => <li key={w} className="text-[12.5px] leading-relaxed text-muted">• {w}</li>)}
            </ul>
          </div>
        )}
      </Card>
      <Card title="Reproducibility">
        <KV cols={1} rows={[["Analysis ID", m.analysis_id ?? "—"], ["Workflow", WORKFLOW_LABEL[m.workflow] ?? m.workflow], ["Verification level", m.verification_level.replaceAll("_", " ")],
          ["Engine version", m.engine_version], ["Generated (UTC)", m.generated_at.slice(0, 19)], ["Random seed", String(m.seed)],
          ["Dataset SHA-256", <span key="d" className="break-all text-[12px]">{m.dataset_fingerprint_sha256}</span>], ["Config SHA-256", <span key="c" className="break-all text-[12px]">{m.config_hash_sha256}</span>]]} />
        <Note><span className="mt-4 block">Re-running the same file with the same configuration and engine version reproduces every number in this audit.</span></Note>
        {m.result_reused && <Note><span className="mt-2 block">{m.result_reused.note} Original run generated {m.result_reused.original_generated_at?.slice(0, 19).replace("T", " ")} UTC.</span></Note>}
      </Card>
      {dq.issues.length > 0 && (
        <Card title="Row-level issues" subtitle={dq.issues_truncated ? "First 500 shown" : undefined} className="lg:col-span-2">
          <div className="max-h-80 overflow-auto">
            <Table head={["Row", "Field", "Issue", "Blocking"]} rows={dq.issues.map((i) => [i.row ?? "dataset", i.field ?? "—", i.message, i.blocking ? "excluded" : "kept"])} />
          </div>
        </Card>
      )}
      <Card title="Limitations and unverifiable claims" className="lg:col-span-2">
        <ul className="list-disc space-y-1 pl-5 text-[13px]">{r.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        {r.unable_to_assess.length > 0 && (
          <div className="mt-5"><Table head={["Check not performed", "Reason"]} rows={r.unable_to_assess.map((u) => [u.title, u.reason])} /></div>
        )}
      </Card>
      <Card title="Configuration" className="lg:col-span-2">
        <pre className="num max-h-72 overflow-auto rounded-lg bg-panel2 p-4 text-[12px]">{JSON.stringify(m.config, null, 2)}</pre>
      </Card>
      <Card title="Scoring methodology" className="lg:col-span-2">
        <pre className="whitespace-pre-wrap text-[12px] text-muted">{r.scores.methodology?.trim()}</pre>
      </Card>
    </div>
  );
}

export function AuditView({ r, tab: requested, onTab }: { r: R; tab: TabId; onTab: (t: TabId) => void }) {
  const tabs = tabsFor(r);
  const tab: TabId = tabs.some((t) => t.id === requested) ? requested : "summary";
  return (
    <div className="space-y-6">
      {r.meta.synthetic && <SyntheticBanner />}
      <nav className="scroll-x -mx-4 flex gap-1 overflow-x-auto border-b border-line px-4 sm:mx-0 sm:px-0" role="tablist" aria-label="Audit sections">
        {tabs.map((t) => {
          const Icon = t.icon;
          const on = tab === t.id;
          return (
            <button key={t.id} role="tab" aria-selected={on} type="button" onClick={() => onTab(t.id)}
              className={`-mb-px inline-flex h-11 shrink-0 items-center gap-2 whitespace-nowrap border-b-2 px-3 text-[13.5px] transition-colors ${on ? "border-accent font-medium text-ink" : "border-transparent text-muted hover:text-ink"}`}>
              <Icon className={`size-4 ${on ? "text-accent" : "text-subtle"}`} strokeWidth={1.75} aria-hidden />
              {t.label}
            </button>
          );
        })}
      </nav>
      <div role="tabpanel">
        {tab === "summary" && <Summary r={r} />}
        {tab === "ml" && <SignalLab r={r} />}
        {tab === "analytics" && <Analytics r={r} />}
        {tab === "risk" && <Risk r={r} />}
        {tab === "robustness" && <Robustness r={r} />}
        {tab === "bias" && <Bias r={r} />}
        {tab === "data" && <DataTab r={r} />}
      </div>
      <p className="border-t border-line pt-5 text-[12.5px] leading-relaxed text-subtle">{r.meta.disclaimer} Period: {date(String(r.performance?.timeseries?.start ?? r.ml?.start ?? ""))} to {date(String(r.performance?.timeseries?.end ?? r.ml?.end ?? ""))}.</p>
    </div>
  );
}
