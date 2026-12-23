"use client";

import { CountUp } from "@/components/motion";
import { WORKFLOWS } from "@/lib/landing";
import { useSiteFacts } from "@/lib/useSiteFacts";

/** Facts about the auditing engine itself, read from the live API (calibration registry and meta).
 * Nothing here describes trading performance. */
export function MetricStrip() {
  const { meta, calibration, loading } = useSiteFacts();
  const tiles: { value: number | string | null; label: string; sub?: string }[] = [
    { value: WORKFLOWS.length, label: "kinds of evidence", sub: "trades, price bars, returns, ML signals" },
    { value: calibration?.thresholds ?? null, label: "severity thresholds", sub: "each with a stated basis" },
    { value: calibration?.references ?? null, label: "cited references", sub: "methods from the literature" },
    { value: calibration ? `${calibration.reproduced}/${calibration.cases}` : null, label: "published examples", sub: "reproduced by the engine" },
    { value: meta ? `v${meta.engine_version}` : null, label: "engine version", sub: "recorded in every report" },
  ];
  const shown = loading ? tiles : tiles.filter((t) => t.value !== null);
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line lg:grid-cols-5">
      {shown.map((t) => (
        <div key={t.label} className="flex flex-col-reverse justify-end bg-bg px-4 py-4 last:col-span-2 sm:px-5 lg:last:col-span-1">
          <dt className="mt-2 text-[12.5px] leading-snug text-muted"><span className="text-ink/90">{t.label}</span>{t.sub && <span className="block text-subtle">{t.sub}</span>}</dt>
          <dd className="num text-[24px] font-medium leading-none tracking-[-0.03em] text-ink sm:text-[26px]">
            {t.value === null ? <span className="ba-skeleton inline-block h-6 w-12 rounded" aria-label="Loading" /> : typeof t.value === "number" ? <CountUp value={t.value} /> : t.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
