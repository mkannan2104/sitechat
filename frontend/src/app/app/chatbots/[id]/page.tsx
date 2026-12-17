"use client";
import Link from "next/link";
import { AlertTriangle, CalendarClock, FileText, Layers, MessagesSquare, RotateCcw } from "lucide-react";
import { useBot } from "@/components/app/bot-context";
import { useBotAction } from "@/components/app/chatbot-actions";
import { PreviewChat } from "@/components/app/preview-chat";
import { StatTile } from "@/components/app/stat";
import { Timeline } from "@/components/app/timeline";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Alert, Skeleton } from "@/components/ui/feedback";
import { fmtDateTime, fmtNum, SCHEDULE_LABEL, timeAgo, TRIGGER_LABEL } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { Execution } from "@/lib/types";

export default function OverviewPage() {
  const { bot, running, refresh } = useBot();
  const latestId = bot.latest_execution?.id;
  const { data: ex } = useApi<Execution>(latestId ? `/chatbots/${bot.id}/executions/${latestId}` : null, { refreshInterval: running ? 1500 : 0 });
  const { run, busy } = useBotAction(() => refresh());
  const building = bot.build_status === "processing";

  return (
    <div className="space-y-6">
      {bot.build_status === "failed" && (
        <Alert tone="error" title="We couldn't finish setting up your chatbot">
          {bot.latest_execution?.error || "Something went wrong while learning your website."}{" "}
          <span className="mt-2 block"><Button size="sm" variant="danger" loading={busy === "retry"} onClick={() => run(bot, "retry")}><RotateCcw className="size-3.5" />Try again</Button></span>
        </Alert>
      )}
      {bot.archived_at && <Alert tone="warning" title="Archived">This chatbot doesn&apos;t answer visitors and automatic updates are paused. Restore it from the actions menu.</Alert>}
      {!bot.enabled && !bot.archived_at && bot.build_status === "ready" && <Alert tone="warning" title="Paused">Visitors see the chat as unavailable. Turn it back on from the actions menu.</Alert>}

      {(building || running || bot.build_status === "failed") && (
        <Card>
          <CardHeader title={building ? "Learning your website…" : running ? `${TRIGGER_LABEL[ex?.trigger || "manual"]} in progress` : "Last setup"}
            description={building ? "We're learning your website. This usually takes a few minutes — you can close this page, we'll email you when it's ready." : running ? "You can close this page — your chatbot keeps working while we update it." : undefined}
            action={ex && <StatusBadge status={ex.status} />} />
          <CardBody className="py-5">{ex?.stages ? <Timeline stages={ex.stages} cancelled={ex.status === "cancelled"} /> : <div className="space-y-4">{Array.from({ length: 9 }).map((_, i) => <Skeleton key={i} className="h-8" />)}</div>}</CardBody>
        </Card>
      )}

      {bot.build_status === "ready" && (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          <StatTile label="Pages learned" value={fmtNum(bot.pages_indexed)} icon={FileText} hint="From your website" />
          <StatTile label="Conversations" value={fmtNum(bot.conversations)} icon={MessagesSquare} hint="All time" />
          <StatTile label="Last updated" value={<span className="text-lg">{timeAgo(bot.last_crawled_at)}</span>} icon={Layers} hint={fmtDateTime(bot.last_crawled_at)} />
          <StatTile label="Next update" value={<span className="text-lg">{bot.next_crawl_at ? timeAgo(bot.next_crawl_at) : "—"}</span>} icon={CalendarClock}
            hint={bot.schedule.paused ? "Automatic updates paused" : (bot.schedule.summary || SCHEDULE_LABEL[bot.schedule.type])} />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title="Website information" />
            <CardBody>
              <dl className="space-y-3 text-sm">
                <Row k="Website"><a href={bot.website_url} target="_blank" rel="noopener noreferrer" className="break-all text-brand-600 hover:underline">{bot.website_url}</a></Row>
                                <Row k="Pages">{Object.keys(bot.page_counts).length ? Object.entries(bot.page_counts).map(([s, n]) => <Badge key={s} tone={s === "active" ? "green" : s === "removed" ? "red" : "amber"} className="mr-1">{n} {PAGE_WORD[s] || s}</Badge>) : "—"}</Row>
                <Row k="Page limit">Up to {bot.max_pages} pages</Row>
                <Row k="Updates">{bot.schedule.summary || SCHEDULE_LABEL[bot.schedule.type]}{bot.schedule.paused && " (paused)"}</Row>
                <Row k="Industry"><span className="capitalize">{bot.settings.industry.replace("_", " ")}</span></Row>
                <Row k="Created">{fmtDateTime(bot.created_at)}</Row>
              </dl>
            </CardBody>
          </Card>
          {ex && !running && bot.build_status === "ready" && (
            <Card>
              <CardHeader title="Latest update" description={`${TRIGGER_LABEL[ex.trigger]} · ${fmtDateTime(ex.completed_at || ex.created_at)}`} action={<StatusBadge status={ex.status} />} />
              <CardBody>
                <div className="grid grid-cols-3 gap-3 text-center">
                  {[["New", ex.pages_new], ["Updated", ex.pages_updated], ["Removed", ex.pages_removed]].map(([l, n]) => (
                    <div key={l as string} className="rounded-lg bg-slate-50 py-2.5"><p className="text-lg font-semibold tabular-nums">{n}</p><p className="text-xs text-muted">{l}</p></div>))}
                </div>
                {ex.error && <p className="mt-3 flex gap-2 text-sm text-red-600"><AlertTriangle className="mt-0.5 size-4 shrink-0" />{ex.error}</p>}
                <Link href={`/app/chatbots/${bot.id}/crawls/${ex.id}`} className="mt-3 inline-block text-sm font-medium text-brand-600 hover:text-brand-700">See what changed →</Link>
              </CardBody>
            </Card>
          )}
        </div>
        <Card className="lg:col-span-3">
          <CardHeader title="Test your chatbot" description="Your chatbot answers using your website's content. Test chats aren't counted in your analytics." />
          <PreviewChat botId={bot.id} welcome={bot.settings.welcome_message}
            disabled={bot.build_status !== "ready" ? "Available once your chatbot is ready" : undefined} />
        </Card>
      </div>
    </div>
  );
}

const PAGE_WORD: Record<string, string> = { active: "learned", unavailable: "temporarily unreachable", removed: "removed" };

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <div className="grid grid-cols-[110px_1fr] gap-3"><dt className="text-muted">{k}</dt><dd className="min-w-0 text-ink">{children}</dd></div>;
}
