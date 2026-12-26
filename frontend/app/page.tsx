import { ArrowRight, Ban, Fingerprint, KeyRound, ServerCog, Trash2 } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/AppShell";
import { LabGlyph } from "@/components/glyphs";
import { AuditLauncher } from "@/components/landing/AuditLauncher";
import { ClaimVsAudit } from "@/components/landing/ClaimVsAudit";
import { DeveloperStrip } from "@/components/landing/DeveloperStrip";
import { EngineFacts } from "@/components/landing/EngineFacts";
import { Faq } from "@/components/landing/Faq";
import { HeroTerminal } from "@/components/landing/HeroTerminal";
import { LandingNav } from "@/components/landing/LandingNav";
import { SampleCompare } from "@/components/landing/SampleCompare";
import { SampleGallery } from "@/components/landing/SampleGallery";
import { Button } from "@/components/ui";
import { FORMATS, LABS, PIPELINE } from "@/lib/landing";

// Real checks the engine runs, phrased as the question each one answers.
const INVESTIGATES: [string, [string, string][]][] = [
  ["Is it overfitted?", [["Probability of backtest overfitting", "Does the best variant stay good on the half it was not chosen on?"], ["Deflated Sharpe ratio", "Is the Sharpe still significant after counting every variant tried?"], ["Walk-forward selection", "Do re-chosen parameters keep working on the next period?"], ["Parameter sensitivity", "Is the setting on a plateau or a lucky spike?"]]],
  ["Is it biased?", [["Look-ahead", "Did a decision use its own future?"], ["Survivorship", "Are failed or delisted securities missing?"], ["Point-in-time membership", "Was each stock in the index when it was used?"], ["Label overlap and leakage", "Do ML features or folds see the answer?"]]],
  ["Is it realistic?", [["Transaction-cost survival", "How much extra cost turns the profit to zero?"], ["Execution delay and fills", "Were the fills possible at those prices and times?"], ["Position overlap", "Did the stated capital allow every open position?"], ["Corporate actions", "Could a split be posing as a return?"]]],
  ["Is it fragile?", [["Tail risk", "How bad are the worst days, and how often?"], ["Profit concentration", "How few trades carry the whole result?"], ["Regime dependence", "Does it only work in one kind of market?"], ["Track record length", "Is there enough history to believe the Sharpe?"]]],
];

const NOT = [
  "Execute trades, or give buy or sell recommendations.",
  "Present an integrity label as a probability of future profit.",
  "Count a check that could not run as a pass. It is reported as Unable to assess, with the reason.",
];

const PRIVACY = [
  { icon: ServerCog, title: "Processed on our server", body: "Files are uploaded to the Backtest Autopsy server for analysis. They are never sent to third-party or AI services." },
  { icon: KeyRound, title: "Private to your browser", body: "There are no accounts. A private key in your browser owns your audits, and you can carry it to another device." },
  { icon: Trash2, title: "Deleted on your word", body: "Delete one file or everything at any time. Raw files and results also expire after the periods the server states." },
];

const ENDPOINTS: [string, string, string][] = [
  ["POST", "/api/v1/datasets", "Upload a file; get a suggested column mapping"],
  ["POST", "/api/v1/analyses", "Queue an audit with your mapping and configuration"],
  ["GET", "/api/v1/analyses/{id}", "Status, then the full result as JSON"],
  ["GET", "/api/v1/analyses/{id}/report.pdf", "The 16-section PDF report"],
  ["POST", "/api/v1/samples/{id}/run", "Audit one of the nine synthetic samples"],
];

const FOOTER_LINKS: [string, string][] = [["/overview", "Overview"], ["/autopsy/new", "New autopsy"], ["/audits", "My audits"], ["/reports", "Reports"], ["/docs", "Documentation"], ["/settings", "Settings and data deletion"]];

const WRAP = "mx-auto w-full max-w-[1240px] px-5 sm:px-8";

