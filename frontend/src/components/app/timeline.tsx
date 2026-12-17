"use client";
import { Check, Circle, Loader2, X } from "lucide-react";
import { cn } from "@/lib/cn";
import { fmtTime } from "@/lib/format";
import type { Stage } from "@/lib/types";

/** Step-by-step progress list. Driven entirely by server state (works after reloads, on any device). */
export function Timeline({ stages, cancelled }: { stages: Stage[]; cancelled?: boolean }) {
  return (
    <ol className="relative">
      {stages.map((s, i) => {
        const last = i === stages.length - 1;
        return (
          <li key={s.id} className="relative flex gap-4 pb-5 last:pb-0">
            {!last && <span className={cn("absolute left-[15px] top-8 bottom-0 w-px", s.status === "done" ? "bg-emerald-300" : "bg-line")} aria-hidden />}
            <span className={cn("relative z-10 grid size-8 shrink-0 place-items-center rounded-full ring-4 ring-white",
              s.status === "done" && "bg-emerald-500 text-white", s.status === "running" && "bg-brand-500 text-white",
              s.status === "error" && "bg-red-500 text-white", s.status === "pending" && "border-2 border-line bg-white text-slate-300")}>
              {s.status === "done" ? <Check className="size-4" strokeWidth={3} /> : s.status === "running" ? <Loader2 className="size-4 animate-spin" />
                : s.status === "error" ? <X className="size-4" strokeWidth={3} /> : <Circle className="size-2 fill-current" />}
            </span>
            <div className="min-w-0 flex-1 pt-1">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <p className={cn("text-sm font-medium", s.status === "pending" ? "text-slate-400" : s.status === "error" ? "text-red-700" : "text-ink")}>
                  {s.title}{s.status === "running" && <span className="ml-2 text-xs font-normal text-brand-700">In progress</span>}
                  {s.status === "pending" && cancelled && <span className="ml-2 text-xs font-normal">Skipped</span>}
                </p>
                {(s.completed_at || s.started_at) && s.status !== "pending" && (
                  <span className="text-xs tabular-nums text-muted">{fmtTime(s.completed_at || s.started_at)}</span>)}
              </div>
              {s.detail && <p className={cn("mt-0.5 text-[13px] break-words", s.status === "error" ? "text-red-600" : "text-muted")}>{s.detail}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
