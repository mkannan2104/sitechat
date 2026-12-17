import { ArrowRight, Check, Clock, Code, Globe, MessageSquare } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { CodeBlock } from "@/components/ui/copy";
import { HOME_FAQ, HOME_FEATURES } from "@/components/marketing/content";
import { EMBED_SNIPPET } from "@/components/marketing/embed-snippet";
import { Faq } from "@/components/marketing/faq";
import { JsonLd } from "@/components/marketing/json-ld";
import { ProductMock } from "@/components/marketing/product-mock";
import { CtaBanner, Eyebrow, FeatureCard, HeroBackdrop, SectionHeading } from "@/components/marketing/sections";
import { pageMetadata } from "@/lib/seo";
import { SITE } from "@/lib/site";

export const metadata = pageMetadata({
  title: `${SITE.name} — An AI chatbot that knows your website`,
  description: "Paste your website address and SiteChat creates a friendly chatbot that answers your visitors' questions using only your website. Add it to your site with one line of code. Free to use.",
  path: "/",
  absoluteTitle: true,
});

const STEPS = [
  { icon: Globe, title: "Paste your website address", body: "Create an account, confirm your email and enter the address of the website you want your chatbot to know." },
  { icon: Clock, title: "We learn your website", body: "SiteChat reads your pages and learns from them. Watch the progress or close the page — we'll email you when it's ready." },
  { icon: Code, title: "Add one line to your site", body: "Copy one line of code into your website. Visitors get quick answers, with links to your pages, in a chat that matches your brand." },
];

export default function HomePage() {
  const ld = [
    { "@context": "https://schema.org", "@type": "Organization", name: SITE.name, url: SITE.url, logo: `${SITE.url}/icon.svg`, description: SITE.description },
    { "@context": "https://schema.org", "@type": "WebSite", name: SITE.name, url: SITE.url, description: SITE.description, inLanguage: "en" },
    {
      "@context": "https://schema.org", "@type": "SoftwareApplication", name: SITE.name, url: SITE.url,
      applicationCategory: "BusinessApplication", operatingSystem: "Web", description: SITE.description,
      offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
    },
  ];
  return (
    <>
      <JsonLd data={ld} />

      {/* Hero */}
      <section className="relative isolate overflow-hidden">
        <HeroBackdrop />
        <div className="container-page pb-16 pt-16 text-center sm:pt-24">
          <Eyebrow><span className="size-1.5 rounded-full bg-emerald-500" aria-hidden />Free to use · Answers only from your website</Eyebrow>
          <h1 className="mx-auto mt-6 max-w-4xl text-balance text-4xl font-semibold tracking-tight text-ink sm:text-6xl">
            Turn your website into an AI assistant that <span className="text-brand-600">only tells the truth</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-pretty text-lg leading-8 text-slate-600">
            Paste your website address. SiteChat learns from your pages and gives you a chatbot that answers visitors using only your website — showing where each answer came from, and saying so honestly when it doesn&apos;t know.
          </p>
          <div className="mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <ButtonLink href="/register" size="lg" className="w-full sm:w-auto">Create your chatbot <ArrowRight className="size-4" aria-hidden /></ButtonLink>
            <ButtonLink href="/how-it-works" size="lg" variant="outline" className="w-full sm:w-auto">See how it works</ButtonLink>
          </div>
          <ul className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-sm text-slate-600">
            {["Free to use", "One line of code to install", "Keeps itself up to date"].map((t) => (
              <li key={t} className="inline-flex items-center gap-1.5"><Check className="size-4 text-emerald-600" aria-hidden />{t}</li>
            ))}
          </ul>
        </div>
        <div className="container-page pb-20">
          <ProductMock />
        </div>
      </section>

      {/* Features */}
      <section aria-labelledby="features-title" className="border-t border-line bg-surface py-20 sm:py-24">
        <div className="container-page">
          <SectionHeading id="features-title" eyebrow="Features" title="Everything you need for a website assistant you can trust"
            lead="From learning your website to showing what visitors ask, SiteChat takes care of it all for you." />
          <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {HOME_FEATURES.map((f) => <FeatureCard key={f.title} icon={f.icon} title={f.title}>{f.body}</FeatureCard>)}
          </div>
          <div className="mt-10 text-center">
            <ButtonLink href="/features" variant="outline">Explore all features <ArrowRight className="size-4" aria-hidden /></ButtonLink>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section aria-labelledby="steps-title" className="py-20 sm:py-24">
        <div className="container-page">
          <SectionHeading id="steps-title" eyebrow="How it works" title="Live on your site in three steps"
            lead="Nothing to prepare and nothing to write. Your website already has the answers." />
          <ol className="mt-14 grid gap-6 md:grid-cols-3">
            {STEPS.map((s, i) => (
              <li key={s.title} className="relative rounded-2xl border border-line bg-white p-6 shadow-card">
                <div className="flex items-center gap-3">
                  <span className="grid size-9 place-items-center rounded-full bg-brand-600 text-sm font-medium text-white">{i + 1}</span>
                  <s.icon className="size-5 text-brand-600" aria-hidden />
                </div>
                <h3 className="mt-5 text-lg font-semibold text-ink">{s.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{s.body}</p>
              </li>
            ))}
          </ol>
          <div className="mt-10 text-center">
            <ButtonLink href="/how-it-works" variant="ghost">See how it works <ArrowRight className="size-4" aria-hidden /></ButtonLink>
          </div>
        </div>
      </section>

      {/* Snippet */}
      <section aria-labelledby="embed-title" className="border-y border-line bg-surface py-20 sm:py-24">
        <div className="container-page grid items-center gap-12 lg:grid-cols-2">
          <div>
            <SectionHeading id="embed-title" align="left" eyebrow="Install" title="One line of code. Any website."
              lead="Copy one line into your website and the chatbot appears. It won't slow down or change your website's look, and answers appear as they're written." />
            <ul className="mt-6 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
              {["Works on any website", "Works with website builders", "Won't change your website's look", "Matches your brand colour", "Choose which websites can show it", "Speaks in your tone of voice"].map((t) => (
                <li key={t} className="flex items-center gap-2"><Check className="size-4 text-brand-600" aria-hidden />{t}</li>
              ))}
            </ul>
            <ButtonLink href="/docs#embed" variant="outline" className="mt-8">How to add it <ArrowRight className="size-4" aria-hidden /></ButtonLink>
          </div>
          <div className="min-w-0">
            <CodeBlock code={EMBED_SNIPPET} label="Your line of code" className="shadow-pop" />
            <p className="mt-3 flex items-center gap-2 text-[13px] text-muted">
              <MessageSquare className="size-4" aria-hidden />Your dashboard gives you this line, ready to copy and paste.
            </p>
          </div>
        </div>
      </section>

      <Faq items={HOME_FAQ} lead="Short answers to what people ask first." />
      <CtaBanner />
    </>
  );
}
