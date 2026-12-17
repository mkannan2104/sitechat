"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { MessagesSquare, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/field";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { qs } from "@/lib/api";
import { fmtDateTime, fmtDuration, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { ChatbotList, ConversationRow, Paged } from "@/lib/types";

/** Conversation list with filters. With `botId` it's scoped to one chatbot (detail tab); otherwise a chatbot filter is shown. */
export function ConversationsView({ botId }: { botId?: string }) {
  const [q, setQ] = useState(""); const [dq, setDq] = useState("");
  const [bot, setBot] = useState(botId || "");
  const [visitor, setVisitor] = useState("all"); const [outcome, setOutcome] = useState("all");
  const [from, setFrom] = useState(""); const [to, setTo] = useState("");
  const [preview, setPreview] = useState(false);
  const [page, setPage] = useState(1);
  useEffect(() => { const t = setTimeout(() => { setDq(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const { data: bots } = useApi<ChatbotList>(botId ? null : "/chatbots?page_size=100&sort=name&order=asc");
  const { data, error, isLoading, mutate } = useApi<Paged<ConversationRow>>(`/conversations${qs({ chatbot_id: bot, q: dq, visitor, outcome, from, to,
    include_preview: preview || undefined, page, page_size: 20 })}`, { refreshInterval: 15000 });
  const reset = (fn: () => void) => { fn(); setPage(1); };
  const filtered = dq || visitor !== "all" || outcome !== "all" || from || to || (!botId && bot);
  return (
    <Card>
      <div className="grid gap-2 border-b border-line p-4 sm:grid-cols-2 xl:grid-cols-[1fr_auto_auto_auto_auto]">
        <div className="relative sm:col-span-2 xl:col-span-1"><Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search messages or pages" className="pl-9" aria-label="Search conversations" /></div>
        {!botId && <Select value={bot} onChange={(e) => reset(() => setBot(e.target.value))} aria-label="Chatbot" className="xl:w-48">
          <option value="">All chatbots</option>{bots?.items.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</Select>}
        <Select value={visitor} onChange={(e) => reset(() => setVisitor(e.target.value))} aria-label="Visitor type" className="xl:w-40">
          <option value="all">All visitors</option><option value="new">New visitors</option><option value="returning">Returning visitors</option></Select>
        <Select value={outcome} onChange={(e) => reset(() => setOutcome(e.target.value))} aria-label="Outcome" className="xl:w-40">
          <option value="all">All outcomes</option><option value="converted">Reached a goal</option><option value="unanswered">Has unanswered questions</option><option value="answered">All questions answered</option></Select>
        <div className="flex items-center gap-1.5 rounded-lg border border-line px-2 shadow-sm">
          <input type="date" value={from} max={to || undefined} onChange={(e) => reset(() => setFrom(e.target.value))} aria-label="From date" className="h-9 bg-transparent text-[13px] focus:outline-none" />
          <span className="text-slate-400">–</span>
          <input type="date" value={to} min={from || undefined} onChange={(e) => reset(() => setTo(e.target.value))} aria-label="To date" className="h-9 bg-transparent text-[13px] focus:outline-none" />
        </div>
      </div>
      <label className="flex items-center gap-2 border-b border-line px-4 py-2 text-[13px] text-muted">
        <input type="checkbox" checked={preview} onChange={(e) => reset(() => setPreview(e.target.checked))} className="accent-brand-600" />Include my dashboard test chats</label>
      {error && !data ? <ErrorState error={error} onRetry={() => mutate()} />
        : isLoading && !data ? <div className="space-y-3 p-4">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-12" />)}</div>
        : data && !data.items.length ? <EmptyState icon={MessagesSquare} title={filtered ? "No conversations match" : "No conversations yet"}
            description={filtered ? "Try different filters." : "Conversations appear here when visitors chat with your chatbot."} />
        : data && <>
          <Table><thead><tr><Th>Conversation</Th>{!botId && <Th>Chatbot</Th>}<Th>Visitor</Th><Th>Status</Th><Th className="text-right">Messages</Th><Th>Duration</Th><Th>Last message</Th></tr></thead>
            <tbody>{data.items.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50/60">
                <Td className="max-w-[340px]"><Link href={`/app/conversations/${c.id}`} className="block truncate font-medium text-ink hover:text-brand-700">{c.first_message || "No message"}</Link>
                  <p className="truncate text-xs text-muted">Started {fmtDateTime(c.started_at)}{c.page_url && ` · ${c.page_url.replace(/^https?:\/\//, "")}`}</p></Td>
                {!botId && <Td className="whitespace-nowrap text-slate-600">{c.chatbot_name}</Td>}
                <Td><Badge tone={c.visitor_type === "returning" ? "violet" : "gray"}>{c.visitor_type === "returning" ? "Returning" : "New"}</Badge>{c.is_preview && <Badge tone="amber" className="ml-1">Test</Badge>}</Td>
                <Td><div className="flex flex-wrap gap-1">
                  {c.status === "active" ? <Badge tone="blue" dot>Ongoing</Badge> : <Badge tone="gray">Ended</Badge>}
                  {c.converted && <Badge tone="green">Reached a goal</Badge>}{c.unanswered_count > 0 && <Badge tone="amber">{c.unanswered_count} unanswered</Badge>}</div></Td>
                <Td className="text-right tabular-nums">{c.message_count}</Td>
                <Td className="tabular-nums text-slate-600">{fmtDuration(c.duration_seconds)}</Td>
                <Td className="whitespace-nowrap text-slate-600">{timeAgo(c.last_message_at)}</Td>
              </tr>))}</tbody></Table>
          <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} noun="conversations" />
        </>}
    </Card>
  );
}
