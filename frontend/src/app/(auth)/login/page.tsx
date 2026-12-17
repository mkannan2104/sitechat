import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginForm, LoginHeading } from "@/components/auth/login-form";

export const metadata: Metadata = {
  title: "Sign in",
  description: "Sign in to SiteChat to manage your website chatbots, conversations and analytics.",
  alternates: { canonical: "/login" },
  robots: { index: true, follow: true },
};

export default function LoginPage() {
  return (
    <Suspense fallback={<LoginHeading />}><LoginForm /></Suspense>
  );
}
