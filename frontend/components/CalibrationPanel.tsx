"use client";

import { CircleCheck, CircleX } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type CalibrationRegistry } from "@/lib/api";
import { BASIS_LABEL } from "@/lib/format";
import { ErrorBox, LoadingBlock, Table } from "./ui";

const fmt = (v: unknown): string =>
  typeof v === "number" ? (Number.isInteger(v) ? String(v) : v.toFixed(4).replace(/0+$/, "").replace(/\.$/, "")) : Array.isArray(v) ? v.map(fmt).join(", ") : String(v ?? "—");

const kv = (o: Record<string, unknown>) =>
  Object.entries(o).map(([k, v]) => `${k.replaceAll("_", " ")} ${fmt(v)}`).join(" · ");

/** Threshold provenance, loaded from the engine so the page and the reports never disagree. */
export function CalibrationPanel() {
  const [reg, setReg] = useState<CalibrationRegistry | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.calibration().then(setReg, (e: Error) => setErr(e.message));
  }, []);

  const short = (id: string) => {
    const c = reg?.references.find((r) => r.id === id)?.citation ?? id;
    return c.slice(0, c.indexOf(")") + 1) || c;
  };

  if (err) return <ErrorBox>The calibration registry could not be loaded because the analysis API could not be reached ({err}).</ErrorBox>;
  if (!reg) return <LoadingBlock label="Loading thresholds" rows={4} />;
  const cell = (t: string) => <span className="inline-block min-w-[16rem] whitespace-normal text-muted">{t}</span>;
  return (
    <>
      <p className="max-w-[72ch] text-[15px] leading-[1.7] text-muted">
        Every check states the basis of its cut-offs. <b className="font-medium text-ink">Published</b> means the cut-off is the decision rule of a cited paper.{" "}
        <b className="font-medium text-ink">Informed</b> means a judgement placed using figures reported in cited studies. Where only part of a rule has support, the rule says which part is judgement.{" "}
        <b className="font-medium text-ink">Judgement</b> means a documented choice with no direct published anchor. {reg.limitations}
      </p>
      <p className="text-[13px] text-muted">Calibration {reg.version}: {reg.counts.published} published, {reg.counts.informed} informed by published evidence, {reg.counts.judgement} documented judgement.</p>
      <Table label="Thresholds" head={["Check", "Basis", "Rule", "Sources"]}
        rows={reg.thresholds.map((t) => [t.check_id.replaceAll("_", " "), BASIS_LABEL[t.basis], cell(t.rule + (t.rationale ? ` ${t.rationale}` : "")), cell(t.references.map(short).join("; ") || "—")])} />
      <h3 className="pt-6 text-[16px] font-semibold text-ink">Published examples run through the engine</h3>
      <p className="max-w-[72ch] text-[15px] leading-[1.7] text-muted">Worked examples are recalculated; other rows show how the engine grades a figure reported in the paper. Only published summary statistics are used, never third-party return series.</p>
      <Table label="Published examples" head={["Case", "Source", "Published", "Engine", "Severity", "As expected"]}
        rows={reg.cases.map((c) => [
          cell(c.title), short(c.reference), cell(kv(c.published)), cell(kv(c.engine)), c.severity.replaceAll("_", " "),
          c.reproduced
            ? <span key="r" className="inline-flex items-center gap-1.5 text-ok"><CircleCheck className="size-4" strokeWidth={1.75} aria-hidden />Yes</span>
            : <span key="r" className="inline-flex items-center gap-1.5 text-critical"><CircleX className="size-4" strokeWidth={1.75} aria-hidden />No</span>,
        ])} />
    </>
  );
}
