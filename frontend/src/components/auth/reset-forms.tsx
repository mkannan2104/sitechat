"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import { OtpInput, startCooldown } from "./otp-input";
import { EMAIL_RE, PasswordInput, PasswordStrength, passwordProblem } from "./password-input";
import { useCooldown } from "./verify-form";

export function ForgotForm() {
  const router = useRouter();
  const sp = useSearchParams();
  const [email, setEmail] = useState(sp.get("email") || "");
  const [error, setError] = useState<string | null>(null);
  const [fieldErr, setFieldErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!EMAIL_RE.test(email.trim())) { setFieldErr("Enter a valid email address."); return; }
    setFieldErr(null); setError(null); setLoading(true);
    try {
      const r = await api<{ resend_after: number }>("/auth/forgot-password", { body: { email: email.trim() } });
      startCooldown("reset", email.trim(), r.resend_after);
      router.push(`/reset-password?email=${encodeURIComponent(email.trim())}&sent=1`);
    } catch (err) { setLoading(false); setError((err as Error).message); }
  }
  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      {error && <Alert tone="error">{error}</Alert>}
      <Field label="Email" error={fieldErr}>
        {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} invalid={!!fieldErr} autoFocus placeholder="you@company.com" />}
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={loading}>Send reset code</Button>
      <p className="text-center text-sm text-muted">Remembered it? <Link href="/login" className="font-medium text-brand-600 hover:text-brand-700">Back to sign in</Link></p>
    </form>
  );
}

export function ResetForm() {
  const router = useRouter();
  const sp = useSearchParams();
  const email = sp.get("email") || "";
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errs, setErrs] = useState<{ code?: string; pw?: string; confirm?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(sp.get("sent") ? `If an account exists for ${email}, we sent it a 6-digit code.` : null);
  const [loading, setLoading] = useState(false);
  const left = useCooldown("reset", email);

  if (!email) return <Alert tone="error" title="Missing email">Start from <Link href="/forgot-password" className="underline">forgot password</Link>.</Alert>;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const x: typeof errs = {};
    if (code.length !== 6) x.code = "Enter the 6-digit code from the email.";
    const p = passwordProblem(pw); if (p) x.pw = p;
    if (!x.pw && confirm !== pw) x.confirm = "Passwords don't match.";
    setErrs(x); setError(null);
    if (Object.keys(x).length) return;
    setLoading(true);
    try {
      await api("/auth/reset-password", { body: { email, code, password: pw } });
      router.replace(`/login?reset=1&email=${encodeURIComponent(email)}`);
    } catch (err) { setLoading(false); setError((err as Error).message); }
  }
  async function resend() {
    setError(null);
    try {
      const r = await api<{ resend_after: number }>("/auth/forgot-password", { body: { email } });
      startCooldown("reset", email, r.resend_after); setInfo(`A new code is on its way to ${email}.`);
    } catch (err) {
      if (err instanceof ApiError && err.retryAfter) startCooldown("reset", email, err.retryAfter);
      setError((err as Error).message);
    }
  }
  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      {info && !error && <Alert tone="success">{info}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}
      <div className="space-y-1.5">
        <span className="block text-sm font-medium text-slate-800">Reset code</span>
        <OtpInput value={code} onChange={setCode} invalid={!!errs.code} />
        {errs.code && <p role="alert" className="text-[13px] text-red-600">{errs.code}</p>}
        <p className="text-[13px] text-muted">
          <button type="button" onClick={resend} disabled={left > 0} className="font-medium text-brand-600 hover:text-brand-700 disabled:text-slate-400">{left > 0 ? `Resend in ${left}s` : "Resend code"}</button>
        </p>
      </div>
      <Field label="New password" error={errs.pw} hint="At least 8 characters with a letter and a number.">
        {(id, d) => <div className="space-y-2"><PasswordInput id={id} aria-describedby={d} autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} invalid={!!errs.pw} /><PasswordStrength value={pw} /></div>}
      </Field>
      <Field label="Confirm new password" error={errs.confirm}>
        {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} invalid={!!errs.confirm} />}
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={loading}>Reset password</Button>
    </form>
  );
}
