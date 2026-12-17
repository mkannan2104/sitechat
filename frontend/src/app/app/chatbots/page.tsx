"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Bot, ExternalLink, Plus, Search, X } from "lucide-react";
import { BotActionsMenu } from "@/components/app/chatbot-actions";
import { ProgressBar } from "@/components/app/build-progress";
import { PageHeader } from "@/components/app/shell";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/field";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { qs } from "@/lib/api";
import { cn } from "@/lib/cn";
import { fmtDate, fmtNum, hostOf, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { ChatbotList } from "@/lib/types";

const TABS = [["all", "All"], ["active", "Live"], ["processing", "Setting up"], ["failed", "Setup failed"], ["inactive", "Paused"], ["archived", "Archived"]] as const;

export default function ChatbotsPage() {
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  const [status, setStatus] = useState("all");
  const [sort, setSort] = useState("created_at");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  useEffect(() => { const t = setTimeout(() => { setDq(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const { data, error, isLoading, mutate } = useApi<ChatbotList>(`/chatbots${qs({ q: dq, status, sort, order, page, page_size: pageSize })}`, {
    refreshInterval: (d) => (d?.items.some((b) => b.latest_execution && ["queued", "running"].includes(b.latest_execution.status)) ? 3000 : 30000),
  });
  const onSort = (k: string) => { if (k === sort) setOrder(order === "asc" ? "desc" : "asc"); else { setSort(k); setOrder(k === "name" ? "asc" : "desc"); } setPage(1); };
  const th = (k: string, label: string, cls?: string) => <Th sort={k} active={sort === k} order={order} onSort={onSort} className={cls}>{label}</Th>;
  const filtered = dq || status !== "all";

  return (
    <>
      <PageHeader title="Chatbots" description="Each chatbot learns one website and keeps up to date automatically."
        actions={<ButtonLink href="/app/chatbots/new"><Plus className="size-4" />New chatbot</ButtonLink>} />
      <Card>
        <div className="flex flex-col gap-3 border-b border-line p-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="-mx-1 flex gap-1 overflow-x-auto px-1" role="tablist" aria-label="Filter by status">
            {TABS.map(([k, l]) => (
              <button key={k} role="tab" aria-selected={status === k} onClick={() => { setStatus(k); setPage(1); }}
                className={cn("inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md px-3 text-[13px] font-medium",
                  status === k ? "bg-white text-ink shadow-sm ring-1 ring-line" : "text-slate-600 hover:bg-slate-100")}>
                {l}{data && <span className={cn("rounded-full px-1.5 text-[11px] tabular-nums", status === k ? "bg-slate-100" : "bg-slate-100 text-slate-500")}>{data.counts[k] ?? 0}</span>}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <div className="relative flex-1 lg:w-72">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or website" className="pl-9 pr-8" aria-label="Search chatbots" />
              {q && <button onClick={() => setQ("")} className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-600" aria-label="Clear search"><X className="size-3.5" /></button>}
            </div>
            <Select value={`${sort}:${order}`} onChange={(e) => { const [s, o] = e.target.value.split(":"); setSort(s); setOrder(o as "asc" | "desc"); setPage(1); }} className="w-44 lg:hidden" aria-label="Sort">
              <option value="created_at:desc">Newest first</option><option value="created_at:asc">Oldest first</option>
              <option value="name:asc">Name A–Z</option><option value="conversations:desc">Most conversations</option>
              <option value="last_crawled_at:desc">Recently updated</option>
            </Select>
          </div>
        </div>
        {error && !data ? <ErrorState error={error} onRetry={() => mutate()} />
          : isLoading && !data ? <div className="space-y-3 p-4">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12" />)}</div>
          : data && data.items.length === 0 ? (
            filtered ? <EmptyState icon={Search} title="No chatbots match" description="Try a different search or status filter."
                action={<button className="text-sm font-medium text-brand-600" onClick={() => { setQ(""); setStatus("all"); }}>Clear filters</button>} />
              : <EmptyState icon={Bot} title="No chatbots yet" description="Create your first chatbot from your website address."
                action={<ButtonLink href="/app/chatbots/new"><Plus className="size-4" />New chatbot</ButtonLink>} />)
          : data && (
            <>
              <Table className="min-w-0">
                <thead><tr>
                  {th("name", "Chatbot", "min-w-[220px]")}<Th>Status</Th>{th("conversations", "Conversations", "text-right")}{th("pages_indexed", "Pages", "text-right")}
                  {th("last_crawled_at", "Last updated")}{th("next_crawl_at", "Next update")}{th("created_at", "Created")}<Th><span className="sr-only">Actions</span></Th>
                </tr></thead>
                <tbody>
                  {data.items.map((b) => {
                    const running = b.latest_execution && ["queued", "running"].includes(b.latest_execution.status);
                    return (
                      <tr key={b.id} className="hover:bg-slate-50/60">
                        <Td>
                          <Link href={`/app/chatbots/${b.id}`} className="font-medium text-ink hover:text-brand-700">{b.name}</Link>
                          <a href={b.website_url} target="_blank" rel="noopener noreferrer" className="mt-0.5 flex items-center gap-1 text-xs text-muted hover:text-brand-600">
                            {hostOf(b.website_url)}<ExternalLink className="size-3" /></a>
                          {running && b.latest_execution && <div className="mt-2 max-w-[260px]"><ProgressBar p={b.latest_execution} compact /></div>}
                        </Td>
                        <Td><StatusBadge status={b.status} kind="bot" />{running && b.status !== "processing" && <p className="mt-1 text-xs text-brand-700">Updating…</p>}</Td>
                        <Td className="text-right tabular-nums">{fmtNum(b.conversations)}</Td>
                        <Td className="text-right tabular-nums">{fmtNum(b.pages_indexed)}</Td>
                        <Td className="whitespace-nowrap text-slate-600" title={b.last_crawled_at || ""}>{timeAgo(b.last_crawled_at)}</Td>
                        <Td className="whitespace-nowrap text-slate-600">{b.next_crawl_at ? timeAgo(b.next_crawl_at) : <span className="text-muted">{b.schedule.type === "off" ? "Off" : b.schedule.paused ? "Paused" : "—"}</span>}</Td>
                        <Td className="whitespace-nowrap text-slate-600">{fmtDate(b.created_at)}</Td>
                        <Td className="text-right"><BotActionsMenu bot={b} onChanged={() => mutate()} /></Td>
                      </tr>
                    );
                  })}
                </tbody>
              </Table>
              <div className="flex flex-wrap items-center justify-between border-t border-line">
                <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} noun="chatbots" />
                <label className="flex items-center gap-2 px-4 pb-3 text-sm text-muted sm:pb-0">Rows
                  <Select value={pageSize} onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }} className="h-8 w-20">
                    {[10, 25, 50].map((n) => <option key={n}>{n}</option>)}</Select></label>
              </div>
            </>)}
      </Card>
    </>
  );
}
