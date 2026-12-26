"use client";

import { BookOpen, ChevronDown, ChevronRight, FileText, Files, KeyRound, LayoutDashboard, Menu, Moon, PanelLeftClose, PanelLeftOpen, Plus, Settings, Sun, X, type LucideIcon } from "lucide-react";
import { motion, MotionConfig } from "motion/react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { AuditsProvider, plainName, useAudits } from "@/lib/useAudits";
import { prefetchSiteFacts } from "@/lib/useSiteFacts";
import { LabGlyph, Mark, type LabId } from "./glyphs";
import { DemoBadge, OutcomeBadge } from "./ui";

type Item = { href: string; label: string } & ({ icon: LucideIcon; lab?: undefined } | { lab: LabId; icon?: undefined });

const NAV: { group: string; items: Item[] }[] = [
  {
    group: "Workspace",
    items: [
      { href: "/overview", label: "Overview", icon: LayoutDashboard },
      { href: "/autopsy/new", label: "New Autopsy", icon: Plus },
      { href: "/audits", label: "My Audits", icon: Files },
    ],
  },
  {
    group: "Laboratories",
    items: [
      { href: "/lab/analytics", label: "Strategy Analytics", lab: "analytics" },
      { href: "/lab/risk", label: "Risk Laboratory", lab: "risk" },
      { href: "/lab/robustness", label: "Robustness Laboratory", lab: "robustness" },
      { href: "/lab/bias", label: "Bias Diagnostics", lab: "bias" },
    ],
  },
  {
    group: "Resources",
    items: [
      { href: "/reports", label: "Reports", icon: FileText },
      { href: "/docs", label: "Documentation", icon: BookOpen },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];
const LAB_LABEL = Object.fromEntries(NAV[1].items.map((i) => [i.lab, i.label])) as Partial<Record<string, string>>;
const EXTRA_LABEL: Record<string, string> = { ml: "Signal Laboratory", data: "Data & Reproducibility" };

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5 rounded-md" aria-label="Backtest Autopsy home">
      <Mark />
      {!compact && <span className="whitespace-nowrap text-[15px] font-semibold tracking-[-0.01em] text-ink">Backtest Autopsy</span>}
    </Link>
  );
}

export function ThemeToggle({ withLabel = false }: { withLabel?: boolean }) {
  const [theme, setTheme] = useState<string>("dark");
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "dark"), []);
  const next = theme === "dark" ? "light" : "dark";
  const flip = () => {
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("ba-theme", next); } catch { /* storage blocked: the choice lasts for this page */ }
    setTheme(next);
  };
  const Icon = theme === "dark" ? Sun : Moon;
  return (
    <button type="button" onClick={flip} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}
      className={`inline-flex h-9 items-center gap-2 rounded-md text-muted transition-colors hover:bg-panel2 hover:text-ink ${withLabel ? "border border-line-strong px-3 text-[13px] font-medium" : "w-9 justify-center"}`}>
      <Icon className="size-4" strokeWidth={1.75} aria-hidden />
      {withLabel && <span>Switch to {next}</span>}
    </button>
  );
}

/** Which sidebar entry is lit. An open audit lights the laboratory being viewed. */
function activeHref(path: string, tab: string | null): string {
  if (/^\/audits\/[^/]+/.test(path) && tab && LAB_LABEL[tab]) return `/lab/${tab}`;
  if (path === "/compare") return "/audits";
  return NAV.flatMap((g) => g.items).find((i) => path === i.href || path.startsWith(`${i.href}/`))?.href ?? "";
}

