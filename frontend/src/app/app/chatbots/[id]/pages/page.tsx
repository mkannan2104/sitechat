"use client";
import { Fragment, useEffect, useState } from "react";
import { ExternalLink, FileText, Search } from "lucide-react";
import { useBot } from "@/components/app/bot-context";
import { StatusBadge } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/field";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { qs } from "@/lib/api";
import { fmtNum, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { Paged, PageRow } from "@/lib/types";

export default function PagesTab() {
  const { bot } = useBot();
  const [q, setQ] = useState(""); const [dq, setDq] = useState("");
  const [status, setStatus] = useState("active");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => { const t = setTimeout(() => { setDq(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const { data, error, isLoading, mutate } = useApi<Paged<PageRow>>(`/chatbots/${bot.id}/pages${qs({ q: dq, status, page, page_size: 25 })}`);
  return (
    <Card>
      <CardHeader title="Pages" description="The pages of your website your chatbot has learned. Removed pages are no longer used in answers." />
      <div className="flex flex-col gap-2 border-b border-line p-4 sm:flex-row">
        <div className="relative flex-1"><Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by page address or title" className="pl-9" aria-label="Search pages" /></div>
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="sm:w-44" aria-label="Page status">
          <option value="active">Learned</option><option value="unavailable">Temporarily unreachable</option><option value="removed">Removed</option><option value="all">All pages</option>
        </Select>
      </div>
      {error && !data ? <ErrorState error={error} onRetry={() => mutate()} />
        : isLoading && !data ? <div className="space-y-3 p-4">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-10" />)}</div>
        : data && !data.items.length ? <EmptyState icon={FileText} title={dq || status !== "active" ? "No pages match" : "No pages learned yet"}
            description={bot.build_status === "processing" ? "Pages appear here once your chatbot has finished learning your website." : "Try another filter."} />
        : data && <>
          <Table><thead><tr><Th>Page</Th><Th>Status</Th><Th>Category</Th><Th className="text-right">Words</Th><Th>Last changed</Th><Th>Last checked</Th></tr></thead>
            <tbody>{data.items.map((p) => (
              <Fragment key={p.id}>
                <tr className="cursor-pointer hover:bg-slate-50/60" onClick={() => setOpen(open === p.id ? null : p.id)}>
                  <Td className="max-w-[380px]"><p className="truncate font-medium text-ink">{p.title || "Untitled page"}</p>
                    <a href={p.url} target="_blank" rel="noopener noreferrer" onClick={(e) => e.stopPropagation()} className="flex items-center gap-1 truncate text-xs text-muted hover:text-brand-600">
                      <span className="truncate">{p.url}</span><ExternalLink className="size-3 shrink-0" /></a></Td>
                  <Td><StatusBadge status={p.status} kind="page" /></Td>
                  <Td className="capitalize text-slate-600">{p.category || "—"}</Td>
                  <Td className="text-right tabular-nums">{fmtNum(p.words)}</Td>
                  <Td className="whitespace-nowrap text-slate-600">{timeAgo(p.last_changed_at)}</Td><Td className="whitespace-nowrap text-slate-600">{timeAgo(p.last_crawled_at)}</Td>
                </tr>
                {open === p.id && <tr><Td colSpan={6} className="bg-slate-50/70 text-sm text-slate-700">
                  <p className="font-medium text-ink">Summary</p><p className="mt-1">{p.summary || "No summary."}</p>
                  <p className="mt-2 text-xs text-muted">First found {timeAgo(p.first_seen_at)}</p></Td></tr>}
              </Fragment>))}</tbody></Table>
          <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} noun="pages" />
        </>}
    </Card>
  );
}
