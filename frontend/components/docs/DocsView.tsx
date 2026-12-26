"use client";

import { Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CalibrationPanel } from "../CalibrationPanel";
import { EmptyState, inputCls } from "../ui";
import { DOCS } from "./content";

const ALL = DOCS.flatMap((g) => g.sections);

export function DocsView() {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Set<string> | null>(null);
  const [active, setActive] = useState(ALL[0].id);
  const box = useRef<HTMLDivElement>(null);

  // Search reads the rendered text, so everything on the page is covered, thresholds included.
  useEffect(() => {
    const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const items = box.current?.querySelectorAll<HTMLElement>("[data-doc-item]") ?? [];
    if (!words.length) {
      items.forEach((el) => { el.hidden = false; });
      setHits(null);
      return;
    }
    const has = (el: Element | null) => { const t = el?.textContent?.toLowerCase() ?? ""; return words.every((w) => t.includes(w)); };
    setHits(new Set(ALL.filter((s) => has(document.getElementById(s.id))).map((s) => s.id)));
    // A metrics section with some matching metrics shows only those.
    items.forEach((el) => { el.hidden = !has(el) && [...(el.parentElement?.children ?? [])].some(has); });
  }, [q]);

  useEffect(() => {
    const seen = new Map<string, boolean>();
    const io = new IntersectionObserver((es) => {
      es.forEach((e) => seen.set(e.target.id, e.isIntersecting));
      const first = ALL.find((s) => seen.get(s.id));
      if (first) setActive(first.id);
    }, { rootMargin: "-80px 0px -55% 0px" });
    ALL.forEach((s) => { const el = document.getElementById(s.id); if (el) io.observe(el); });
    return () => io.disconnect();
  }, []);

  const show = (id: string) => !hits || hits.has(id);
  const n = hits?.size;
  return (
    <div className="grid gap-x-12 gap-y-6 lg:grid-cols-[230px_minmax(0,1fr)]">
      <div className="min-w-0 lg:sticky lg:top-20 lg:max-h-[calc(100vh-6.5rem)] lg:self-start lg:overflow-y-auto lg:pb-6 lg:pr-1">
        <div className="relative p-0.5" role="search"><Search className="pointer-events-none absolute left-3.5 top-3 size-4 text-subtle" strokeWidth={1.75} aria-hidden /><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search documentation" aria-label="Search documentation" className={`${inputCls} pl-9`} /></div>
        <p role="status" className="min-h-6 px-1 pt-1.5 text-[12.5px] text-muted">{n != null && `${n} ${n === 1 ? "section" : "sections"} found`}</p>
        <label className="block lg:hidden"><span className="sr-only">Go to section</span>
          <select className={inputCls} value={active} onChange={(e) => { setActive(e.target.value); document.getElementById(e.target.value)?.scrollIntoView(); }}>
            {DOCS.map((g) => <optgroup key={g.title} label={g.title}>{g.sections.filter((s) => show(s.id)).map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}</optgroup>)}
          </select>
        </label>
        <nav aria-label="Documentation" className="hidden space-y-5 lg:block">
          {DOCS.filter((g) => g.sections.some((s) => show(s.id))).map((g) => (
            <div key={g.title}>
              <div className="mb-1 px-3 text-[12.5px] font-semibold text-ink">{g.title}</div>
              <ul>{g.sections.filter((s) => show(s.id)).map((s) => <li key={s.id}><a href={`#${s.id}`} aria-current={active === s.id ? "location" : undefined} className={`block border-l py-1.5 pl-3 pr-2 text-[13.5px] leading-snug transition-colors ${active === s.id ? "border-accent font-medium text-ink" : "border-line text-muted hover:border-line-strong hover:text-ink"}`}>{s.title}</a></li>)}</ul>
            </div>
          ))}
        </nav>
      </div>
      <div ref={box} className="min-w-0 max-w-[860px]">
        {n === 0 && <EmptyState icon={Search} title="Nothing found" body={<>No section mentions “{q}”. Try a metric name, a file format or an endpoint.</>} />}
        {DOCS.map((g) => g.sections.map((s) => (
          <section key={s.id} id={s.id} hidden={!show(s.id)} aria-labelledby={`${s.id}-h`} className="scroll-mt-20 border-b border-line pb-12 pt-10 first:pt-0 last:border-0">
            <h2 id={`${s.id}-h`} className="mb-4 text-[23px] font-semibold tracking-[-0.02em] text-ink"><a href={`#${s.id}`} className="hover:underline hover:decoration-line-strong hover:underline-offset-4">{s.title}</a></h2>
            <div className="space-y-4">{s.id === "calibration" ? <CalibrationPanel /> : s.body}</div>
          </section>
        )))}
      </div>
    </div>
  );
}
