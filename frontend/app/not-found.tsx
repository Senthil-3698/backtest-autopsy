import { ArrowLeft, Compass } from "lucide-react";
import Link from "next/link";
import { Logo } from "@/components/AppShell";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col bg-bg text-ink">
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center px-5 sm:px-8"><Logo /></header>
      <main id="main" className="mx-auto flex w-full max-w-xl flex-1 flex-col items-center justify-center px-5 pb-24 text-center">
        <span className="flex size-12 items-center justify-center rounded-full bg-panel2 text-muted"><Compass className="size-5" strokeWidth={1.5} aria-hidden /></span>
        <p className="num mt-5 text-[13px] text-subtle">404</p>
        <h1 className="mt-1 text-[26px] font-medium tracking-[-0.02em]">This page does not exist</h1>
        <p className="mt-3 text-[14.5px] leading-relaxed text-muted">The link may be mistyped, or the page may have moved. Shared report links have their own address and expire after a set time.</p>
        <div className="mt-7 flex flex-wrap justify-center gap-2">
          <Link href="/" className="inline-flex h-10 items-center gap-2 rounded-full bg-ink px-4 text-[13.5px] font-medium text-bg hover:opacity-90"><ArrowLeft className="size-4" strokeWidth={1.75} aria-hidden />Home</Link>
          <Link href="/overview" className="inline-flex h-10 items-center rounded-full border border-line-strong px-4 text-[13.5px] text-ink hover:bg-panel2">Open dashboard</Link>
        </div>
      </main>
    </div>
  );
}
