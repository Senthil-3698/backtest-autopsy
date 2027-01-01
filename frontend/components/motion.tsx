"use client";

import { useEffect, useState } from "react";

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

export function ScoreRing({ score, outcome, size = 132, stroke = 9, label = "Composite score", compact = false, muted = false }: { score: number | null; outcome?: string; size?: number; stroke?: number; label?: string; compact?: boolean; /** Evidence is insufficient: the number must not read as a grade. */ muted?: boolean }) {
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
  const tone = score == null || muted ? "var(--na)" : (outcome && OUTCOME_TONE[outcome]) || "var(--accent)";
  return (
    <div className="relative inline-flex shrink-0 items-center justify-center" style={{ width: size, height: size }} role="img" aria-label={score == null ? `${label}: not available` : `${label}: ${score} out of 100`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--line)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={tone} strokeWidth={stroke} strokeLinecap="butt"
          strokeDasharray={c} strokeDashoffset={c * (1 - k)} style={{ transition: "stroke-dashoffset 1.1s cubic-bezier(0.2, 0.7, 0.2, 1)" }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center" aria-hidden>
        {score == null ? <span className="text-[22px] text-subtle">—</span> : <span className={`num font-semibold leading-none tracking-[-0.03em] ${muted ? "text-subtle" : "text-ink"} ${compact ? "text-[20px]" : "text-[32px]"}`}>{Math.round(score)}</span>}
        {!compact && <span className="mt-1 text-[11px] text-muted">of 100</span>}
      </div>
    </div>
  );
}