function NavList({ slim = false, id }: { slim?: boolean; id: string }) {
  const path = usePathname();
  const active = activeHref(path, useSearchParams().get("tab"));
  return (
    <nav aria-label="Primary" className={`flex flex-col gap-5 ${slim ? "px-2" : "px-3"}`}>
      {NAV.map((g) => (
        <div key={g.group}>
          {slim ? <div className="mx-2 mb-2 border-t border-line first:border-0" aria-hidden /> : <div className="px-2.5 pb-1.5 text-[12px] font-medium text-subtle">{g.group}</div>}
          <ul className="flex flex-col gap-0.5">
            {g.items.map(({ href, label, icon: Icon, lab }) => {
              const on = active === href;
              return (
                <li key={href} className="relative">
                  {on && <motion.span layoutId={`${id}-active`} className="absolute inset-0 rounded-md bg-panel2 shadow-[inset_2px_0_0_var(--accent)]" transition={{ duration: 0.25, ease: [0.2, 0.7, 0.2, 1] }} aria-hidden />}
                  <Link href={href} aria-current={on ? "page" : undefined} aria-label={slim ? label : undefined} title={slim ? label : undefined}
                    className={`relative flex h-9 items-center rounded-md text-[13.5px] transition-colors ${slim ? "justify-center" : "gap-2.5 px-2.5"} ${on ? "font-medium text-ink" : "text-muted hover:bg-panel2/60 hover:text-ink"}`}>
                    {Icon ? <Icon className={`size-4 shrink-0 ${on ? "text-accent" : ""}`} strokeWidth={1.75} aria-hidden /> : <LabGlyph id={lab!} />}
                    {!slim && <span className="truncate">{label}</span>}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/** Breadcrumb trail for the current route. The last crumb is the page itself. */
function Crumbs() {
  const path = usePathname();
  const tab = useSearchParams().get("tab");
  const { list } = useAudits();
  const trail: { label: string; href?: string }[] = [];
  const auditId = path.match(/^\/audits\/([^/]+)/)?.[1];
  if (auditId) {
    const a = list?.find((x) => x.id === auditId);
    trail.push({ label: "My Audits", href: "/audits" }, { label: a ? plainName(a.name) : "Audit", href: `/audits/${auditId}` });
    const t = tab && (LAB_LABEL[tab] ?? EXTRA_LABEL[tab]);
    if (t) trail.push({ label: t });
  } else if (path === "/compare") trail.push({ label: "My Audits", href: "/audits" }, { label: "Compare" });
  else {
    const g = NAV.find((x) => x.items.some((i) => path.startsWith(i.href)));
    if (g) trail.push({ label: g.group }, { label: g.items.find((i) => path.startsWith(i.href))!.label });
  }
  return (
    <nav aria-label="Breadcrumb" className="min-w-0">
      <ol className="flex min-w-0 items-center gap-1.5 text-[13px]">
        {trail.map((c, i) => {
          const last = i === trail.length - 1;
          return (
            <li key={`${i}-${c.label}`} className={`flex min-w-0 items-center gap-1.5 ${last ? "" : "shrink-[2]"}`}>
              {i > 0 && <ChevronRight className="size-3.5 shrink-0 text-subtle" strokeWidth={1.75} aria-hidden />}
              {c.href && !last ? <Link href={c.href} className="truncate text-muted hover:text-ink">{c.label}</Link>
                : <span className={`truncate ${last ? "font-medium text-ink" : "text-muted"}`} aria-current={last ? "page" : undefined}>{c.label}</span>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

/** Switches between completed audits and keeps the laboratory that is open. */
function AuditSwitcher() {
  const { list } = useAudits();
  const path = usePathname();
  const tab = useSearchParams().get("tab");
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);
  useEffect(() => setOpen(false), [path]);
  useEffect(() => {
    if (!open) return;
    const down = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    window.addEventListener("pointerdown", down);
    window.addEventListener("keydown", key);
    return () => { window.removeEventListener("pointerdown", down); window.removeEventListener("keydown", key); };
  }, [open]);
  const done = (list ?? []).filter((a) => a.status === "completed");
  if (!done.length) return null;
  const current = done.find((a) => path === `/audits/${a.id}`);
  const go = (id: string) => { setOpen(false); router.push(`/audits/${id}${tab ? `?tab=${tab}` : ""}`); };
  return (
    <div ref={box} className="relative hidden md:block">
      <button ref={btn} type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-controls="audit-switcher"
        className="inline-flex h-9 max-w-[260px] items-center gap-2 rounded-md border border-line bg-panel px-3 text-[13px] text-ink transition-colors hover:border-line-strong">
        <span className="text-muted">{current ? "Audit" : "Latest"}</span>
        <span className="truncate font-medium">{plainName((current ?? done[0]).name)}</span>
        <ChevronDown className={`size-3.5 shrink-0 text-subtle transition-transform ${open ? "rotate-180" : ""}`} strokeWidth={1.75} aria-hidden />
      </button>
      {open && (
        <div id="audit-switcher" className="ba-fade-up absolute right-0 top-11 z-40 w-[380px] overflow-hidden rounded-[var(--radius-card)] border border-line-strong bg-raise shadow-[var(--shadow-pop)]" style={{ animationDuration: "0.16s" }}>
          <ul className="max-h-[360px] overflow-y-auto p-1.5">
            {done.slice(0, 10).map((a) => (
              <li key={a.id}>
                <button type="button" onClick={() => go(a.id)} aria-current={a.id === current?.id || undefined}
                  className={`flex w-full flex-col gap-1.5 rounded-md px-3 py-2 text-left hover:bg-line/60 ${a.id === current?.id ? "bg-line/60" : ""}`}>
                  <span className="flex w-full items-center justify-between gap-3"><span className="truncate text-[13px] font-medium text-ink">{plainName(a.name)}</span><span className="fig text-[12.5px] text-muted">{a.composite_score ?? "—"}</span></span>
                  <span className="flex flex-wrap items-center gap-2"><OutcomeBadge label={a.outcome_label} />{a.synthetic && <DemoBadge />}</span>
                </button>
              </li>
            ))}
          </ul>
          <Link href="/audits" className="block border-t border-line px-4 py-2.5 text-[13px] text-muted hover:text-ink">All audits</Link>
        </div>
      )}
    </div>
  );
}

const DISCLAIMER = "Research and educational tool. Not investment advice.";

function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const [slim, setSlim] = useState(false);
  const menuBtn = useRef<HTMLButtonElement>(null);
  const drawer = useRef<HTMLDialogElement>(null);
  const { reload } = useAudits();
  useEffect(() => setOpen(false), [path]);
  useEffect(() => prefetchSiteFacts(), []);
  useEffect(() => { try { setSlim(localStorage.getItem("ba-sidebar") === "slim"); } catch { /* storage blocked */ } }, []);
  // An audit that finished on its own page should appear in the switcher and lists at once.
  useEffect(() => { void reload(); }, [path, reload]);
  useEffect(() => {
    const d = drawer.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  const toggle = () => setSlim((s) => {
    try { localStorage.setItem("ba-sidebar", s ? "wide" : "slim"); } catch { /* storage blocked */ }
    return !s;
  });
  const ToggleIcon = slim ? PanelLeftOpen : PanelLeftClose;
  return (
    <div className="min-h-screen lg:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-panel focus:px-3 focus:py-2">Skip to content</a>

      <aside className={`hidden shrink-0 border-r border-line bg-bg2 transition-[width] duration-200 ease-out lg:block ${slim ? "w-[60px]" : "w-[236px]"}`}>
        <div className="sticky top-0 flex h-screen flex-col overflow-hidden">
          <div className={`flex h-14 shrink-0 items-center border-b border-line ${slim ? "justify-center" : "px-4"}`}><Logo compact={slim} /></div>
          <div className="flex-1 overflow-y-auto overflow-x-hidden py-4"><Suspense><NavList slim={slim} id="side" /></Suspense></div>
          {!slim && <p className="whitespace-nowrap px-5 pb-3 text-[12px] leading-snug text-subtle">Not investment advice</p>}
          <div className="border-t border-line p-2">
            <button type="button" onClick={toggle} aria-expanded={!slim} aria-label={slim ? "Expand sidebar" : "Collapse sidebar"} title={slim ? "Expand sidebar" : "Collapse sidebar"}
              className={`flex h-9 w-full items-center gap-2.5 rounded-md text-[13px] text-muted hover:bg-panel2/60 hover:text-ink ${slim ? "justify-center" : "px-3"}`}>
              <ToggleIcon className="size-4 shrink-0" strokeWidth={1.75} aria-hidden />{!slim && "Collapse"}
            </button>
          </div>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-4 border-b border-line bg-bg2 px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button ref={menuBtn} type="button" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}
              className="-ml-1.5 inline-flex size-9 shrink-0 items-center justify-center rounded-md text-ink hover:bg-panel2 lg:hidden">
              <Menu className="size-5" strokeWidth={1.75} aria-hidden />
            </button>
            <Suspense><Crumbs /></Suspense>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <Suspense><AuditSwitcher /></Suspense>
            <ThemeToggle />
            <Link href="/settings#access" aria-label="Access key and settings" title="Access key and settings" className="inline-flex size-9 items-center justify-center rounded-md text-muted hover:bg-panel2 hover:text-ink">
              <KeyRound className="size-4" strokeWidth={1.75} aria-hidden />
            </Link>
          </div>
        </header>

        <dialog ref={drawer} aria-label="Navigation" onClose={() => { setOpen(false); }} onClick={(e) => { if (e.target === drawer.current) setOpen(false); }}
          className="ba-drawer m-0 h-dvh max-h-none w-[min(300px,86vw)] border-r border-line bg-bg2 p-0 text-ink lg:hidden">
          <div className="flex h-full flex-col">
            <div className="flex h-14 items-center justify-between border-b border-line px-4">
              <Logo />
              <button type="button" onClick={() => setOpen(false)} aria-label="Close menu" className="inline-flex size-9 items-center justify-center rounded-md text-muted hover:bg-panel2 hover:text-ink">
                <X className="size-5" strokeWidth={1.75} aria-hidden />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto py-4"><Suspense><NavList id="drawer" /></Suspense></div>
            <p className="border-t border-line px-5 py-4 text-[12px] leading-snug text-subtle">{DISCLAIMER}</p>
          </div>
        </dialog>

        <main id="main" className="mx-auto w-full min-w-0 max-w-[1560px] px-4 py-6 sm:px-6 lg:px-8 lg:py-7"><div key={path} className="ba-page">{children}</div></main>
        <footer className="mx-auto max-w-[1560px] px-4 pb-8 pt-2 text-[12px] leading-relaxed text-subtle sm:px-6 lg:px-8">
          {DISCLAIMER} Integrity assessments describe the quality of the supplied backtest evidence, not the likelihood of future profitability.
        </footer>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user">
      <AuditsProvider><Shell>{children}</Shell></AuditsProvider>
    </MotionConfig>
  );
}
