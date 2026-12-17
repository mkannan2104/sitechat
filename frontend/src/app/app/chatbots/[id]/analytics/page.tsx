"use client";
import Link from "next/link";
import { useBot } from "@/components/app/bot-context";
import { AnalyticsPanels } from "@/components/app/analytics-panels";
import { DateRangeFilter, useRange } from "@/components/app/date-range";
import { Card } from "@/components/ui/card";
import { Alert, ErrorState } from "@/components/ui/feedback";
import { useApi } from "@/lib/hooks/use-api";
import type { Analytics } from "@/lib/types";

export default function BotAnalytics() {
  const { bot } = useBot();
  const { range, setRange, query } = useRange("30d");
  const { data, error, isLoading, mutate } = useApi<Analytics>(`/chatbots/${bot.id}/analytics?${query}`);
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3"><DateRangeFilter range={range} onChange={setRange} /></div>
      {data && !bot.conversion_rules.length && <Alert tone="info" title="You haven't set any goals yet">
        Add a goal, like a visit to your “thank you” page, to see how many chats lead to a sign-up, booking or sale. <Link href={`/app/chatbots/${bot.id}/settings`} className="font-medium underline">Add a goal</Link>.</Alert>}
      {error && !data ? <Card><ErrorState error={error} onRetry={() => mutate()} /></Card> : <AnalyticsPanels data={data} loading={isLoading && !data} />}
    </div>
  );
}
