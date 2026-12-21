"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const NAV = [
  { href: "/overview", label: "Overview" },
  { href: "/autopsy/new", label: "New Autopsy" },
  { href: "/audits", label: "My Audits" },
  { href: "/lab/analytics", label: "Strategy Analytics" },
  { href: "/lab/risk", label: "Risk Laboratory" },
  { href: "/lab/robustness", label: "Robustness Laboratory" },
  { href: "/lab/bias", label: "Bias Diagnostics" },
  { href: "/reports", label: "Reports" },
  { href: "/docs", label: "Documentation" },
  { href: "/settings", label: "Settings" },
];

export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2" aria-label="Backtest Autopsy home">
      <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden>
        <rect x="1" y="1" width="22" height="22" rx="4" fill="none" stroke="var(--accent)" strokeWidth="1.6" />
        <path d="M4 15 L8 11 L11 13 L15 7 L20 10" fill="none" stroke="var(--ink)" strokeWidth="1.6" />
        <path d="M13 17 h7" stroke="var(--accent)" strokeWidth="1.6" />
      </svg>
      <span className="text-[13px] font-bold tracking-wide">BACKTEST<span className="text-accent"> AUTOPSY</span></span>
    </Link>
  );
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<string>("dark");
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "dark"), []);
  const flip = () => {
    const t = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t;
    localStorage.setItem("ba-theme", t);
    setTheme(t);
  };
  return (
    <button type="button" onClick={flip} className="rounded border border-line px-2 py-1 text-[11px] text-muted hover:text-ink" aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
      {theme === "dark" ? "Light theme" : "Dark theme"}
    </button>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);
  const active = (href: string) => path === href || (href !== "/overview" && path.startsWith(href)) || (href === "/audits" && path.startsWith("/audits"));
  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-panel focus:px-3 focus:py-2">Skip to content</a>
      <aside className={`fixed inset-y-0 left-0 z-40 w-56 border-r border-line bg-panel transition-transform lg:static lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex h-12 items-center border-b border-line px-4"><Logo /></div>
        <nav aria-label="Primary" className="p-2">
          {NAV.map((n, i) => (
            <div key={n.href}>
              {(i === 3 || i === 7) && <div className="my-2 border-t border-line" />}
              <Link href={n.href} aria-current={active(n.href) ? "page" : undefined}
                className={`block rounded px-3 py-1.5 text-[13px] ${active(n.href) ? "bg-panel2 font-semibold text-ink" : "text-muted hover:bg-panel2/60 hover:text-ink"}`}>
                {n.label}
              </Link>
            </div>
          ))}
        </nav>
        <div className="absolute bottom-0 w-full border-t border-line p-3 text-[10.5px] leading-snug text-muted">
          Research and educational tool. Not investment advice.
        </div>
      </aside>
      {open && <button type="button" aria-label="Close menu" className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 items-center justify-between gap-3 border-b border-line bg-panel px-4">
          <button type="button" className="rounded border border-line px-2 py-1 text-xs lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">Menu</button>
          <span className="hidden text-[11px] uppercase tracking-[0.2em] text-muted lg:block">Don&apos;t trust the backtest. Audit it.</span>
          <ThemeToggle />
        </header>
        <main id="main" className="mx-auto w-full max-w-[1400px] flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
