"use client";
import { useMemo, useState } from "react";
import { Segmented } from "@/components/ui/tabs";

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
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Segmented mode="group" label="Date range" value={range.preset} onChange={(id) => onChange(presetRange(id))}
        items={PRESETS.map((p) => ({ value: p.id as string, label: p.label }))} />
      <div className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-white px-3 shadow-sm ring-1 ring-inset ring-line focus-within:ring-2 focus-within:ring-brand-500">
        <label className="sr-only" htmlFor="dr-from">From</label>
        <input id="dr-from" type="date" value={range.from} max={range.to} onChange={(e) => e.target.value && onChange({ ...range, preset: "custom", from: e.target.value })}
          className="h-7 bg-transparent text-[13px] text-slate-700 focus:outline-none" />
        <span className="text-slate-400">–</span>
        <label className="sr-only" htmlFor="dr-to">To</label>
        <input id="dr-to" type="date" value={range.to} min={range.from} max={today} onChange={(e) => e.target.value && onChange({ ...range, preset: "custom", to: e.target.value })}
          className="h-7 bg-transparent text-[13px] text-slate-700 focus:outline-none" />
      </div>
      <Segmented mode="group" label="Group by" value={range.granularity} onChange={(g) => onChange({ ...range, granularity: g })}
        items={[{ value: "day", label: "Daily" }, { value: "week", label: "Weekly" }, { value: "month", label: "Monthly" }] as const} />
    </div>
  );
}
