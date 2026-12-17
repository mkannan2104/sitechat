import { ChevronDown } from "lucide-react";
import { JsonLd } from "./json-ld";
import { SectionHeading } from "./sections";

export type FaqItem = { q: string; a: string };

/** Accessible FAQ built on <details>; also emits FAQPage structured data. */
export function Faq({ items, title = "Frequently asked questions", lead, id = "faq" }: { items: FaqItem[]; title?: string; lead?: string; id?: string }) {
  const ld = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: items.map((i) => ({ "@type": "Question", name: i.q, acceptedAnswer: { "@type": "Answer", text: i.a } })),
  };
  return (
    <section aria-labelledby={`${id}-title`} className="container-page py-20">
      <JsonLd data={ld} />
      <SectionHeading id={`${id}-title`} title={title} lead={lead} />
      <div className="mx-auto mt-10 max-w-3xl divide-y divide-line rounded-2xl border border-line bg-white shadow-card">
        {items.map((i) => (
          <details key={i.q} className="group px-5 sm:px-6 [&_summary::-webkit-details-marker]:hidden">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-5 text-left text-[15px] font-medium text-ink">
              <h3>{i.q}</h3>
              <ChevronDown className="size-4 shrink-0 text-slate-400 transition-transform group-open:rotate-180" aria-hidden />
            </summary>
            <p className="-mt-1 pb-5 text-sm leading-6 text-slate-600">{i.a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
