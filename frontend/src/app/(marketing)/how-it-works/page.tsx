import { ArrowRight, Bell, Check, FileText, Globe, Lock, MessagesSquare, RefreshCw, ShieldCheck } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { CodeBlock } from "@/components/ui/copy";
import { SETUP_STEPS } from "@/components/marketing/content";
import { EMBED_SNIPPET } from "@/components/marketing/embed-snippet";
import { CtaBanner, PageHero, SectionHeading } from "@/components/marketing/sections";
import { pageMetadata } from "@/lib/seo";

export const metadata = pageMetadata({
  title: "How it works",
  description: "Paste your website address, let SiteChat learn your pages, make the chatbot your own and add it to your website with one line of code. Here's what to expect.",
  path: "/how-it-works",
});

const VISITOR_STEPS = [
  { icon: MessagesSquare, title: "Visitors ask in their own words", body: "A friendly chat button sits on your website. Visitors open it and type their question, just as they'd ask a person." },
  { icon: FileText, title: "Answers from your website", body: "The chatbot replies using only your own pages, in the tone of voice you chose, with links to the pages the answer came from." },
  { icon: ShieldCheck, title: "Honest when it doesn't know", body: "If the answer isn't on your website, it says so with your own message. You'll see the question in your list of unanswered questions." },
];

const WEBSITE_POINTS = [
  { icon: Globe, title: "Any website", body: "Whether it was made with a website builder or built by a developer, SiteChat can learn from it." },
  { icon: Lock, title: "Public pages only", body: "SiteChat only reads pages anyone can already see. Pages behind a login stay private." },
  { icon: FileText, title: "Up to 500 pages", body: "Each chatbot can learn from up to 500 pages of your website." },
];

export default function HowItWorksPage() {
  return (
    <>
      <PageHero eyebrow="How it works" title="From your website to a helpful chatbot"
        lead="No technical skills needed. Here's what happens after you paste your website address.">
        <ButtonLink href="/register" size="lg">Create your chatbot <ArrowRight className="size-4" aria-hidden /></ButtonLink>
        <ButtonLink href="/docs#getting-started" size="lg" variant="outline">Getting started guide</ButtonLink>
      </PageHero>

      {/* Setup steps */}
      <section aria-labelledby="setup-title" className="py-20 sm:py-24">
        <div className="container-page grid gap-12 lg:grid-cols-[1fr_1.4fr]">
          <div className="lg:sticky lg:top-24 lg:self-start">
            <SectionHeading id="setup-title" align="left" eyebrow="Getting set up" title="Live on your website in a few simple steps"
              lead="Your dashboard guides you through each step and shows the progress as SiteChat learns your website." />
            <div className="mt-6 flex items-start gap-3 rounded-xl border border-line bg-surface p-4 text-sm text-slate-700">
              <Bell className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden />
              <p>You don&apos;t need to keep the page open. Close the browser and we&apos;ll email you when your chatbot is ready.</p>
            </div>
          </div>
          <ol className="relative space-y-1 before:absolute before:bottom-6 before:left-[19px] before:top-6 before:w-px before:bg-line">
            {SETUP_STEPS.map((s, i) => (
              <li key={s.title} className="relative flex gap-4 rounded-xl p-3 transition-colors hover:bg-surface">
                <span className={i === SETUP_STEPS.length - 1
                  ? "relative grid size-10 shrink-0 place-items-center rounded-full bg-brand-600 text-white ring-4 ring-white"
                  : "relative grid size-10 shrink-0 place-items-center rounded-full border border-brand-200 bg-brand-50 text-sm font-medium text-brand-700 ring-4 ring-white"}>
                  {i === SETUP_STEPS.length - 1 ? <Check className="size-5" aria-hidden /> : i + 1}
                </span>
                <div className="pt-1.5">
                  <h3 className="font-semibold text-ink">{s.title}</h3>
                  <p className="mt-1 text-sm leading-6 text-slate-600">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Your website */}
      <section aria-labelledby="website-title" className="border-y border-line bg-surface py-20 sm:py-24">
        <div className="container-page">
          <SectionHeading id="website-title" eyebrow="Your website" title="Works with the website you already have"
            lead="There's nothing to rebuild and nothing to prepare." />
          <div className="mt-12 grid gap-5 md:grid-cols-3">
            {WEBSITE_POINTS.map((p) => (
              <div key={p.title} className="rounded-2xl border border-line bg-white p-6 shadow-card">
                <p.icon className="size-5 text-brand-600" aria-hidden />
                <h3 className="mt-4 font-semibold text-ink">{p.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{p.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Visitor experience */}
      <section aria-labelledby="visitor-title" className="py-20 sm:py-24">
        <div className="container-page">
          <SectionHeading id="visitor-title" eyebrow="For your visitors" title="What your visitors see"
            lead="Quick, honest answers that come straight from your website." />
          <ol className="mt-12 grid gap-5 md:grid-cols-3">
            {VISITOR_STEPS.map((s, i) => (
              <li key={s.title} className="rounded-2xl border border-line bg-white p-6 shadow-card">
                <div className="flex items-center justify-between">
                  <s.icon className="size-5 text-brand-600" aria-hidden />
                  <span className="text-xs font-medium text-slate-400">Step {i + 1}</span>
                </div>
                <h3 className="mt-4 font-semibold text-ink">{s.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{s.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Keep fresh + install */}
      <section aria-labelledby="fresh-title" className="border-t border-line bg-surface py-20 sm:py-24">
        <div className="container-page grid gap-12 lg:grid-cols-2">
          <div>
            <SectionHeading id="fresh-title" align="left" eyebrow="Staying up to date" title="Keeps itself up to date"
              lead="When your website changes, your chatbot keeps up — automatically." />
            <ul className="mt-6 space-y-3 text-sm text-slate-700">
              {[
                "Automatic updates: every hour, every few hours, daily, weekly, or on the days and time you choose",
                "New, changed and removed pages are picked up for you",
                "Update now with one click whenever you've made a change",
                "We email you if an update doesn't go through",
              ].map((t) => <li key={t} className="flex gap-2"><RefreshCw className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden />{t}</li>)}
            </ul>
          </div>
          <div className="min-w-0">
            <h2 className="text-2xl font-semibold tracking-tight text-ink">Then add it to your website</h2>
            <p className="mt-3 text-slate-600">Copy one line of code into your website. It works on any website and won&apos;t change your website&apos;s look.</p>
            <CodeBlock code={EMBED_SNIPPET} label="Your line of code" className="mt-6" />
            <ButtonLink href="/docs#embed" variant="outline" className="mt-6">Step-by-step instructions <ArrowRight className="size-4" aria-hidden /></ButtonLink>
          </div>
        </div>
      </section>

      <CtaBanner />
    </>
  );
}
