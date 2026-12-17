"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Alert, Skeleton } from "@/components/ui/feedback";
import { ApiError, api } from "@/lib/api";
import type { UnsubscribeInfo } from "@/lib/types";

type State =
  | { kind: "loading" }
  | { kind: "invalid"; message?: string }
  | { kind: "error"; message: string }
  | { kind: "ready"; info: UnsubscribeInfo }
  | { kind: "done"; label: string };

const SETTINGS = "/app/account/notifications";

export function UnsubscribeView() {
  const sp = useSearchParams();
  const token = sp.get("token") || "";
  const [state, setState] = useState<State>(token ? { kind: "loading" } : { kind: "invalid" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const path = `/email/unsubscribe?token=${encodeURIComponent(token)}`;

  const load = useCallback(async () => {
    if (!token) { setState({ kind: "invalid" }); return; }
    setState({ kind: "loading" });
    try {
      setState({ kind: "ready", info: await api<UnsubscribeInfo>(path) });
    } catch (e) {
      if (e instanceof ApiError && (e.status === 400 || e.status === 404 || e.status === 410)) setState({ kind: "invalid", message: e.message });
      else setState({ kind: "error", message: (e as Error).message });
    }
  }, [token, path]);

  useEffect(() => { void load(); }, [load]);

  async function unsubscribe() {
    setBusy(true); setError(null);
    try {
      const r = await api<{ ok: boolean; label?: string }>(path, { method: "POST" });
      setState({ kind: "done", label: r?.label || (state.kind === "ready" ? state.info.label : "these") });
    } catch (e) {
      if (e instanceof ApiError && e.status === 400) setState({ kind: "invalid", message: e.message });
      else setError((e as Error).message);
    } finally { setBusy(false); }
  }

  if (state.kind === "loading") {
    return <div className="space-y-3" aria-busy><Skeleton className="h-7 w-3/4" /><Skeleton className="h-4 w-full" /><Skeleton className="h-10 w-full" /></div>;
  }

  if (state.kind === "invalid") {
    return (
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">This link doesn&apos;t work any more</h1>
        <p className="mt-2 text-sm text-muted">{state.message || "The link may be incomplete or too old."} You can still choose which emails you get in your email settings.</p>
        <ButtonLink href={SETTINGS} className="mt-6 w-full">Go to email settings</ButtonLink>
      </div>
    );
  }

  if (state.kind === "error") {
    return (
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">Something went wrong</h1>
        <p className="mt-2 text-sm text-muted">{state.message}</p>
        <Button variant="outline" className="mt-6 w-full" onClick={() => void load()}>Try again</Button>
      </div>
    );
  }

  if (state.kind === "done") {
    return (
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">You&apos;re unsubscribed</h1>
        <Alert tone="success" className="mt-4">
          You won&apos;t get {state.label} emails any more. You can change this any time in your{" "}
          <Link href={SETTINGS} className="font-medium underline">email settings</Link>.
        </Alert>
      </div>
    );
  }

  const { info } = state;
  if (!info.subscribed) {
    return (
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">You&apos;re already unsubscribed</h1>
        <p className="mt-2 text-sm text-muted">
          <span className="text-ink">{info.email_masked}</span> doesn&apos;t get {info.label} emails. You can turn them back on any time in your{" "}
          <Link href={SETTINGS} className="font-medium text-brand-600 hover:text-brand-700">email settings</Link>.
        </p>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-xl font-semibold tracking-tight text-ink">Stop sending you {info.label} emails?</h1>
      <p className="mt-2 text-sm text-muted">
        This applies to <span className="text-ink">{info.email_masked}</span>. Security emails, like sign-in codes and password resets, will still be sent.
      </p>
      {error && <Alert tone="error" className="mt-4">{error}</Alert>}
      <Button className="mt-6 w-full" size="lg" loading={busy} onClick={unsubscribe}>Unsubscribe</Button>
      <p className="mt-4 text-center text-sm text-muted">
        Changed your mind? Just close this page, or <Link href={SETTINGS} className="font-medium text-brand-600 hover:text-brand-700">manage all email settings</Link>.
      </p>
    </div>
  );
}
