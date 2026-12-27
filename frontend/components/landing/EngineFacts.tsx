"use client";

import { useSiteFacts } from "@/lib/useSiteFacts";

/** Facts about the engine itself, read from the live API. Nothing here describes trading performance. */
export function EngineFacts() {
  const { meta, calibration, loading } = useSiteFacts();
  const all: { value: number | string | null; label: string }[] = [
    { value: calibration?.thresholds ?? null, label: "severity thresholds, each with a stated basis" },
    { value: calibration?.references ?? null, label: "cited references behind the methods" },
    { value: calibration ? `${calibration.reproduced}/${calibration.cases}` : null, label: "published examples handled as expected by the engine" },
    { value: meta ? `v${meta.engine_version}` : null, label: "engine version, recorded in every report" },
  ];
  const shown = loading ? all : all.filter((t) => t.value !== null);
  return (
    <dl className="grid grid-cols-2 gap-x-8 gap-y-10 self-start">
      {shown.map((t) => (
        <div key={t.label} className="flex flex-col-reverse justify-end border-t border-line-strong pt-4">
          <dt className="mt-2 text-[13px] leading-snug text-muted">{t.label}</dt>
          <dd className="fig text-[30px] font-medium leading-none tracking-[-0.03em] text-ink">{t.value === null ? <span className="ba-skeleton inline-block h-7 w-14 rounded" aria-label="Loading" /> : t.value}</dd>
        </div>
      ))}
    </dl>
  );
}
