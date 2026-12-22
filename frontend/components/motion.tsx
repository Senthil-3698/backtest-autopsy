"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

/** True when the visitor's system asks for reduced motion. */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const on = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return reduced;
}

/** Animates from 0 to `value` once (ease-out). Renders the final value immediately for reduced
 * motion and on the server, so the true number is always what screen readers and crawlers get. */
export function CountUp({ value, format = (v) => String(Math.round(v)), duration = 900, className }: {
  value: number; format?: (v: number) => string; duration?: number; className?: string;
}) {
  const reduced = useReducedMotion();
  const [shown, setShown] = useState(value);
  const first = useRef(true);
  useEffect(() => {
    if (reduced || !Number.isFinite(value)) {
      setShown(value);
      return;
    }
    const from = first.current ? 0 : shown;
    first.current = false;
    let raf = 0;
    const t0 = performance.now();
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / duration);
      const e = 1 - Math.pow(1 - k, 3);
      setShown(from + (value - from) * e);
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, reduced, duration]);
  return (
    <span className={className}>
      <span aria-hidden>{format(shown)}</span>
      <span className="sr-only">{format(value)}</span>
    </span>
  );
}

/** Fades children up when they first scroll into view. */
export function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) {
        setShown(true);
        io.disconnect();
      }
    }, { rootMargin: "0px 0px -8% 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <div ref={ref} data-reveal data-shown={shown} className={className} style={{ transitionDelay: `${delay}ms` }}>
      {children}
    </div>
  );
}

/** Integrity score ring: the arc grows to the composite score (0-100). */
// The ring follows the outcome label, not the raw score: a 75 can still carry "High Integrity
// Concerns" when a single high finding caps the verdict, and the colour must not contradict it.
const OUTCOME_TONE: Record<string, string> = {
  "Strong Evidence": "var(--ok)",
  "Conditional Evidence": "var(--low)",
  "Weak Evidence": "var(--moderate)",
  "High Integrity Concerns": "var(--critical)",
  "Insufficient Evidence": "var(--na)",
};

export function ScoreRing({ score, outcome, size = 132, stroke = 9, label = "Composite score" }: { score: number | null; outcome?: string; size?: number; stroke?: number; label?: string }) {
  const reduced = useReducedMotion();
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const [k, setK] = useState(0);
  useEffect(() => {
    if (score == null) return;
    if (reduced) {
      setK(score / 100);
      return;
    }
    const id = requestAnimationFrame(() => setK(score / 100));
    return () => cancelAnimationFrame(id);
  }, [score, reduced]);
  const tone = score == null ? "var(--na)" : (outcome && OUTCOME_TONE[outcome]) || "var(--accent)";
  return (
    <div className="relative inline-flex shrink-0 items-center justify-center" style={{ width: size, height: size }} role="img" aria-label={score == null ? `${label}: not available` : `${label}: ${score} out of 100`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--line)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={tone} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - k)} style={{ transition: "stroke-dashoffset 1.1s cubic-bezier(0.2, 0.7, 0.2, 1)" }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center" aria-hidden>
        {score == null ? <span className="text-[22px] text-subtle">—</span> : <CountUp value={score} className="num text-[32px] font-medium leading-none tracking-[-0.03em] text-ink" />}
        <span className="mt-1 text-[11px] text-muted">of 100</span>
      </div>
    </div>
  );
}
