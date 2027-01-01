"use client";

import Link from "next/link";
import { CircleAlert, CircleCheck, CircleDashed, FlaskConical, Info, type LucideIcon, OctagonAlert, Shield, ShieldAlert, ShieldCheck, ShieldHalf, ShieldQuestionMark, TriangleAlert, X } from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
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

/* ---------------------------------------------------------------- surfaces */

export function Card({ title, subtitle, actions, children, className = "", icon: Icon, flush = false }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; icon?: LucideIcon; flush?: boolean }) {
  return (
    <section className={`flex min-w-0 flex-col rounded-[var(--radius-card)] border border-line bg-panel shadow-[var(--shadow-card)] ${className}`}>
      {(title || actions) && (
        <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line px-4 py-3 sm:px-5">
          <div className="flex min-w-0 items-start gap-2.5">
            {Icon && <Icon className="mt-0.5 size-4 shrink-0 text-subtle" strokeWidth={1.75} aria-hidden />}
            <div className="min-w-0">
              {title && <h2 className="text-[14px] font-semibold leading-snug text-ink">{title}</h2>}
              {subtitle && <p className="mt-0.5 text-[12.5px] leading-snug text-muted">{subtitle}</p>}
            </div>
          </div>
          {actions}
        </header>
      )}
      <div className={flush ? "min-w-0 flex-1" : "min-w-0 flex-1 p-4 sm:p-5"}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "neg" | "pos" | "muted" }) {
  const c = tone === "neg" ? "text-critical" : tone === "pos" ? "text-ok" : tone === "muted" ? "text-muted" : "text-ink";
  return (
    <div className="min-w-0">
      <div className="text-[12.5px] leading-snug text-muted">{label}</div>
      <div className={`num mt-1 text-[22px] font-medium leading-tight tracking-[-0.02em] ${c}`}>{value}</div>
      {hint && <div className="mt-1 text-[12px] leading-snug text-subtle">{hint}</div>}
    </div>
  );
}

export interface Metric { label: string; value: ReactNode; hint?: ReactNode; tone?: "neg" | "pos" | "muted" }

/** A row of headline figures separated by hairlines. Wraps to fewer columns on narrow screens. */
export function MetricBand({ items, className = "", min = 132 }: { items: Metric[]; className?: string; min?: number }) {
  return (
    <div className={`overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel ${className}`}>
      {/* The negative margin hides the outer hairlines, whatever the number of columns. */}
      <div className="-mb-px -mr-px grid" style={{ gridTemplateColumns: `repeat(auto-fit, minmax(min(100%, ${min}px), 1fr))` }}>
        {items.map((m) => <div key={m.label} className="border-b border-r border-line px-4 py-3.5"><Stat {...m} /></div>)}
      </div>
    </div>
  );
}

