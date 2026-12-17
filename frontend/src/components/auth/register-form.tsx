"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { browserTimeZone } from "@/lib/format";
import { startCooldown } from "./otp-input";
import { EMAIL_RE, PasswordInput, PasswordStrength, passwordProblem } from "./password-input";

type Errs = Partial<Record<"name" | "email" | "password" | "confirm" | "terms", string>>;

export function RegisterForm() {
  const router = useRouter();
  const [f, setF] = useState({ name: "", email: "", password: "", confirm: "", terms: false });
  const [errors, setErrors] = useState<Errs>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF((x) => ({ ...x, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const errs: Errs = {};
    if (!f.name.trim()) errs.name = "Enter your name.";
    if (!EMAIL_RE.test(f.email.trim())) errs.email = "Enter a valid email address.";
    const p = passwordProblem(f.password); if (p) errs.password = p;
    if (!errs.password && f.confirm !== f.password) errs.confirm = "Passwords don't match.";
    if (!f.terms) errs.terms = "Please accept the terms to continue.";
    setErrors(errs); setError(null);
    if (Object.keys(errs).length) return;
    setLoading(true);
    try {
      const r = await api<{ email: string; resend_after: number }>("/auth/register", { body: { name: f.name.trim(), email: f.email.trim(), password: f.password, timezone: browserTimeZone() } });
      startCooldown("verify", r.email, r.resend_after);
      router.push(`/verify-email?email=${encodeURIComponent(r.email)}&sent=1`);
    } catch (err) {
      setLoading(false);
      setError((err as Error).message);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {error && <Alert tone="error">{error}{error.includes("Sign in") && <> <Link href={`/login?email=${encodeURIComponent(f.email)}`} className="font-medium underline">Go to sign in</Link></>}</Alert>}
      <Field label="Full name" error={errors.name}>
        {(id, d) => <Input id={id} aria-describedby={d} autoComplete="name" value={f.name} onChange={set("name")} invalid={!!errors.name} autoFocus maxLength={120} />}
      </Field>
      <Field label="Work email" error={errors.email}>
        {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" value={f.email} onChange={set("email")} invalid={!!errors.email} placeholder="you@company.com" />}
      </Field>
      <Field label="Password" error={errors.password} hint="At least 8 characters with a letter and a number.">
        {(id, d) => <div className="space-y-2"><PasswordInput id={id} aria-describedby={d} autoComplete="new-password" value={f.password} onChange={set("password")} invalid={!!errors.password} /><PasswordStrength value={f.password} /></div>}
      </Field>
      <Field label="Confirm password" error={errors.confirm}>
        {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="new-password" value={f.confirm} onChange={set("confirm")} invalid={!!errors.confirm} />}
      </Field>
      <div>
        <label className="flex items-start gap-2.5 text-sm text-slate-600">
          <input type="checkbox" checked={f.terms} onChange={set("terms")} className="mt-0.5 size-4 rounded border-line accent-brand-600" aria-invalid={!!errors.terms || undefined} />
          <span>I agree to the <Link href="/terms" target="_blank" className="font-medium text-brand-600 hover:underline">Terms</Link> and <Link href="/privacy" target="_blank" className="font-medium text-brand-600 hover:underline">Privacy Policy</Link>.</span>
        </label>
        {errors.terms && <p role="alert" className="mt-1 text-[13px] text-red-600">{errors.terms}</p>}
      </div>
      <Button type="submit" className="w-full" size="lg" loading={loading}>Create account</Button>
      <p className="text-center text-sm text-muted">Already have an account? <Link href="/login" className="font-medium text-brand-600 hover:text-brand-700">Sign in</Link></p>
    </form>
  );
}
