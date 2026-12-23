import { ArrowUpRight, Ban, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { Logo } from "@/components/AppShell";
import { AutopsyShowcase } from "@/components/AutopsyShowcase";
import { FinanceBackdrop } from "@/components/FinanceBackdrop";
import { AuditLauncher } from "@/components/landing/AuditLauncher";
import { DeveloperStrip } from "@/components/landing/DeveloperStrip";
import { Faq } from "@/components/landing/Faq";
import { LabsBento } from "@/components/landing/LabsBento";
import { LandingNav } from "@/components/landing/LandingNav";
import { MetricStrip } from "@/components/landing/MetricStrip";
import { MotionRoot, SectionHead } from "@/components/landing/MotionRoot";
import { Pipeline } from "@/components/landing/Pipeline";
import { SampleGallery } from "@/components/landing/SampleGallery";

// Real checks and methods the engine runs (see the Documentation page for each definition).
const CHECKS = [
  "Deflated Sharpe ratio", "Probability of backtest overfitting", "Walk-forward analysis", "Look-ahead bias", "Survivorship bias",
  "Transaction-cost survival", "Purged cross-validation", "Stationary block bootstrap", "Point-in-time index membership", "Tail risk",
  "Delisting stress", "Parameter sensitivity", "Label overlap", "Regime dependence", "Minimum track record length", "Score rank IC",
];

const NOT = [
  "We do not execute trades or give buy or sell recommendations.",
  "Integrity labels describe evidence quality, never the probability of future profit.",
  "When a test cannot be run from your data, we say \u201cUnable to assess\u201d and explain why.",
  "Uploaded files are processed on our server, never sent to third-party or AI services, and can be deleted at any time.",
];

const ENDPOINTS: [string, string, string][] = [
  ["POST", "/api/v1/datasets", "Upload a file; get a suggested column mapping"],
  ["POST", "/api/v1/analyses", "Queue an audit with your mapping and configuration"],
  ["GET", "/api/v1/analyses/{id}", "Status, then the full result as JSON"],
  ["GET", "/api/v1/analyses/{id}/report.pdf", "The 16-section PDF report"],
  ["POST", "/api/v1/samples/{id}/run", "Audit one of the nine synthetic samples"],
];

const FOOTER_LINKS: [string, string][] = [
  ["/overview", "Dashboard"], ["/autopsy/new", "New autopsy"], ["/audits", "My audits"], ["/docs", "Methodology"], ["/settings", "Settings and data deletion"],
];

export default function Landing() {
  return (
    <MotionRoot>
      <div className="ba-studio min-h-screen overflow-x-clip bg-bg text-ink">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-panel focus:px-3 focus:py-2">Skip to content</a>
        <LandingNav />

        <main id="main">
          <section className="relative overflow-hidden" aria-labelledby="hero-title">
            <FinanceBackdrop />
            <div className="pointer-events-none absolute inset-x-0 top-0 h-[520px] bg-[radial-gradient(60%_60%_at_50%_0%,color-mix(in_srgb,var(--accent)_16%,transparent),transparent)]" aria-hidden />
            <div className="relative mx-auto max-w-6xl px-5 pb-14 pt-14 sm:px-8 sm:pt-20">
              <div className="mx-auto max-w-4xl text-center">
                <p className="ba-fade-up inline-flex items-center gap-2 rounded-full border border-line bg-panel/60 px-3 py-1 text-[12.5px] text-muted backdrop-blur">
                  <span className="relative flex size-2"><span className="ba-pulse absolute inset-0 rounded-full bg-ok" /><span className="relative size-2 rounded-full bg-ok" /></span>
                  Independent strategy auditing
                </p>
                <h1 id="hero-title" className="ba-fade-up mt-6 text-[40px] font-medium leading-[1.04] tracking-[-0.04em] text-ink sm:text-[64px]" style={{ animationDelay: "0.08s" }}>
                  Your backtest looks profitable.{" "}
                  <span className="bg-gradient-to-r from-accent via-[color-mix(in_srgb,var(--accent)_60%,var(--ink))] to-ok bg-clip-text text-transparent">But is it trustworthy?</span>
                </h1>
                <p className="ba-fade-up mx-auto mt-6 max-w-2xl text-[17px] leading-relaxed text-muted sm:text-[18px]" style={{ animationDelay: "0.16s" }}>
                  Upload the evidence behind a strategy. Every number is recalculated from your raw data, stress-tested and explained in an integrity report you can share.
                </p>
              </div>
              <div className="ba-fade-up mx-auto mt-10 max-w-4xl" style={{ animationDelay: "0.24s" }}>
                <AuditLauncher />
                <p className="mt-3 text-center text-[12.5px] text-subtle">The synthetic sample runs a live audit on labelled, generated data. No sign-up needed.</p>
              </div>
              <div className="ba-fade-up mx-auto mt-10 max-w-4xl" style={{ animationDelay: "0.32s" }}>
                <MetricStrip />
              </div>
            </div>
          </section>

          <div className="ba-marquee-wrap relative overflow-hidden border-y border-line py-3.5 [mask-image:linear-gradient(90deg,transparent,black_8%,black_92%,transparent)]" aria-label="Checks the engine runs">
            <ul className="ba-marquee flex w-max gap-8 whitespace-nowrap text-[13px] text-muted">
              {[...CHECKS, ...CHECKS].map((c, i) => (
                <li key={i} aria-hidden={i >= CHECKS.length} className="inline-flex items-center gap-2"><ShieldCheck className="size-3.5 text-accent" strokeWidth={1.75} aria-hidden />{c}</li>
              ))}
            </ul>
          </div>

          <section className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-28" aria-labelledby="report-title">
            <SectionHead eyebrow="The report" title="Inside a finished autopsy" id="report-title">
              Two real audits of synthetic strategies: one built to be robust, one built to be overfitted. Switch between them to see how the same checks reach different verdicts.
            </SectionHead>
            <div className="mt-10"><AutopsyShowcase /></div>
          </section>

          <section id="labs" className="scroll-mt-20 border-t border-line" aria-labelledby="labs-title">
            <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-28">
              <SectionHead eyebrow="Laboratories" title="Six labs, one verdict" id="labs-title">
                Each lab runs its own checks and reports them with evidence, interpretation and the limits of the test. Missing evidence lowers coverage; it is never counted as a pass.
              </SectionHead>
              <div className="mt-10"><LabsBento /></div>
            </div>
          </section>

          <section id="samples" className="scroll-mt-20 border-t border-line" aria-labelledby="samples-title">
            <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-28">
              <SectionHead eyebrow="Sample audits" title="Nine synthetic strategies, nine real verdicts" id="samples-title">
                Each dataset is generated to exhibit a different weakness, or none. The verdicts below are the engine&apos;s own output, and any of them can be run again live. None of it is real market or investment performance.
              </SectionHead>
              <div className="mt-10"><SampleGallery /></div>
            </div>
          </section>

          <section id="pipeline" className="scroll-mt-20 border-t border-line" aria-labelledby="pipeline-title">
            <div className="mx-auto grid max-w-6xl gap-10 px-5 py-20 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16 lg:py-28">
              <div className="lg:sticky lg:top-28 lg:self-start">
                <SectionHead eyebrow="How it works" title="From upload to verdict" id="pipeline-title">
                  Five stages, the same for every kind of evidence. Each stage is recorded in the report, so another person can reproduce the audit from the same file and configuration.
                </SectionHead>
              </div>
              <Pipeline />
            </div>
          </section>

          <section id="developers" className="scroll-mt-20 border-t border-line" aria-labelledby="dev-title">
            <div className="mx-auto grid max-w-6xl gap-10 px-5 py-20 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16 lg:py-28">
              <div className="min-w-0">
                <SectionHead eyebrow="For developers" title="Audit from your own pipeline" id="dev-title">
                  Everything the site does goes through a public REST API. Audits belong to the cookie the API issues, so keep it between calls. No account or API key is needed.
                </SectionHead>
                <ul className="mt-8 divide-y divide-line border-y border-line">
                  {ENDPOINTS.map(([m, p, d]) => (
                    <li key={p} className="grid gap-1 py-3 sm:grid-cols-[3.5rem_1fr]">
                      <span className="code text-[11.5px] font-semibold text-accent">{m}</span>
                      <span className="min-w-0"><code className="break-all text-[12.5px] text-ink">{p}</code><span className="mt-0.5 block text-[12.5px] text-muted">{d}</span></span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="min-w-0 lg:pt-10"><DeveloperStrip /></div>
            </div>
          </section>

          <section className="border-t border-line" aria-labelledby="principles-title">
            <div className="mx-auto grid max-w-6xl gap-10 px-5 py-20 sm:px-8 lg:grid-cols-2 lg:gap-16 lg:py-24">
              <div>
                <h2 id="principles-title" className="text-[24px] font-medium tracking-[-0.02em]">Evidence, not opinions</h2>
                <p className="mt-4 text-[14.5px] leading-relaxed text-muted">
                  Each finding carries a technical explanation, a plain-English interpretation, the numbers behind it, why it matters financially and the limits of the test. Findings are classified as Critical, High, Moderate or Low concern, No issue detected within tested scope, or Unable to assess.
                </p>
                <p className="mt-4 text-[14.5px] leading-relaxed text-muted">
                  The overall label (Strong, Conditional or Weak Evidence, High Integrity Concerns, or Insufficient Evidence) follows published rules, and every severity threshold states whether it comes from the literature or from judgement.
                </p>
                <Link href="/docs" className="mt-6 inline-flex items-center gap-1.5 text-[14px] font-medium text-accent hover:opacity-80">
                  Read the methodology <ArrowUpRight className="size-4" strokeWidth={1.75} aria-hidden />
                </Link>
              </div>
              <div>
                <h2 className="text-[24px] font-medium tracking-[-0.02em]">What we will not do</h2>
                <ul className="mt-4 divide-y divide-line border-y border-line">
                  {NOT.map((x) => (
                    <li key={x} className="flex gap-3 py-4 text-[14.5px] leading-relaxed text-muted">
                      <Ban className="mt-1 size-4 shrink-0 text-subtle" strokeWidth={1.5} aria-hidden />
                      {x}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </section>

          <section id="faq" className="scroll-mt-20 border-t border-line" aria-labelledby="faq-title">
            <div className="mx-auto grid max-w-6xl gap-10 px-5 py-20 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16 lg:py-28">
              <SectionHead eyebrow="Questions" title="Before you upload" id="faq-title">
                How your data is handled, what the samples are, and what a verdict does and does not mean.
              </SectionHead>
              <Faq />
            </div>
          </section>
        </main>

        <footer className="border-t border-line">
          <div className="mx-auto grid max-w-6xl gap-8 px-5 py-12 sm:px-8 md:grid-cols-[auto_1fr] md:gap-16">
            <div>
              <Logo />
              <nav aria-label="Footer" className="mt-5">
                <ul className="grid gap-2 text-[13.5px]">
                  {FOOTER_LINKS.map(([href, label]) => <li key={href}><Link href={href} className="text-muted hover:text-ink">{label}</Link></li>)}
                </ul>
              </nav>
            </div>
            <p className="max-w-2xl text-[12.5px] leading-relaxed text-subtle md:justify-self-end">
              Backtest Autopsy is an analytical and educational research tool. Historical and simulated results do not guarantee future performance. Integrity assessments describe the quality of the supplied backtest evidence, not the likelihood of future profitability. Nothing produced is investment advice.
            </p>
          </div>
        </footer>
      </div>
    </MotionRoot>
  );
}
