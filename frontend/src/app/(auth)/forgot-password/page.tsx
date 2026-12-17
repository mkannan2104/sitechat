import type { Metadata } from "next";
import { Suspense } from "react";
import { ForgotForm } from "@/components/auth/reset-forms";

export const metadata: Metadata = { title: "Forgot password", robots: { index: false, follow: false } };

export default function ForgotPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Forgot your password?</h1>
      <p className="mt-1.5 mb-8 text-sm text-muted">Enter your email and we&apos;ll send you a code to reset it.</p>
      <Suspense><ForgotForm /></Suspense>
    </>
  );
}
