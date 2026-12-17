import type { Metadata } from "next";
import { Suspense } from "react";
import { ResetForm } from "@/components/auth/reset-forms";

export const metadata: Metadata = { title: "Reset password", robots: { index: false, follow: false } };

export default function ResetPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Set a new password</h1>
      <p className="mt-1.5 mb-8 text-sm text-muted">Enter the code from your email and choose a new password. You&apos;ll be signed out everywhere else.</p>
      <Suspense><ResetForm /></Suspense>
    </>
  );
}
