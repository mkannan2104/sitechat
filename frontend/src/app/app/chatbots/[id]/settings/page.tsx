"use client";
import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { useBot } from "@/components/app/bot-context";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Alert, useToast } from "@/components/ui/feedback";
import { Field, Input, Select, Switch, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { INDUSTRIES, PERSONALITIES } from "@/lib/chatbot";
import type { BotSettings, ChatbotDetail, ConversionRule, WidgetSettings } from "@/lib/types";

type Form = { name: string; max_pages: number; settings: BotSettings; widget: WidgetSettings; domains: string; rules: ConversionRule[] };
const fromBot = (b: ChatbotDetail): Form => ({ name: b.name, max_pages: b.max_pages, settings: { ...b.settings }, widget: { ...b.widget },
  domains: b.allowed_domains.join("\n"), rules: b.conversion_rules.map((r) => ({ ...r })) });

const ANSWER_LENGTHS: [number, string][] = [[150, "Short"], [300, "Medium"], [500, "Long"]];
const nearestLength = (v: number) => ANSWER_LENGTHS.reduce((a, [n]) => (Math.abs(n - v) < Math.abs(a - v) ? n : a), ANSWER_LENGTHS[0][0]);

export default function SettingsTab() {
  const { bot, refresh } = useBot();
  const toast = useToast();
  const [f, setF] = useState<Form>(() => fromBot(bot));
  const [saved, setSaved] = useState<string>(() => JSON.stringify(fromBot(bot)));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {                       // pick up server changes when nothing is being edited
    if (JSON.stringify(f) === saved) { const n = fromBot(bot); setF(n); setSaved(JSON.stringify(n)); }
  }, [bot.updated_at]); // eslint-disable-line react-hooks/exhaustive-deps
  const dirty = JSON.stringify(f) !== saved;
  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => { if (dirty) { e.preventDefault(); } };
    window.addEventListener("beforeunload", h); return () => window.removeEventListener("beforeunload", h);
  }, [dirty]);
  const st = <K extends keyof BotSettings>(k: K, v: BotSettings[K]) => setF((x) => ({ ...x, settings: { ...x.settings, [k]: v } }));
  const wd = <K extends keyof WidgetSettings>(k: K, v: WidgetSettings[K]) => setF((x) => ({ ...x, widget: { ...x.widget, [k]: v } }));

  async function save() {
    setError(null);
    if (!f.name.trim()) return setError("Name can't be empty.");
    if (!/^#[0-9a-fA-F]{6}$/.test(f.widget.color)) return setError("Please pick a colour with the colour picker, or enter one like #4b54b4.");
    for (const r of f.rules) if (!r.name.trim() || (r.type !== "source_link_click" && !r.value.trim())) return setError("Each goal needs a name and the detail it should look for.");
    setSaving(true);
    try {
      const b = await api<ChatbotDetail>(`/chatbots/${bot.id}`, { method: "PATCH", body: {
        name: f.name.trim(), max_pages: f.max_pages, settings: f.settings, widget: f.widget,
        allowed_domains: f.domains.split(/[\n,]/).map((d) => d.trim()).filter(Boolean), conversion_rules: f.rules } });
      const n = fromBot(b); setF(n); setSaved(JSON.stringify(n)); refresh();
      toast("success", "Settings saved.");
    } catch (e) { setError((e as Error).message); } finally { setSaving(false); }
  }

  return (
    <div className="space-y-6 pb-20">
      <Card><CardHeader title="General" /><CardBody className="grid gap-5 sm:grid-cols-2">
        <Field label="Chatbot name">{(id) => <Input id={id} value={f.name} maxLength={120} onChange={(e) => setF({ ...f, name: e.target.value })} />}</Field>
        <Field label="Most pages to learn" hint="Between 1 and 500. Takes effect at the next update.">{(id, d) => <Input id={id} aria-describedby={d} type="number" min={1} max={500} value={f.max_pages}
          onChange={(e) => setF({ ...f, max_pages: Math.min(500, Math.max(1, parseInt(e.target.value || "1", 10))) })} />}</Field>
        <Field label="Website" hint="To use a different website, create a new chatbot.">{(id, d) => <Input id={id} aria-describedby={d} value={bot.website_url} disabled />}</Field>
      </CardBody></Card>

      <Card><CardHeader title="How your chatbot replies" description="Choose how your chatbot talks to visitors." /><CardBody className="space-y-5">
        <div className="grid gap-5 sm:grid-cols-3">
          <Field label="Industry">{(id) => <Select id={id} value={f.settings.industry} onChange={(e) => st("industry", e.target.value)}>{INDUSTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}</Field>
          <Field label="Tone">{(id) => <Select id={id} value={f.settings.personality} onChange={(e) => st("personality", e.target.value)}>{PERSONALITIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}</Field>
          <Field label="Answer language">{(id) => <Input id={id} value={f.settings.language} maxLength={40} onChange={(e) => st("language", e.target.value)} />}</Field>
        </div>
        <Field label="Welcome message">{(id) => <Input id={id} value={f.settings.welcome_message} maxLength={500} onChange={(e) => st("welcome_message", e.target.value)} />}</Field>
        <Field label="Reply when it doesn't know the answer" hint="Sent when your website doesn't cover the visitor's question.">{(id, d) => <Input id={id} aria-describedby={d} value={f.settings.fallback_message} maxLength={500} onChange={(e) => st("fallback_message", e.target.value)} />}</Field>
        <Field label="Extra instructions" hint="Optional. For example: “Always suggest booking online.” Up to 2,000 characters.">
          {(id, d) => <Textarea id={id} aria-describedby={d} value={f.settings.instructions} maxLength={2000} onChange={(e) => st("instructions", e.target.value)} />}</Field>
        <Field label="Answer length" className="sm:max-w-xs">{(id) => <Select id={id} value={nearestLength(f.settings.max_response_tokens)}
          onChange={(e) => st("max_response_tokens", Number(e.target.value))}>{ANSWER_LENGTHS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}</Field>
        <Switch checked={f.settings.knowledge_only} onChange={(v) => st("knowledge_only", v)} label="Answer only from your website"
          description="Recommended. Turn this off to also answer general questions not covered by your website." />
      </CardBody></Card>

      <Card><CardHeader title="Chat appearance" /><CardBody className="grid gap-5 sm:grid-cols-2">
        <Field label="Title">{(id) => <Input id={id} value={f.widget.title} maxLength={60} onChange={(e) => wd("title", e.target.value)} />}</Field>
        <Field label="Subtitle">{(id) => <Input id={id} value={f.widget.subtitle} maxLength={80} onChange={(e) => wd("subtitle", e.target.value)} />}</Field>
        <Field label="Brand colour">{(id) => <div className="flex gap-2"><input type="color" value={f.widget.color} onChange={(e) => wd("color", e.target.value)} className="h-10 w-12 cursor-pointer rounded-lg border border-line" aria-label="Pick colour" />
          <Input id={id} value={f.widget.color} onChange={(e) => wd("color", e.target.value)} className="" /></div>}</Field>
        <Field label="Position">{(id) => <Select id={id} value={f.widget.position} onChange={(e) => wd("position", e.target.value as "left" | "right")}><option value="right">Bottom right</option><option value="left">Bottom left</option></Select>}</Field>
        <Field label="Chat button text">{(id) => <Input id={id} value={f.widget.launcher_label} maxLength={40} onChange={(e) => wd("launcher_label", e.target.value)} />}</Field>
        <div className="space-y-4 sm:pt-6">
          <Switch checked={f.widget.show_sources} onChange={(v) => wd("show_sources", v)} label="Show links to the pages used in each answer" />
          <Switch checked={f.widget.open_on_load} onChange={(v) => wd("open_on_load", v)} label="Open chat automatically on first visit" />
        </div>
      </CardBody></Card>

      <Card><CardHeader title="Websites that can show your chatbot" description="Leave empty to allow your chatbot on any website." /><CardBody>
        <Field hint="One website address per line, e.g. example.com. Add *.example.com to include addresses like shop.example.com.">{(id, d) => <Textarea id={id} aria-describedby={d} value={f.domains} onChange={(e) => setF({ ...f, domains: e.target.value })} className="" placeholder={"example.com\n*.example.com"} />}</Field>
      </CardBody></Card>

      <Card><CardHeader title="Goals" description="Count a chat as a success when the visitor goes on to do one of these within 7 days."
        action={<Button size="sm" variant="outline" disabled={f.rules.length >= 20} onClick={() => setF({ ...f, rules: [...f.rules, { type: "url_visit", name: "", value: "" }] })}><Plus className="size-3.5" />Add goal</Button>} />
        <CardBody className="space-y-3">
          {!f.rules.length && <p className="text-sm text-muted">No goals yet. For example, count a visit to your “thank you” page after someone books or buys.</p>}
          {f.rules.map((r, i) => {
            const upd = (p: Partial<ConversionRule>) => setF({ ...f, rules: f.rules.map((x, j) => (j === i ? { ...x, ...p } : x)) });
            return (
              <div key={i} className="grid items-end gap-3 rounded-lg border border-line p-3 sm:grid-cols-[180px_1fr_1fr_auto]">
                <Field label="When">{(id) => <Select id={id} value={r.type} onChange={(e) => upd({ type: e.target.value as ConversionRule["type"], value: "" })}>
                  <option value="url_visit">Visitor opens a page</option><option value="custom_event">Your website reports an action</option><option value="source_link_click">Visitor clicks a link in an answer</option></Select>}</Field>
                <Field label="Name">{(id) => <Input id={id} value={r.name} maxLength={80} onChange={(e) => upd({ name: e.target.value })} placeholder="e.g. Booked appointment" />}</Field>
                {r.type === "source_link_click" ? <p className="pb-2.5 text-sm text-muted">Any click on a link your chatbot shares in an answer</p>
                  : <Field label={r.type === "url_visit" ? "Page address contains" : "Action name"} hint={r.type === "custom_event" ? "Needs one line of code added by your web developer — see “For your web developer” on the Add to your website tab." : undefined}>{(id, d) => <Input id={id} aria-describedby={d} value={r.value} maxLength={300} className=""
                      onChange={(e) => upd({ value: e.target.value })} placeholder={r.type === "url_visit" ? "/thank-you" : "signup"} />}</Field>}
                <button type="button" onClick={() => setF({ ...f, rules: f.rules.filter((_, j) => j !== i) })} className="grid size-10 place-items-center rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600" aria-label={`Remove goal ${r.name || i + 1}`}><Trash2 className="size-4" /></button>
              </div>);
          })}
        </CardBody></Card>

      <div className="sticky bottom-0 z-10 -mx-4 border-t border-line bg-white/90 px-4 py-3 backdrop-blur sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {error ? <Alert tone="error" className="py-2">{error}</Alert> : <span className="text-sm text-muted">{dirty ? "You have unsaved changes." : "All changes saved."}</span>}
          <div className="flex gap-2">
            <Button variant="outline" disabled={!dirty || saving} onClick={() => { setF(JSON.parse(saved)); setError(null); }}>Discard</Button>
            <Button onClick={save} disabled={!dirty} loading={saving}>Save changes</Button>
          </div>
        </div>
      </div>
    </div>
  );
}
