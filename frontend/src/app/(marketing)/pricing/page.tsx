import { ArrowRight, Check } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { Faq, type FaqItem } from "@/components/marketing/faq";
import { CtaBanner, PageHero } from "@/components/marketing/sections";
import { pageMetadata } from "@/lib/seo";

export const metadata = pageMetadata({
  title: "Pricing",
  description: "SiteChat is free to use. Every feature is included — the chatbot, automatic updates, results and conversions, and full customisation.",
  path: "/pricing",
});

const INCLUDED = [
  "A chatbot that learns your website for you",
  "Answers only from your website, with links to the pages they came from",
  "Says so when it doesn't know, instead of guessing",
  "One line of code to add it to any website",
  "Automatic updates: every hour, every few hours, daily, weekly, or on the days and time you choose",
  "Results: conversations, visitors, conversions, top and unanswered questions",
  "Business type, tone of voice, your own guidance, welcome message and reply when it doesn't know",
  "Your colour and name, and a choice of which websites can show your chatbot",
  "Email alerts when your chatbot is ready or an update doesn't go through",
];

const LIMITS = [
  { label: "Chatbots per account", value: "Up to 100" },
  { label: "Pages per chatbot", value: "Up to 500" },
  { label: "Per-message fees", value: "None" },
];

const PRICING_FAQ: FaqItem[] = [
  { q: "Is SiteChat really free?", a: "Yes. There are no paid plans, no seats to count and nothing to pay per message." },
  { q: "Do I need a credit card?", a: "No. Just sign up with your email address." },
  { q: "Are there any limits?", a: "Each account can create up to 100 chatbots, and each chatbot can learn from up to 500 pages of a website." },
  { q: "Is any feature held back?", a: "No. Every feature described on this site — the chatbot, automatic updates, results, conversion tracking and customisation — is included." },
];

export default function PricingPage() {
  return (
    <>
      <PageHero eyebrow="Pricing" title="Simple, honest pricing: free" lead="SiteChat is free to use. There are no plans to compare, no seats to count and no per-message fees — every feature is included." />

      <section aria-labelledby="plan-title" className="container-page -mt-px py-20">
        <div className="mx-auto grid max-w-5xl overflow-hidden rounded-3xl border border-line bg-white shadow-pop lg:grid-cols-[1.3fr_1fr]">
          <div className="p-8 sm:p-10">
            <h2 id="plan-title" className="text-2xl font-semibold tracking-tight text-ink">Free</h2>
            <p className="mt-2 text-slate-600">Everything SiteChat does, included.</p>
            <h3 className="mt-8 text-sm font-semibold text-ink">What&apos;s included</h3>
            <ul className="mt-4 grid gap-3 text-sm text-slate-700">
              {INCLUDED.map((t) => (
                <li key={t} className="flex gap-3"><Check className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden />{t}</li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col border-t border-line bg-surface p-8 sm:p-10 lg:border-l lg:border-t-0">
            <p className="flex items-baseline gap-2">
              <span className="text-5xl font-semibold tracking-tight text-ink">$0</span>
              <span className="text-sm text-muted">forever</span>
            </p>
            <p className="mt-2 text-sm text-slate-600">No credit card needed.</p>
            <ButtonLink href="/register" size="lg" className="mt-6 w-full">Create your chatbot <ArrowRight className="size-4" aria-hidden /></ButtonLink>
            <dl className="mt-8 divide-y divide-line text-sm">
              {LIMITS.map((l) => (
                <div key={l.label} className="flex justify-between gap-4 py-3">
                  <dt className="text-slate-600">{l.label}</dt>
                  <dd className="text-right font-medium text-ink">{l.value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      <Faq items={PRICING_FAQ} title="Pricing questions" />
      <CtaBanner title="Free to use. Ready when you are." />
    </>
  );
}
