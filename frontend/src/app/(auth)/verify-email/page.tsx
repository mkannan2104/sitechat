import type { Metadata } from "next";
import { MailCheck } from "lucide-react";
import { Suspense } from "react";
import { VerifyForm } from "@/components/auth/verify-form";

export const metadata: Metadata = { title: "Verify your email", robots: { index: false, follow: false } };

export default function VerifyPage() {
  return (
    <>
      <div className="mb-5 grid size-11 place-items-center rounded-full bg-brand-50 text-brand-600"><MailCheck className="size-5" /></div>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Check your email</h1>
      <p className="mt-1.5 mb-8 text-sm text-muted">Enter the 6-digit code we emailed you to confirm your address. The code works for 10 minutes.</p>
      <Suspense><VerifyForm /></Suspense>
    </>
  );
}
