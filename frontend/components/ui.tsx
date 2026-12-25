import Link from "next/link";
import { CircleAlert, CircleCheck, CircleDashed, FlaskConical, Info, type LucideIcon, OctagonAlert, Shield, ShieldAlert, ShieldCheck, ShieldHalf, ShieldQuestionMark, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { SeverityKey } from "@/lib/api";
import { OUTCOME_CLS, SEVERITY_META } from "@/lib/format";

export const SEVERITY_ICON: Record<SeverityKey, LucideIcon> = {
  critical: OctagonAlert,
  high: TriangleAlert,
  moderate: CircleAlert,
  low: Info,
  none_detected: CircleCheck,
  unable_to_assess: CircleDashed,
};

const OUTCOME_ICON: Record<string, LucideIcon> = {
  "Strong Evidence": ShieldCheck,
  "Conditional Evidence": ShieldHalf,
  "Weak Evidence": Shield,
  "High Integrity Concerns": ShieldAlert,
  "Insufficient Evidence": ShieldQuestionMark,
};

export function Card({ title, subtitle, actions, children, className = "", icon: Icon }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; icon?: LucideIcon }) {
  return (
    <section className={`min-w-0 rounded-[var(--radius-card)] border border-line bg-panel shadow-[var(--shadow-card)] ${className}`}>
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 px-5 pt-5 sm:px-6">
          <div className="flex min-w-0 items-start gap-2.5">
            {Icon && <Icon className="mt-0.5 size-4 shrink-0 text-subtle" strokeWidth={1.75} aria-hidden />}
            <div className="min-w-0">
              {title && <h2 className="text-[15px] font-medium tracking-[-0.01em] text-ink">{title}</h2>}
              {subtitle && <p className="mt-1 text-[13px] leading-snug text-muted">{subtitle}</p>}
            </div>
          </div>
          {actions}
        </header>
      )}
      <div className={title || actions ? "px-5 pb-5 pt-4 sm:px-6 sm:pb-6" : "p-5 sm:p-6"}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "neg" | "pos" | "muted" }) {
  const c = tone === "neg" ? "text-critical" : tone === "pos" ? "text-ok" : tone === "muted" ? "text-muted" : "text-ink";
  return (
    <div className="min-w-0">
      <div className="truncate text-[12.5px] text-muted">{label}</div>
      <div className={`num mt-1 text-[22px] font-medium leading-tight tracking-[-0.02em] ${c}`}>{value}</div>
      {hint && <div className="mt-1 text-[12px] text-subtle">{hint}</div>}
    </div>
  );
}

