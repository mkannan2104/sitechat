"use client";
import Link from "next/link";
import { Archive, Bot, CheckCircle2, MessageSquare, MessagesSquare, Percent, Plus, Sigma } from "lucide-react";
import { AnalyticsPanels } from "@/components/app/analytics-panels";
import { InProgressList } from "@/components/app/build-progress";
import { ChartCard, RankBars, SegmentBar, TrendArea, bucketLabel } from "@/components/app/charts";
import { DateRangeFilter, useRange } from "@/components/app/date-range";
import { PageHeader, useUser } from "@/components/app/shell";
import { StatTile } from "@/components/app/stat";
import { ButtonLink } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/feedback";
import { fmtNum, fmtPct } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { Dashboard } from "@/lib/types";

export default function DashboardPage() {
  const user = useUser();
  const { range, setRange, query } = useRange("30d");
  const { data, error, isLoading, mutate } = useApi<Dashboard>(`/dashboard?${query}`, {
    refreshInterval: (d) => (d?.in_progress.length ? 4000 : 60000),
  });
  const st = data?.stats;
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  if (error && !data) return <><PageHeader title="Dashboard" /><Card><ErrorState error={error} onRetry={() => mutate()} /></Card></>;

  if (data && st && st.total_chatbots === 0) {
    return (
      <>
        <PageHeader title={`${greet}, ${user.name.split(" ")[0]}`} description="Let's set up your first chatbot." />
        <Card><EmptyState icon={Bot} title="Create your first chatbot"
          description="Enter your website address. We learn your website, then give you one line of code to add the chatbot to your site."
          action={<ButtonLink href="/app/chatbots/new" size="lg"><Plus className="size-4" />Create chatbot</ButtonLink>} className="py-20" /></Card>
      </>
    );
  }

  const g = data?.range.granularity || "day";
  return (
    <>
      <PageHeader title={`${greet}, ${user.name.split(" ")[0]}`} description="Here's how your chatbots are performing."
        actions={<ButtonLink href="/app/chatbots/new"><Plus className="size-4" />New chatbot</ButtonLink>} />
      <div className="space-y-6">
        {data && <InProgressList bots={data.in_progress} />}
        <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-4 2xl:grid-cols-7">
          <StatTile label="Total chatbots" value={fmtNum(st?.total_chatbots)} icon={Bot} loading={isLoading && !data} />
          <StatTile label="Live" value={fmtNum(st?.active_chatbots)} icon={CheckCircle2} loading={isLoading && !data} />
          <StatTile label="Archived" value={fmtNum(st?.archived_chatbots)} icon={Archive} loading={isLoading && !data} />
          <StatTile label="Conversations" value={fmtNum(st?.total_conversations)} icon={MessagesSquare} hint="All time" loading={isLoading && !data} />
          <StatTile label="Messages" value={fmtNum(st?.total_messages)} icon={MessageSquare} hint="All time" loading={isLoading && !data} />
          <StatTile label="Conversion rate" value={fmtPct(st?.conversion_rate)} icon={Percent} hint="Selected period" loading={isLoading && !data} />
          <StatTile label="Average chats per chatbot" value={fmtNum(st?.avg_conversations_per_chatbot)} icon={Sigma} hint="All time" loading={isLoading && !data} />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-6">
          <h2 className="text-base font-semibold text-ink">Activity</h2>
          <DateRangeFilter range={range} onChange={setRange} />
        </div>

        <AnalyticsPanels data={data} loading={isLoading && !data} />

        <div className="grid gap-4 sm:gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader title="Chatbot performance" description="Conversations per chatbot in the selected period"
              action={<Link href="/app/chatbots" className="text-[13px] font-medium text-brand-600 hover:text-brand-700">All chatbots</Link>} />
            <CardBody>
              {!data ? <div className="space-y-4">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-8" />)}</div>
                : data.performance.length === 0 ? <p className="py-8 text-center text-sm text-muted">No conversations in this period yet.</p>
                : <RankBars valueLabel="conversations" rows={data.performance.slice(0, 8).map((p) => ({ name: p.name, value: p.conversations, sub: `${fmtPct(p.conversion_rate)} reached a goal` }))} />}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Chatbots by status" description="How many are live, paused or archived" />
            <CardBody>
              {!data ? <Skeleton className="h-24" /> : <SegmentBar parts={[
                { label: "Live", value: data.status_breakdown.active, color: "#4f8a6a" },
                { label: "Paused", value: data.status_breakdown.inactive, color: "#c3c8d0" },
                { label: "Setting up", value: data.status_breakdown.processing, color: "#8088d0" },
                { label: "Setup failed", value: data.status_breakdown.failed, color: "#a85a51" },
                { label: "Archived", value: data.status_breakdown.archived, color: "#c09d5c" },
              ]} />}
            </CardBody>
          </Card>
        </div>

        <div className="grid gap-4 sm:gap-6 lg:grid-cols-2">
          <ChartCard title="Conversation growth" description="Cumulative conversations, all chatbots" loading={!data} empty={!data?.series.some((p) => p.cumulative_conversations)}
            table={{ head: ["Period", "Total conversations"], rows: (data?.series || []).map((p) => [bucketLabel(p.date, g, true), p.cumulative_conversations]) }}>
            <TrendArea data={data?.series || []} dataKey="cumulative_conversations" name="Total conversations" g={g} />
          </ChartCard>
          <ChartCard title="Chatbot growth" description="Total chatbots created over time" loading={!data} empty={!data?.series.some((p) => p.chatbots_total)}
            table={{ head: ["Period", "Chatbots"], rows: (data?.series || []).map((p) => [bucketLabel(p.date, g, true), p.chatbots_total ?? 0]) }}>
            <TrendArea data={data?.series || []} dataKey="chatbots_total" name="Chatbots" g={g} color="#8088d0" />
          </ChartCard>
        </div>
      </div>
    </>
  );
}
