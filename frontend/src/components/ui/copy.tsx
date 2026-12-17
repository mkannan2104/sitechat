"use client";
import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/cn";

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  }
}

export function CopyButton({ text, label = "Copy", className }: { text: string; label?: string; className?: string }) {
  const [state, setState] = useState<"idle" | "ok" | "err">("idle");
  return (
    <button type="button" onClick={async () => { setState((await copyText(text)) ? "ok" : "err"); setTimeout(() => setState("idle"), 1800); }}
      className={cn("inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-white px-2.5 text-[13px] font-medium text-slate-700 shadow-sm hover:bg-slate-50", className)}
      aria-label={state === "ok" ? "Copied" : label}>
      {state === "ok" ? <Check className="size-3.5 text-emerald-600" /> : <Copy className="size-3.5" />}
      {state === "ok" ? "Copied" : state === "err" ? "Couldn't copy" : label}
    </button>
  );
}

export function CodeBlock({ code, label, className }: { code: string; label?: string; className?: string }) {
  return (
    <div className={cn("overflow-hidden rounded-lg border border-line bg-surface", className)}>
      <div className="flex items-center justify-between border-b border-line bg-white px-3 py-1.5">
        <span className="text-xs font-medium text-muted">{label}</span>
        <CopyButton text={code} className="h-7" />
      </div>
      <pre className="overflow-x-auto p-4 text-[13px] leading-6 text-slate-700"><code>{code}</code></pre>
    </div>
  );
}