export function KV({ rows, cols = 2 }: { rows: [string, ReactNode][]; cols?: 1 | 2 | 3 }) {
  const grid = cols === 1 ? "grid-cols-1" : cols === 2 ? "sm:grid-cols-2" : "sm:grid-cols-2 xl:grid-cols-3";
  return (
    <dl className={`grid gap-x-8 ${grid}`}>
      {rows.map(([k, v]) => (
        <div key={k} className="flex min-w-0 items-baseline justify-between gap-4 border-b border-line py-2 text-[13px]">
          <dt className="min-w-0 text-muted">{k}</dt>
          <dd className="num min-w-0 max-w-[65%] break-words text-right text-ink">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

/* ------------------------------------------------------------------ badges */

export function SeverityBadge({ s, short = true, scope }: { s: SeverityKey; short?: boolean; scope?: string }) {
  const m = SEVERITY_META[s];
  const Icon = SEVERITY_ICON[s];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded px-2 py-1 text-[12px] font-medium ${scope && s === "none_detected" ? "leading-snug" : "whitespace-nowrap leading-none"} ${m.cls}`}>
      <Icon className="size-3.5 shrink-0" strokeWidth={2} aria-hidden />
      {scope && s === "none_detected" ? `${m.short} ${scope}` : short ? m.short : m.label}
    </span>
  );
}

export function OutcomeBadge({ label, large = false }: { label: string | null; large?: boolean }) {
  if (!label) return <span className="text-[13px] text-subtle">—</span>;
  const Icon = OUTCOME_ICON[label] ?? Shield;
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded font-medium leading-none ${large ? "gap-2 px-3 py-2 text-[15px]" : "gap-1.5 px-2 py-1 text-[12px]"} ${OUTCOME_CLS[label] ?? "bg-panel2 text-muted"}`}>
      <Icon className={large ? "size-4.5 shrink-0" : "size-3.5 shrink-0"} strokeWidth={2} aria-hidden />
      {label}
    </span>
  );
}

/** Marks a run of a built-in synthetic sample, so it is never mistaken for the visitor's own data. */
export function DemoBadge() {
  return (
    <span className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded border border-moderate/35 px-1.5 py-0.5 text-[11.5px] font-medium leading-none text-moderate" title="Demo run on a built-in synthetic dataset, not your data">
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

/* ---------------------------------------------------------------- controls */

type ButtonVariant = "primary" | "ghost" | "quiet" | "danger";

export function buttonClass({ variant = "primary", size = "md", className = "" }: { variant?: ButtonVariant; size?: "sm" | "md" | "lg"; className?: string }) {
  const cls = {
    primary: "bg-cta text-cta-ink hover:brightness-110 active:brightness-95",
    ghost: "border border-line-strong bg-panel text-ink hover:bg-panel2",
    quiet: "text-muted hover:bg-panel2 hover:text-ink",
    danger: "border border-critical/50 text-critical hover:bg-critical/10",
  }[variant];
  const sz = { sm: "h-8 px-3 text-[13px]", md: "h-9 px-3.5 text-[13.5px]", lg: "h-11 px-5 text-[14.5px]" }[size];
  return `inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-md font-semibold transition-[background-color,color,filter] disabled:pointer-events-none disabled:opacity-45 ${sz} ${cls} ${className}`;
}

export function Button({ children, onClick, href, variant = "primary", disabled, type = "button", className = "", icon: Icon, size = "md", download }: {
  children: ReactNode; onClick?: () => void; href?: string; variant?: ButtonVariant; disabled?: boolean; type?: "button" | "submit"; className?: string; icon?: LucideIcon; size?: "sm" | "md" | "lg"; download?: boolean;
}) {
  const base = buttonClass({ variant, size, className });
  const inner = <>{Icon && <Icon className="size-4 shrink-0" strokeWidth={1.75} aria-hidden />}{children}</>;
  // Files come straight from the API, so they need a plain link rather than client-side routing.
  if (href && !disabled) return download ? <a href={href} className={base}>{inner}</a> : <Link href={href} className={base}>{inner}</Link>;
  return (
    <button type={type} onClick={onClick} disabled={disabled} className={base}>
      {inner}
    </button>
  );
}

export function IconButton({ label, icon: Icon, onClick, tone, expanded, className = "" }: { label: string; icon: LucideIcon; onClick: () => void; tone?: "danger"; expanded?: boolean; className?: string }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} title={label} aria-expanded={expanded}
      className={`inline-flex size-8 shrink-0 items-center justify-center rounded-md text-subtle transition-colors ${tone === "danger" ? "hover:bg-critical/10 hover:text-critical" : "hover:bg-panel2 hover:text-ink"} ${className}`}>
      <Icon className="size-4" strokeWidth={1.75} aria-hidden />
    </button>
  );
}

/** Mutually exclusive view options (toggle buttons, not tabs: they change one chart or list). */
export function Segmented<T extends string>({ label, items, value, onChange }: { label: string; items: { value: T; label: ReactNode }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div role="group" aria-label={label} className="inline-flex max-w-full overflow-x-auto rounded-md border border-line bg-bg2 p-0.5 text-[12.5px] [scrollbar-width:none]">
      {items.map((it) => {
        const on = it.value === value;
        return (
          <button key={it.value} type="button" onClick={() => onChange(it.value)} aria-pressed={on}
            className={`whitespace-nowrap rounded px-2.5 py-1 transition-colors ${on ? "bg-panel2 font-medium text-ink shadow-[inset_0_0_0_1px_var(--line-strong)]" : "text-muted hover:text-ink"}`}>{it.label}</button>
        );
      })}
    </div>
  );
}

export const inputCls = "h-9 w-full rounded-md border border-line-strong bg-bg2 px-3 text-[13.5px] text-ink transition-colors placeholder:text-subtle hover:border-subtle focus:border-accent focus:outline-none focus-visible:outline-none focus:ring-2 focus:ring-accent/20 disabled:opacity-50";
export const fileCls = "block w-full text-[13px] text-muted file:mr-3 file:h-9 file:cursor-pointer file:rounded-md file:border file:border-solid file:border-line-strong file:bg-panel file:px-3.5 file:text-[13px] file:font-medium file:text-ink hover:file:bg-panel2";

export function Field({ label, hint, children }: { label: ReactNode; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="block min-w-0 text-[13px]">
      <span className="mb-1.5 block font-medium text-ink">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-[12.5px] leading-snug text-muted">{hint}</span>}
    </label>
  );
}

/* ------------------------------------------------------- states and notices */

export function EmptyState({ title, body, action, icon: Icon = CircleDashed }: { title: string; body: ReactNode; action?: ReactNode; icon?: LucideIcon }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
      <span className="flex size-11 items-center justify-center rounded-md border border-line bg-bg2 text-muted"><Icon className="size-5" strokeWidth={1.5} aria-hidden /></span>
      <div className="mt-4 text-[15px] font-semibold text-ink">{title}</div>
      <div className="mt-1.5 max-w-md text-[13.5px] leading-relaxed text-muted">{body}</div>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorBox({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-2.5 rounded-[var(--radius-card)] border border-critical/40 bg-critical/8 px-4 py-3 text-[13.5px] text-critical">
      <CircleAlert className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Callout({ icon: Icon = Info, tone = "info", title, children, action }: { icon?: LucideIcon; tone?: "info" | "ok" | "warn" | "demo"; title?: ReactNode; children?: ReactNode; action?: ReactNode }) {
  const c = { info: "border-line text-subtle", ok: "border-ok/35 text-ok", warn: "border-high/40 text-high", demo: "border-moderate/35 text-moderate" }[tone];
  return (
    <div className={`flex flex-col gap-3 rounded-[var(--radius-card)] border bg-panel px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6 ${c}`}>
      <div className="flex min-w-0 items-start gap-2.5">
        <Icon className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} aria-hidden />
        <div className="min-w-0 text-[13px] leading-relaxed text-muted">{title && <span className="font-semibold text-ink">{title} </span>}{children}</div>
      </div>
      {action}
    </div>
  );
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="text-[12.5px] leading-relaxed text-muted">{children}</p>;
}

/** Shown in place of a chart or table when the engine could not run that analysis. */
export function NotAssessed({ reason, title = "Not assessed" }: { reason?: ReactNode; title?: string }) {
  return (
    <div className="flex items-start gap-3 rounded-md border border-dashed border-line-strong px-4 py-3.5">
      <span className="ba-hatch mt-0.5 size-4 shrink-0 rounded-sm border border-line-strong" aria-hidden />
      <p className="text-[13px] leading-relaxed text-muted"><span className="font-medium text-ink">{title}.</span> {reason}</p>
    </div>
  );
}

/** The visitor's own statement about an upload; the audit cannot verify it. */
export function DeclaredSyntheticBanner() {
  return <Callout icon={FlaskConical} tone="demo" title="Declared synthetic.">You stated that this data is invented. It is not real market data or real investment performance.</Callout>;
}

export function SyntheticBanner() {
  return (
    <Callout icon={FlaskConical} tone="demo" title="Synthetic data.">
      This audit uses a generated demonstration dataset. It is not real market data or real investment performance.
    </Callout>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`ba-skeleton rounded-[var(--radius-card)] ${className}`} aria-hidden />;
}

export function LoadingBlock({ label = "Loading", rows = 3 }: { label?: string; rows?: number }) {
  return (
    <div role="status" className="space-y-3">
      <span className="sr-only">{label}…</span>
      <Skeleton className="h-20" />
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-10" />)}
    </div>
  );
}

export function Progress({ value, label }: { value: number; label?: string }) {
  return (
    <div>
      <div className="h-1.5 overflow-hidden rounded-sm bg-panel2" role="progressbar" aria-label={label ?? "Progress"} aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full bg-accent transition-all duration-500" style={{ width: `${Math.max(2, value * 100)}%` }} />
      </div>
      {label && <div className="mt-2 text-[13px] text-muted">{label}</div>}
    </div>
  );
}

/* ----------------------------------------------------------------- dialogs */

/** Modal built on the native dialog element (focus trap, Escape and inert background included). */
export function Dialog({ open, onClose, title, children, footer, width = 460 }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode; width?: number }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }} aria-labelledby={id}
      className="ba-dialog max-h-[min(92dvh,900px)] w-[calc(100vw-1.5rem)] overflow-hidden rounded-[var(--radius-card)] border border-line-strong bg-panel p-0 text-ink shadow-[var(--shadow-pop)]" style={{ maxWidth: width }}>
      {open && (
        <div className="flex max-h-[min(92dvh,900px)] flex-col">
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-3.5">
            <h2 id={id} className="min-w-0 pt-1 text-[15px] font-semibold leading-snug">{title}</h2>
            <IconButton label="Close" icon={X} onClick={onClose} />
          </div>
          <div className="min-h-0 overflow-y-auto px-5 py-4">{children}</div>
          {footer && <div className="flex flex-col-reverse gap-2 border-t border-line px-5 py-3.5 sm:flex-row sm:items-center sm:justify-end">{footer}</div>}
        </div>
      )}
    </dialog>
  );
}

export interface ConfirmRequest { title: string; body: ReactNode; confirm: string; run: () => Promise<void> | void }

/** One dialog per page for destructive actions: set a request to open it. */
export function ConfirmDialog({ request, onClose }: { request: ConfirmRequest | null; onClose: () => void }) {
  const [busy, setBusy] = useState(false);
  const go = async () => {
    if (!request) return;
    setBusy(true);
    try {
      await request.run();
    } finally {
      setBusy(false);
      onClose();
    }
  };
  return (
    <Dialog open={request !== null} onClose={onClose} title={request?.title ?? ""}
      footer={<><Button variant="ghost" onClick={onClose} disabled={busy}>Cancel</Button><Button variant="danger" onClick={go} disabled={busy}>{busy ? "Working…" : request?.confirm}</Button></>}>
      <div className="text-[13.5px] leading-relaxed text-muted">{request?.body}</div>
    </Dialog>
  );
}

/* ------------------------------------------------------------------- table */

export function Table({ head, rows, align, label = "Table" }: { head: ReactNode[]; rows: ReactNode[][]; align?: ("l" | "r")[]; label?: string }) {
  return (
    <div className="scroll-x relative overflow-x-auto" tabIndex={0} role="region" aria-label={`${label} (scrolls sideways on small screens)`}>
      <table className="w-full border-collapse text-[13px]">
        <thead>
          <tr className="border-b border-line-strong text-left text-[12px] text-muted">
            {head.map((h, i) => (
              <th key={i} scope="col" className={`whitespace-nowrap py-2 pr-4 font-medium last:pr-0 ${align?.[i] === "r" ? "text-right" : ""}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line transition-colors last:border-0 hover:bg-panel2/60">
              {r.map((c, j) => (
                <td key={j} className={`py-2 pr-4 align-middle last:pr-0 ${align?.[j] === "r" ? "num whitespace-nowrap text-right" : typeof c === "string" && c.length > 48 ? "min-w-[16rem]" : "whitespace-nowrap"}`}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SectionLabel({ children, icon: Icon, action }: { children: ReactNode; icon?: LucideIcon; action?: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h2 className="flex items-center gap-2 text-[15px] font-semibold text-ink">
        {Icon && <Icon className="size-4 text-subtle" strokeWidth={1.75} aria-hidden />}
        {children}
      </h2>
      {action}
    </div>
  );
}
