import { cn } from "@/lib/cn";

/** Quiet badges: neutral surface + one small coloured dot (status is never colour-only: the label is always text). */
type Tone = "gray" | "green" | "blue" | "amber" | "red" | "violet" | "slate";
const DOT: Record<Tone, string> = {
  gray: "bg-slate-400", slate: "bg-slate-500", green: "bg-emerald-500", blue: "bg-brand-500", amber: "bg-amber-500", red: "bg-red-500", violet: "bg-brand-400",
};
const BG: Record<Tone, string> = {
  gray: "bg-slate-50 text-slate-600 ring-slate-200", slate: "bg-slate-100 text-slate-700 ring-slate-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-100", blue: "bg-brand-50 text-brand-700 ring-brand-100",
  amber: "bg-amber-50 text-amber-700 ring-amber-100", red: "bg-red-50 text-red-700 ring-red-100", violet: "bg-brand-50 text-brand-700 ring-brand-100",
};

export function Badge({ tone = "gray", dot, className, children }: { tone?: Tone; dot?: boolean; className?: string; children: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap", BG[tone], className)}>
      {dot && <span className={cn("size-1.5 rounded-full", DOT[tone])} aria-hidden />}
      {children}
    </span>
  );
}

const STATUS: Record<string, { tone: Tone; label: string }> = {
  active: { tone: "green", label: "Live" },
  inactive: { tone: "gray", label: "Paused" },
  processing: { tone: "blue", label: "Setting up" },
  failed: { tone: "red", label: "Didn't finish" },
  archived: { tone: "amber", label: "Archived" },
  queued: { tone: "gray", label: "Waiting to start" },
  running: { tone: "blue", label: "In progress" },
  completed: { tone: "green", label: "Done" },
  cancelled: { tone: "amber", label: "Cancelled" },
  removed: { tone: "red", label: "Removed" },
  unavailable: { tone: "amber", label: "Temporarily unreachable" },
  ended: { tone: "gray", label: "Ended" },
};
/** Chatbot statuses where the wording differs from update (run) statuses. */
const BOT: Record<string, { tone: Tone; label: string }> = { failed: { tone: "red", label: "Setup failed" } };
/** Website page statuses. */
const PAGE: Record<string, { tone: Tone; label: string }> = { active: { tone: "green", label: "Learned" } };

export function StatusBadge({ status, kind }: { status: string; kind?: "bot" | "page" }) {
  const s = (kind === "bot" ? BOT[status] : kind === "page" ? PAGE[status] : undefined) || STATUS[status] || { tone: "gray" as Tone, label: status };
  return <Badge tone={s.tone} dot>{s.label}</Badge>;
}
