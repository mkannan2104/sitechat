"use client";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { BotCtx } from "@/components/app/bot-context";
import { ArrowLeft, ExternalLink, RefreshCw } from "lucide-react";
import { BotActionsMenu, useBotAction } from "@/components/app/chatbot-actions";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorState, Skeleton } from "@/components/ui/feedback";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { hostOf } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { ChatbotDetail } from "@/lib/types";


const TABS = [["", "Overview"], ["pages", "Pages"], ["crawls", "Update history"], ["conversations", "Conversations"], ["analytics", "Analytics"],
  ["schedule", "Schedule"], ["integration", "Add to your website"], ["settings", "Settings"]] as const;

export default function ChatbotLayout({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>();
  const path = usePathname();
  const { data: bot, error, mutate } = useApi<ChatbotDetail>(`/chatbots/${id}`, {
    refreshInterval: (d) => (d?.latest_execution && ["queued", "running"].includes(d.latest_execution.status) ? 2000 : 30000),
  });
  const running = !!bot?.latest_execution && ["queued", "running"].includes(bot.latest_execution.status);
  const { run, busy } = useBotAction(() => mutate());

  if (error && !bot) {
    const nf = error instanceof ApiError && error.status === 404;
    return <Card><ErrorState error={nf ? new Error("This chatbot doesn't exist or was deleted.") : error} onRetry={nf ? undefined : () => mutate()} />
      {nf && <p className="pb-8 text-center"><Link href="/app/chatbots" className="text-sm font-medium text-brand-600">Back to chatbots</Link></p>}</Card>;
  }
  if (!bot) return <div className="space-y-4"><Skeleton className="h-8 w-64" /><Skeleton className="h-5 w-96" /><Skeleton className="h-10 w-full" /><Skeleton className="h-72 w-full" /></div>;
  const base = `/app/chatbots/${bot.id}`;
  return (
    <BotCtx.Provider value={{ bot, refresh: () => mutate(), running }}>
      <Link href="/app/chatbots" className="mb-3 inline-flex items-center gap-1 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4" />Chatbots</Link>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="truncate text-xl font-semibold tracking-tight text-ink sm:text-2xl">{bot.name}</h1>
            <StatusBadge status={bot.status} kind="bot" />
            {running && bot.status !== "processing" && <span className="inline-flex items-center gap-1 text-xs font-medium text-brand-700"><RefreshCw className="size-3 animate-spin" />Updating…</span>}
          </div>
          <a href={bot.website_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex items-center gap-1 text-sm text-muted hover:text-brand-600">
            {hostOf(bot.website_url)}<ExternalLink className="size-3.5" /></a>
        </div>
        <div className="flex items-center gap-2">
          {bot.build_status === "ready" && !bot.archived_at && (
            <Button variant="outline" size="sm" disabled={running} loading={busy === "crawl"} onClick={() => run(bot, "crawl")}>
              {!busy && <RefreshCw className="size-3.5" />}{running ? "Updating…" : "Update now"}</Button>)}
          <BotActionsMenu bot={bot} onChanged={() => mutate()} showView={false} />
        </div>
      </div>
      <nav className="-mx-4 mb-6 overflow-x-auto border-b border-line px-4 sm:mx-0 sm:px-0" aria-label="Chatbot sections">
        <div className="flex gap-2">
          {TABS.map(([seg, label]) => {
            const href = seg ? `${base}/${seg}` : base;
            const active = seg ? path === href || path.startsWith(href + "/") : path === base;
            return (
              <Link key={seg} href={href} aria-current={active ? "page" : undefined}
                className={cn("-mb-px shrink-0 rounded-t-md border-b-2 px-3 pt-2 pb-3 text-sm font-medium whitespace-nowrap transition-colors",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                  active ? "border-brand-600 text-brand-700" : "border-transparent text-slate-600 hover:border-slate-300 hover:text-ink")}>{label}</Link>
            );
          })}
        </div>
      </nav>
      {children}
    </BotCtx.Provider>
  );
}
