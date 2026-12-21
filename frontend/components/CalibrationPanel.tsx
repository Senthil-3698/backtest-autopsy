"use client";

import { BookOpen, CircleCheck, CircleX } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type CalibrationRegistry } from "@/lib/api";
import { BASIS_LABEL } from "@/lib/format";
import { Card, ErrorBox, Table } from "./ui";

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

  return (
    <div id="calibration" className="grid scroll-mt-24 gap-5 lg:col-span-2 lg:gap-6">
      <Card title="How severity thresholds are set" icon={BookOpen}
        subtitle={reg ? `Calibration ${reg.version}: ${reg.counts.published} published, ${reg.counts.informed} informed by published evidence, ${reg.counts.judgement} documented judgement.` : undefined}>
        {err && <ErrorBox>The calibration registry could not be loaded because the analysis API could not be reached ({err}).</ErrorBox>}
        {!reg && !err && <p className="text-[13.5px] text-muted">Loading…</p>}
        {reg && (
          <div className="space-y-5">
            <p className="text-[13.5px] leading-relaxed text-muted">
              Every check states the basis of its cut-offs. <b className="font-medium text-ink">Published</b> means the cut-off is the decision rule of a cited paper.{" "}
              <b className="font-medium text-ink">Informed</b> means a judgement placed using outcomes reported in cited studies of real backtests.{" "}
              <b className="font-medium text-ink">Judgement</b> means a documented choice with no direct published anchor. {reg.limitations}
            </p>
            <Table head={["Check", "Basis", "Rule", "Sources"]}
              rows={reg.thresholds.map((t) => [
                t.check_id.replaceAll("_", " "),
                BASIS_LABEL[t.basis],
                t.rule + (t.rationale ? ` ${t.rationale}` : ""),
                t.references.map(short).join("; ") || "—",
              ])} />
          </div>
        )}
      </Card>
      {reg && (
        <Card title="Published examples reproduced by the engine" subtitle="Rebuilt from summary statistics reported in each paper. No third-party return series are used.">
          <Table head={["Case", "Source", "Published", "Engine", "Severity", "Reproduced"]}
            rows={reg.cases.map((c) => [
              c.title,
              short(c.reference),
              kv(c.published),
              kv(c.engine),
              c.severity.replaceAll("_", " "),
              c.reproduced ? (
                <span className="inline-flex items-center gap-1.5 text-ok"><CircleCheck className="size-4" strokeWidth={1.75} aria-hidden />Yes</span>
              ) : (
                <span className="inline-flex items-center gap-1.5 text-critical"><CircleX className="size-4" strokeWidth={1.75} aria-hidden />No</span>
              ),
            ])} />
        </Card>
      )}
    </div>
  );
}
