"use client";

import { ChevronDown, Compass } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Finding, SeverityKey } from "@/lib/api";
import { SEVERITY_META, SEVERITY_ORDER } from "@/lib/format";
import { BIAS_QUESTIONS, NEXT_STEP, needsNextStep } from "@/lib/investigate";
import { Card, SeverityBadge } from "../ui";
import { BasisLine, LabHeader, SeverityIcon, sortFindings, words, type R } from "./shared";

function show(v: unknown): string {
  if (v == null) return "—";
  if (typeof v === "number") return Math.abs(v) < 10 && !Number.isInteger(v) ? v.toFixed(4) : v.toLocaleString("en-US");
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (Array.isArray(v)) return v.length ? v.map(show).join(", ") : "none";
  if (typeof v === "object") return Object.entries(v).map(([k, x]) => `${words(k)} ${show(x)}`).join(", ") || "none";
  return String(v);
}

/** One finding in full: plain English first, then numbers, method, limits and what to do next. */
function FindingDetail({ f }: { f: Finding }) {
  const ev = Object.entries(f.evidence ?? {});
  const next = needsNextStep(f.severity) ? NEXT_STEP[f.check_id] : undefined;
  const H = ({ children }: { children: string }) => <h4 className="mb-1 text-[13px] font-semibold text-ink">{children}</h4>;
  return (
    <article className="space-y-5 text-[13.5px] leading-relaxed" aria-label={f.title}>
      <header>
        <div className="flex flex-wrap items-center gap-2"><SeverityBadge s={f.severity} short={false} scope={f.scope} /><span className="text-[12.5px] text-muted">{f.category}</span></div>
        <h3 className="mt-3 text-[19px] font-semibold leading-snug tracking-[-0.01em] text-ink">{f.title}</h3>
        <p className="mt-2 max-w-[70ch] text-[15px] leading-relaxed text-ink">{f.plain_english}</p>
        {f.severity === "unable_to_assess" && <p className="ba-hatch mt-3 rounded-md border border-line-strong p-px"><span className="block rounded-[5px] bg-panel px-3 py-2 text-[13px] text-muted">This check did not run. It is not a pass, and it lowers the audit&apos;s evidence coverage.</span></p>}
        {f.severity === "none_detected" && <p className="mt-2 text-[13px] text-muted">This holds only within the tested scope. It does not prove the problem is absent.</p>}
      </header>
      {ev.length > 0 && (
        <section>
          <H>Evidence</H>
          <dl className="grid gap-x-8 sm:grid-cols-2">
            {ev.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4 border-b border-line py-1.5 text-[13px]">
                <dt className="text-muted">{words(k)}</dt>
                <dd className="num min-w-0 max-w-[60%] break-words text-right text-ink">{show(v)}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      <section><H>Technical explanation</H><p className="max-w-[75ch] text-muted">{f.technical}</p></section>
      {f.significance && <section><H>Financial significance</H><p className="max-w-[75ch] text-muted">{f.significance}</p></section>}
      {f.limitations && <section><H>Limits of this test</H><p className="max-w-[75ch] text-muted">{f.limitations}</p></section>}
      {f.threshold_basis && <section><H>How the severity was set</H><BasisLine b={f.threshold_basis} /></section>}
      {next && (
        <section className="rounded-md border border-line-strong bg-bg2 px-4 py-3">
          <h4 className="flex items-center gap-2 text-[13px] font-semibold text-ink"><Compass className="size-4 text-accent" strokeWidth={1.75} aria-hidden />Suggested next step</h4>
          <p className="mt-1 max-w-[75ch] text-muted">{next}</p>
          <p className="mt-1.5 text-[12px] text-subtle">General guidance for this check, not a result computed from your data.</p>
        </section>
      )}
    </article>
  );
}

/** The named investigations. Checks that could not run are always stated beside the ones that did. */
function Investigations({ fs, onPick }: { fs: Finding[]; onPick: (id: string) => void }) {
  return (
    <Card title="Investigations" subtitle="The questions this laboratory asks, and what the evidence allowed it to answer" flush>
      {/* The negative margin hides the outer hairlines, whatever the number of columns. */}
      <div className="overflow-hidden rounded-b-[var(--radius-card)]">
        <ul className="-mb-px -mr-px grid sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {BIAS_QUESTIONS.map((q) => {
            const mine = sortFindings(fs.filter((f) => q.checks.includes(f.check_id)));
            const ran = mine.filter((f) => f.severity !== "unable_to_assess");
            const head = ran[0] ?? mine[0];
            const gaps = mine.length - ran.length;
            const body = (
              <>
                <span className="block text-[13.5px] font-medium text-ink">{q.title}</span>
                <span className="mt-0.5 block text-[12.5px] leading-snug text-muted">{q.asks}</span>
                <span className="mt-2.5 flex flex-wrap items-center gap-2 text-[12px] text-muted">
                  {head ? <SeverityBadge s={head.severity} /> : "Not part of this workflow"}
                  {ran.length > 0 && gaps > 0 && <span>{gaps} of {mine.length} checks could not run</span>}
                </span>
              </>
            );
            return (
              <li key={q.title} className="border-b border-r border-line">
                {head ? <button type="button" onClick={() => onPick(head.check_id)} className="h-full w-full px-4 py-3.5 text-left transition-colors hover:bg-panel2/60 sm:px-5">{body}</button> : <div className="px-4 py-3.5 opacity-80 sm:px-5">{body}</div>}
              </li>
            );
          })}
        </ul>
      </div>
    </Card>
  );
}

