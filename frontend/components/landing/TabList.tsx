"use client";

import { useRef, type KeyboardEvent, type ReactNode } from "react";

/** Accessible tab list (arrow keys, Home, End) for one `${id}-panel`. */
export function TabList<T extends string>({ id, label, items, value, onChange }: { id: string; label: string; items: { value: T; label: ReactNode }[]; value: T; onChange: (v: T) => void }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const move = (e: KeyboardEvent, i: number) => {
    const n = items.length;
    const j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (j < 0) return;
    e.preventDefault();
    onChange(items[j].value);
    refs.current[j]?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className="inline-flex max-w-full gap-0.5 overflow-x-auto rounded-md border border-line bg-bg2 p-0.5 [scrollbar-width:none]">
      {items.map((it, i) => {
        const on = it.value === value;
        return (
          <button key={it.value} ref={(el) => { refs.current[i] = el; }} type="button" role="tab" id={`${id}-tab-${it.value}`} aria-selected={on} aria-controls={`${id}-panel`}
            tabIndex={on ? 0 : -1} onClick={() => onChange(it.value)} onKeyDown={(e) => move(e, i)}
            className={`inline-flex h-8 shrink-0 items-center gap-1.5 whitespace-nowrap rounded px-3 text-[13px] transition-colors ${on ? "bg-panel2 font-medium text-ink shadow-[inset_0_0_0_1px_var(--line-strong)]" : "text-muted hover:text-ink"}`}>{it.label}</button>
        );
      })}
    </div>
  );
}
