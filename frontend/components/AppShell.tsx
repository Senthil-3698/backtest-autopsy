"use client";

import { BookOpen, ChartLine, FileText, Files, Gauge, Layers, LayoutDashboard, Menu, Moon, Plus, Scale, ScanSearch, Settings, Sun, X, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { prefetchSiteFacts } from "@/lib/useSiteFacts";

const NAV: { group: string; items: { href: string; label: string; icon: LucideIcon }[] }[] = [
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
      { href: "/lab/analytics", label: "Strategy Analytics", icon: ChartLine },
      { href: "/lab/risk", label: "Risk Laboratory", icon: Gauge },
      { href: "/lab/robustness", label: "Robustness Laboratory", icon: Layers },
      { href: "/lab/bias", label: "Bias Diagnostics", icon: Scale },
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

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5 rounded-lg" aria-label="Backtest Autopsy home">
      <span className="flex size-7 items-center justify-center rounded-lg bg-accent text-accent-ink">
        <ScanSearch className="size-4" strokeWidth={1.75} aria-hidden />
      </span>
      {!compact && <span className="text-[14.5px] font-semibold tracking-[-0.01em] text-ink">Backtest Autopsy</span>}
    </Link>
  );
}

export function ThemeToggle({ withLabel = false }: { withLabel?: boolean }) {
  const [theme, setTheme] = useState<string>("light");
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "light"), []);
  const next = theme === "dark" ? "light" : "dark";
  const flip = () => {
    document.documentElement.dataset.theme = next;
    localStorage.setItem("ba-theme", next);
    setTheme(next);
  };
  const Icon = theme === "dark" ? Sun : Moon;
  return (
    <button type="button" onClick={flip} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}
      className={`inline-flex h-9 items-center gap-2 rounded-lg text-muted transition-colors hover:bg-panel2 hover:text-ink ${withLabel ? "px-2.5 text-[13px]" : "w-9 justify-center"}`}>
      <Icon className="size-4" strokeWidth={1.75} aria-hidden />
      {withLabel && <span>{next === "dark" ? "Dark" : "Light"} theme</span>}
    </button>
  );
}

function NavList({ active }: { active: (href: string) => boolean }) {
  return (
    <nav aria-label="Primary" className="flex flex-col gap-6 px-3">
      {NAV.map((g) => (
        <div key={g.group}>
          <div className="px-3 pb-1.5 text-[12px] text-subtle">{g.group}</div>
          <ul className="flex flex-col gap-0.5">
            {g.items.map(({ href, label, icon: Icon }) => {
              const on = active(href);
              return (
                <li key={href}>
                  <Link href={href} aria-current={on ? "page" : undefined}
                    className={`flex h-9 items-center gap-3 rounded-lg px-3 text-[13.5px] transition-colors ${on ? "bg-panel2 font-medium text-ink" : "text-muted hover:bg-panel2/70 hover:text-ink"}`}>
                    <Icon className={`size-4 shrink-0 ${on ? "text-accent" : ""}`} strokeWidth={1.75} aria-hidden />
                    {label}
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

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const menuBtn = useRef<HTMLButtonElement>(null);
  const closeBtn = useRef<HTMLButtonElement>(null);
  useEffect(() => setOpen(false), [path]);
  useEffect(() => prefetchSiteFacts(), []);
  useEffect(() => {
    if (!open) return;
    closeBtn.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);
  const close = () => {
    setOpen(false);
    menuBtn.current?.focus();
  };
  const active = (href: string) => path === href || (href !== "/overview" && path.startsWith(href)) || (href === "/audits" && path.startsWith("/audits"));
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[256px_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-panel focus:px-3 focus:py-2">Skip to content</a>

      {/* desktop sidebar */}
      <aside className="hidden border-r border-line bg-panel lg:block">
        <div className="sticky top-0 flex h-screen flex-col">
          <div className="flex h-16 items-center px-6"><Logo /></div>
          <div className="flex-1 overflow-y-auto py-4"><NavList active={active} /></div>
          <div className="space-y-3 border-t border-line px-6 py-4">
            <ThemeToggle withLabel />
            <p className="text-[12px] leading-snug text-subtle">Research and educational tool. Not investment advice.</p>
          </div>
        </div>
      </aside>

      {/* mobile and tablet top bar */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-line bg-panel/90 px-4 backdrop-blur sm:px-6 lg:hidden">
        <Logo />
        <div className="flex items-center gap-1">
          <ThemeToggle />
          <button ref={menuBtn} type="button" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}
            className="inline-flex size-9 items-center justify-center rounded-lg text-ink hover:bg-panel2">
            <Menu className="size-5" strokeWidth={1.75} aria-hidden />
          </button>
        </div>
      </header>

      {/* mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button type="button" aria-label="Close menu" tabIndex={-1} className="absolute inset-0 bg-ink/20 backdrop-blur-[2px]" onClick={close} />
          <div className="absolute inset-y-0 left-0 flex w-[min(300px,86vw)] flex-col border-r border-line bg-panel shadow-xl">
            <div className="flex h-14 items-center justify-between px-5">
              <Logo />
              <button ref={closeBtn} type="button" onClick={close} aria-label="Close menu" className="inline-flex size-9 items-center justify-center rounded-lg text-muted hover:bg-panel2 hover:text-ink">
                <X className="size-5" strokeWidth={1.75} aria-hidden />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto py-4"><NavList active={active} /></div>
            <p className="border-t border-line px-6 py-4 text-[12px] leading-snug text-subtle">Research and educational tool. Not investment advice.</p>
          </div>
        </div>
      )}

      <main id="main" className="mx-auto w-full min-w-0 max-w-[1320px] px-4 py-6 sm:px-6 sm:py-8 lg:px-10 lg:py-10"><div key={path} className="ba-page">{children}</div></main>
    </div>
  );
}
