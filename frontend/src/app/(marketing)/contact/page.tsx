import Link from "next/link";
import { BookOpen, ChartColumn, Code } from "lucide-react";
import { ContactForm } from "@/components/marketing/contact-form";
import { PageHero } from "@/components/marketing/sections";
import { pageMetadata } from "@/lib/seo";

export const metadata = pageMetadata({
  title: "Contact",
  description: "Questions about SiteChat, setting up your chatbot or adding it to your website? Send us a message and we'll get back to you.",
  path: "/contact",
});

const SHORTCUTS = [
  { icon: BookOpen, title: "Getting started", body: "Create your first chatbot step by step.", href: "/docs#getting-started" },
  { icon: Code, title: "Adding it to your website", body: "Where to paste your line of code, step by step.", href: "/docs#embed" },
  { icon: ChartColumn, title: "Troubleshooting", body: "Quick fixes for the most common questions.", href: "/docs#troubleshooting" },
];

export default function ContactPage() {
  return (
    <>
      <PageHero eyebrow="Contact" title="Get in touch" lead="Have a question about SiteChat or need a hand with your setup? Send us a message and we'll reply by email." />
      <section aria-label="Contact" className="container-page grid gap-10 py-16 lg:grid-cols-[1.6fr_1fr]">
        <div className="rounded-2xl border border-line bg-white p-6 shadow-card sm:p-8">
          <ContactForm />
        </div>
        <aside aria-labelledby="shortcuts-title">
          <h2 id="shortcuts-title" className="text-base font-semibold text-ink">Looking for a quick answer?</h2>
          <p className="mt-1 text-sm text-slate-600">Many questions are already answered in our help guide.</p>
          <ul className="mt-5 space-y-3">
            {SHORTCUTS.map((s) => (
              <li key={s.href}>
                <Link href={s.href} className="flex gap-3 rounded-xl border border-line bg-white p-4 shadow-card transition-colors hover:border-brand-200 hover:bg-brand-50/40">
                  <s.icon className="mt-0.5 size-5 shrink-0 text-brand-600" aria-hidden />
                  <span>
                    <span className="block text-sm font-medium text-ink">{s.title}</span>
                    <span className="mt-0.5 block text-[13px] text-slate-600">{s.body}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </aside>
      </section>
    </>
  );
}
