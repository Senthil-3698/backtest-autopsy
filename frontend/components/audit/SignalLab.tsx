"use client";

import type { CvProbe } from "@/lib/api";
import { int, num, pct } from "@/lib/format";
import { IcByYearChart, SeriesChart } from "../charts";
import { BarRows, IntervalPlot } from "../plots";
import { Card, KV, NotAssessed, Note, Table } from "../ui";
import { MembershipCard } from "./portfolio";
import { FindingLine, LabLayout, findingFor, type R } from "./shared";

export function worstInflation(cv: CvProbe): number | null {
  const v = [cv.inflation, cv.excluding_flagged?.available ? cv.excluding_flagged.inflation : null].filter((x): x is number => typeof x === "number");
  return v.length ? Math.max(...v) : null;
}

function ProbeTable({ p, label }: { p: CvProbe; label: string }) {
  const sc = p.schemes!;
  return (
    <div className="min-w-0 flex-1">
      <div className="mb-1 text-[12.5px] font-medium">{label} <span className="font-normal text-muted">· {p.n_features} feature(s), {p.k} folds{p.unit === "dates" ? " of whole dates" : ""}, embargo {p.embargo} {p.unit ?? "rows"}</span></div>
      <div className="mb-3"><BarRows format={(v) => num(v, 3)} rows={[{ label: "Shuffled", value: sc.shuffled.rank_ic, color: "var(--chart-neg)" }, { label: "Contiguous", value: sc.contiguous.rank_ic, color: "var(--chart-ctx)" }, { label: "Purged", value: sc.purged.rank_ic }]} /></div>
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

export function SignalLab({ r, onOpen }: { r: R; onOpen: (id: string) => void }) {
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
    <LabLayout id="ml" r={r} onOpen={onOpen}>
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <Card title="Predictive skill" subtitle={sk.available ? `Measured on ${sk.scope}` : undefined}>
        {sk.available && bs?.available && bs.lower != null && bs.upper != null && sk.rank_ic != null && (
          <div className="mb-4 border-b border-line pb-4"><IntervalPlot label="Bootstrap 95% interval of rank IC" format={(v) => num(v, 3)} outer={[bs.lower, bs.upper]} marks={[{ v: sk.rank_ic, label: "Measured" }]} refs={[{ v: 0, label: "No skill" }]} /></div>
        )}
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
        ) : <NotAssessed title="Not measured" reason={sk.reason} />}
      </Card>
      <Card title="Label overlap" subtitle={`Spans from the ${ml.label_span_source}`}>
        <KV cols={1} rows={[[ml.panel ? "Dates" : "Rows", int(ml.panel ? ml.n_dates : ml.n_rows)], [`Mean label span (${u})`, num(ov.mean_span, 1)], [`Longest span (${u})`, int(ov.max_span)], ["Mean concurrency", num(ov.mean_concurrency, 2)],
          ["Average uniqueness", num(ov.average_uniqueness, 3)], [`Effective sample size (${u})`, num(ov.effective_n, 1)]]} />
        <Note><span className="mt-4 block">Overlapping labels share the same future returns, so neighbouring {u} are not independent. {ml.panel ? "The panel's significance tests use Newey-West errors with a lag of the longest span minus one." : "Significance tests above use the effective sample size (López de Prado 2018, ch. 4)."}</span></Note>
      </Card>
      {ml.membership && <MembershipCard m={ml.membership} />}
      <Card title="Train / test comparison">
        {sp.available ? (
          <><BarRows format={(v) => num(v, 3)} rows={[{ label: "Train", value: sp.train_ic, color: "var(--chart-ctx)" }, { label: "Test (held out)", value: sp.test_ic }]} />
          <KV cols={1} rows={[["Train rank IC", num(sp.train_ic, 3)], ["Test rank IC", num(sp.test_ic, 3)], ["Retention (test ÷ train)", num(sp.retention, 2)],
            [`Train ${u}`, int(sp.n_train)], [`Test ${u}`, int(sp.n_test)], ["Test strictly after training", sp.test_after_train ? "yes" : "no (interleaved with training rows)"]]} /></>
        ) : <NotAssessed title="Not measured" reason={sp.reason} />}
      </Card>
      <Card title="Feature screen" subtitle={ml.panel ? "Mean per-date rank correlation of each feature with the label" : "Same-row rank correlation of each feature with the label"}>
        {ml.feature_screen.length ? (
          <div className="max-h-80 overflow-auto">
            <Table head={["Feature", "Rank correlation with label"]} align={["l", "r"]}
              rows={ml.feature_screen.map((d) => [<span key="f">{d.feature}{Math.abs(d.rank_corr_with_label ?? 0) >= 0.8 && <span className="block text-critical">mirrors the label</span>}</span>, num(d.rank_corr_with_label, 3)])} />
          </div>
        ) : <Note>No feature columns supplied.</Note>}
      </Card>
      <Card title="Cross-validation leakage probe" subtitle={cv.available ? cv.baseline : undefined} className="lg:col-span-2">
        {cv.available ? (
          <>
            <div className="flex flex-col gap-8 lg:flex-row">
              <ProbeTable p={cv} label="All features" />
              {cv.excluding_flagged?.available && <ProbeTable p={cv.excluding_flagged} label={`Without ${cv.excluding_flagged.excluded?.join(", ")}`} />}
            </div>
            {cv.sampling && <Note><span className="mt-4 block">{cv.sampling}</span></Note>}
            <Note><span className="mt-4 block">The same transparent baseline is fitted three ways. When shuffled folds score well above purged folds, information leaks between neighbouring rows and random-split validation overstates skill. This measures the data, not your model.</span></Note>
          </>
        ) : <NotAssessed title="Not performed" reason={cv.reason} />}
      </Card>
      {qs?.available && (
        <Card title="Quintile spread" subtitle={`${int(qs.n_dates)} dates with at least 10 assets`} className="lg:col-span-2">
          <div className="grid gap-6 md:grid-cols-[1fr_2fr]">
            <KV cols={1} rows={[["Top minus bottom (mean label)", num(qs.mean_spread, 4)], ["Newey-West t-statistic", num(qs.t_stat)], ["Dates with positive spread", pct(qs.hit_rate, 1)]]} />
            <div className="min-w-0"><BarRows format={(v) => num(v, 4)} rows={(qs.mean_label_by_quantile ?? []).map((v, i, a) => ({ label: `Quintile ${i + 1}${i === 0 ? ", lowest prediction" : i === a.length - 1 ? ", highest" : ""}`, value: v }))} />
            <Table head={["Quintile", ...(qs.mean_label_by_quantile ?? []).map((_, i) => (i === 0 ? "1 (lowest)" : i === (qs.n_quantiles ?? 5) - 1 ? `${i + 1} (highest)` : String(i + 1)))]} align={["l", "r", "r", "r", "r", "r"]}
              rows={[["Mean label", ...(qs.mean_label_by_quantile ?? []).map((v) => num(v, 4))]]} /></div>
          </div>
          <Note><span className="mt-4 block">{qs.note}</span></Note>
        </Card>
      )}
      {(r.charts.cumulative_ic?.length ?? 0) > 0 && (
        <Card className="lg:col-span-2"><SeriesChart title="Cumulative rank IC" data={r.charts.cumulative_ic!} ylabel="Cumulative IC" caption="Running sum of each date's cross-sectional rank IC on the rows used for the skill measurement. A steady upward slope means consistent skill; flat or falling stretches show when it stopped working." /></Card>
      )}
      {(r.charts.ic_by_year?.length ?? 0) > 0 && <Card className="lg:col-span-2"><IcByYearChart data={r.charts.ic_by_year!} /></Card>}
    </div>
    </LabLayout>
  );
}
