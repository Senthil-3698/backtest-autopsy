"use client";

import { Plus } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { EASE, FAQ } from "@/lib/landing";

export function Faq() {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <ul className="divide-y divide-line border-y border-line">
      {FAQ.map((f, i) => {
        const on = open === i;
        return (
          <li key={f.q}>
            <h3>
              <button type="button" id={`faq-q-${i}`} aria-expanded={on} aria-controls={`faq-a-${i}`} onClick={() => setOpen(on ? null : i)}
                className="flex w-full items-center justify-between gap-4 py-4 text-left text-[15px] font-medium text-ink transition-colors hover:text-accent">
                {f.q}
                <Plus className={`size-4 shrink-0 text-muted transition-transform duration-300 ${on ? "rotate-45" : ""}`} strokeWidth={1.75} aria-hidden />
              </button>
            </h3>
            <AnimatePresence initial={false}>
              {on && (
                <motion.div id={`faq-a-${i}`} role="region" aria-labelledby={`faq-q-${i}`} key="a"
                  initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.3, ease: EASE }}
                  className="overflow-hidden">
                  <p className="max-w-2xl pb-5 text-[14px] leading-relaxed text-muted">{f.a}</p>
                </motion.div>
              )}
            </AnimatePresence>
          </li>
        );
      })}
    </ul>
  );
}