export function Bias({ r, focus }: { r: R; focus: string | null }) {
  const all = useMemo(() => sortFindings(r.findings), [r]);
  const [filter, setFilter] = useState<SeverityKey | "all">("all");
  const [picked, setPicked] = useState<string | null>(focus);
  const desk = useRef<HTMLDivElement>(null);
  const list = all.filter((f) => filter === "all" || f.severity === filter);
  const current = list.find((f) => f.check_id === picked) ?? list[0];
  const pick = (id: string, scroll = false) => {
    setPicked(id);
    if (scroll) {
      setFilter("all");
      requestAnimationFrame(() => (document.getElementById(`finding-${id}`) ?? desk.current)?.scrollIntoView({ block: "nearest" }));
    }
  };
  useEffect(() => { if (focus) pick(focus, true); }, [focus]);
  return (
    <div className="space-y-5">
      <LabHeader id="bias" r={r} />
      <Investigations fs={r.findings} onPick={(id) => pick(id, true)} />
      <div ref={desk} className="overflow-clip rounded-[var(--radius-card)] border border-line bg-panel">
        <div className="scroll-x flex gap-1 overflow-x-auto border-b border-line px-3 py-2.5" role="group" aria-label="Filter findings by severity">
          {(["all", ...SEVERITY_ORDER] as const).map((s) => {
            const on = filter === s;
            const count = s === "all" ? r.findings.length : r.scores.counts[s] ?? 0;
            return (
              <button key={s} type="button" onClick={() => setFilter(s)} aria-pressed={on} disabled={!count}
                className={`inline-flex h-8 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 text-[12.5px] transition-colors disabled:opacity-45 ${on ? "bg-panel2 font-medium text-ink shadow-[inset_0_0_0_1px_var(--line-strong)]" : "text-muted hover:text-ink"}`}>
                {s !== "all" && <SeverityIcon s={s} className="size-3.5" />}{s === "all" ? "All findings" : SEVERITY_META[s].short} <span className="num">{count}</span>
              </button>
            );
          })}
        </div>
        <div className="lg:grid lg:grid-cols-[minmax(280px,360px)_minmax(0,1fr)]">
          <ul className="divide-y divide-line lg:max-h-[780px] lg:overflow-y-auto lg:border-r lg:border-line">
            {list.map((f) => {
              const on = current?.check_id === f.check_id;
              const open = picked === f.check_id;
              return (
                <li key={f.check_id} id={`finding-${f.check_id}`} className="scroll-mt-20">
                  <button type="button" onClick={() => setPicked(open ? null : f.check_id)} aria-expanded={open}
                    className={`flex w-full items-start gap-3 px-4 py-3 text-left transition-colors ${on ? "lg:bg-panel2 lg:shadow-[inset_2px_0_0_var(--accent)]" : "hover:bg-panel2/60"}`}>
                    <SeverityIcon s={f.severity} className="mt-0.5 size-4" />
                    <span className="min-w-0 flex-1"><span className="block text-[13.5px] font-medium leading-snug text-ink">{f.title}</span><span className="mt-0.5 block text-[12.5px] text-muted">{SEVERITY_META[f.severity].short}{f.severity === "none_detected" && f.scope ? ` ${f.scope}` : ""} · {f.category}</span></span>
                    <ChevronDown className={`mt-0.5 size-4 shrink-0 text-subtle transition-transform lg:-rotate-90 ${open ? "rotate-180" : ""}`} strokeWidth={1.75} aria-hidden />
                  </button>
                  {open && <div className="border-t border-line bg-bg2/50 px-4 py-5 lg:hidden"><FindingDetail f={f} /></div>}
                </li>
              );
            })}
          </ul>
          <div className="hidden p-6 lg:block" aria-live="polite">{current && <div key={current.check_id} className="ba-fade" style={{ animationDuration: "0.2s" }}><FindingDetail f={current} /></div>}</div>
        </div>
      </div>
    </div>
  );
}
