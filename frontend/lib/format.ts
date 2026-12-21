import type { SeverityKey } from "./api";

export const pct = (x: unknown, d = 2): string => (typeof x === "number" && Number.isFinite(x) ? `${(x * 100).toFixed(d)}%` : "—");
export const num = (x: unknown, d = 2): string =>
  typeof x === "number" && Number.isFinite(x) ? x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—";
export const int = (x: unknown): string => (typeof x === "number" && Number.isFinite(x) ? Math.round(x).toLocaleString("en-US") : "—");
export const money = (x: unknown): string =>
  typeof x === "number" && Number.isFinite(x) ? x.toLocaleString("en-US", { maximumFractionDigits: 0 }) : "—";
export const date = (s: string | null | undefined): string => (s ? new Date(s).toISOString().slice(0, 10) : "—");
export const dateTime = (s: string | null | undefined): string => (s ? new Date(s).toLocaleString() : "—");

export const SEVERITY_ORDER: SeverityKey[] = ["critical", "high", "moderate", "low", "none_detected", "unable_to_assess"];

export const SEVERITY_META: Record<SeverityKey, { label: string; short: string; cls: string; dot: string }> = {
  critical: { label: "Critical concern", short: "Critical", cls: "text-critical border-critical/40 bg-critical/10", dot: "bg-critical" },
  high: { label: "High concern", short: "High", cls: "text-high border-high/40 bg-high/10", dot: "bg-high" },
  moderate: { label: "Moderate concern", short: "Moderate", cls: "text-moderate border-moderate/40 bg-moderate/10", dot: "bg-moderate" },
  low: { label: "Low concern", short: "Low", cls: "text-low border-low/40 bg-low/10", dot: "bg-low" },
  none_detected: { label: "No issue detected within tested scope", short: "No issue detected", cls: "text-ok border-ok/40 bg-ok/10", dot: "bg-ok" },
  unable_to_assess: { label: "Unable to assess", short: "Unable to assess", cls: "text-na border-na/40 bg-na/10", dot: "bg-na" },
};

export const OUTCOME_CLS: Record<string, string> = {
  "Strong Evidence": "text-ok border-ok/50 bg-ok/10",
  "Conditional Evidence": "text-low border-low/50 bg-low/10",
  "Weak Evidence": "text-moderate border-moderate/50 bg-moderate/10",
  "High Integrity Concerns": "text-critical border-critical/50 bg-critical/10",
  "Insufficient Evidence": "text-na border-na/50 bg-na/10",
};

export const WORKFLOW_LABEL: Record<string, string> = {
  trade_audit: "Trade history audit",
  strategy_audit: "OHLCV strategy audit",
  returns_audit: "Return series audit",
  ml_signal_audit: "ML signal audit",
};