function Heading({ id, title, children }: { id: string; title: string; children?: ReactNode }) {
  return (
    <div className="grid gap-x-12 gap-y-4 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end">
      <h2 id={id} className="max-w-2xl text-balance text-[30px] font-semibold leading-[1.1] tracking-[-0.03em] text-ink sm:text-[42px]">{title}</h2>
      {children && <p className="max-w-xl text-[15.5px] leading-relaxed text-muted">{children}</p>}
    </div>
  );
}

function Section({ id, title, intro, children, tone = "" }: { id: string; title: string; intro?: ReactNode; children: ReactNode; tone?: string }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={`scroll-mt-16 border-t border-line ${tone}`}>
      <div className={`${WRAP} py-16 sm:py-24`}>
        <Heading id={`${id}-title`} title={title}>{intro}</Heading>
        <div className="mt-10 sm:mt-14">{children}</div>
      </div>
    </section>
  );
}

export default function Landing() {
  return (
    <div className="min-h-screen overflow-x-clip bg-bg text-ink">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-panel focus:px-3 focus:py-2">Skip to content</a>
      <LandingNav />
      <main id="main">
        <section aria-labelledby="hero-title" className="relative">
          <div className="ba-grid absolute inset-x-0 bottom-0 top-0 [mask-image:linear-gradient(transparent,black_55%)]" aria-hidden />
          <div className={`${WRAP} relative pb-16 pt-12 sm:pb-24 sm:pt-20`}>
            <div className="grid gap-x-12 gap-y-7 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end">
              <h1 id="hero-title" className="text-balance text-[42px] font-semibold leading-[1.02] tracking-[-0.04em] sm:text-[64px]">Your backtest looks profitable. Prove that it deserves to be.</h1>
              <div className="lg:pb-2">
                <p className="max-w-lg text-[17px] leading-relaxed text-muted">Independent quantitative audits that expose overfitting, hidden biases, unrealistic assumptions and fragile trading strategies.</p>
                <div className="mt-6 flex flex-wrap gap-2.5">
                  <Button href="/autopsy/new" size="lg">Run your first autopsy<ArrowRight className="size-4" strokeWidth={2} aria-hidden /></Button>
                  <a href="#labs" className="inline-flex h-11 items-center rounded-md border border-line-strong bg-panel px-5 text-[14.5px] font-semibold text-ink hover:bg-panel2">Explore the laboratories</a>
                </div>
              </div>
            </div>
            <div className="mt-12 sm:mt-16"><HeroTerminal /></div>
          </div>
        </section>

        <Section id="problem" title="A backtest shows you what worked. It cannot tell you why." intro="Try enough variants and one of them will look excellent. Leave out costs, delisted stocks or the date a figure was published, and it will look better still. None of that appears in the equity curve.">
          <ClaimVsAudit />
        </Section>

        <Section id="investigates" title="Four questions every strategy has to answer" tone="bg-bg2" intro="Each check returns its evidence, a plain-English reading, why it matters financially and the limits of the test.">
          <div className="grid gap-x-10 gap-y-12 sm:grid-cols-2 lg:grid-cols-4">
            {INVESTIGATES.map(([q, items]) => (
              <div key={q}>
                <h3 className="border-b-2 border-accent pb-3 text-[18px] font-semibold tracking-[-0.01em] text-ink">{q}</h3>
                <dl className="divide-y divide-line">{items.map(([k, v]) => <div key={k} className="py-3.5"><dt className="text-[14px] font-medium text-ink">{k}</dt><dd className="mt-1 text-[13.5px] leading-relaxed text-muted">{v}</dd></div>)}</dl>
              </div>
            ))}
          </div>
        </Section>

        <Section id="labs" title="Six laboratories, one verdict" intro="Every laboratory runs its own checks. Missing evidence lowers coverage; it is never counted as a pass.">
          <div className="grid overflow-hidden rounded-[var(--radius-card)] border border-line bg-panel sm:grid-cols-2 lg:grid-cols-3">
            {LABS.map((lab) => (
              <article key={lab.id} className="group relative -mb-px -mr-px flex flex-col border-b border-r border-line p-6 transition-colors hover:bg-panel2/50 sm:p-7">
                <LabGlyph id={lab.id} className="size-11 text-muted transition-colors group-hover:text-ink [&_*]:[stroke-width:1]" />
                <h3 className="mt-7 text-[18px] font-semibold tracking-[-0.01em] text-ink">{lab.title}</h3>
                <p className="mt-2 text-[14px] leading-relaxed text-muted">{lab.body}</p>
                <ul className="mt-5 space-y-1.5 text-[13px] text-muted" aria-label={`${lab.title} checks`}>{lab.checks.map((c) => <li key={c} className="flex gap-2.5"><span className="mt-[9px] h-px w-2.5 shrink-0 bg-subtle" aria-hidden />{c}</li>)}</ul>
                {lab.href && <Link href={lab.href} className="mt-6 inline-flex items-center gap-1.5 pt-1 text-[13.5px] font-medium text-accent hover:underline">Open laboratory<span className="sr-only">: {lab.title}</span></Link>}
              </article>
            ))}
          </div>
        </Section>

        <Section id="samples" title="Same checks, different verdicts" tone="bg-bg2" intro="Nine synthetic strategies, each generated to show a different weakness, or none. Put any two next to each other, then run one live.">
          <SampleCompare />
          <h3 className="mb-5 mt-16 text-[22px] font-semibold tracking-[-0.02em] text-ink">All nine sample audits</h3>
          <SampleGallery />
        </Section>

        <Section id="workflow" title="From file to verdict in five stages" intro="The stages are the same for every kind of evidence, and each one is recorded in the report.">
          <ol className="grid gap-y-0 lg:grid-cols-5 lg:gap-x-6">
            {PIPELINE.map((p, i) => (
              <li key={p.title} className="relative grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-4 pb-8 last:pb-0 lg:block lg:pb-0">
                <span className="absolute bottom-0 left-[17px] top-9 w-px bg-line-strong lg:left-9 lg:right-[-1.5rem] lg:top-[17px] lg:h-px lg:w-auto" aria-hidden hidden={i === PIPELINE.length - 1} />
                <span className="fig relative flex size-9 items-center justify-center rounded border border-accent bg-bg text-[14px] font-medium text-accent" aria-hidden>{i + 1}</span>
                <div><h3 className="pt-1.5 text-[16px] font-semibold text-ink lg:mt-5 lg:pt-0">{p.title}</h3><p className="mt-2 text-[13.5px] leading-relaxed text-muted">{p.body}</p></div>
              </li>
            ))}
          </ol>
        </Section>

        <Section id="platforms" title="Bring the export you already have" tone="bg-bg2" intro="Platform exports are recognised and converted when you upload them. Every excluded row is counted in the report.">
          <dl className="divide-y divide-line border-y border-line">
            {["tradingview", "quantconnect", "metatrader5", "generic"].map((k) => {
              const [name, detail] = FORMATS[k].label.split(": ");
              return <div key={k} className="grid gap-x-10 gap-y-1 py-5 md:grid-cols-[240px_200px_minmax(0,1fr)]"><dt className="text-[18px] font-semibold tracking-[-0.01em] text-ink">{name}</dt><dd className="fig pt-1 text-[13px] text-muted">{detail ?? "Any column names"}</dd><dd className="max-w-xl text-[14px] leading-relaxed text-muted">{FORMATS[k].help}</dd></div>;
            })}
          </dl>
        </Section>

        <Section id="methodology" title="Methods you can check, results you can rebuild" intro="Every severity threshold says whether it comes from a published paper or from documented judgement. The same file, configuration and seed give the same audit.">
          <div className="grid gap-x-16 gap-y-12 lg:grid-cols-2">
            <EngineFacts />
            <div>
              <h3 className="flex items-center gap-2.5 text-[16px] font-semibold text-ink"><Fingerprint className="size-5 text-accent" strokeWidth={1.5} aria-hidden />Recorded in every report</h3>
              <ul className="mt-4 divide-y divide-line border-y border-line text-[14px] text-muted">
                {["SHA-256 fingerprint of the uploaded file", "Hash of the full audit configuration", "Engine and calibration version", "Seed of every random routine", "Rows excluded, and why", "What could not be verified"].map((x) => <li key={x} className="py-2.5">{x}</li>)}
              </ul>
              <Link href="/docs" className="mt-5 inline-block text-[14px] font-medium text-accent hover:underline">Read the methodology</Link>
            </div>
          </div>
        </Section>

        <Section id="developers" title="Audit from your own pipeline" tone="bg-bg2" intro="Everything the site does goes through a public REST API. Audits belong to the cookie the API issues, so keep it between calls. No account or API key is needed.">
          <div className="grid gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
            <ul className="divide-y divide-line border-y border-line lg:self-start">
              {ENDPOINTS.map(([m, p, d]) => <li key={p} className="grid grid-cols-[3.25rem_minmax(0,1fr)] gap-x-2 py-3"><span className="code pt-0.5 text-[12px] font-semibold text-accent">{m}</span><span className="min-w-0"><code className="break-all text-[13px] text-ink">{p}</code><span className="mt-0.5 block text-[13px] text-muted">{d}</span></span></li>)}
            </ul>
            <div className="min-w-0"><DeveloperStrip /></div>
          </div>
        </Section>

        <Section id="privacy" title="Your strategy stays yours">
          <div className="grid gap-x-10 gap-y-8 md:grid-cols-3">
            {PRIVACY.map(({ icon: Icon, title, body }) => <div key={title} className="border-t border-line-strong pt-5"><Icon className="size-5 text-accent" strokeWidth={1.5} aria-hidden /><h3 className="mt-4 text-[16px] font-semibold text-ink">{title}</h3><p className="mt-2 text-[14px] leading-relaxed text-muted">{body}</p></div>)}
          </div>
          <div className="mt-14 grid gap-x-12 gap-y-5 rounded-[var(--radius-card)] border border-line bg-panel p-6 sm:p-8 md:grid-cols-[220px_minmax(0,1fr)]">
            <h3 className="text-[18px] font-semibold tracking-[-0.01em]">What we will not do</h3>
            <ul className="space-y-3">{NOT.map((x) => <li key={x} className="flex gap-3 text-[14.5px] leading-relaxed text-muted"><Ban className="mt-1 size-4 shrink-0 text-subtle" strokeWidth={1.75} aria-hidden />{x}</li>)}</ul>
          </div>
        </Section>

        <section id="faq" aria-labelledby="faq-title" className="scroll-mt-16 border-t border-line bg-bg2">
          <div className={`${WRAP} grid gap-x-16 gap-y-8 py-16 sm:py-24 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]`}>
            <h2 id="faq-title" className="text-[30px] font-semibold leading-[1.1] tracking-[-0.03em] sm:text-[42px]">Before you upload</h2>
            <Faq />
          </div>
        </section>

        <section id="launch" aria-labelledby="launch-title" className="relative scroll-mt-16 border-t border-line">
          <div className="ba-grid absolute inset-0" aria-hidden />
          <div className={`${WRAP} relative py-20 sm:py-28`}>
            <h2 id="launch-title" className="max-w-3xl text-balance text-[36px] font-semibold leading-[1.05] tracking-[-0.035em] sm:text-[56px]">Don&apos;t trust the backtest. Audit it.</h2>
            <p className="mb-10 mt-5 max-w-xl text-[16px] leading-relaxed text-muted">Pick the evidence you have. No sign-up is needed, and the synthetic sample runs a live audit on labelled, generated data.</p>
            <AuditLauncher />
          </div>
        </section>
      </main>

      <footer className="border-t border-line bg-bg2">
        <div className={`${WRAP} grid gap-10 py-12 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]`}>
          <div>
            <Logo />
            <nav aria-label="Footer" className="mt-6"><ul className="grid grid-cols-2 gap-x-6 gap-y-2 text-[13.5px]">{FOOTER_LINKS.map(([href, label]) => <li key={href}><Link href={href} className="text-muted hover:text-ink">{label}</Link></li>)}</ul></nav>
          </div>
          <p className="max-w-2xl text-[13px] leading-relaxed text-muted md:justify-self-end">Backtest Autopsy is an analytical and educational research tool. Historical and simulated results do not guarantee future performance. Integrity assessments describe the quality of the supplied backtest evidence, not the likelihood of future profitability. Nothing produced is investment advice.</p>
        </div>
      </footer>
    </div>
  );
}
