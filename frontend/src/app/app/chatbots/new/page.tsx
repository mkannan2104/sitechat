"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, Globe, Info } from "lucide-react";
import { PageHeader } from "@/components/app/shell";
import { Button } from "@/components/ui/button";
import { Card, CardBody } from "@/components/ui/card";
import { Alert } from "@/components/ui/feedback";
import { Field, Input, Select } from "@/components/ui/field";
import { api } from "@/lib/api";
import { SCHEDULE_LABEL } from "@/lib/format";
import type { Chatbot } from "@/lib/types";
import { INDUSTRIES, normalizeUrl } from "@/lib/chatbot";

export default function NewChatbotPage() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("general");
  const [maxPages, setMaxPages] = useState(50);
  const [schedule, setSchedule] = useState("daily");
  const [err, setErr] = useState<{ url?: string; pages?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const n = normalizeUrl(url);
    const x: typeof err = {};
    if (!n) x.url = "Enter a valid website address, for example https://example.com";
    if (!Number.isInteger(maxPages) || maxPages < 1 || maxPages > 500) x.pages = "Choose between 1 and 500 pages.";
    setErr(x); setError(null);
    if (Object.keys(x).length) return;
    setLoading(true);
    try {
      const bot = await api<Chatbot>("/chatbots", { body: { website_url: n, name: name.trim() || undefined, industry, max_pages: maxPages, schedule_type: schedule } });
      router.push(`/app/chatbots/${bot.id}`);
    } catch (e2) { setLoading(false); setError((e2 as Error).message); }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Create a chatbot" description="We'll learn your website and set up a chatbot you can add to your site with one line of code."
        back={<Link href="/app/chatbots" className="mb-3 inline-flex items-center gap-1 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4" />Chatbots</Link>} />
      <Card>
        <CardBody className="p-5 sm:p-6">
          <form onSubmit={submit} noValidate className="space-y-5">
            {error && <Alert tone="error">{error}</Alert>}
            <Field label="Website address" error={err.url} hint="Your homepage works best — we find your other pages from there.">
              {(id, d) => (
                <div className="relative">
                  <Globe className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
                  <Input id={id} aria-describedby={d} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.example.com"
                    inputMode="url" autoComplete="url" autoFocus invalid={!!err.url} className="h-11 pl-9 text-[15px]" />
                </div>)}
            </Field>
            <Field label="Chatbot name" hint="Optional. Shown in your dashboard and at the top of the chat. If left empty, we use your website name.">
              {(id, d) => <Input id={id} aria-describedby={d} value={name} onChange={(e) => setName(e.target.value)} maxLength={120} placeholder="e.g. Acme Support" />}
            </Field>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="Industry" hint="Helps your chatbot use the right tone.">
                {(id, d) => <Select id={id} aria-describedby={d} value={industry} onChange={(e) => setIndustry(e.target.value)}>
                  {INDUSTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}
              </Field>
              <Field label="Most pages to learn" error={err.pages} hint="Between 1 and 500 pages.">
                {(id, d) => <Input id={id} aria-describedby={d} type="number" min={1} max={500} value={Number.isNaN(maxPages) ? "" : maxPages}
                  onChange={(e) => setMaxPages(parseInt(e.target.value, 10))} invalid={!!err.pages} />}
              </Field>
            </div>
            <Field label="Keep up to date" hint="How often your chatbot checks your website for changes. You can change this later.">
              {(id, d) => <Select id={id} aria-describedby={d} value={schedule} onChange={(e) => setSchedule(e.target.value)}>
                {["daily", "weekly", "12h", "6h", "hourly", "30m", "off"].map((s) => <option key={s} value={s}>{SCHEDULE_LABEL[s]}</option>)}</Select>}
            </Field>
            <div className="flex items-start gap-2.5 rounded-lg bg-slate-50 px-3.5 py-3 text-[13px] text-slate-600">
              <Info className="mt-0.5 size-4 shrink-0 text-slate-400" />
              <p>Learning your website usually takes a few minutes. You can close this page — we&apos;ll email you when your chatbot is ready. We only read public pages.</p>
            </div>
            <div className="flex justify-end gap-2 border-t border-line pt-5">
              <Link href="/app/chatbots" className="inline-flex h-10 items-center rounded-lg px-4 text-sm font-medium text-slate-600 hover:bg-slate-100">Cancel</Link>
              <Button type="submit" loading={loading}>Create chatbot</Button>
            </div>
          </form>
        </CardBody>
      </Card>
    </div>
  );
}
