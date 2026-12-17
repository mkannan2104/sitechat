import type { Metadata } from "next";
import Link from "next/link";
import { CheckCircle2 } from "lucide-react";
import { Logo } from "@/components/brand/logo";

export const metadata: Metadata = { robots: { index: false, follow: true } };

const POINTS = [
  "Paste your website address — we learn it for you",
  "Answers only from your website, with links to the right pages",
  "One line of code to add it to any website",
  "Stays up to date automatically when your website changes",
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_480px] xl:grid-cols-[1fr_540px]">
      <div className="flex flex-col px-5 py-6 sm:px-10">
        <Logo />
        <main className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[400px]">{children}</div>
        </main>
        <p className="text-center text-xs text-muted">
          <Link href="/privacy" className="hover:text-ink">Privacy</Link><span className="mx-2">·</span>
          <Link href="/terms" className="hover:text-ink">Terms</Link><span className="mx-2">·</span>
          <Link href="/contact" className="hover:text-ink">Contact</Link>
        </p>
      </div>
      <aside className="relative hidden overflow-hidden border-l border-line bg-surface lg:block" aria-hidden>
        <div className="absolute inset-0 opacity-60 [background-image:linear-gradient(#eef0f3_1px,transparent_1px),linear-gradient(90deg,#eef0f3_1px,transparent_1px)] [background-size:32px_32px]" />
        <div className="relative flex h-full flex-col justify-center px-12 text-ink">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight">Your website,<br />answering questions 24/7.</h2>
          <ul className="mt-8 space-y-4 text-[15px] text-slate-600">
            {POINTS.map((p) => <li key={p} className="flex gap-3"><CheckCircle2 className="mt-0.5 size-5 shrink-0 text-brand-500" />{p}</li>)}
          </ul>
          <div className="mt-12 rounded-xl bg-white p-4 shadow-card ring-1 ring-line">
            <div className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-sm bg-brand-600 px-3.5 py-2 text-sm text-white">What are your opening hours?</div>
            <div className="mt-2 w-fit max-w-[85%] rounded-2xl rounded-bl-sm bg-slate-100 px-3.5 py-2 text-sm text-ink">We&apos;re open Monday to Friday, 8 am – 6 pm, and Saturday 9 am – 1 pm.</div>
            <p className="mt-3 text-xs text-muted">Example</p>
          </div>
        </div>
      </aside>
    </div>
  );
}
