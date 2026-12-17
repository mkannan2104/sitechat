import type { Metadata } from "next";
import { RegisterForm } from "@/components/auth/register-form";

export const metadata: Metadata = {
  title: "Create your account",
  description: "Create a SiteChat account and turn your website into an AI assistant in minutes.",
  alternates: { canonical: "/register" },
  robots: { index: true, follow: true },
};

export default function RegisterPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Create your account</h1>
      <p className="mt-1.5 mb-8 text-sm text-muted">Turn your website into a chat assistant in minutes.</p>
      <RegisterForm />
    </>
  );
}
