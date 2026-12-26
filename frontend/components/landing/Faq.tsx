import { Plus } from "lucide-react";
import { FAQ } from "@/lib/landing";

export function Faq() {
  return (
    <div className="divide-y divide-line border-y border-line">
      {FAQ.map((f, i) => (
        <details key={f.q} open={i === 0} className="group">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-4 text-[15.5px] font-medium text-ink hover:text-accent [&::-webkit-details-marker]:hidden">
            {f.q}<Plus className="size-4 shrink-0 text-muted transition-transform duration-200 group-open:rotate-45" strokeWidth={1.75} aria-hidden />
          </summary>
          <p className="max-w-2xl pb-5 text-[14px] leading-relaxed text-muted">{f.a}</p>
        </details>
      ))}
    </div>
  );
}
