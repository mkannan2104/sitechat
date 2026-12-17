"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PageHeader, useUser } from "@/components/app/shell";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Alert, useToast } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";

export default function ProfilePage() {
  const user = useUser();
  const router = useRouter();
  const toast = useToast();
  const [name, setName] = useState(user.name);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return setError("Enter your name.");
    setSaving(true); setError(null);
    try { await api("/me", { method: "PATCH", body: { name: name.trim() } }); toast("success", "Profile updated."); router.refresh(); }
    catch (err) { setError((err as Error).message); } finally { setSaving(false); }
  }
  return (
    <div className="max-w-2xl">
      <PageHeader title="Profile" description="Your personal details." />
      <Card><CardHeader title="Personal information" /><CardBody>
        <form onSubmit={save} className="space-y-5" noValidate>
          {error && <Alert tone="error">{error}</Alert>}
          <Field label="Full name">{(id) => <Input id={id} value={name} maxLength={120} onChange={(e) => setName(e.target.value)} autoComplete="name" />}</Field>
          <Field label="Email" hint="Your verified sign-in email. It can't be changed.">{(id, d) => <Input id={id} aria-describedby={d} value={user.email} disabled />}</Field>
          <p className="text-sm text-muted">Member since {fmtDate(user.created_at)}</p>
          <div className="flex justify-end border-t border-line pt-4"><Button type="submit" loading={saving} disabled={name.trim() === user.name}>Save</Button></div>
        </form>
      </CardBody></Card>
    </div>
  );
}
