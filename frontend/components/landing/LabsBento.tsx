"use client";

import { ArrowUpRight, Brain, ChartLine, Fingerprint, Gauge, Import, Layers, Scale, type LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import type { PointerEvent, ReactNode } from "react";
import { EASE, FORMATS, LABS } from "@/lib/landing";

const ICON: Record<string, LucideIcon> = { analytics: ChartLine, risk: Gauge, robustness: Layers, bias: Scale, data: Fingerprint, ml: Brain };
const SPAN: Record<string, string> = { wide: "lg:col-span-2", tall: "lg:row-span-2", base: "" };

function spot(e: PointerEvent<HTMLElement>) {
  const r = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
  e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
}

function Tile({ children, className = "", i }: { children: ReactNode; className?: string; i: number }) {
  return (
    <motion.article onPointerMove={spot} initial={{ opacity: 0, y: 16 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, amount: 0.2 }}
      transition={{ duration: 0.55, ease: EASE, delay: (i % 3) * 0.06 }}
      className={`ba-spot group flex flex-col rounded-2xl border border-line bg-panel p-5 transition-colors hover:border-line-strong sm:p-6 ${className}`}>
      {children}
    </motion.article>
  );
}

export function LabsBento() {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {LABS.map((lab, i) => {
        const Icon = ICON[lab.id];
        return (
          <Tile key={lab.id} i={i} className={`${SPAN[lab.span]} ${lab.span === "wide" ? "sm:col-span-2" : ""}`}>
            <div className="flex items-start justify-between gap-3">
              <span className="flex size-9 items-center justify-center rounded-xl border border-line bg-panel2 text-accent"><Icon className="size-4.5" strokeWidth={1.6} aria-hidden /></span>
              {lab.href && (
                <Link href={lab.href} className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[12.5px] text-muted transition-colors hover:bg-panel2 hover:text-ink">
                  Open<span className="sr-only"> {lab.title}</span> <ArrowUpRight className="size-3.5" strokeWidth={2} aria-hidden />
                </Link>
              )}
            </div>
            <h3 className="mt-5 text-[16px] font-medium tracking-[-0.01em] text-ink">{lab.title}</h3>
            <p className="mt-2 max-w-md text-[13.5px] leading-relaxed text-muted">{lab.body}</p>
            <ul className={`mt-5 flex flex-wrap gap-1.5 ${lab.span === "tall" ? "lg:mt-auto lg:flex-col lg:items-start lg:pt-8" : ""}`} aria-label={`${lab.title} checks`}>
              {lab.checks.map((c) => <li key={c} className="rounded-full border border-line bg-bg/60 px-2.5 py-1 text-[12px] text-muted">{c}</li>)}
            </ul>
          </Tile>
        );
      })}
      <Tile i={LABS.length}>
        <span className="flex size-9 items-center justify-center rounded-xl border border-line bg-panel2 text-accent"><Import className="size-4.5" strokeWidth={1.6} aria-hidden /></span>
        <h3 className="mt-5 text-[16px] font-medium tracking-[-0.01em] text-ink">Platform imports</h3>
        <p className="mt-2 text-[13.5px] leading-relaxed text-muted">Upload the export your platform already produces. It is recognised and converted, and every excluded row is counted in the report.</p>
        <ul className="mt-5 flex flex-wrap gap-1.5" aria-label="Recognised formats">
          {Object.entries(FORMATS).map(([k, f]) => <li key={k} className="rounded-full border border-line bg-bg/60 px-2.5 py-1 text-[12px] text-muted">{f.label.split(":")[0]}</li>)}
        </ul>
      </Tile>
    </div>
  );
}
