"use client";

import { Check, Copy, Eye, EyeOff, LogIn, RefreshCw } from "lucide-react";
import { useState } from "react";
import { api, type AccessKey } from "@/lib/api";
import { Button, ConfirmDialog, ErrorBox, IconButton, inputCls } from "./ui";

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
  const [asking, setAsking] = useState(false);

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
  const rotate = () => run(async () => {
    setKey(await api.rotateKey());
    setShown(true);
    setMsg("Your access key has been replaced. Other devices need the new key.");
    onChanged?.();
  });

  const valid = /^[A-Za-z0-9_-]{40,64}$/.test(input.trim());

  return (
    <div className="space-y-6">
      <p className="text-[13.5px] leading-relaxed text-muted">
        There are no accounts. Your audits are tied to a private key kept in this browser. Use the same key on another device to see the same audits.
        Anyone with the key can open and delete your audits, so keep it private.
      </p>
      <div>
        <h3 className="mb-2 text-[13.5px] font-medium text-ink">This browser&apos;s key</h3>
        {key && (
          <div className="mb-3 flex items-center gap-1 rounded-md border border-line-strong bg-bg2 py-1 pl-3 pr-1">
            <code className="fig min-w-0 flex-1 truncate text-[13px] text-ink" aria-label="Your access key">{shown ? key.key : "•".repeat(32)}</code>
            <IconButton label={shown ? "Hide key" : "Show key"} icon={shown ? EyeOff : Eye} onClick={() => setShown(!shown)} />
            <IconButton label={copied ? "Copied" : "Copy key"} icon={copied ? Check : Copy} onClick={copy} />
          </div>
        )}
        <div className="flex flex-wrap gap-2">
          {!key && <Button variant="ghost" icon={Eye} onClick={reveal} disabled={busy}>Show my access key</Button>}
          <Button variant="ghost" icon={RefreshCw} onClick={() => setAsking(true)} disabled={busy}>Replace key</Button>
        </div>
      </div>
      <form className="border-t border-line pt-5" onSubmit={(e) => { e.preventDefault(); if (valid) use(); }}>
        <label htmlFor="use-key" className="mb-2 block text-[13.5px] font-medium text-ink">Use a key from another device</label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input id="use-key" value={input} onChange={(e) => setInput(e.target.value)} autoComplete="off" spellCheck={false} placeholder="Paste the access key" className={`${inputCls} fig`} />
          <Button type="submit" icon={LogIn} disabled={!valid || busy}>Use this key</Button>
        </div>
        <p className="mt-2 text-[12.5px] leading-relaxed text-muted">This browser then shows that key&apos;s audits instead of its own. Save this browser&apos;s key first if you want to come back to it.</p>
      </form>
      {err && <ErrorBox>{err}</ErrorBox>}
      {msg && <p role="status" className="text-[13.5px] text-ok">{msg}</p>}
      <ConfirmDialog onClose={() => setAsking(false)} request={asking ? {
        title: "Replace your access key?", confirm: "Replace key", run: rotate,
        body: "The current key stops working at once, on every device that uses it. This browser switches to the new key.",
      } : null} />
    </div>
  );
}
