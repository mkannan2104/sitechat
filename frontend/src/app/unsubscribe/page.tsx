import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { Logo } from "@/components/brand/logo";
import { Skeleton } from "@/components/ui/feedback";
import { UnsubscribeView } from "./unsubscribe-view";

export const metadata: Metadata = {
  title: "Email settings",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

/** Public page (no sign-in needed): opened from the link at the bottom of our emails. */
export default function UnsubscribePage() {
  return (
    <div className="flex min-h-dvh flex-col bg-surface px-5 py-6 sm:px-10">
      <Logo />
      <main className="flex flex-1 items-center justify-center py-10">
        <div className="w-full max-w-[440px] rounded-xl border border-line bg-white p-6 shadow-card sm:p-8">
          <Suspense fallback={<div className="space-y-3"><Skeleton className="h-7 w-3/4" /><Skeleton className="h-4 w-full" /><Skeleton className="h-10 w-full" /></div>}>
            <UnsubscribeView />
          </Suspense>
        </div>
      </main>
      <p className="text-center text-xs text-muted">
        <Link href="/privacy" className="hover:text-ink">Privacy</Link><span className="mx-2">·</span>
        <Link href="/terms" className="hover:text-ink">Terms</Link><span className="mx-2">·</span>
        <Link href="/contact" className="hover:text-ink">Contact</Link>
      </p>
    </div>
  );
}
