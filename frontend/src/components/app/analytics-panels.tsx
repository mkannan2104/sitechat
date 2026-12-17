"use client";
import { HelpCircle, MessageCircleQuestion } from "lucide-react";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState, Skeleton } from "@/components/ui/feedback";
import { fmtDateTime, fmtDuration, fmtNum, fmtPct } from "@/lib/format";
import type { Analytics } from "@/lib/types";
import { C, ChartCard, TrendArea, TrendBars, TrendLine, bucketLabel } from "./charts";
import { StatTile } from "./stat";

/** Conversation analytics shared by the dashboard, the Analytics page and each chatbot's Analytics tab. */
export function AnalyticsPanels({ data, loading, showTotals = true }: { data?: Analytics; loading: boolean; showTotals?: boolean }) {
  const g = data?.range.granularity || "day";
  const s = data?.series || [];
  const empty = !loading && (data?.totals.conversations ?? 0) === 0;
  const t = data?.totals;
  const tbl = (cols: [string, (p: (typeof s)[number]) => string | number][]) => ({
    head: ["Period", ...cols.map((c) => c[0])], rows: s.map((p) => [bucketLabel(p.date, g, true), ...cols.map((c) => c[1](p))]) });
  return (
    <div className="space-y-6">
      {showTotals && (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          <StatTile label="Conversations" value={fmtNum(t?.conversations)} loading={loading} hint={t ? `${fmtNum(t.avg_messages_per_conversation)} messages each on average` : undefined} />
          <StatTile label="Messages" value={fmtNum(t?.messages)} loading={loading} hint={t ? `${fmtNum(t.unanswered_messages)} unanswered` : undefined} />
          <StatTile label="Visitors" value={fmtNum(t?.unique_visitors)} loading={loading} hint={t ? `${fmtNum(t.new_visitors)} new · ${fmtNum(t.returning_visitors)} returning` : undefined} />
          <StatTile label="Conversion rate" value={fmtPct(t?.conversion_rate)} loading={loading} hint={t ? `${fmtNum(t.conversions)} chats reached a goal · about ${fmtDuration(t.avg_duration_seconds)} per chat` : undefined} />
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2 sm:gap-6">
        <ChartCard title="Conversations" description="Chats started" loading={loading} empty={empty}
          table={tbl([["Conversations", (p) => p.conversations]])}>
          <TrendArea data={s} dataKey="conversations" name="Conversations" g={g} />
        </ChartCard>
        <ChartCard title="Messages" description="Messages from visitors and your chatbot" loading={loading} empty={empty}
          table={tbl([["Messages", (p) => p.messages]])}>
          <TrendBars data={s} g={g} series={[{ key: "messages", name: "Messages", color: C.brand }]} />
        </ChartCard>
        <ChartCard title="Conversion rate" description="Share of conversations that led to a goal" loading={loading} empty={empty}
          table={tbl([["Goals reached", (p) => p.conversions], ["Rate", (p) => fmtPct(p.conversion_rate)]])}>
          <TrendLine data={s} dataKey="conversion_rate" name="Conversion rate" g={g} fmt={(v) => `${v}%`} domain={[0, 100]} />
        </ChartCard>
        <ChartCard title="Visitors" description="People who chatted" loading={loading} empty={empty}
          table={tbl([["Visitors", (p) => p.visitors]])}>
          <TrendBars data={s} g={g} series={[{ key: "visitors", name: "Visitors", color: C.s1 }]} />
        </ChartCard>
      </div>
      <div className="grid gap-4 lg:grid-cols-2 sm:gap-6">
        <QuestionList title="Most frequent questions" description="What visitors ask most" loading={loading}
          items={(data?.top_questions || []).map((q) => ({ q: q.question, n: q.count }))} icon={MessageCircleQuestion}
          emptyText="Questions will appear here once visitors start chatting." />
        <QuestionList title="Unanswered questions" description="Your website doesn't answer these yet — consider adding this information" loading={loading}
          items={(data?.unanswered_questions || []).map((q) => ({ q: q.question, n: q.count, sub: `last asked ${fmtDateTime(q.last_asked)}` }))} icon={HelpCircle}
          emptyText="No unanswered questions in this period." />
      </div>
    </div>
  );
}

function QuestionList({ title, description, items, loading, icon, emptyText }: {
  title: string; description: string; items: { q: string; n: number; sub?: string }[]; loading: boolean; icon: React.ComponentType<{ className?: string }>; emptyText: string }) {
  return (
    <Card>
      <CardHeader title={title} description={description} />
      <CardBody className="py-2">
        {loading ? <div className="space-y-3 py-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-5 w-full" />)}</div>
          : !items.length ? <EmptyState icon={icon} title="Nothing yet" description={emptyText} className="py-8" />
          : <ol className="divide-y divide-line">
              {items.map((it, i) => (
                <li key={i} className="flex items-start gap-3 py-2.5">
                  <span className="mt-0.5 w-5 shrink-0 text-right text-xs font-medium text-slate-400 tabular-nums">{i + 1}</span>
                  <div className="min-w-0 flex-1"><p className="text-sm text-ink break-words">{it.q}</p>{it.sub && <p className="text-xs text-muted">{it.sub}</p>}</div>
                  <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 tabular-nums" title={`Asked ${it.n} times`}>{it.n}×</span>
                </li>))}
            </ol>}
      </CardBody>
    </Card>
  );
}
