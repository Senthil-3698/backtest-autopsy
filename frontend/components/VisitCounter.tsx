"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

/** Adds one to an anonymous daily total when a page is opened. Sends only the site area (never the
 *  full address, which can hold a private report link) and the name of the referring site. It sets
 *  no cookie and stores nothing in the browser. */
export function VisitCounter() {
  const path = usePathname();
  const last = useRef<string | null>(null);

  useEffect(() => {
    if (last.current === path) return;
    const arriving = last.current === null;
    last.current = path;
    if (navigator.webdriver) return; // automated browsers, including this project's own tests
    let referrer = "";
    let tag = "";
    if (arriving) {
      const nav = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming | undefined;
      if (nav && nav.type !== "navigate") return; // reloads and the back button are not new visits
      tag = (new URLSearchParams(window.location.search).get("ref") ?? "").slice(0, 32);
      try {
        referrer = document.referrer ? new URL(document.referrer).hostname : "";
      } catch {
        // An unreadable referrer counts as a direct visit.
      }
    }
    const internal = !arriving || referrer === window.location.hostname;
    void fetch("/api/v1/visits", {
      method: "POST",
      keepalive: true,
      credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ page: path.split("/")[1] || "home", internal, referrer: internal ? "" : referrer, tag: internal ? "" : tag }),
    }).catch(() => undefined);
  }, [path]);

  return null;
}
