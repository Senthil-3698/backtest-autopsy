"use client";

import { MotionConfig, motion } from "motion/react";
import type { ReactNode } from "react";
import { EASE } from "@/lib/landing";

/** Honours the visitor's reduced-motion setting for every motion component below it. */
export function MotionRoot({ children }: { children: ReactNode }) {
  return <MotionConfig reducedMotion="user" transition={{ ease: EASE }}>{children}</MotionConfig>;
}

/** Section heading that rises in once when it first scrolls into view. */
export function SectionHead({ eyebrow, title, children, id }: { eyebrow: string; title: string; children?: ReactNode; id?: string }) {
  return (
    <motion.div initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, amount: "some" }} transition={{ duration: 0.6, ease: EASE }} className="max-w-2xl">
      <p className="text-[12.5px] font-medium uppercase tracking-[0.14em] text-accent">{eyebrow}</p>
      <h2 id={id} className="mt-3 text-[30px] font-medium leading-[1.1] tracking-[-0.03em] text-ink sm:text-[40px]">{title}</h2>
      {children && <div className="mt-4 text-[15px] leading-relaxed text-muted">{children}</div>}
    </motion.div>
  );
}
