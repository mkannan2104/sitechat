"use client";
import { AlertCircle, CheckCircle2, Info, RefreshCw, X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { Button } from "./button";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-slate-200/70", className)} aria-hidden />;
}

export function EmptyState({ icon: Icon, title, description, action, className }: {
  icon?: React.ComponentType<{ className?: string }>; title: string; description?: React.ReactNode; action?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center px-6 py-14 text-center", className)}>
      {Icon && <div className="mb-4 grid size-12 place-items-center rounded-full bg-brand-50 text-brand-600"><Icon className="size-6" /></div>}
      <h3 className="text-[15px] font-semibold text-ink">{title}</h3>
      {description && <p className="mt-1 max-w-md text-sm text-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  const msg = error instanceof Error ? error.message : "Something went wrong.";
  return (
    <div role="alert" className={cn("flex flex-col items-center justify-center px-6 py-12 text-center", className)}>
      <div className="mb-3 grid size-11 place-items-center rounded-full bg-red-50 text-red-600"><AlertCircle className="size-5" /></div>
      <p className="text-sm font-medium text-ink">Couldn&apos;t load this</p>
      <p className="mt-1 max-w-md text-sm text-muted">{msg}</p>
      {onRetry && <Button variant="outline" size="sm" className="mt-4" onClick={onRetry}><RefreshCw className="size-3.5" />Try again</Button>}
    </div>
  );
}

export function Alert({ tone = "info", title, children, className }: { tone?: "info" | "error" | "success" | "warning"; title?: string; children?: React.ReactNode; className?: string }) {
  const map = {
    info: ["border-sky-200 bg-sky-50 text-sky-900", Info],
    error: ["border-red-200 bg-red-50 text-red-800", AlertCircle],
    success: ["border-emerald-200 bg-emerald-50 text-emerald-800", CheckCircle2],
    warning: ["border-amber-200 bg-amber-50 text-amber-900", AlertCircle],
  } as const;
  const [cls, Icon] = map[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cn("flex gap-3 rounded-lg border px-4 py-3 text-sm", cls, className)}>
      <Icon className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">{title && <p className="font-medium">{title}</p>}{children && <div className={cn(title && "mt-0.5 opacity-90")}>{children}</div>}</div>
    </div>
  );
}

/* ---------------------------------------------------------------- dialog */
export function Dialog({ open, onClose, title, description, children, footer, size = "md" }: {
  open: boolean; onClose: () => void; title: string; description?: React.ReactNode; children?: React.ReactNode; footer?: React.ReactNode; size?: "md" | "lg" }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    setTimeout(() => ref.current?.querySelector<HTMLElement>("[data-autofocus], input, button")?.focus(), 10);
    return () => { document.removeEventListener("keydown", onKey); document.body.style.overflow = ""; prev?.focus?.(); };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center p-4 sm:items-center" role="presentation">
      <div className="absolute inset-0 bg-slate-900/40 animate-fade-in" onClick={onClose} />
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby="dlg-title"
           className={cn("relative w-full rounded-xl bg-white shadow-pop animate-pop-in", size === "lg" ? "max-w-2xl" : "max-w-md")}>
        <div className="flex items-start justify-between gap-4 px-5 pt-5">
          <div><h2 id="dlg-title" className="text-base font-semibold text-ink">{title}</h2>
            {description && <div className="mt-1 text-sm text-muted">{description}</div>}</div>
          <button onClick={onClose} className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600" aria-label="Close"><X className="size-4" /></button>
        </div>
        {children && <div className="px-5 pt-4">{children}</div>}
        <div className="mt-5 flex flex-wrap justify-end gap-2 border-t border-line bg-slate-50/60 px-5 py-3 rounded-b-xl">{footer}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({ open, onClose, onConfirm, title, description, confirmLabel = "Confirm", tone = "danger", loading, children }: {
  open: boolean; onClose: () => void; onConfirm: () => void; title: string; description?: React.ReactNode; confirmLabel?: string;
  tone?: "danger" | "primary"; loading?: boolean; children?: React.ReactNode }) {
  return (
    <Dialog open={open} onClose={onClose} title={title} description={description}
      footer={<><Button variant="outline" onClick={onClose} disabled={loading}>Cancel</Button>
        <Button variant={tone} onClick={onConfirm} loading={loading} data-autofocus>{confirmLabel}</Button></>}>
      {children}
    </Dialog>
  );
}

/* ---------------------------------------------------------------- toasts */
type Toast = { id: number; tone: "success" | "error" | "info"; text: string };
const ToastCtx = createContext<(tone: Toast["tone"], text: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((tone: Toast["tone"], text: string) => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x.slice(-3), { id, tone, text }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), tone === "error" ? 6000 : 3500);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[min(92vw,360px)] flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} className={cn("pointer-events-auto flex items-start gap-2.5 rounded-lg border bg-white px-4 py-3 text-sm shadow-pop animate-pop-in",
            t.tone === "error" ? "border-red-200" : "border-line")}>
            {t.tone === "success" ? <CheckCircle2 className="mt-0.5 size-4 text-emerald-600" /> : t.tone === "error"
              ? <AlertCircle className="mt-0.5 size-4 text-red-600" /> : <Info className="mt-0.5 size-4 text-sky-600" />}
            <span className="text-slate-800">{t.text}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}
