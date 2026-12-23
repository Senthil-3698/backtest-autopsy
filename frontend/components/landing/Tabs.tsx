"use client";

import { motion } from "motion/react";
import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { EASE } from "@/lib/landing";

/** Accessible tab list (arrow keys, Home, End) with a sliding pill behind the selected tab. */
export function PillTabs<T extends string>({ id, label, items, value, onChange, size = "md" }: {
  id: string; label: string; items: { value: T; label: ReactNode }[]; value: T; onChange: (v: T) => void; size?: "sm" | "md";
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const move = (e: KeyboardEvent, i: number) => {
    const n = items.length;
    const j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (j < 0) return;
    e.preventDefault();
    onChange(items[j].value);
    refs.current[j]?.focus();
  };
  const pad = size === "sm" ? "h-8 px-3 text-[12.5px]" : "h-9 px-3.5 text-[13.5px]";
  return (
    <div role="tablist" aria-label={label} className="flex max-w-full gap-0.5 overflow-x-auto rounded-full border border-line bg-panel2/70 p-1 [scrollbar-width:none]">
      {items.map((it, i) => {
        const on = it.value === value;
        return (
          <button key={it.value} ref={(el) => { refs.current[i] = el; }} type="button" role="tab" id={`${id}-tab-${it.value}`} aria-selected={on} aria-controls={`${id}-panel`}
            tabIndex={on ? 0 : -1} onClick={() => onChange(it.value)} onKeyDown={(e) => move(e, i)}
            className={`relative inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full font-medium transition-colors ${pad} ${on ? "text-bg" : "text-muted hover:text-ink"}`}>
            {on && <motion.span layoutId={`${id}-pill`} className="absolute inset-0 rounded-full bg-ink" transition={{ duration: 0.35, ease: EASE }} aria-hidden />}
            <span className="relative inline-flex items-center gap-1.5">{it.label}</span>
          </button>
        );
      })}
    </div>
  );
}
