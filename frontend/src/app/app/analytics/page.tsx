"use client";
import { useState } from "react";
import { AnalyticsPanels } from "@/components/app/analytics-panels";
import { DateRangeFilter, useRange } from "@/components/app/date-range";
import { PageHeader } from "@/components/app/shell";
import { Card } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/feedback";
import { Select } from "@/components/ui/field";
import { useApi } from "@/lib/hooks/use-api";
import type { Analytics, ChatbotList } from "@/lib/types";

export default function AnalyticsPage() {
  const [bot, setBot] = useState("");
  const { range, setRange, query } = useRange("30d");
  const { data: bots } = useApi<ChatbotList>("/chatbots?page_size=100&sort=name&order=asc");
  const { data, error, isLoading, mutate } = useApi<Analytics>(bot ? `/chatbots/${bot}/analytics?${query}` : `/dashboard?${query}`);
  return (
    <>
      <PageHeader title="Analytics" description="Conversations, visitors, goals reached and the questions people ask. Your own test chats aren't included." />
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <Select value={bot} onChange={(e) => setBot(e.target.value)} className="h-9 w-56" aria-label="Chatbot">
          <option value="">All chatbots</option>{bots?.items.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</Select>
        <DateRangeFilter range={range} onChange={setRange} />
      </div>
      {error && !data ? <Card><ErrorState error={error} onRetry={() => mutate()} /></Card> : <AnalyticsPanels data={data} loading={isLoading && !data} />}
      {data?.conversion_definition && <p className="mt-6 text-xs text-muted">{data.conversion_definition}</p>}
    </>
  );
}
