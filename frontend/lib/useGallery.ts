"use client";

import { useEffect, useState } from "react";
import type { GallerySample } from "@/components/landing/SampleGallery";

let pending: Promise<Record<string, GallerySample>> | null = null;

/** Precomputed engine results for the synthetic samples (public/gallery.json), by sample id. */
export function useGallery(): Record<string, GallerySample> {
  const [g, setG] = useState<Record<string, GallerySample>>({});
  useEffect(() => {
    let live = true;
    pending ??= fetch("/gallery.json").then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((d: { samples: GallerySample[] }) => Object.fromEntries(d.samples.map((s) => [s.id, s])));
    pending.then((d) => { if (live) setG(d); }).catch(() => { pending = null; }); // the cards work without previews
    return () => { live = false; };
  }, []);
  return g;
}
