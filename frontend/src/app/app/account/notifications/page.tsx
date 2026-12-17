"use client";
import { Mail } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PageHeader, useUser } from "@/components/app/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState, ErrorState, Skeleton, useToast } from "@/components/ui/feedback";
import { Field, Select, Switch } from "@/components/ui/field";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { api, qs } from "@/lib/api";
import { browserTimeZone, fmtDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { DigestFrequency, EmailHistory, EmailStatus, NotificationPrefs, NotificationToggle, User } from "@/lib/types";

const ITEMS: [NotificationToggle, string, string][] = [
  ["chatbot_started", "Chatbot created and setup progress", "When you create a chatbot and while we're getting it ready."],
  ["chatbot_completed", "Chatbot ready", "When a new chatbot is ready to add to your website."],
  ["chatbot_failed", "Chatbot setup didn't finish", "When we couldn't finish setting up a chatbot, with what to do next."],
  ["crawl_completed", "Each successful automatic or manual update", "Every time a chatbot finishes updating from your website. This can be often if updates run frequently."],
  ["crawl_failed", "Updates that didn't finish", "When a chatbot couldn't update from your website, with what to do next."],
  ["account_alerts", "Account changes (for example, password changed in settings)", "So you know if something important changes on your account."],
];

const DIGEST: { value: DigestFrequency; label: string }[] = [
  { value: "off", label: "Off" },
  { value: "daily", label: "Daily" },
  { value: "weekly", label: "Weekly" },
];

export default function NotificationsPage() {
  const user = useUser();
  const router = useRouter();
  const toast = useToast();
  const [prefs, setPrefs] = useState<NotificationPrefs>(user.notification_prefs || {});
  const [busy, setBusy] = useState<string | null>(null);

  async function save(k: keyof NotificationPrefs, v: boolean | DigestFrequency) {
    const prev = prefs; setPrefs({ ...prefs, [k]: v }); setBusy(k);
    try {
      const u = await api<User>("/me/notifications", { method: "PUT", body: { prefs: { [k]: v } } });
      if (u?.notification_prefs) setPrefs(u.notification_prefs);
      toast("success", "Email setting saved.");
      router.refresh();
    } catch (e) { setPrefs(prev); toast("error", (e as Error).message); } finally { setBusy(null); }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Notifications" description={<>Emails are sent to <span className="font-medium text-ink">{user.email}</span>.</>} />

      <Card>
        <CardHeader title="Email notifications" description="Choose which emails you'd like to get. Security emails, like sign-in codes and password resets, are always sent." />
        <CardBody className="divide-y divide-line py-0">
          {ITEMS.map(([k, l, d]) => (
            <div key={k} className="py-4"><Switch checked={!!prefs[k]} onChange={(v) => save(k, v)} label={l} description={d} disabled={busy === k} /></div>
          ))}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Summary emails" />
        <CardBody className="space-y-5">
          <Field label="How often" hint="A short report of all your chatbots' updates, sent at 8:00 in your time zone. Daily goes out every morning, weekly on Mondays.">
            {(id, d) => (
              <Select id={id} aria-describedby={d} className="max-w-xs" value={prefs.update_digest || "off"} disabled={busy === "update_digest"}
                onChange={(e) => save("update_digest", e.target.value as DigestFrequency)}>
                {DIGEST.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </Select>
            )}
          </Field>
          <TimeZoneRow saved={user.timezone} />
        </CardBody>
      </Card>

      <EmailHistoryCard />
    </div>
  );
}

function TimeZoneRow({ saved }: { saved?: string }) {
  const router = useRouter();
  const toast = useToast();
  const [tz, setTz] = useState(saved);
  const [device, setDevice] = useState<string | undefined>();
  const [saving, setSaving] = useState(false);
  useEffect(() => { setDevice(browserTimeZone()); }, []);
  useEffect(() => { setTz(saved); }, [saved]);

  async function useDevice() {
    if (!device) return;
    setSaving(true);
    try {
      await api("/me", { method: "PATCH", body: { timezone: device } });
      setTz(device);
      toast("success", "Time zone updated.");
      router.refresh();
    } catch (e) { toast("error", (e as Error).message); } finally { setSaving(false); }
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 text-sm">
      <p className="text-slate-600">Times in emails are shown in: <span className="font-medium text-ink">{tz ? tz.replace(/_/g, " ") : "not set yet"}</span></p>
      {device && device !== tz && (
        <Button variant="outline" size="sm" loading={saving} onClick={useDevice}>Use this device&apos;s time zone ({device.replace(/_/g, " ")})</Button>
      )}
    </div>
  );
}

const STATUS: Record<EmailStatus, { tone: "green" | "amber" | "red" | "gray" | "blue"; label: string }> = {
  sent: { tone: "green", label: "Sent" },
  retrying: { tone: "amber", label: "Didn't arrive yet – retrying" },
  failed: { tone: "red", label: "Couldn't be sent" },
  skipped: { tone: "gray", label: "Not sent (turned off)" },
  pending: { tone: "blue", label: "Sending" },
};

const PAGE_SIZE = 20;

function EmailHistoryCard() {
  const [page, setPage] = useState(1);
  const { data, error, isLoading, mutate } = useApi<EmailHistory>(`/me/email-history${qs({ page, page_size: PAGE_SIZE })}`);
  const pages = data ? Math.max(1, Math.ceil(data.total / (data.page_size || PAGE_SIZE))) : 1;

  return (
    <Card>
      <CardHeader title="Email history" description="Recent emails we've sent you, newest first." />
      {error ? <ErrorState error={error} onRetry={() => mutate()} />
        : isLoading && !data ? (
          <div className="space-y-3 px-5 py-4">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-9 w-full" />)}</div>
        ) : !data || data.items.length === 0 ? (
          <EmptyState icon={Mail} title="No emails yet." />
        ) : (
          <>
            <Table className="min-w-0">
              <thead><tr><Th>Date</Th><Th>Type</Th><Th>Subject</Th><Th>Status</Th></tr></thead>
              <tbody>
                {data.items.map((m) => {
                  const s = STATUS[m.status] || { tone: "gray" as const, label: m.status };
                  const showNote = !!m.note && (m.status === "failed" || m.status === "retrying" || m.status === "skipped");
                  return (
                    <tr key={m.id} className="hover:bg-slate-50/60">
                      <Td className="whitespace-nowrap text-slate-600">{fmtDateTime(m.sent_at || m.created_at)}</Td>
                      <Td className="text-ink">{m.label}</Td>
                      <Td className="max-w-[280px]"><p className="truncate text-slate-600" title={m.subject}>{m.subject}</p></Td>
                      <Td>
                        <Badge tone={s.tone} dot>{s.label}</Badge>
                        {showNote && <p className={`mt-1 max-w-[260px] text-xs ${m.status === "failed" ? "text-red-600" : "text-muted"}`}>{m.note}</p>}
                      </Td>
                    </tr>
                  );
                })}
              </tbody>
            </Table>
            <Pagination page={data.page || page} pages={pages} total={data.total} onPage={setPage} noun="emails" />
          </>
        )}
    </Card>
  );
}
