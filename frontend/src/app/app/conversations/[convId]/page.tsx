"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Bot, ExternalLink, Target, User } from "lucide-react";
import { PageHeader } from "@/components/app/shell";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { ErrorState, Skeleton } from "@/components/ui/feedback";
import { cn } from "@/lib/cn";
import { fmtDateTime, fmtDuration, fmtTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { ConversationDetail } from "@/lib/types";

const RULE_LABEL: Record<string, string> = { url_visit: "Visitor opened a page", custom_event: "Your website reported an action", source_link_click: "Visitor clicked a link in an answer" };

export default function ConversationPage() {
  const { convId } = useParams<{ convId: string }>();
  const router = useRouter();
  const { data: c, error, mutate } = useApi<ConversationDetail>(`/conversations/${convId}`, { refreshInterval: (d) => (d?.status === "active" ? 5000 : 0) });
  const back = <button onClick={() => (history.length > 1 ? router.back() : router.push("/app/conversations"))} className="mb-3 inline-flex items-center gap-1 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4" />Back</button>;
  if (error && !c) return <>{back}<Card><ErrorState error={error} onRetry={() => mutate()} /></Card></>;
  if (!c) return <div className="space-y-4"><Skeleton className="h-8 w-80" /><Skeleton className="h-96" /></div>;
  let day = "";
  return (
    <>
      <PageHeader back={back} title="Conversation" description={<>with <Link href={`/app/chatbots/${c.chatbot_id}`} className="font-medium text-brand-600 hover:underline">{c.chatbot_name}</Link> · started {fmtDateTime(c.started_at)}</>}
        actions={<div className="flex flex-wrap gap-1.5">{c.status === "active" ? <Badge tone="blue" dot>Ongoing</Badge> : <Badge>Ended</Badge>}
          {c.converted && <Badge tone="green">Reached a goal</Badge>}{c.is_preview && <Badge tone="amber">Test chat</Badge>}</div>} />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Transcript" description={`${c.message_count} messages · ${fmtDuration(c.duration_seconds)}`} />
          <CardBody className="space-y-4">
            {c.messages.map((m) => {
              const d = new Date(m.created_at).toDateString(); const sep = d !== day; day = d;
              const me = m.role === "user";
              return (
                <div key={m.id}>
                  {sep && <p className="my-2 text-center text-xs text-muted">{new Date(m.created_at).toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</p>}
                  <div className={cn("flex gap-2.5", me && "flex-row-reverse")}>
                    <span className={cn("grid size-7 shrink-0 place-items-center rounded-full", me ? "bg-slate-200 text-slate-600" : "bg-brand-100 text-brand-700")}>{me ? <User className="size-3.5" /> : <Bot className="size-3.5" />}</span>
                    <div className={cn("flex max-w-[80%] flex-col", me ? "items-end" : "items-start")}>
                      <div className={cn("whitespace-pre-wrap break-words rounded-2xl px-3.5 py-2 text-sm", me ? "rounded-tr-sm bg-brand-600 text-white" : m.fallback ? "rounded-tl-sm bg-amber-50 text-amber-900 ring-1 ring-amber-200" : "rounded-tl-sm bg-slate-100 text-ink")}>{m.content}</div>
                      {!!m.sources.length && <div className="mt-1 flex flex-wrap gap-1">{m.sources.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noopener noreferrer" className="inline-flex max-w-[240px] items-center gap-1 truncate rounded-full border border-line px-2 py-0.5 text-[11px] text-slate-600 hover:text-brand-700"><span className="truncate">{s.title || s.url}</span><ExternalLink className="size-2.5 shrink-0" /></a>)}</div>}
                      <span className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted">{fmtTime(m.created_at)}{m.fallback && !me && <Badge tone="amber">Not answered</Badge>}</span>
                    </div>
                  </div>
                </div>);
            })}
          </CardBody>
        </Card>
        <div className="space-y-6">
          <Card><CardHeader title="Visitor" /><CardBody>
            <dl className="space-y-2.5 text-sm">
              <div><dt className="text-muted">Type</dt><dd>{c.visitor_type === "returning" ? `Returning · ${c.visitor_conversations} conversations` : "New visitor"}</dd></div>
              {c.page_url && <div><dt className="text-muted">Started on</dt><dd className="break-all"><a href={c.page_url} target="_blank" rel="noopener noreferrer" className="text-brand-600 hover:underline">{c.page_url}</a></dd></div>}
              <div><dt className="text-muted">Unanswered questions</dt><dd>{c.unanswered_count}</dd></div>
            </dl></CardBody></Card>
          <Card><CardHeader title="Goals reached" /><CardBody>
            {!c.conversions.length ? <p className="text-sm text-muted">This conversation didn&apos;t lead to a goal.</p>
              : <ul className="space-y-2.5">{c.conversions.map((e) => <li key={e.name} className="flex gap-2.5 text-sm"><Target className="mt-0.5 size-4 text-emerald-600" />
                  <div><p className="font-medium">{e.name}</p><p className="text-xs text-muted">{RULE_LABEL[e.rule_type] || "Goal"} · {fmtDateTime(e.created_at)}</p>{e.page_url && <p className="text-xs break-all text-muted">{e.page_url}</p>}</div></li>)}</ul>}
          </CardBody></Card>
        </div>
      </div>
    </>
  );
}
