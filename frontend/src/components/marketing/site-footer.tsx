import Link from "next/link";
import { Logo } from "@/components/brand/logo";
import { SITE } from "@/lib/site";

const GROUPS = [
  { title: "Product", links: [
    { href: "/features", label: "Features" },
    { href: "/how-it-works", label: "How it works" },
    { href: "/pricing", label: "Pricing" },
  ] },
  { title: "Help", links: [
    { href: "/docs", label: "Help guide" },
    { href: "/docs#embed", label: "Add it to your website" },
    { href: "/docs#troubleshooting", label: "Troubleshooting" },
    { href: "/contact", label: "Contact" },
  ] },
  { title: "Account", links: [
    { href: "/register", label: "Create account" },
    { href: "/login", label: "Sign in" },
  ] },
  { title: "Legal", links: [
    { href: "/privacy", label: "Privacy policy" },
    { href: "/terms", label: "Terms of service" },
  ] },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-line bg-surface">
      <div className="container-page grid gap-10 py-14 lg:grid-cols-[1.4fr_3fr]">
        <div className="max-w-xs">
          <Logo />
          <p className="mt-4 text-sm leading-6 text-muted">{SITE.description}</p>
        </div>
        <nav aria-label="Footer" className="grid grid-cols-2 gap-8 sm:grid-cols-4">
          {GROUPS.map((g) => (
            <div key={g.title}>
              <h2 className="text-[13px] font-semibold uppercase tracking-wide text-slate-500">{g.title}</h2>
              <ul className="mt-3 space-y-2.5">
                {g.links.map((l) => (
                  <li key={l.href}>
                    <Link href={l.href} className="text-sm text-slate-600 transition-colors hover:text-ink">{l.label}</Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
      </div>
      <div className="border-t border-line">
        <div className="container-page flex flex-col gap-2 py-6 text-[13px] text-muted sm:flex-row sm:items-center sm:justify-between">
          <p>&copy; 2026 {SITE.name}. AI chatbots for your website.</p>
          <p>Answers come only from your own website.</p>
        </div>
      </div>
    </footer>
  );
}
