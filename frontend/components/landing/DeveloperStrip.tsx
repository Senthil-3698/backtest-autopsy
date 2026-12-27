"use client";

import { SITE_URL } from "@/lib/site";
import { useEffect, useState } from "react";
import { SNIPPET_LABEL, SNIPPETS, type SnippetLang } from "@/lib/landing";
import { CopyButton } from "./CopyButton";
import { TabList } from "./TabList";

const LANGS = Object.keys(SNIPPETS) as SnippetLang[];

/** Real REST calls against this site's own API: run a synthetic sample audit, wait, read the
 * verdict and download the PDF. The origin is filled in from the page being viewed. */
export function DeveloperStrip() {
  const [lang, setLang] = useState<SnippetLang>("curl");
  const [origin, setOrigin] = useState(SITE_URL);
  useEffect(() => setOrigin(window.location.origin), []);
  const code = SNIPPETS[lang].replaceAll("__ORIGIN__", origin);
  return (
    <div className="overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2.5">
        <TabList id="snippet" label="Language" value={lang} onChange={setLang} items={LANGS.map((l) => ({ value: l, label: SNIPPET_LABEL[l] }))} />
        <CopyButton text={code} label="Copy code" />
      </div>
      <div id="snippet-panel" role="tabpanel" aria-labelledby={`snippet-tab-${lang}`}>
        <pre className="code overflow-x-auto p-4 text-[12.5px] leading-[1.7] text-muted sm:p-5" tabIndex={0} aria-label={`${SNIPPET_LABEL[lang]} example`}><code>{code}</code></pre>
      </div>
    </div>
  );
}
