"use client";
import { useMemo, useState } from "react";
import { cn } from "@/lib/cn";

export type Range = { preset: string; from: string; to: string; granularity: "day" | "week" | "month" };
const PRESETS = [
  { id: "7d", label: "7 days", days: 7, g: "day" },
  { id: "30d", label: "30 days", days: 30, g: "day" },
  { id: "90d", label: "90 days", days: 90, g: "week" },
  { id: "12m", label: "12 months", days: 365, g: "month" },
] as const;

const iso = (d: Date) => d.toISOString().slice(0, 10);

export function presetRange(id: string): Range {
  const p = PRESETS.find((x) => x.id === id) || PRESETS[1];
  const to = new Date();
  const from = new Date(Date.now() - (p.days - 1) * 86400000);
  return { preset: p.id, from: iso(from), to: iso(to), granularity: p.g };
}

export function useRange(initial = "30d") {
  const [range, setRange] = useState<Range>(() => presetRange(initial));
  const query = useMemo(() => `from=${range.from}&to=${range.to}&granularity=${range.granularity}`, [range]);
  return { range, setRange, query };
}

/** Filters row: preset ranges, custom dates, granularity. All values go to the backend; nothing is computed client-side. */
export function DateRangeFilter({ range, onChange }: { range: Range; onChange: (r: Range) => void }) {
  const today = iso(new Date());
  const seg = "h-8 px-3 text-[13px] font-medium rounded-md transition-colors";
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="inline-flex rounded-lg border border-line bg-white p-0.5 shadow-sm" role="group" aria-label="Date range">
        {PRESETS.map((p) => (
          <button key={p.id} type="button" onClick={() => onChange(presetRange(p.id))} aria-pressed={range.preset === p.id}
            className={cn(seg, range.preset === p.id ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100")}>{p.label}</button>
        ))}
      </div>
      <div className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-white px-2 py-1 shadow-sm">
        <label className="sr-only" htmlFor="dr-from">From</label>
        <input id="dr-from" type="date" value={range.from} max={range.to} onChange={(e) => e.target.value && onChange({ ...range, preset: "custom", from: e.target.value })}
          className="h-6 bg-transparent text-[13px] text-slate-700 focus:outline-none" />
        <span className="text-slate-400">–</span>
        <label className="sr-only" htmlFor="dr-to">To</label>
        <input id="dr-to" type="date" value={range.to} min={range.from} max={today} onChange={(e) => e.target.value && onChange({ ...range, preset: "custom", to: e.target.value })}
          className="h-6 bg-transparent text-[13px] text-slate-700 focus:outline-none" />
      </div>
      <div className="inline-flex rounded-lg border border-line bg-white p-0.5 shadow-sm" role="group" aria-label="Group by">
        {(["day", "week", "month"] as const).map((g) => (
          <button key={g} type="button" onClick={() => onChange({ ...range, granularity: g })} aria-pressed={range.granularity === g}
            className={cn(seg, "capitalize", range.granularity === g ? "bg-white text-ink shadow-sm ring-1 ring-line" : "text-slate-600 hover:bg-slate-100")}>{g === "day" ? "Daily" : g === "week" ? "Weekly" : "Monthly"}</button>
        ))}
      </div>
    </div>
  );
}
