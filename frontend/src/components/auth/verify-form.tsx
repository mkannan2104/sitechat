"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { ApiError, api } from "@/lib/api";
import { browserTimeZone } from "@/lib/format";
import { safeNext } from "./login-form";
import { OtpInput, startCooldown, useCooldown } from "./otp-input";

export { useCooldown };

export function VerifyForm() {
  const router = useRouter();
  const sp = useSearchParams();
  const email = sp.get("email") || "";
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(sp.get("sent") ? `We sent a 6-digit code to ${email}.` : null);
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const left = useCooldown("verify", email);

  if (!email) {
    return <Alert tone="error" title="Missing email">Open the link from the sign-up page, or <Link href="/register" className="underline">create an account</Link>.</Alert>;
  }

  async function verify(c = code) {
    if (c.length !== 6) { setError("Enter the 6-digit code."); return; }
    setLoading(true); setError(null);
    try {
      await api("/auth/verify-email", { body: { email, code: c, timezone: browserTimeZone() } });
      router.replace(safeNext(sp.get("next")));
      router.refresh();
    } catch (err) {
      setLoading(false); setCode("");
      if (err instanceof ApiError && err.status === 409) { router.replace(`/login?email=${encodeURIComponent(email)}`); return; }
      setError((err as Error).message);
    }
  }

  async function resend() {
    setResending(true); setError(null); setInfo(null);
    try {
      const r = await api<{ resend_after: number }>("/auth/resend-otp", { body: { email } });
      startCooldown("verify", email, r.resend_after);
      setInfo(`A new code is on its way to ${email}.`);
    } catch (err) {
      if (err instanceof ApiError && err.retryAfter) startCooldown("verify", email, err.retryAfter);
      setError((err as Error).message);
    } finally { setResending(false); }
  }

  return (
    <form onSubmit={(e) => { e.preventDefault(); verify(); }} className="space-y-5" noValidate>
      {info && !error && <Alert tone="success">{info}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}
      <OtpInput value={code} onChange={setCode} disabled={loading} invalid={!!error} onComplete={(c) => verify(c)} />
      <Button type="submit" size="lg" className="w-full" loading={loading}>Verify email</Button>
      <div className="text-center text-sm text-muted">
        Didn&apos;t get it? Check spam, or{" "}
        <button type="button" onClick={resend} disabled={left > 0 || resending} className="font-medium text-brand-600 hover:text-brand-700 disabled:cursor-not-allowed disabled:text-slate-400">
          {left > 0 ? `resend in ${left}s` : resending ? "sending…" : "resend code"}
        </button>
      </div>
      <p className="text-center text-sm text-muted">Wrong email? <Link href="/register" className="font-medium text-brand-600 hover:text-brand-700">Start over</Link></p>
    </form>
  );
}
