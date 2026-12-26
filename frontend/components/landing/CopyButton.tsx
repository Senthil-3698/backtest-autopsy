"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";

/** Copies text to the clipboard and says so (visibly and to screen readers). */
export function CopyButton({ text, label = "Copy", className = "" }: { text: string; label?: string; className?: string }) {
  const [state, setState] = useState<"idle" | "done" | "failed">("idle");
  useEffect(() => {
    if (state === "idle") return;
    const t = setTimeout(() => setState("idle"), 1800);
    return () => clearTimeout(t);
  }, [state]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("done");
    } catch {
      setState("failed");
    }
  };
  return (
    <button type="button" onClick={copy}
      className={`inline-flex h-8 items-center gap-1.5 rounded-md border border-line-strong px-3 text-[12.5px] text-muted transition-colors hover:border-line-strong hover:text-ink ${className}`}>
      {state === "done" ? <Check className="size-3.5 text-ok" strokeWidth={2} aria-hidden /> : <Copy className="size-3.5" strokeWidth={1.75} aria-hidden />}
      <span aria-live="polite">{state === "done" ? "Copied" : state === "failed" ? "Copy failed: select the text" : label}</span>
    </button>
  );
}
