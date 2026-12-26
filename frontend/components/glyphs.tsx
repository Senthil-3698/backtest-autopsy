/** Laboratory marks. Each is a miniature of the chart that laboratory is built around, drawn on a
 * 20-unit grid in currentColor with one lime detail: the thing that laboratory looks for. */

export type LabId = "analytics" | "risk" | "robustness" | "bias" | "ml" | "data";

const HI = "var(--accent)";

const ART: Record<LabId, React.ReactNode> = {
  // equity path and its running peak
  analytics: <><path d="M2.5 15.5 6 11l3 2.5L13 7l1.8 2L17.5 4.5" /><path d="M13 3.6h4.5" stroke={HI} /><path d="M2.5 18h15" opacity=".45" /></>,
  // return distribution with the loss tail marked
  risk: <><path d="M2.5 16.5c4 0 4.3-12 7.5-12s3.5 12 7.5 12" /><path d="M5.9 17V13.4M4 17v-1.2" stroke={HI} strokeWidth="1.9" /><path d="M2.5 18h15" opacity=".45" /></>,
  // parameter grid with the audited cell
  robustness: <><path d="M2.8 2.8h4v4h-4zM8 2.8h4v4H8zM13.2 2.8h4v4h-4zM2.8 8h4v4h-4zM13.2 8h4v4h-4zM2.8 13.2h4v4h-4zM8 13.2h4v4H8zM13.2 13.2h4v4h-4z" /><path d="M8 8h4v4H8z" fill={HI} stroke={HI} /></>,
  // reticle over one data point
  bias: <><circle cx="10" cy="10" r="6" /><path d="M10 1.8v3.4M10 14.8v3.4M1.8 10h3.4M14.8 10h3.4" /><circle cx="10" cy="10" r="1.7" fill={HI} stroke="none" /></>,
  // prediction against outcome
  ml: <><path d="M3 17V3M3 17h14" opacity=".45" /><path d="M5 14.5 16 5.5" stroke={HI} /><path d="M6.5 10.8h.01M9 13.4h.01M10.2 8.2h.01M13 10.2h.01M14 4.6h.01M7.6 14.6h.01" strokeWidth="2.2" /></>,
  // file rows with a verified hash row
  data: <><path d="M3 4.5h14M3 8.5h14M3 16.5h14" /><path d="M3 12.5h5.5M11 12.6l1.7 1.7 3.6-3.6" stroke={HI} /></>,
};

export function LabGlyph({ id, className = "size-4" }: { id: LabId; className?: string }) {
  return (
    <svg viewBox="0 0 20 20" className={`shrink-0 ${className}`} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {ART[id]}
    </svg>
  );
}

/** Product mark: an equity line cut open for inspection. */
export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 28 28" className={`shrink-0 ${className}`} fill="none" aria-hidden>
      <rect x=".5" y=".5" width="27" height="27" rx="5" fill="var(--panel)" stroke="var(--line-strong)" />
      <path d="M5 19.5 9 15l3 2.2" stroke="var(--ink)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="m16 12.8 2.8 1.7L23 8.2" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M15.6 5 12.4 23" stroke="var(--accent)" strokeWidth="1.4" strokeLinecap="round" strokeDasharray="2.2 2.4" />
    </svg>
  );
}
