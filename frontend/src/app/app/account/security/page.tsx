"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Monitor } from "lucide-react";
import { PasswordInput, PasswordStrength, passwordProblem } from "@/components/auth/password-input";
import { PageHeader } from "@/components/app/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Alert, Dialog, ErrorState, Skeleton, useToast } from "@/components/ui/feedback";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { fmtDateTime, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";

type Sess = { id: number; current: boolean; user_agent: string; ip: string; created_at: string; last_seen_at: string };

function device(ua: string) {
  const b = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "Browser";
  const os = /Mac OS X/.test(ua) ? "macOS" : /Windows/.test(ua) ? "Windows" : /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Linux/.test(ua) ? "Linux" : "";
  return os ? `${b} on ${os}` : b;
}

export default function SecurityPage() {
  const toast = useToast();
  const router = useRouter();
  const [cur, setCur] = useState(""); const [pw, setPw] = useState(""); const [conf, setConf] = useState("");
  const [errs, setErrs] = useState<{ cur?: string; pw?: string; conf?: string }>({});
  const [error, setError] = useState<string | null>(null); const [saving, setSaving] = useState(false);
  const { data: sessions, error: sErr, mutate } = useApi<Sess[]>("/me/sessions");
  const [revoking, setRevoking] = useState(false);
  const [del, setDel] = useState(false); const [delPw, setDelPw] = useState(""); const [delErr, setDelErr] = useState<string | null>(null); const [deleting, setDeleting] = useState(false);

  async function change(e: React.FormEvent) {
    e.preventDefault();
    const x: typeof errs = {};
    if (!cur) x.cur = "Enter your current password.";
    const p = passwordProblem(pw); if (p) x.pw = p;
    if (!x.pw && pw !== conf) x.conf = "Passwords don't match.";
    setErrs(x); setError(null);
    if (Object.keys(x).length) return;
    setSaving(true);
    try { await api("/me/password", { body: { current_password: cur, new_password: pw } }); setCur(""); setPw(""); setConf("");
      toast("success", "Password changed. You've been signed out on your other devices."); mutate(); }
    catch (err) { setError((err as Error).message); } finally { setSaving(false); }
  }
  async function revokeOthers() {
    setRevoking(true);
    try { const r = await api<{ revoked: number }>("/me/sessions/revoke-others", { method: "POST" }); toast("success", `Signed out on ${r.revoked} other device${r.revoked === 1 ? "" : "s"}.`); mutate(); }
    catch (err) { toast("error", (err as Error).message); } finally { setRevoking(false); }
  }
  async function deleteAccount() {
    if (!delPw) return setDelErr("Enter your password to confirm.");
    setDeleting(true); setDelErr(null);
    try { await api("/me", { method: "DELETE", body: { password: delPw } }); router.replace("/login?deleted=1"); router.refresh(); }
    catch (err) { setDelErr((err as Error).message); setDeleting(false); }
  }
  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Account & security" description="Your password, signed-in devices and account." />
      <Card><CardHeader title="Change password" description="You'll stay signed in here. Your other devices will be signed out." /><CardBody>
        <form onSubmit={change} noValidate className="space-y-4">
          {error && <Alert tone="error">{error}</Alert>}
          <Field label="Current password" error={errs.cur}>{(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} invalid={!!errs.cur} />}</Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="New password" error={errs.pw}>{(id, d) => <div className="space-y-2"><PasswordInput id={id} aria-describedby={d} autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} invalid={!!errs.pw} /><PasswordStrength value={pw} /></div>}</Field>
            <Field label="Confirm new password" error={errs.conf}>{(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="new-password" value={conf} onChange={(e) => setConf(e.target.value)} invalid={!!errs.conf} />}</Field>
          </div>
          <div className="flex justify-end"><Button type="submit" loading={saving}>Update password</Button></div>
        </form>
      </CardBody></Card>

      <Card><CardHeader title="Signed-in devices" description="Devices currently signed in to your account."
        action={sessions && sessions.length > 1 && <Button size="sm" variant="outline" loading={revoking} onClick={revokeOthers}>Sign out other devices</Button>} />
        <CardBody className="py-2">
          {sErr && !sessions ? <ErrorState error={sErr} onRetry={() => mutate()} /> : !sessions ? <Skeleton className="my-2 h-16" /> :
            <ul className="divide-y divide-line">{sessions.map((s) => (
              <li key={s.id} className="flex items-center gap-3 py-3">
                <Monitor className="size-5 text-slate-400" />
                <div className="min-w-0 flex-1"><p className="text-sm font-medium text-ink">{device(s.user_agent)} {s.current && <Badge tone="green" className="ml-1">This device</Badge>}</p>
                  <p className="text-xs text-muted">Signed in {fmtDateTime(s.created_at)} · last active {timeAgo(s.last_seen_at)}</p></div>
              </li>))}</ul>}
        </CardBody></Card>

      <Card className="border-red-200"><CardHeader title="Delete account" description="Permanently delete your account, all your chatbots and their conversations." />
        <CardBody><Button variant="danger" onClick={() => setDel(true)}>Delete account…</Button></CardBody></Card>
      <Dialog open={del} onClose={() => { setDel(false); setDelPw(""); setDelErr(null); }} title="Delete your account?"
        description="This signs you out and permanently deletes all your chatbots, everything they learned and their conversations. The chat disappears from your websites right away. This can't be undone."
        footer={<><Button variant="outline" onClick={() => setDel(false)} disabled={deleting}>Cancel</Button><Button variant="danger" loading={deleting} onClick={deleteAccount}>Delete account</Button></>}>
        <Field label="Confirm with your password" error={delErr}>{(id, d) => <PasswordInput id={id} aria-describedby={d} value={delPw} onChange={(e) => setDelPw(e.target.value)} autoComplete="current-password" data-autofocus />}</Field>
      </Dialog>
    </div>
  );
}
