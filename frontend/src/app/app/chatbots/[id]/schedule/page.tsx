"use client";
import { useEffect, useMemo, useState } from "react";
import { CalendarClock, Pause, Play, RefreshCw } from "lucide-react";
import { useBot } from "@/components/app/bot-context";
import { useBotAction } from "@/components/app/chatbot-actions";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Alert, ErrorState, Skeleton, useToast } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { fmtDateTime, SCHEDULE_LABEL, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { Schedule } from "@/lib/types";

// shown Monday first; values follow the server's numbering (0 = Sunday)
const DAYS: [number, string, string][] = [[1, "Mon", "Monday"], [2, "Tue", "Tuesday"], [3, "Wed", "Wednesday"], [4, "Thu", "Thursday"],
  [5, "Fri", "Friday"], [6, "Sat", "Saturday"], [0, "Sun", "Sunday"]];

function browserTimeZone(): string {
  try { return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"; } catch { return "UTC"; }
}

function sameDays(a: number[], b: number[] | null) {
  return !!b && a.length === b.length && [...a].sort().every((d, i) => d === [...b].sort()[i]);
}

export default function ScheduleTab() {
  const { bot, refresh, running } = useBot();
  const toast = useToast();
  const { data, error, mutate } = useApi<Schedule>(`/chatbots/${bot.id}/schedule`, { refreshInterval: running ? 5000 : 30000 });
  const tz = useMemo(browserTimeZone, []);
  const [type, setType] = useState("daily");
  const [days, setDays] = useState<number[]>([1, 2, 3, 4, 5]);
  const [time, setTime] = useState("03:00");
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const { run, busy } = useBotAction(() => { refresh(); mutate(); });

  useEffect(() => {
    if (!data) return;
    setType(data.type);
    if (data.days) setDays(data.days);
    if (data.time) setTime(data.time);
  }, [data?.type, data?.days?.join(","), data?.time]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error && !data) return <Card><ErrorState error={error} onRetry={() => mutate()} /></Card>;
  if (!data) return <Skeleton className="h-96" />;

  const customChanged = type === "custom" && (!sameDays(days, data.days) || time !== data.time || tz !== data.timezone);
  const dirty = type !== data.type || customChanged;
  const custom = type === "custom";
  const unreadableCustom = data.type === "custom" && !data.days;   // set some other way; saving will replace it

  function toggleDay(d: number) {
    setErr(null);
    setDays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]));
  }

  async function save() {
    if (custom && !days.length) { setErr("Choose at least one day."); return; }
    setSaving(true); setErr(null);
    try {
      const body = custom ? { type, days, time, timezone: tz } : { type, timezone: tz };
      const s = await api<Schedule>(`/chatbots/${bot.id}/schedule`, { method: "PUT", body });
      mutate(s, false); refresh();
      toast("success", type === "off" ? "Automatic updates are turned off." : "Saved. Your chatbot will update " + s.summary.toLowerCase() + ".");
    } catch (e) { setErr((e as Error).message); } finally { setSaving(false); }
  }

  async function toggle() {
    setSaving(true);
    try {
      const s = await api<Schedule>(`/chatbots/${bot.id}/schedule/${data!.paused ? "resume" : "pause"}`, { method: "POST" });
      mutate(s, false); refresh();
      toast("success", s.paused ? "Automatic updates paused." : "Automatic updates resumed.");
    } catch (e) { toast("error", (e as Error).message); } finally { setSaving(false); }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <Card className="lg:col-span-3">
        <CardHeader title="Automatic updates"
          description="Your chatbot regularly checks your website and learns new or changed pages, and forgets pages you've removed. This keeps happening even when you're signed out." />
        <CardBody className="space-y-5">
          {bot.archived_at && <Alert tone="warning">Archived chatbots don't update. Restore this chatbot to turn automatic updates back on.</Alert>}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" role="radiogroup" aria-label="How often">
            {data.available_types.map((t) => (
              <button key={t} type="button" role="radio" aria-checked={type === t} onClick={() => { setType(t); setErr(null); }}
                className={cn("rounded-lg border px-3 py-2.5 text-left text-sm font-medium transition-colors",
                  type === t ? "border-brand-500 bg-brand-50 text-brand-700 ring-2 ring-brand-100" : "border-line text-slate-700 hover:bg-slate-50")}>
                {SCHEDULE_LABEL[t] ?? t}
              </button>))}
          </div>

          {custom && (
            <div className="space-y-4 rounded-xl border border-line bg-surface p-4">
              {unreadableCustom && <Alert tone="info">This chatbot has a custom schedule. Choose days and a time below to replace it.</Alert>}
              <fieldset>
                <legend className="text-sm font-medium text-ink">On these days</legend>
                <div className="mt-2 flex flex-wrap gap-2">
                  {DAYS.map(([d, short, long]) => {
                    const on = days.includes(d);
                    return (
                      <button key={d} type="button" aria-pressed={on} aria-label={long} onClick={() => toggleDay(d)}
                        className={cn("h-9 min-w-12 rounded-lg border px-3 text-sm font-medium transition-colors",
                          on ? "border-brand-500 bg-brand-600 text-white" : "border-line bg-white text-slate-700 hover:bg-slate-50")}>
                        {short}
                      </button>);
                  })}
                </div>
                <div className="mt-2 flex gap-3 text-xs">
                  <button type="button" className="text-brand-600 hover:underline" onClick={() => setDays([1, 2, 3, 4, 5])}>Weekdays</button>
                  <button type="button" className="text-brand-600 hover:underline" onClick={() => setDays([0, 1, 2, 3, 4, 5, 6])}>Every day</button>
                  <button type="button" className="text-brand-600 hover:underline" onClick={() => setDays([0, 6])}>Weekends</button>
                </div>
              </fieldset>
              <Field label="At" hint={`Your time zone: ${tz.replace(/_/g, " ")}`}>
                {(id, d) => <Input id={id} aria-describedby={d} type="time" value={time} onChange={(e) => { setTime(e.target.value); setErr(null); }} className="w-36" />}
              </Field>
            </div>)}

          {err && <Alert tone="error">{err}</Alert>}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <div className="flex flex-wrap gap-2">
              {data.type !== "off" && (
                <Button variant="outline" onClick={toggle} loading={saving && !dirty} disabled={!!bot.archived_at}>
                  {data.paused ? <><Play className="size-4" />Resume</> : <><Pause className="size-4" />Pause</>}
                </Button>)}
              <Button variant="outline" onClick={() => run(bot, "crawl")} loading={busy === "crawl"}
                disabled={running || bot.build_status !== "ready" || !!bot.archived_at}>
                <RefreshCw className="size-4" />{running ? "Updating…" : "Update now"}
              </Button>
            </div>
            <Button onClick={save} disabled={!dirty} loading={saving && dirty}>Save</Button>
          </div>
        </CardBody>
      </Card>

      <div className="space-y-6 lg:col-span-2">
        <Card>
          <CardHeader title="Overview" />
          <CardBody className="space-y-3 text-sm">
            <div className="flex justify-between gap-4"><span className="text-muted">How often</span>
              <span className="text-right font-medium">{data.summary}{data.paused && " · paused"}</span></div>
            <div className="flex justify-between gap-4"><span className="text-muted">Last updated</span>
              <span className="text-right">{data.last_crawled_at ? fmtDateTime(data.last_crawled_at) : "Not yet"}</span></div>
            <div className="flex justify-between gap-4"><span className="text-muted">Next update</span>
              <span className="text-right font-medium">{data.next_crawl_at ? `${fmtDateTime(data.next_crawl_at)} (${timeAgo(data.next_crawl_at)})` : "None planned"}</span></div>
            {data.upcoming.length > 1 && (
              <div>
                <p className="text-muted">Coming up</p>
                <ul className="mt-1 space-y-0.5">
                  {data.upcoming.map((u) => <li key={u} className="flex items-center gap-2 tabular-nums"><CalendarClock className="size-3.5 text-slate-400" />{fmtDateTime(u)}</li>)}
                </ul>
              </div>)}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Recent automatic updates" />
          <CardBody className="py-2">
            {!data.recent_scheduled_runs.length ? <p className="py-4 text-sm text-muted">No automatic updates yet.</p> : (
              <ul className="divide-y divide-line">
                {data.recent_scheduled_runs.map((e) => (
                  <li key={e.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                    <div>
                      <p>{fmtDateTime(e.started_at || e.created_at)}</p>
                      <p className="text-xs text-muted">{e.pages_new} new · {e.pages_updated} updated · {e.pages_removed} removed</p>
                    </div>
                    <StatusBadge status={e.status} />
                  </li>))}
              </ul>)}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
