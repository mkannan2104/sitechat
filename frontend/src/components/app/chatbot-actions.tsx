"use client";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Archive, ArchiveRestore, Eye, MoreHorizontal, Pause, Play, RefreshCw, RotateCcw, Settings, Trash2 } from "lucide-react";
import { ConfirmDialog, useToast } from "@/components/ui/feedback";
import { api } from "@/lib/api";
import type { Chatbot } from "@/lib/types";

export type BotAction = "activate" | "deactivate" | "archive" | "restore" | "retry" | "crawl" | "delete";

export function useBotAction(onDone?: () => void) {
  const toast = useToast();
  const [busy, setBusy] = useState<BotAction | null>(null);
  async function run(bot: Pick<Chatbot, "id" | "name">, action: BotAction) {
    setBusy(action);
    try {
      if (action === "delete") await api(`/chatbots/${bot.id}`, { method: "DELETE" });
      else if (action === "crawl") await api(`/chatbots/${bot.id}/crawl`, { method: "POST" });
      else await api(`/chatbots/${bot.id}/actions/${action}`, { method: "POST" });
      const msg: Record<BotAction, string> = {
        activate: `“${bot.name}” is live — it answers visitors again.`, deactivate: `“${bot.name}” is paused — visitors see the chat as unavailable.`,
        archive: `“${bot.name}” archived. Automatic updates are paused.`, restore: `“${bot.name}” restored.`,
        retry: "Setting up again. We'll email you when it's ready.", crawl: "Update started. Your chatbot keeps working in the meantime.", delete: `“${bot.name}” deleted.`,
      };
      toast("success", msg[action]);
      onDone?.();
      return true;
    } catch (e) {
      toast("error", (e as Error).message);
      return false;
    } finally { setBusy(null); }
  }
  return { run, busy };
}

const CONFIRM: Partial<Record<BotAction, { title: string; body: (n: string) => string; label: string; tone: "danger" | "primary" }>> = {
  delete: { title: "Delete chatbot?", body: (n) => `“${n}”, everything it learned, its update history and its conversations will be permanently deleted. The chat disappears from your website right away. This can't be undone.`, label: "Delete chatbot", tone: "danger" },
  archive: { title: "Archive chatbot?", body: (n) => `“${n}” will stop answering on your website and automatic updates pause. Everything is kept, and you can restore it any time.`, label: "Archive", tone: "primary" },
  deactivate: { title: "Pause chatbot?", body: (n) => `Visitors will see the chat for “${n}” as unavailable until you turn it back on.`, label: "Pause", tone: "primary" },
};

/** Row/header actions menu with confirmation for destructive actions. */
export function BotActionsMenu({ bot, onChanged, align = "right", showView = true }: { bot: Chatbot; onChanged: () => void; align?: "left" | "right"; showView?: boolean }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState<BotAction | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const { run, busy } = useBotAction(() => { onChanged(); });
  useEffect(() => {
    const h = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", h); document.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", h); document.removeEventListener("keydown", k); };
  }, []);
  const running = bot.latest_execution && ["queued", "running"].includes(bot.latest_execution.status);
  const items: { a: BotAction | "view" | "settings"; label: string; icon: React.ComponentType<{ className?: string }>; danger?: boolean; show: boolean }[] = [
    { a: "view", label: "View details", icon: Eye, show: showView },
    { a: "settings", label: "Edit settings", icon: Settings, show: true },
    { a: "crawl", label: "Update now", icon: RefreshCw, show: bot.build_status === "ready" && !bot.archived_at && !running },
    { a: "retry", label: "Try setup again", icon: RotateCcw, show: bot.build_status === "failed" && !bot.archived_at && !running },
    { a: "activate", label: "Turn on", icon: Play, show: !bot.enabled && !bot.archived_at },
    { a: "deactivate", label: "Pause", icon: Pause, show: bot.enabled && !bot.archived_at },
    { a: "archive", label: "Archive", icon: Archive, show: !bot.archived_at },
    { a: "restore", label: "Restore", icon: ArchiveRestore, show: !!bot.archived_at },
    { a: "delete", label: "Delete", icon: Trash2, danger: true, show: true },
  ];
  async function pick(a: (typeof items)[number]["a"]) {
    setOpen(false);
    if (a === "view") return router.push(`/app/chatbots/${bot.id}`);
    if (a === "settings") return router.push(`/app/chatbots/${bot.id}/settings`);
    if (CONFIRM[a]) return setConfirm(a);
    await run(bot, a);
  }
  const c = confirm ? CONFIRM[confirm] : null;
  return (
    <div ref={ref} className="relative inline-block text-left">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open} aria-label={`Actions for ${bot.name}`}
        className="grid size-8 place-items-center rounded-md text-slate-500 hover:bg-slate-100 hover:text-ink"><MoreHorizontal className="size-4" /></button>
      {open && (
        <div role="menu" className={`absolute z-30 mt-1 w-48 rounded-lg border border-line bg-white p-1 shadow-pop animate-pop-in ${align === "right" ? "right-0" : "left-0"}`}>
          {items.filter((i) => i.show).map((i) => (
            <button key={i.a} role="menuitem" type="button" onClick={() => pick(i.a)}
              className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-sm ${i.danger ? "text-red-600 hover:bg-red-50" : "text-slate-700 hover:bg-slate-50"}`}>
              <i.icon className={`size-4 ${i.danger ? "" : "text-slate-400"}`} />{i.label}</button>
          ))}
        </div>
      )}
      {c && confirm && (
        <ConfirmDialog open onClose={() => setConfirm(null)} title={c.title} description={c.body(bot.name)} confirmLabel={c.label} tone={c.tone}
          loading={busy === confirm} onConfirm={async () => {
            const ok = await run(bot, confirm);
            setConfirm(null);
            if (ok && confirm === "delete" && window.location.pathname.includes(bot.id)) router.replace("/app/chatbots");
          }} />
      )}
    </div>
  );
}