export function KV({ rows, cols = 2 }: { rows: [string, ReactNode][]; cols?: 1 | 2 | 3 }) {
  const grid = cols === 1 ? "grid-cols-1" : cols === 2 ? "sm:grid-cols-2" : "sm:grid-cols-2 xl:grid-cols-3";
  return (
    <dl className={`grid gap-x-8 ${grid}`}>
      {rows.map(([k, v]) => (
        <div key={k} className="flex min-w-0 items-baseline justify-between gap-4 border-b border-line py-2.5 text-[13.5px]">
          <dt className="shrink-0 text-muted">{k}</dt>
          <dd className="num min-w-0 break-words text-right text-ink">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function SeverityBadge({ s, short = true }: { s: SeverityKey; short?: boolean }) {
  const m = SEVERITY_META[s];
  const Icon = SEVERITY_ICON[s];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-[12px] font-medium leading-none ${m.cls}`}>
      <Icon className="size-3.5 shrink-0" strokeWidth={2} aria-hidden />
      {short ? m.short : m.label}
    </span>
  );
}

export function OutcomeBadge({ label, large = false }: { label: string | null; large?: boolean }) {
  if (!label) return <span className="text-[13px] text-subtle">—</span>;
  const Icon = OUTCOME_ICON[label] ?? Shield;
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full font-medium leading-none ${large ? "gap-2 px-3.5 py-2 text-[15px]" : "gap-1.5 px-2.5 py-1 text-[12px]"} ${OUTCOME_CLS[label] ?? "bg-panel2 text-muted"}`}>
      <Icon className={large ? "size-4.5 shrink-0" : "size-3.5 shrink-0"} strokeWidth={2} aria-hidden />
      {label}
    </span>
  );
}

type ButtonVariant = "primary" | "ghost" | "quiet" | "danger";

export function Button({ children, onClick, href, variant = "primary", disabled, type = "button", className = "", icon: Icon, size = "md" }: {
  children: ReactNode; onClick?: () => void; href?: string; variant?: ButtonVariant; disabled?: boolean; type?: "button" | "submit"; className?: string; icon?: LucideIcon; size?: "sm" | "md" | "lg";
}) {
  const cls = {
    primary: "bg-accent text-accent-ink hover:opacity-90",
    ghost: "border border-line-strong bg-panel text-ink hover:bg-panel2",
    quiet: "text-muted hover:bg-panel2 hover:text-ink",
    danger: "border border-critical/40 text-critical hover:bg-critical/8",
  }[variant];
  const sz = { sm: "h-8 px-3 text-[13px]", md: "h-9 px-4 text-[13.5px]", lg: "h-11 px-5 text-[14.5px]" }[size];
  const base = `inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-colors disabled:pointer-events-none disabled:opacity-45 ${sz} ${cls} ${className}`;
  const inner = <>{Icon && <Icon className="size-4 shrink-0" strokeWidth={1.75} aria-hidden />}{children}</>;
  if (href && !disabled) return <Link href={href} className={base}>{inner}</Link>;
  return (
    <button type={type} onClick={onClick} disabled={disabled} className={base}>
      {inner}
    </button>
  );
}

export function EmptyState({ title, body, action, icon: Icon = CircleDashed }: { title: string; body: ReactNode; action?: ReactNode; icon?: LucideIcon }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <span className="flex size-11 items-center justify-center rounded-full bg-panel2 text-muted"><Icon className="size-5" strokeWidth={1.5} aria-hidden /></span>
      <div className="mt-4 text-[15px] font-medium text-ink">{title}</div>
      <div className="mt-1.5 max-w-md text-[13.5px] text-muted">{body}</div>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorBox({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-critical/30 bg-critical/6 px-4 py-3 text-[13.5px] text-critical">
      <CircleAlert className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="text-[13px] leading-relaxed text-muted">{children}</p>;
}

export function SyntheticBanner() {
  return (
    <div className="flex items-start gap-2.5 rounded-xl border border-moderate/30 bg-moderate/6 px-4 py-3 text-[13px] text-ink">
      <FlaskConical className="mt-0.5 size-4 shrink-0 text-moderate" strokeWidth={1.75} aria-hidden />
      <p><span className="font-medium">Synthetic data.</span> <span className="text-muted">This audit uses a generated demonstration dataset. It is not real market data or real investment performance.</span></p>
    </div>
  );
}

export function Progress({ value, label }: { value: number; label?: string }) {
  return (
    <div>
      <div className="h-1 overflow-hidden rounded-full bg-panel2" role="progressbar" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full rounded-full bg-accent transition-all duration-500" style={{ width: `${Math.max(3, value * 100)}%` }} />
      </div>
      {label && <div className="mt-2 text-[13px] text-muted">{label}</div>}
    </div>
  );
}

export function Table({ head, rows, align }: { head: ReactNode[]; rows: ReactNode[][]; align?: ("l" | "r")[] }) {
  return (
    <div className="scroll-x -mx-5 overflow-x-auto px-5 focus-visible:outline-2 focus-visible:outline-accent sm:-mx-6 sm:px-6" tabIndex={0} role="region" aria-label="Table (scrolls sideways on small screens)">
      <table className="w-full border-collapse text-[13px]">
        <thead>
          <tr className="border-b border-line text-left text-[12px] text-muted">
            {head.map((h, i) => (
              <th key={i} scope="col" className={`whitespace-nowrap py-2.5 pr-4 font-medium last:pr-0 ${align?.[i] === "r" ? "text-right" : ""}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line last:border-0 hover:bg-panel2/50">
              {r.map((c, j) => (
                <td key={j} className={`py-2.5 pr-4 align-middle last:pr-0 ${align?.[j] === "r" ? "num whitespace-nowrap text-right" : typeof c === "string" && c.length > 48 ? "min-w-[16rem]" : "whitespace-nowrap"}`}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Small section heading used between groups of cards. */
/** Marks a run of a built-in synthetic sample, so it is never mistaken for the visitor's own data. */
export function DemoBadge() {
  return (
    <span className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full bg-moderate/10 px-2 py-0.5 text-[11.5px] font-medium leading-none text-moderate" title="Demo run on a built-in synthetic dataset, not your data">
      <FlaskConical className="size-3 shrink-0" strokeWidth={2} aria-hidden />
      Demo · synthetic
    </span>
  );
}

/** An audit's name with a Demo badge for sample runs (the badge replaces the "Synthetic:" title prefix). */
export function AuditName({ name, synthetic }: { name: string; synthetic: boolean }) {
  if (!synthetic) return <>{name}</>;
  return <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">{name.replace(/^Synthetic:\s*/i, "")}<DemoBadge /></span>;
}

export function SectionLabel({ children, icon: Icon }: { children: ReactNode; icon?: LucideIcon }) {
  return (
    <h3 className="flex items-center gap-2 text-[13px] font-medium text-muted">
      {Icon && <Icon className="size-4 text-subtle" strokeWidth={1.75} aria-hidden />}
      {children}
    </h3>
  );
}
