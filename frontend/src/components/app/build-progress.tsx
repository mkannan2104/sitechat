"use client";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { hostOf } from "@/lib/format";
import type { Chatbot, Progress } from "@/lib/types";

export function ProgressBar({ p, compact }: { p: Progress; compact?: boolean }) {
  const pct = Math.round((p.done / p.total) * 100);
  return (
    <div className="min-w-0">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="flex min-w-0 items-center gap-1.5 font-medium text-brand-700">
          <Loader2 className="size-3 shrink-0 animate-spin" />
          <span className="truncate">{p.status === "queued" ? "Getting ready — starting shortly" : p.stage_title || "Getting started"}</span>
        </span>
        <span className="shrink-0 tabular-nums text-muted">{pct}%</span>
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-brand-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Progress">
        <div className="h-full rounded-full bg-brand-500 transition-all duration-700" style={{ width: `${Math.max(4, pct)}%` }} />
      </div>
      {!compact && p.stage_detail && <p className="mt-1 truncate text-xs text-muted">{p.stage_detail}</p>}
    </div>
  );
}

export function InProgressList({ bots }: { bots: Chatbot[] }) {
  if (!bots.length) return null;
  return (
    <div className="rounded-xl border border-brand-200 bg-brand-50/60 p-4">
      <p className="text-sm font-medium text-brand-900">Learning your website</p>
      <p className="text-xs text-brand-800/80">This usually takes a few minutes. You can close this page — we&apos;ll email you when it&apos;s ready.</p>
      <ul className="mt-3 grid gap-3 md:grid-cols-2">
        {bots.map((b) => b.latest_execution && (
          <li key={b.id}><Link href={`/app/chatbots/${b.id}`} className="block rounded-lg border border-brand-100 bg-white p-3 hover:border-brand-300">
            <p className="mb-2 truncate text-sm font-medium text-ink">{b.name} <span className="font-normal text-muted">· {hostOf(b.website_url)}</span></p>
            <ProgressBar p={b.latest_execution} />
          </Link></li>
        ))}
      </ul>
    </div>
  );
}
