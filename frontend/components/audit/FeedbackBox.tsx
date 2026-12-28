"use client";

import { ThumbsDown, ThumbsUp } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Card, ErrorBox, Field, inputCls } from "@/components/ui";
import { api } from "@/lib/api";

const MAX = 1000;

/** One optional question at the end of a visitor's own report. Nothing is sent until they press Send. */
export function FeedbackBox({ id, alreadySent }: { id: string; alreadySent: boolean }) {
  const [enabled, setEnabled] = useState(false);
  const [useful, setUseful] = useState<boolean | null>(null);
  const [message, setMessage] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [err, setErr] = useState<string | null>(null);
  const thanks = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (alreadySent) return;
    let stop = false;
    // A public demo stores nothing from visitors, so it does not ask.
    api.meta().then((m) => { if (!stop) setEnabled(!m.demo_mode); }).catch(() => undefined);
    return () => { stop = true; };
  }, [alreadySent]);
  // The form is gone after sending, so move keyboard and screen-reader focus to the confirmation.
  useEffect(() => { if (state === "sent") thanks.current?.focus(); }, [state]);

  if (alreadySent || !enabled) return null;
  if (state === "sent")
    return <p ref={thanks} tabIndex={-1} role="status" className="mt-6 rounded-[var(--radius-card)] border border-line bg-panel px-4 py-4 text-[13.5px] text-ink outline-none sm:px-5">Thank you. Your feedback was sent.</p>;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (useful === null) return;
    setState("sending");
    setErr(null);
    try {
      await api.sendFeedback(id, useful, message);
      setState("sent");
    } catch (x) {
      setErr((x as Error).message);
      setState("idle");
    }
  };
  const choice = (value: boolean, label: string, Icon: typeof ThumbsUp) => (
    <button type="button" aria-pressed={useful === value} onClick={() => setUseful(value)}
      className={`inline-flex h-9 items-center gap-2 rounded-md border px-3.5 text-[13px] font-medium transition-colors ${useful === value ? "border-accent bg-accent-soft text-ink" : "border-line-strong text-muted hover:text-ink"}`}>
      <Icon className="size-4" strokeWidth={1.75} aria-hidden />{label}
    </button>
  );
  return (
    <Card title="Was this report useful?" className="mt-6">
      <form onSubmit={submit} className="space-y-4">
        <div role="group" aria-label="Was this report useful?" className="flex gap-2">{choice(true, "Yes", ThumbsUp)}{choice(false, "No", ThumbsDown)}</div>
        {useful !== null && (
          <>
            <Field label="What is missing or confusing? (optional)" hint="Please leave out personal or strategy details. Your answer is stored without your audit or browser attached, so it cannot be deleted on request later. It is removed after a year.">
              <textarea value={message} onChange={(e) => setMessage(e.target.value)} maxLength={MAX} rows={3} className={`${inputCls} h-auto min-h-20 resize-y py-2 leading-relaxed`} />
            </Field>
            {err && <ErrorBox>{err}</ErrorBox>}
            <Button type="submit" disabled={state === "sending"}>{state === "sending" ? "Sending" : "Send feedback"}</Button>
          </>
        )}
      </form>
    </Card>
  );
}
