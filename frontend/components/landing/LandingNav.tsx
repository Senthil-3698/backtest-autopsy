"use client";

import { Menu, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Logo, ThemeToggle } from "@/components/AppShell";
import { Button } from "@/components/ui";
import { EASE } from "@/lib/landing";

const LINKS = [
  ["#labs", "Laboratories"],
  ["#samples", "Sample audits"],
  ["#workflow", "Workflow"],
  ["#platforms", "Platforms"],
  ["#developers", "API"],
  ["#faq", "Questions"],
] as const;

export function LandingNav() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        btn.current?.focus();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [open]);

  return (
    <header className={`sticky top-0 z-30 border-b bg-bg transition-colors ${scrolled ? "border-line" : "border-transparent"}`}>
      <div className="mx-auto flex h-16 max-w-[1240px] items-center justify-between gap-4 px-5 sm:px-8">
        <Logo />
        <nav aria-label="Sections" className="hidden items-center gap-0.5 lg:flex">
          {LINKS.map(([href, label]) => (
            <a key={href} href={href} className="whitespace-nowrap rounded-md px-2 py-1.5 text-[13.5px] xl:px-3 text-muted transition-colors hover:bg-panel2 hover:text-ink">{label}</a>
          ))}
        </nav>
        <div className="flex items-center gap-1.5">
          <Link href="/docs" className="hidden h-9 items-center rounded-md px-3 text-[13.5px] text-muted transition-colors hover:bg-panel2 hover:text-ink sm:inline-flex">Methodology</Link>
          <ThemeToggle />
          <Button href="/overview" variant="ghost" className="max-sm:hidden">Open workspace</Button>
          <button ref={btn} type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-controls="landing-menu" aria-label={open ? "Close menu" : "Open menu"}
            className="inline-flex size-9 items-center justify-center rounded-md text-muted transition-colors hover:bg-panel2 hover:text-ink lg:hidden">
            {open ? <X className="size-4.5" strokeWidth={1.75} aria-hidden /> : <Menu className="size-4.5" strokeWidth={1.75} aria-hidden />}
          </button>
        </div>
      </div>
      <AnimatePresence>
        {open && (
          <motion.nav id="landing-menu" aria-label="Sections" key="menu"
            initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22, ease: EASE }}
            className="border-t border-line bg-bg px-5 pb-5 pt-2 sm:px-8 lg:hidden">
            <ul className="mx-auto grid max-w-[1240px] gap-0.5">
              {LINKS.map(([href, label]) => (
                <li key={href}><a href={href} onClick={() => setOpen(false)} className="block rounded-md px-3 py-2.5 text-[15px] text-ink hover:bg-panel2">{label}</a></li>
              ))}
              <li><Link href="/docs" className="block rounded-md px-3 py-2.5 text-[15px] text-ink hover:bg-panel2">Methodology</Link></li>
              <li className="pt-2"><Button href="/overview" size="lg" className="w-full">Open workspace</Button></li>
            </ul>
          </motion.nav>
        )}
      </AnimatePresence>
    </header>
  );
}
