import { ArrowLeft } from "lucide-react";
import { Logo } from "@/components/AppShell";
import { Button } from "@/components/ui";

export const metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col bg-bg text-ink">
      <header className="mx-auto flex h-16 w-full max-w-[1240px] items-center px-5 sm:px-8"><Logo /></header>
      <main id="main" className="ba-grid flex flex-1 items-center border-t border-line">
        <div className="mx-auto w-full max-w-[1240px] px-5 pb-24 sm:px-8">
          <p className="fig text-[15px] text-accent">404</p>
          <h1 className="mt-3 max-w-xl text-[34px] font-semibold leading-tight tracking-[-0.025em] sm:text-[44px]">This page does not exist</h1>
          <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-muted">The link may be mistyped, or the page may have moved. Shared report links have their own address and expire after a set time.</p>
          <div className="mt-8 flex flex-wrap gap-2.5"><Button href="/" size="lg"><ArrowLeft className="size-4" strokeWidth={1.75} aria-hidden />Home</Button><Button href="/overview" size="lg" variant="ghost">Open dashboard</Button></div>
        </div>
      </main>
    </div>
  );
}
