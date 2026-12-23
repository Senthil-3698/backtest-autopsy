"use client";

import { ClipboardCheck, FileText, FlaskConical, Sigma, Upload, type LucideIcon } from "lucide-react";
import { motion, useMotionValueEvent, useReducedMotion, useScroll, useSpring } from "motion/react";
import { useRef, useState } from "react";
import { PIPELINE } from "@/lib/landing";

const ICONS: LucideIcon[] = [Upload, ClipboardCheck, Sigma, FlaskConical, FileText];

/** The five stages of an audit. A rail fills as the section scrolls past and lights each stage. */
export function Pipeline() {
  const ref = useRef<HTMLOListElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start 75%", "end 55%"] });
  const smooth = useSpring(scrollYProgress, { stiffness: 140, damping: 28, restDelta: 0.001 });
  const fill = useReducedMotion() ? scrollYProgress : smooth;
  const [active, setActive] = useState(0);
  useMotionValueEvent(scrollYProgress, "change", (v) => setActive(Math.min(PIPELINE.length - 1, Math.floor(v * PIPELINE.length))));

  return (
    <ol ref={ref} className="relative grid gap-3">
      <div className="absolute bottom-6 left-[27px] top-6 w-px bg-line" aria-hidden>
        <motion.div className="absolute inset-0 origin-top bg-accent" style={{ scaleY: fill }} />
      </div>
      {PIPELINE.map((p, i) => {
        const Icon = ICONS[i];
        const on = i <= active;
        return (
          <li key={p.title} className={`relative flex gap-5 rounded-2xl border p-4 transition-colors duration-500 sm:p-5 ${i === active ? "border-line-strong bg-panel" : "border-transparent"}`}>
            <span className={`relative z-10 flex size-[22px] shrink-0 translate-x-[6px] translate-y-1 items-center justify-center rounded-full border transition-colors duration-500 ${on ? "border-accent bg-accent text-accent-ink" : "border-line-strong bg-bg text-subtle"}`} aria-hidden>
              <span className="num text-[10.5px] font-semibold">{i + 1}</span>
            </span>
            <div className="min-w-0">
              <h3 className="flex items-center gap-2 text-[15.5px] font-medium tracking-[-0.01em] text-ink">
                <Icon className={`size-4 transition-colors duration-500 ${on ? "text-accent" : "text-subtle"}`} strokeWidth={1.75} aria-hidden />{p.title}
              </h3>
              <p className="mt-1.5 max-w-xl text-[13.5px] leading-relaxed text-muted">{p.body}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
