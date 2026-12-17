"use client";
import Link from "next/link";
import { useState } from "react";
import { History } from "lucide-react";
import { useBot } from "@/components/app/bot-context";
import { StatusBadge } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/feedback";
import { Select } from "@/components/ui/field";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { qs } from "@/lib/api";
import { fmtDate, fmtDateTime, fmtDuration, TRIGGER_LABEL } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { Execution, Paged } from "@/lib/types";

export default function CrawlsTab() {
  const { bot, running } = useBot();
  const [status, setStatus] = useState("all"); const [trigger, setTrigger] = useState("all"); const [page, setPage] = useState(1);
  const { data, error, isLoading, mutate } = useApi<Paged<Execution>>(`/chatbots/${bot.id}/executions${qs({ status, trigger, page })}`, { refreshInterval: running ? 2000 : 30000 });
  return (
    <Card>
      <CardHeader title="Update history" description="Each time your chatbot learned your website, and what changed." action={<>
        <Select value={trigger} onChange={(e) => { setTrigger(e.target.value); setPage(1); }} className="h-8 w-36" aria-label="Type">
          <option value="all">All types</option><option value="initial">Setup</option><option value="manual">Manual update</option><option value="scheduled">Automatic update</option></Select>
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="h-8 w-36" aria-label="Status">
          <option value="all">All statuses</option><option value="completed">Done</option><option value="failed">Didn&apos;t finish</option><option value="running">In progress</option><option value="queued">Waiting to start</option><option value="cancelled">Cancelled</option></Select></>} />
      {error && !data ? <ErrorState error={error} onRetry={() => mutate()} />
        : isLoading && !data ? <div className="space-y-3 p-4">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-10" />)}</div>
        : data && !data.items.length ? <EmptyState icon={History} title="No updates match" description="Change the filters to see more." />
        : data && <>
          <Table><thead><tr><Th>Update</Th><Th>Status</Th><Th>Started</Th><Th>Finished</Th><Th className="text-right">Pages checked</Th>
            <Th className="text-right">New</Th><Th className="text-right">Updated</Th><Th className="text-right">Removed</Th><Th className="text-right">Couldn&apos;t open</Th></tr></thead>
            <tbody>{data.items.map((e) => (
              <tr key={e.id} className="hover:bg-slate-50/60">
                <Td><Link href={`/app/chatbots/${bot.id}/crawls/${e.id}`} className="text-sm font-medium text-brand-700 hover:underline">{fmtDate(e.started_at || e.created_at)}</Link>
                  <p className="text-xs text-muted">{TRIGGER_LABEL[e.trigger]}{e.duration_seconds !== null && ` · ${fmtDuration(e.duration_seconds)}`}</p></Td>
                <Td><StatusBadge status={e.status} />{e.error && <p className="mt-1 max-w-[220px] truncate text-xs text-red-600" title={e.error}>{e.error}</p>}</Td>
                <Td className="whitespace-nowrap text-slate-600">{fmtDateTime(e.started_at)}</Td><Td className="whitespace-nowrap text-slate-600">{fmtDateTime(e.completed_at)}</Td>
                {[e.pages_crawled, e.pages_new, e.pages_updated, e.pages_removed, e.pages_failed].map((n, i) => <Td key={i} className="text-right tabular-nums">{n}</Td>)}
              </tr>))}</tbody></Table>
          <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} noun="updates" />
        </>}
    </Card>
  );
}
