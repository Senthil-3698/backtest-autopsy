"use client";

import { LayoutGrid } from "lucide-react";
import { motion } from "motion/react";
import { useRef, useState, type KeyboardEvent } from "react";
import type { AuditResult } from "@/lib/api";
import { LabGlyph, type LabId } from "../glyphs";
import { DeclaredSyntheticBanner, SyntheticBanner } from "../ui";
import { Analytics } from "./Analytics";
import { Bias } from "./Bias";
import { DataTab } from "./DataTab";
import { Risk } from "./Risk";
import { Robustness } from "./Robustness";
import { LabHeader } from "./shared";
import { SignalLab } from "./SignalLab";
import { Summary } from "./Summary";

export const TABS = [
  { id: "summary", label: "Summary" },
  { id: "ml", label: "Signal Laboratory" },
  { id: "analytics", label: "Strategy Analytics" },
  { id: "risk", label: "Risk Laboratory" },
  { id: "robustness", label: "Robustness Laboratory" },
  { id: "bias", label: "Bias Diagnostics" },
  { id: "data", label: "Data & Reproducibility" },
] as const;
export type TabId = (typeof TABS)[number]["id"];

/** ML-signal audits have no equity curve, so they show the signal tab instead of the performance tabs. */
export function tabsFor(r: AuditResult) {
  const ml = r.meta.workflow === "ml_signal_audit";
  return TABS.filter((t) => (ml ? !["analytics", "risk", "robustness"].includes(t.id) : t.id !== "ml"));
}

export function AuditView({ r, tab: requested, onTab }: { r: AuditResult; tab: TabId; onTab: (t: TabId) => void }) {
  const tabs = tabsFor(r);
  const tab: TabId = tabs.some((t) => t.id === requested) ? requested : "summary";
  const [focus, setFocus] = useState<string | null>(null);
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const openFinding = (id: string) => { setFocus(id); onTab("bias"); };
  const go = (t: TabId) => { setFocus(null); onTab(t); };
  const key = (e: KeyboardEvent, i: number) => {
    const n = tabs.length;
    const j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (j < 0) return;
    e.preventDefault();
    go(tabs[j].id);
    refs.current[j]?.focus();
  };
  return (
    <div className="space-y-5">
      {r.meta.synthetic ? <SyntheticBanner /> : r.meta.config.declared_synthetic === true && <DeclaredSyntheticBanner />}
      <div className="scroll-x -mx-4 flex gap-1 overflow-x-auto border-b border-line px-4 sm:mx-0 sm:px-0" role="tablist" aria-label="Audit sections">
        {tabs.map((t, i) => {
          const on = tab === t.id;
          return (
            <button key={t.id} ref={(el) => { refs.current[i] = el; }} id={`tab-${t.id}`} role="tab" aria-selected={on} aria-controls="audit-panel" tabIndex={on ? 0 : -1} type="button" onClick={() => go(t.id)} onKeyDown={(e) => key(e, i)}
              className={`relative inline-flex h-11 shrink-0 items-center gap-2 whitespace-nowrap px-3 text-[13.5px] transition-colors ${on ? "font-medium text-ink" : "text-muted hover:text-ink"}`}>
              {t.id === "summary" ? <LayoutGrid className="size-4" strokeWidth={1.75} aria-hidden /> : <LabGlyph id={t.id as LabId} />}
              {t.label}
              {on && <motion.span layoutId="audit-tab" className="absolute inset-x-0 -bottom-px h-0.5 bg-accent" transition={{ duration: 0.25, ease: [0.2, 0.7, 0.2, 1] }} aria-hidden />}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" id="audit-panel" aria-labelledby={`tab-${tab}`} key={tab} className="ba-page">
        {tab === "summary" && <Summary r={r} onOpen={openFinding} />}
        {tab === "ml" && <SignalLab r={r} onOpen={openFinding} />}
        {tab === "analytics" && <Analytics r={r} onOpen={openFinding} />}
        {tab === "risk" && <Risk r={r} onOpen={openFinding} />}
        {tab === "robustness" && <Robustness r={r} onOpen={openFinding} />}
        {tab === "bias" && <Bias r={r} focus={focus} />}
        {tab === "data" && <div className="space-y-5"><LabHeader id="data" r={r} /><DataTab r={r} /></div>}
      </div>
      <p className="border-t border-line pt-4 text-[12.5px] leading-relaxed text-subtle">{r.meta.disclaimer}</p>
    </div>
  );
}
