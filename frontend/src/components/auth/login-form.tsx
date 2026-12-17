"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import { browserTimeZone } from "@/lib/format";
import type { LoginChallenge, LoginResend } from "@/lib/types";
import { OtpInput, startCooldown, useCooldown } from "./otp-input";
import { EMAIL_RE, PasswordInput } from "./password-input";

export function safeNext(n: string | null) { return n && n.startsWith("/") && !n.startsWith("//") ? n : "/app"; }

/** Heading shown above the sign-in form (also used as the page's loading fallback). */
export function LoginHeading({ step = "password", email }: { step?: "password" | "code"; email?: string }) {
  return step === "code" ? (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Check your email</h1>
      <p className="mt-1.5 mb-8 text-sm text-muted">
        We sent a 6-digit sign-in code to <span className="font-medium text-ink break-all">{email}</span>. Enter it below to finish signing in.
      </p>
    </>
  ) : (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Welcome back</h1>
      <p className="mt-1.5 mb-8 text-sm text-muted">Sign in to manage your chatbots.</p>
    </>
  );
}

function minutes(sec: number) {
  const m = Math.max(1, Math.round(sec / 60));
  return `${m} minute${m === 1 ? "" : "s"}`;
}

export function LoginForm() {
  const router = useRouter();
  const sp = useSearchParams();
  const next = safeNext(sp.get("next"));
  const [step, setStep] = useState<"password" | "code">("password");
  const [email, setEmail] = useState(sp.get("email") || "");
  const [codeEmail, setCodeEmail] = useState("");
  const [expiresIn, setExpiresIn] = useState<number | null>(null);
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function done() {
    router.replace(next);
    router.refresh();
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const errs: typeof errors = {};
    if (!EMAIL_RE.test(email.trim())) errs.email = "Enter a valid email address.";
    if (!password) errs.password = "Enter your password.";
    setErrors(errs); setError(null);
    if (Object.keys(errs).length) return;
    setLoading(true);
    try {
      const r = await api<Partial<LoginChallenge> | null>("/auth/login", { body: { email: email.trim(), password, timezone: browserTimeZone() } });
      if (r && r.otp_required) {
        const addr = r.email || email.trim();
        if (r.resend_after) startCooldown("login", addr, r.resend_after);
        setCodeEmail(addr);
        setExpiresIn(r.expires_in ?? null);
        setPassword("");
        setStep("code");
        setLoading(false);
        return;
      }
      done(); // signed in straight away
    } catch (err) {
      setLoading(false);
      if (err instanceof ApiError && err.status === 403) {
        router.push(`/verify-email?email=${encodeURIComponent(email.trim())}&next=${encodeURIComponent(next)}&sent=1`);
        return;
      }
      setError((err as Error).message);
    }
  }

  if (step === "code") {
    return (
      <>
        <LoginHeading step="code" email={codeEmail} />
        <CodeStep email={codeEmail} expiresIn={expiresIn} onSignedIn={done}
          onBack={() => { setStep("password"); setError(null); setErrors({}); }} />
      </>
    );
  }

  return (
    <>
      <LoginHeading />
      <form onSubmit={submit} noValidate className="space-y-5">
        {sp.get("expired") && <Alert tone="info">You&apos;ve been signed out. Please sign in again.</Alert>}
        {sp.get("reset") && <Alert tone="success">Password updated. Sign in with your new password.</Alert>}
        {sp.get("deleted") && <Alert tone="info">Your account was deleted.</Alert>}
        {error && <Alert tone="error">{error}</Alert>}
        <Field label="Email" error={errors.email}>
          {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" value={email} invalid={!!errors.email}
            onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" autoFocus />}
        </Field>
        <div className="space-y-1.5">
          <Field label="Password" error={errors.password}>
            {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="current-password" value={password} invalid={!!errors.password}
              onChange={(e) => setPassword(e.target.value)} />}
          </Field>
          <p className="text-right"><Link href={`/forgot-password${email ? `?email=${encodeURIComponent(email)}` : ""}`} className="text-[13px] font-medium text-brand-600 hover:text-brand-700">Forgot password?</Link></p>
        </div>
        <Button type="submit" className="w-full" size="lg" loading={loading}>Continue</Button>
        <p className="text-center text-sm text-muted">New to SiteChat? <Link href="/register" className="font-medium text-brand-600 hover:text-brand-700">Create an account</Link></p>
      </form>
    </>
  );
}

function CodeStep({ email, expiresIn, onSignedIn, onBack }: { email: string; expiresIn: number | null; onSignedIn: () => void; onBack: () => void }) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(expiresIn ? `The code works for ${minutes(expiresIn)}.` : null);
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const left = useCooldown("login", email);

  async function verify(c = code) {
    if (loading) return;
    if (c.length !== 6) { setError("Enter the 6-digit code."); return; }
    setLoading(true); setError(null);
    try {
      await api("/auth/login/verify", { body: { email, code: c, timezone: browserTimeZone() } });
      onSignedIn();
    } catch (err) {
      setLoading(false); setCode("");
      if (err instanceof ApiError && err.status === 429 && err.retryAfter) startCooldown("login", email, err.retryAfter);
      setError((err as Error).message);
    }
  }

  async function resend() {
    setResending(true); setError(null); setInfo(null);
    try {
      const r = await api<LoginResend>("/auth/login/resend", { body: { email } });
      if (r?.resend_after) startCooldown("login", email, r.resend_after);
      setCode("");
      setInfo(`A new code is on its way to ${email}.${r?.expires_in ? ` It works for ${minutes(r.expires_in)}.` : ""}`);
    } catch (err) {
      if (err instanceof ApiError && err.retryAfter) startCooldown("login", email, err.retryAfter);
      setError((err as Error).message);
    } finally { setResending(false); }
  }

  return (
    <form onSubmit={(e) => { e.preventDefault(); verify(); }} className="space-y-5" noValidate>
      {info && !error && <Alert tone="info">{info}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}
      <OtpInput value={code} onChange={setCode} disabled={loading} invalid={!!error} onComplete={(c) => verify(c)} />
      <Button type="submit" size="lg" className="w-full" loading={loading}>Sign in</Button>
      <div className="text-center text-sm text-muted">
        Didn&apos;t get it? Check your spam folder, or{" "}
        <button type="button" onClick={resend} disabled={left > 0 || resending} className="font-medium text-brand-600 hover:text-brand-700 disabled:cursor-not-allowed disabled:text-slate-400">
          {left > 0 ? `send a new code in ${left}s` : resending ? "sending…" : "send a new code"}
        </button>
      </div>
      <p className="text-center text-sm text-muted">
        <button type="button" onClick={onBack} className="font-medium text-brand-600 hover:text-brand-700">Use a different account</button>
      </p>
    </form>
  );
}
