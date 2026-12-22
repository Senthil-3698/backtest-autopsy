"use client";

import { useEffect, useRef } from "react";

/** Smooth curve through sums of sines: an abstract texture, deliberately not shaped like a price
 * series (no axes, no values) so it can never be mistaken for data. */
function wave(seed: number, w = 1200, h = 420, amp = 70, base = 0.55): string {
  const pts: string[] = [];
  for (let x = 0; x <= w; x += 20) {
    const t = x / w;
    const y = h * base
      + amp * Math.sin(t * Math.PI * (1.3 + seed * 0.4) + seed)
      + amp * 0.45 * Math.sin(t * Math.PI * (3.1 + seed) + seed * 2.1)
      + amp * 0.2 * Math.sin(t * Math.PI * (7.3 + seed * 1.7));
    pts.push(`${x},${y.toFixed(1)}`);
  }
  return "M" + pts.join(" L");
}

const WAVES = [
  { d: wave(0.3, 1200, 420, 60, 0.62), o: 0.55, w: 1.5, dur: "26s" },
  { d: wave(1.2, 1200, 420, 80, 0.5), o: 0.35, w: 1.2, dur: "34s" },
  { d: wave(2.4, 1200, 420, 45, 0.74), o: 0.25, w: 1, dur: "41s" },
];

const NODES: [number, number][] = [[192, 96], [576, 192], [864, 96], [1056, 288], [384, 288]];

/**
 * Decorative backdrop for dark hero sections: graph-paper grid, slow flowing lines, a few pulsing
 * nodes and a soft light that follows the pointer. Purely visual (aria-hidden); every animation
 * stops under prefers-reduced-motion.
 */
export function FinanceBackdrop({ className = "" }: { className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current?.parentElement;
    const layer = ref.current;
    if (!el || !layer) return;
    let raf = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const r = el.getBoundingClientRect();
        layer.style.setProperty("--mx", `${e.clientX - r.left}px`);
        layer.style.setProperty("--my", `${e.clientY - r.top}px`);
      });
    };
    el.addEventListener("pointermove", move);
    return () => {
      el.removeEventListener("pointermove", move);
      cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div ref={ref} aria-hidden className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}
      style={{ ["--mx" as string]: "70%", ["--my" as string]: "30%" }}>
      {/* depth: two soft glows in the accent family */}
      <div className="absolute inset-0" style={{ background: "radial-gradient(60% 70% at 85% 0%, rgb(77 138 208 / 0.22), transparent 70%), radial-gradient(50% 60% at 0% 100%, rgb(20 160 143 / 0.10), transparent 70%)" }} />
      {/* graph paper, panning slowly, faded towards the edges */}
      <div className="absolute -inset-12 [mask-image:radial-gradient(75%_80%_at_60%_40%,black,transparent)]">
        <svg className="ba-grid-pan h-[calc(100%+48px)] w-[calc(100%+48px)]">
          <defs>
            <pattern id="ba-grid-minor" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M24 0H0V24" fill="none" stroke="rgb(141 178 219 / 0.07)" strokeWidth="1" />
            </pattern>
            <pattern id="ba-grid-major" width="96" height="96" patternUnits="userSpaceOnUse">
              <rect width="96" height="96" fill="url(#ba-grid-minor)" />
              <path d="M96 0H0V96" fill="none" stroke="rgb(141 178 219 / 0.13)" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#ba-grid-major)" />
        </svg>
      </div>
      {/* flowing lines */}
      <svg className="absolute inset-x-0 bottom-0 h-[80%] w-full" viewBox="0 0 1200 420" preserveAspectRatio="none">
        <defs>
          <linearGradient id="ba-wave" x1="0" x2="1">
            <stop offset="0" stopColor="#8db2db" stopOpacity="0" />
            <stop offset="0.35" stopColor="#8db2db" stopOpacity="1" />
            <stop offset="1" stopColor="#14a08f" stopOpacity="0.6" />
          </linearGradient>
        </defs>
        {WAVES.map((w) => (
          <path key={w.d.slice(0, 24)} d={w.d} fill="none" stroke="url(#ba-wave)" strokeOpacity={w.o} strokeWidth={w.w}
            vectorEffect="non-scaling-stroke" className="ba-drift" style={{ animationDuration: w.dur }} />
        ))}
      </svg>
      {/* pulsing nodes on grid intersections */}
      <svg className="absolute inset-0 h-full w-full">
        {NODES.map(([x, y], i) => (
          <circle key={`${x}-${y}`} cx={x} cy={y} r="2.5" fill="#8db2db" className="ba-pulse" style={{ animationDelay: `${i * 0.6}s`, transformOrigin: `${x}px ${y}px` }} />
        ))}
      </svg>
      {/* light that follows the pointer */}
      <div className="absolute inset-0 transition-[background] duration-300" style={{ background: "radial-gradient(420px circle at var(--mx) var(--my), rgb(141 178 219 / 0.12), transparent 60%)" }} />
    </div>
  );
}
