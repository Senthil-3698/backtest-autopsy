"use client";

import { useEffect, useState } from "react";
import { api } from "./api";

export type Meta = Awaited<ReturnType<typeof api.meta>>;
export interface CalibrationCounts { thresholds: number; references: number; cases: number; reproduced: number }
export interface SiteFacts { meta: Meta | null; calibration: CalibrationCounts | null; error: boolean }

// One request per page load, shared by every component that shows a server-reported fact.
let pending: Promise<SiteFacts> | null = null;

function load(): Promise<SiteFacts> {
  pending ??= Promise.allSettled([api.meta(), api.calibration()]).then(([m, c]) => ({
    meta: m.status === "fulfilled" ? m.value : null,
    calibration: c.status === "fulfilled"
      ? { thresholds: c.value.thresholds.length, references: c.value.references.length, cases: c.value.cases.length, reproduced: c.value.cases.filter((x) => x.reproduced === true).length }
      : null,
    error: m.status === "rejected" || c.status === "rejected",
  }));
  return pending;
}

/** Limits and counts as the server reports them right now; null until loaded or if unreachable. */
export function useSiteFacts(): SiteFacts & { loading: boolean } {
  const [facts, setFacts] = useState<SiteFacts | null>(null);
  useEffect(() => {
    let live = true;
    load().then((f) => { if (live) setFacts(f); });
    return () => { live = false; };
  }, []);
  return { meta: facts?.meta ?? null, calibration: facts?.calibration ?? null, error: facts?.error ?? false, loading: facts === null };
}

/** Starts the shared meta request without rendering anything. The app shell calls this on every
 * page so the browser receives its owner cookie before its first POST: without the cookie, that
 * POST is rate limited by address, and behind the hosting proxy many visitors share an address. */
export function prefetchSiteFacts(): void {
  void load();
}
