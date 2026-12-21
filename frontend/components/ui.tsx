import Link from "next/link";
import type { ReactNode } from "react";
import type { SeverityKey } from "@/lib/api";
import { OUTCOME_CLS, SEVERITY_META } from "@/lib/format";

export function Card({ title, subtitle, actions, children, className = "" }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-md border border-line bg-panel ${className}`}>
      {(title || actions) && (
        <header className="flex items-start justify-between gap-4 border-b border-line px-4 py-2.5">
          <div>
            {title && <h2 className="text-[13px] font-semibold tracking-wide text-ink">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "neg" | "pos" | "muted" }) {
  const c = tone === "neg" ? "text-critical" : tone === "pos" ? "text-ok" : tone === "muted" ? "text-muted" : "text-ink";
  return (
    <div className="min-w-0">
      <div className="truncate text-[11px] uppercase tracking-wider text-muted">{label}</div>
      <div className={`num mt-0.5 text-lg font-semibold ${c}`}>{value}</div>
      {hint && <div className="mt-0.5 text-[11px] text-muted">{hint}</div>}
    </div>
  );
}

export function KV({ rows, cols = 2 }: { rows: [string, ReactNode][]; cols?: 1 | 2 | 3 }) {
  const grid = cols === 1 ? "grid-cols-1" : cols === 2 ? "sm:grid-cols-2" : "sm:grid-cols-2 lg:grid-cols-3";
  return (
    <dl className={`grid gap-x-6 ${grid}`}>
      {rows.map(([k, v]) => (
        <div key={k} className="flex items-baseline justify-between gap-3 border-b border-line/70 py-1.5 text-[13px]">
          <dt className="text-muted">{k}</dt>
          <dd className="num text-right text-ink">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function SeverityBadge({ s, short = true }: { s: SeverityKey; short?: boolean }) {
  const m = SEVERITY_META[s];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded border px-1.5 py-0.5 text-[11px] font-medium ${m.cls}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${m.dot}`} aria-hidden />
      {short ? m.short : m.label}
    </span>
  );
}

export function OutcomeBadge({ label, large = false }: { label: string | null; large?: boolean }) {
  if (!label) return <span className="text-xs text-muted">—</span>;
  return <span className={`inline-block rounded border font-semibold ${large ? "px-3 py-1 text-base" : "px-2 py-0.5 text-[11px]"} ${OUTCOME_CLS[label] ?? "border-line text-muted"}`}>{label}</span>;
}

export function Button({ children, onClick, href, variant = "primary", disabled, type = "button", className = "" }: { children: ReactNode; onClick?: () => void; href?: string; variant?: "primary" | "ghost" | "danger"; disabled?: boolean; type?: "button" | "submit"; className?: string }) {
  const cls = {
    primary: "bg-accent text-accent-ink hover:brightness-110",
    ghost: "border border-line text-ink hover:bg-panel2",
    danger: "border border-critical/50 text-critical hover:bg-critical/10",
  }[variant];
  const base = `inline-flex items-center justify-center gap-2 rounded px-3.5 py-2 text-[13px] font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${cls} ${className}`;
  if (href) return <Link href={href} className={base}>{children}</Link>;
  return (
    <button type={type} onClick={onClick} disabled={disabled} className={base}>
      {children}
    </button>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-line px-6 py-12 text-center">
      <div className="text-sm font-semibold text-ink">{title}</div>
      <div className="mt-1 max-w-md text-[13px] text-muted">{body}</div>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorBox({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded border border-critical/50 bg-critical/10 px-3 py-2 text-[13px] text-critical">
      {children}
    </div>
  );
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="text-xs leading-relaxed text-muted">{children}</p>;
}

export function SyntheticBanner() {
  return (
    <div className="rounded border border-high/40 bg-high/10 px-3 py-1.5 text-xs text-high">
      SYNTHETIC DATA. This audit uses a generated demonstration dataset. It is not real market data or real investment performance.
    </div>
  );
}

export function Progress({ value, label }: { value: number; label?: string }) {
  return (
    <div>
      <div className="h-1.5 overflow-hidden rounded bg-panel2" role="progressbar" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full bg-accent transition-all" style={{ width: `${Math.max(3, value * 100)}%` }} />
      </div>
      {label && <div className="mt-1 text-xs text-muted">{label}</div>}
    </div>
  );
}

export function Table({ head, rows, align }: { head: ReactNode[]; rows: ReactNode[][]; align?: ("l" | "r")[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-[12.5px]">
        <thead>
          <tr className="border-b border-line text-left text-[11px] uppercase tracking-wider text-muted">
            {head.map((h, i) => (
              <th key={i} className={`px-2 py-1.5 font-medium ${align?.[i] === "r" ? "text-right" : ""}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line/60 hover:bg-panel2/60">
              {r.map((c, j) => (
                <td key={j} className={`px-2 py-1.5 ${align?.[j] === "r" ? "num text-right" : ""}`}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
