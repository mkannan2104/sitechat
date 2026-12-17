"use client";
import { cn } from "@/lib/cn";

export type SegmentItem<T extends string | number> = { value: T; label: React.ReactNode; count?: number };

/**
 * Segmented control: a grey track with the selected option raised in white.
 * Used for in-page tabs (role="tablist") and for option groups such as date ranges (role="group", aria-pressed).
 */
export function Segmented<T extends string | number>({ items, value, onChange, label, mode = "tabs", size = "md", className }: {
  items: readonly SegmentItem<T>[];
  value: T;
  onChange: (v: T) => void;
  label: string;
  mode?: "tabs" | "group";
  size?: "sm" | "md";
  className?: string;
}) {
  const tabs = mode === "tabs";
  return (
    <div className={cn("max-w-full overflow-x-auto [scrollbar-width:none]", className)}>
      <div role={tabs ? "tablist" : "group"} aria-label={label}
        className="inline-flex items-center gap-0.5 rounded-lg bg-slate-100 p-1 ring-1 ring-inset ring-slate-200/80">
        {items.map((it) => {
          const on = it.value === value;
          return (
            <button key={String(it.value)} type="button" onClick={() => onChange(it.value)}
              {...(tabs ? { role: "tab", "aria-selected": on } : { "aria-pressed": on })}
              className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-md font-medium whitespace-nowrap transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-1 focus-visible:ring-offset-slate-100",
                size === "sm" ? "h-7 px-2.5 text-[12.5px]" : "h-8 px-3 text-[13px]",
                on ? "bg-white text-brand-700 shadow-sm ring-1 ring-slate-900/5" : "text-slate-600 hover:bg-white/60 hover:text-ink")}>
              {it.label}
              {it.count !== undefined && (
                <span className={cn("min-w-5 rounded-full px-1.5 text-center text-[11px] leading-[18px] tabular-nums",
                  on ? "bg-brand-50 text-brand-700" : "bg-slate-200/80 text-slate-500")}>{it.count}</span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
