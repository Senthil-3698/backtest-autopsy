import type { BasisKind, SeverityKey } from "./api";

/** A non-zero value that would print as zero keeps two significant digits, so a small result never reads as none. */
export const pct = (x: unknown, d = 2): string => {
  if (typeof x !== "number" || !Number.isFinite(x)) return "—";
  const v = x * 100;
  const s = v.toFixed(d);
  if (Number(s) !== 0) return `${s}%`;
  return `${v === 0 ? (0).toFixed(d) : v.toFixed(Math.min(d + 6, 1 - Math.floor(Math.log10(Math.abs(v)))))}%`;
};
export const num = (x: unknown, d = 2): string =>
  typeof x === "number" && Number.isFinite(x) ? x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—";
export const int = (x: unknown): string => (typeof x === "number" && Number.isFinite(x) ? Math.round(x).toLocaleString("en-US") : "—");
export const money = (x: unknown): string =>
  typeof x === "number" && Number.isFinite(x) ? x.toLocaleString("en-US", { maximumFractionDigits: Math.abs(x) < 100 ? 2 : 0 }) : "—";
export const date = (s: string | null | undefined): string => (s ? new Date(s).toISOString().slice(0, 10) : "—");
export const dateTime = (s: string | null | undefined): string => (s ? new Date(s).toLocaleString() : "—");

export const SEVERITY_ORDER: SeverityKey[] = ["critical", "high", "moderate", "low", "none_detected", "unable_to_assess"];

export const SEVERITY_META: Record<SeverityKey, { label: string; short: string; cls: string; dot: string }> = {
  critical: { label: "Critical concern", short: "Critical", cls: "text-critical bg-critical/10", dot: "bg-critical" },
  high: { label: "High concern", short: "High", cls: "text-high bg-high/10", dot: "bg-high" },
  moderate: { label: "Moderate concern", short: "Moderate", cls: "text-moderate bg-moderate/10", dot: "bg-moderate" },
  low: { label: "Low concern", short: "Low", cls: "text-low bg-low/10", dot: "bg-low" },
  none_detected: { label: "No issue detected within tested scope", short: "No issue detected", cls: "text-ok bg-ok/10", dot: "bg-ok" },
  unable_to_assess: { label: "Unable to assess", short: "Unable to assess", cls: "text-na bg-na/10", dot: "bg-na" },
};

export const OUTCOME_CLS: Record<string, string> = {
  "Strong Evidence": "text-ok bg-ok/10",
  "Conditional Evidence": "text-low bg-low/10",
  "Weak Evidence": "text-moderate bg-moderate/10",
  "High Integrity Concerns": "text-critical bg-critical/10",
  "Insufficient Evidence": "text-na bg-na/10",
};

export const WORKFLOW_LABEL: Record<string, string> = {
  trade_audit: "Trade history audit",
  strategy_audit: "OHLCV strategy audit",
  returns_audit: "Return series audit",
  ml_signal_audit: "ML signal audit",
};

export const BASIS_LABEL: Record<BasisKind, string> = {
  published: "Published",
  informed: "Informed by published evidence",
  judgement: "Documented judgement",
};
