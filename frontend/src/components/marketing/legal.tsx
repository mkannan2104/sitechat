import { PageHero } from "./sections";

export const LEGAL_UPDATED = "December 17, 2026";
export const LEGAL_UPDATED_ISO = "2026-12-17";

export function LegalPage({ title, lead, toc, children }: { title: string; lead: string; toc: { id: string; label: string }[]; children: React.ReactNode }) {
  return (
    <>
      <PageHero eyebrow="Legal" title={title} lead={lead} />
      <div className="container-page grid gap-10 py-14 lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-14">
        <aside className="lg:sticky lg:top-24 lg:self-start">
          <nav aria-label={`${title} sections`} className="rounded-xl border border-line bg-surface p-4 lg:border-0 lg:bg-transparent lg:p-0">
            <p className="mb-3 text-xs font-medium uppercase tracking-wide text-slate-500">Contents</p>
            <ol className="space-y-1 text-sm">
              {toc.map((t) => (
                <li key={t.id}><a href={`#${t.id}`} className="block rounded-md px-2 py-1 text-slate-600 hover:bg-slate-100 hover:text-ink">{t.label}</a></li>
              ))}
            </ol>
          </nav>
        </aside>
        <article className="prose-doc min-w-0 max-w-3xl">
          <p className="!mt-0 text-sm text-muted">Last updated: <time dateTime={LEGAL_UPDATED_ISO}>{LEGAL_UPDATED}</time></p>
          {children}
        </article>
      </div>
    </>
  );
}
