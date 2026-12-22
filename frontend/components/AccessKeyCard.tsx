"use client";

import { Check, Copy, Eye, EyeOff, KeyRound, LogIn, RefreshCw } from "lucide-react";
import { useState } from "react";
import { api, type AccessKey } from "@/lib/api";
import { Button, Card, ErrorBox } from "./ui";

/** Cross-device access without accounts: the browser's private key can be shown, used on another
 * device, or replaced (which revokes every copy of the old key). */
export function AccessKeyCard({ onChanged }: { onChanged?: () => void }) {
  const [key, setKey] = useState<AccessKey | null>(null);
  const [shown, setShown] = useState(false);
  const [copied, setCopied] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      await fn();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const reveal = () => run(async () => {
    setKey(await api.revealKey());
    setShown(true);
  });
  const copy = async () => {
    if (!key) return;
    try {
      await navigator.clipboard.writeText(key.key);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setErr("Copying is blocked in this browser. Select the key and copy it manually.");
    }
  };
  const use = () => run(async () => {
    const r = await api.useKey(input.trim());
    setInput("");
    setKey(null);
    setShown(false);
    setMsg(`This browser now uses that key: ${r.analyses} audit${r.analyses === 1 ? "" : "s"} and ${r.datasets} file${r.datasets === 1 ? "" : "s"}.`);
    onChanged?.();
  });
  const rotate = () => {
    if (!window.confirm("Replace your access key? The current key stops working at once, on every device that uses it. This browser switches to the new key.")) return;
    run(async () => {
      setKey(await api.rotateKey());
      setShown(true);
      setMsg("Your access key has been replaced. Other devices need the new key.");
      onChanged?.();
    });
  };

  const valid = /^[A-Za-z0-9_-]{40,64}$/.test(input.trim());

  return (
    <Card title="Access on another device" icon={KeyRound} className="lg:col-span-2">
      <div className="grid gap-6 lg:grid-cols-2 lg:gap-8">
        <div className="space-y-4">
          <p className="text-[13.5px] leading-relaxed text-muted">
            There are no accounts. Your audits are tied to a private key kept in this browser. Use the same key on another device to see the same audits.
            Anyone with the key can open and delete your audits, so keep it private.
          </p>
          {key && (
            <div className="flex items-center gap-2 rounded-lg border border-line bg-panel2 px-3 py-2">
              <code className="num min-w-0 flex-1 truncate text-[13px]" aria-label="Your access key">{shown ? key.key : "•".repeat(32)}</code>
              <button type="button" onClick={() => setShown(!shown)} aria-label={shown ? "Hide key" : "Show key"} className="inline-flex size-8 items-center justify-center rounded-md text-subtle hover:bg-panel hover:text-ink">
                {shown ? <EyeOff className="size-4" strokeWidth={1.75} aria-hidden /> : <Eye className="size-4" strokeWidth={1.75} aria-hidden />}
              </button>
              <button type="button" onClick={copy} aria-label="Copy key" className="inline-flex size-8 items-center justify-center rounded-md text-subtle hover:bg-panel hover:text-ink">
                {copied ? <Check className="size-4 text-ok" strokeWidth={1.75} aria-hidden /> : <Copy className="size-4" strokeWidth={1.75} aria-hidden />}
              </button>
            </div>
          )}
          <div className="flex flex-wrap gap-3">
            {!key && <Button variant="ghost" icon={Eye} onClick={reveal} disabled={busy}>Show my access key</Button>}
            <Button variant="ghost" icon={RefreshCw} onClick={rotate} disabled={busy}>Replace key</Button>
          </div>
        </div>
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (valid) use(); }}>
          <label htmlFor="use-key" className="block text-[13.5px] font-medium">Use a key from another device</label>
          <input id="use-key" value={input} onChange={(e) => setInput(e.target.value)} autoComplete="off" spellCheck={false} placeholder="Paste the access key"
            className="num w-full rounded-lg border border-line-strong bg-panel px-3 py-2 text-[13.5px] focus:border-accent focus:outline-none" />
          <p className="text-[12.5px] text-muted">This browser then shows that key&apos;s audits instead of its own. Save this browser&apos;s key first if you want to come back to it.</p>
          <Button type="submit" icon={LogIn} disabled={!valid || busy}>Use this key</Button>
        </form>
      </div>
      {err && <div className="mt-5"><ErrorBox>{err}</ErrorBox></div>}
      {msg && <p role="status" className="mt-5 text-[13.5px] text-ok">{msg}</p>}
    </Card>
  );
}
