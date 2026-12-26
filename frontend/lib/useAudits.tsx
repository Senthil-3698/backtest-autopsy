"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, type AnalysisSummary } from "./api";

interface AuditsState { list: AnalysisSummary[] | null; error: string | null; reload: () => Promise<void> }

const Ctx = createContext<AuditsState>({ list: null, error: null, reload: async () => undefined });

/** The visitor's audits, loaded once for the whole workspace and shared by the top bar, the
 * overview, My Audits, Reports and the laboratories. Refreshes every 3 s while an audit runs. */
export function AuditsProvider({ children }: { children: ReactNode }) {
  const [list, setList] = useState<AnalysisSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(async () => {
    try {
      setList(await api.analyses());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => { void reload(); }, [reload]);
  useEffect(() => {
    if (!list?.some(isActive)) return;
    const t = setTimeout(reload, 3000);
    return () => clearTimeout(t);
  }, [list, reload]);
  const value = useMemo(() => ({ list, error, reload }), [list, error, reload]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useAudits = () => useContext(Ctx);

export const isActive = (a: AnalysisSummary) => a.status === "queued" || a.status === "running";

/** The audit a laboratory opens by default: the visitor's own data first, a demo run otherwise. */
export function defaultAudit(list: AnalysisSummary[]): AnalysisSummary | undefined {
  return list.find((a) => a.status === "completed" && !a.synthetic) ?? list.find((a) => a.status === "completed");
}

export const plainName = (name: string) => name.replace(/^Synthetic:\s*/i, "");
