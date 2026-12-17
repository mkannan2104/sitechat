"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, XCircle } from "lucide-react";
import { useBot } from "@/components/app/bot-context";
import { StatTile } from "@/components/app/stat";
import { Timeline } from "@/components/app/timeline";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Alert, ConfirmDialog, ErrorState, Skeleton, useToast } from "@/components/ui/feedback";
import { api } from "@/lib/api";
import { fmtDate, fmtDateTime, fmtDuration, TRIGGER_LABEL } from "@/lib/format";
import { useApi } from "@/lib/hooks/use-api";
import type { Execution } from "@/lib/types";

export default function ExecutionPage() {
  const { bot, refresh } = useBot();
  const { exId } = useParams<{ exId: string }>();
  const toast = useToast();
  const [confirm, setConfirm] = useState(false); const [busy, setBusy] = useState(false);
  const { data: ex, error, mutate } = useApi<Execution>(`/chatbots/${bot.id}/executions/${exId}`, {
    refreshInterval: (d) => (d && ["queued", "running"].includes(d.status) ? 1500 : 0) });
  if (error && !ex) return <Card><ErrorState error={error} onRetry={() => mutate()} /></Card>;
  if (!ex) return <Skeleton className="h-96" />;
  const r = ex.report || {};
  const live = ["queued", "running"].includes(ex.status);
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><Link href={`/app/chatbots/${bot.id}/crawls`} className="inline-flex items-center gap-1 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4" />Update history</Link>
          <h2 className="mt-1 flex items-center gap-3 text-lg font-semibold text-ink"><span>{ex.trigger === "initial" ? "Setup" : "Update"} on {fmtDate(ex.started_at || ex.created_at)}</span><StatusBadge status={ex.status} /></h2>
          <p className="text-sm text-muted">{TRIGGER_LABEL[ex.trigger]} · started {fmtDateTime(ex.started_at || ex.created_at)}{ex.completed_at && ` · finished ${fmtDateTime(ex.completed_at)} (took ${fmtDuration(ex.duration_seconds)})`}</p></div>
        {live && <Button variant="outline" onClick={() => setConfirm(true)}><XCircle className="size-4" />Stop update</Button>}
      </div>
      {ex.error && <Alert tone="error" title="This update didn't finish">{ex.error}</Alert>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {([["Pages checked", ex.pages_crawled], ["New", ex.pages_new], ["Updated", ex.pages_updated], ["No change", ex.pages_unchanged], ["Removed", ex.pages_removed], ["Couldn't open", ex.pages_failed]] as const)
          .map(([l, n]) => <StatTile key={l} label={l} value={n} />)}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Progress" /><CardBody className="py-5">{ex.stages && <Timeline stages={ex.stages} cancelled={ex.status === "cancelled"} />}</CardBody></Card>
        <div className="space-y-6">
          {!!(r.duplicate_pages?.length || r.insufficient_content_pages?.length) && <Card><CardHeader title="Pages we skipped" /><CardBody className="text-sm">
            <dl className="grid grid-cols-2 gap-y-2">
              <dt className="text-muted">Same content as another page</dt><dd>{r.duplicate_pages?.length ?? 0}</dd>
              <dt className="text-muted">Too little text to learn from</dt><dd>{r.insufficient_content_pages?.length ?? 0}</dd>
            </dl>
          </CardBody></Card>}
          {!!r.failed_pages?.length && <Card><CardHeader title="Pages we couldn't open" description="We'll try these again at the next update." />
            <CardBody className="max-h-80 overflow-auto text-sm"><ul className="space-y-2">
              {r.failed_pages.map((f, i) => <li key={i}><a href={f.url} target="_blank" rel="noopener noreferrer" className="break-all text-ink hover:text-brand-600">{f.url}</a></li>)}
            </ul></CardBody></Card>}
          {!!r.blocked_pages?.length && <Card><CardHeader title="Pages your website asked us not to read" description="Your website's settings tell us to skip these pages, so the chatbot doesn't learn from them." />
            <CardBody className="max-h-80 overflow-auto text-sm"><ul className="space-y-2">
              {r.blocked_pages.map((f, i) => <li key={i}><a href={f.url} target="_blank" rel="noopener noreferrer" className="break-all text-ink hover:text-brand-600">{f.url}</a></li>)}
            </ul></CardBody></Card>}
        </div>
      </div>
      <ConfirmDialog open={confirm} onClose={() => setConfirm(false)} title="Stop this update?" confirmLabel="Stop update" loading={busy}
        description={ex.trigger === "initial" && bot.build_status !== "ready" ? "Your chatbot isn't ready yet. If you stop now, setup won't finish — you can start it again later." : "Your chatbot keeps everything it already knows."}
        onConfirm={async () => { setBusy(true); try { await api(`/chatbots/${bot.id}/executions/${ex.id}/cancel`, { method: "POST" }); toast("success", "Update stopped."); mutate(); refresh(); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); setConfirm(false); } }} />
    </div>
  );
}
