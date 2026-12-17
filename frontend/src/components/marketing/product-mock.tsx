import { FileText, Lock, MessageSquare, Send, X } from "lucide-react";
import { LogoMark } from "@/components/brand/logo";

/**
 * Purely illustrative HTML/CSS mock of a website with the SiteChat widget open.
 * Content is an invented example conversation, labelled as such.
 */
export function ProductMock() {
  return (
    <figure className="relative mx-auto w-full max-w-5xl">
      <div aria-hidden className="absolute -inset-x-6 -inset-y-8 -z-10 rounded-[2.5rem] bg-gradient-to-b from-brand-100/70 via-white to-transparent blur-2xl" />
      <div role="img" aria-label="Illustration: a business website with the SiteChat chatbot open, answering a visitor's questions from the site's own pages and linking to its sources."
        className="overflow-hidden rounded-2xl border border-line bg-white shadow-[0_30px_80px_-20px_rgb(15_23_42/0.35)]">
        {/* browser chrome */}
        <div className="flex items-center gap-3 border-b border-line bg-slate-50 px-4 py-3">
          <div className="flex gap-1.5">
            <span className="size-3 rounded-full bg-slate-200" /><span className="size-3 rounded-full bg-slate-200" /><span className="size-3 rounded-full bg-slate-200" />
          </div>
          <div className="mx-auto flex h-7 w-full max-w-sm items-center justify-center gap-1.5 rounded-md border border-line bg-white px-3 text-xs text-slate-500">
            <Lock className="size-3" />your-website.com/pricing
          </div>
          <div className="hidden w-12 sm:block" />
        </div>

        <div className="relative grid min-h-[460px] grid-cols-1 sm:min-h-[500px] md:grid-cols-[1fr_380px]">
          {/* fake page */}
          <div className="hidden p-8 md:block">
            <div className="flex items-center justify-between">
              <div className="h-4 w-24 rounded bg-slate-300" />
              <div className="flex gap-4"><div className="h-2.5 w-12 rounded bg-slate-200" /><div className="h-2.5 w-12 rounded bg-slate-200" /><div className="h-2.5 w-12 rounded bg-slate-200" /></div>
            </div>
            <div className="mt-12 h-7 w-3/4 rounded bg-slate-200" />
            <div className="mt-3 h-7 w-1/2 rounded bg-slate-200" />
            <div className="mt-6 space-y-2"><div className="h-2.5 w-full rounded bg-slate-100" /><div className="h-2.5 w-11/12 rounded bg-slate-100" /><div className="h-2.5 w-4/6 rounded bg-slate-100" /></div>
            <div className="mt-8 grid grid-cols-3 gap-3">
              {[0, 1, 2].map((i) => (
                <div key={i} className="rounded-xl border border-line p-4">
                  <div className="h-3 w-1/2 rounded bg-slate-200" />
                  <div className="mt-4 h-5 w-2/3 rounded bg-brand-100" />
                  <div className="mt-4 space-y-1.5"><div className="h-2 w-full rounded bg-slate-100" /><div className="h-2 w-5/6 rounded bg-slate-100" /><div className="h-2 w-4/6 rounded bg-slate-100" /></div>
                </div>
              ))}
            </div>
          </div>

          {/* widget panel */}
          <div className="flex flex-col bg-slate-50/60 p-3 sm:p-5 md:border-l md:border-line">
            <div className="flex flex-1 flex-col overflow-hidden rounded-2xl border border-line bg-white shadow-pop">
              <div className="flex items-center gap-3 bg-brand-600 px-4 py-3 text-white">
                <LogoMark className="size-7 rounded-lg ring-1 ring-white/30" />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium leading-tight">Ask our website</p>
                  <p className="text-[11px] text-brand-100">Answers from this site&apos;s pages</p>
                </div>
                <X className="size-4 opacity-80" />
              </div>
              <div className="flex-1 space-y-3 p-4 text-[13px] leading-5">
                <div className="max-w-[85%] rounded-2xl rounded-tl-sm bg-slate-100 px-3 py-2 text-slate-800">Hi! Ask me anything about our plans, setup or support.</div>
                <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-brand-600 px-3 py-2 text-white">Is there a free trial?</div>
                <div className="max-w-[90%] rounded-2xl rounded-tl-sm bg-slate-100 px-3 py-2 text-slate-800">
                  Yes — every plan starts with a 14-day free trial, and no card is required to sign up.
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <span className="inline-flex items-center gap-1 rounded-md border border-line bg-white px-1.5 py-0.5 text-[11px] text-brand-700"><FileText className="size-3" />/pricing</span>
                    <span className="inline-flex items-center gap-1 rounded-md border border-line bg-white px-1.5 py-0.5 text-[11px] text-brand-700"><FileText className="size-3" />/faq</span>
                  </div>
                </div>
                <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-brand-600 px-3 py-2 text-white">Do you have an office in Berlin?</div>
                <div className="max-w-[90%] rounded-2xl rounded-tl-sm bg-slate-100 px-3 py-2 text-slate-800">
                  I couldn&apos;t find that on this website, so I don&apos;t want to guess. The contact page lists the best way to ask the team directly.
                </div>
              </div>
              <div className="flex items-center gap-2 border-t border-line p-3">
                <div className="h-9 flex-1 rounded-lg border border-line bg-white px-3 text-[13px] leading-9 text-slate-400">Type your question…</div>
                <div className="grid size-9 place-items-center rounded-lg bg-brand-600 text-white"><Send className="size-4" /></div>
              </div>
            </div>
            <div className="mt-3 flex justify-end">
              <div className="grid size-12 place-items-center rounded-full bg-brand-600 text-white shadow-pop"><MessageSquare className="size-5" /></div>
            </div>
          </div>
        </div>
      </div>
      <figcaption className="mt-4 text-center text-[13px] text-muted">
        Illustration with an example conversation — the chatbot answers only from the website&apos;s own pages and says so when it doesn&apos;t know.
      </figcaption>
    </figure>
  );
}
