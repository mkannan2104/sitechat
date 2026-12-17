"use client";
import { useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Table2, LineChart as LineIcon } from "lucide-react";
import { Card, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/feedback";
import { cn } from "@/lib/cn";

/* chart roles: one hue for single series; slots 1/2 of the validated categorical palette for 2-series identity */
export const C = { brand: "#4b54b4", s1: "#8088d0", s2: "#a9afe0", grid: "#f0f1f4", axis: "#9ca3af", text: "#1e2533", muted: "#6b7280" };

export type Pt = Record<string, string | number | undefined>;

export function bucketLabel(iso: string, g: string, long = false) {
  const d = new Date(iso + "T00:00:00");
  if (g === "month") return d.toLocaleDateString(undefined, { month: long ? "long" : "short", year: "numeric" });
  const s = d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  return g === "week" ? (long ? `Week of ${s}` : s) : s;
}

function Tip({ active, payload, label, g, fmt }: { active?: boolean; payload?: { name: string; value: number; color: string; dataKey: string }[]; label?: string; g: string; fmt?: (v: number, k: string) => string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-pop">
      <p className="mb-1 font-medium text-ink">{label ? bucketLabel(label, g, true) : ""}</p>
      {payload.map((p) => (
        <p key={p.dataKey} className="flex items-center gap-2 text-slate-600">
          <span className="size-2 rounded-full" style={{ background: p.color }} />{p.name}
          <span className="ml-auto pl-3 font-medium text-ink tabular-nums">{fmt ? fmt(p.value, p.dataKey) : p.value.toLocaleString()}</span>
        </p>
      ))}
    </div>
  );
}

const axisProps = { tick: { fontSize: 11, fill: C.muted }, tickLine: false, axisLine: false } as const;

export function ChartCard({ title, description, loading, empty, table, children, className, height = 240 }: {
  title: string; description?: string; loading?: boolean; empty?: boolean; table?: { head: string[]; rows: (string | number)[][] };
  children: React.ReactNode; className?: string; height?: number }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <Card className={cn("flex flex-col", className)}>
      <CardHeader title={title} description={description} action={table && !loading && !empty ? (
        <button onClick={() => setAsTable((t) => !t)} className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-ink"
          aria-pressed={asTable}>{asTable ? <><LineIcon className="size-3.5" />Chart</> : <><Table2 className="size-3.5" />Table</>}</button>) : undefined} />
      <div className="flex-1 px-3 py-4 sm:px-5">
        {loading ? <div style={{ height }}><Skeleton className="h-full w-full" /></div>
          : empty ? <div style={{ height }} className="grid place-items-center text-center text-sm text-muted">No data in this period yet.</div>
          : asTable && table ? (
            <div className="max-h-[320px] overflow-auto">
              <table className="w-full text-left text-sm">
                <thead><tr>{table.head.map((h) => <th key={h} className="sticky top-0 border-b border-line bg-white py-2 pr-3 text-xs font-medium text-slate-500">{h}</th>)}</tr></thead>
                <tbody>{table.rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="border-b border-line py-1.5 pr-3 tabular-nums">{c}</td>)}</tr>)}</tbody>
              </table>
            </div>)
          : <div style={{ height }}>{children}</div>}
      </div>
    </Card>
  );
}

export function TrendArea({ data, dataKey, name, g, color = C.brand, fmt }: { data: Pt[]; dataKey: string; name: string; g: string; color?: string; fmt?: (v: number, k: string) => string }) {
  const id = `g-${dataKey}`;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
        <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={0.18} /><stop offset="100%" stopColor={color} stopOpacity={0} /></linearGradient></defs>
        <CartesianGrid stroke={C.grid} vertical={false} />
        <XAxis dataKey="date" {...axisProps} tickFormatter={(v) => bucketLabel(v, g)} minTickGap={24} />
        <YAxis {...axisProps} allowDecimals={false} width={44} tickFormatter={fmt ? (v) => fmt(v, dataKey) : undefined} />
        <Tooltip content={<Tip g={g} fmt={fmt} />} cursor={{ stroke: C.axis, strokeDasharray: "3 3" }} />
        <Area type="monotone" dataKey={dataKey} name={name} stroke={color} strokeWidth={2} fill={`url(#${id})`} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: "#fff" }} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function TrendLine({ data, dataKey, name, g, color = C.brand, fmt, domain }: { data: Pt[]; dataKey: string; name: string; g: string; color?: string; fmt?: (v: number, k: string) => string; domain?: [number, number] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke={C.grid} vertical={false} />
        <XAxis dataKey="date" {...axisProps} tickFormatter={(v) => bucketLabel(v, g)} minTickGap={24} />
        <YAxis {...axisProps} width={44} domain={domain} tickFormatter={fmt ? (v) => fmt(v, dataKey) : undefined} />
        <Tooltip content={<Tip g={g} fmt={fmt} />} cursor={{ stroke: C.axis, strokeDasharray: "3 3" }} />
        <Line type="monotone" dataKey={dataKey} name={name} stroke={color} strokeWidth={2} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: "#fff" }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function TrendBars({ data, series, g, stacked }: { data: Pt[]; series: { key: string; name: string; color: string }[]; g: string; stacked?: boolean }) {
  return (
    <div className="flex h-full flex-col">
      {series.length > 1 && (
        <div className="mb-2 flex flex-wrap gap-4 px-2 text-xs text-slate-600">
          {series.map((s) => <span key={s.key} className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm" style={{ background: s.color }} />{s.name}</span>)}
        </div>
      )}
      <div className="flex-1">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }} barCategoryGap="28%">
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="date" {...axisProps} tickFormatter={(v) => bucketLabel(v, g)} minTickGap={16} />
            <YAxis {...axisProps} allowDecimals={false} width={44} />
            <Tooltip content={<Tip g={g} />} cursor={{ fill: "rgba(148,163,184,.12)" }} />
            {series.map((s, i) => (
              <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} stackId={stacked ? "a" : undefined} maxBarSize={36}
                radius={stacked ? (i === series.length - 1 ? [4, 4, 0, 0] : [0, 0, 0, 0]) : [4, 4, 0, 0]}
                stroke="#fff" strokeWidth={stacked ? 1 : 0} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/** Horizontal ranking bars: one hue, value labels at bar ends. */
export function RankBars({ rows, valueLabel }: { rows: { name: string; value: number; sub?: string }[]; valueLabel: string }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="space-y-3" aria-label={valueLabel}>
      {rows.map((r) => (
        <li key={r.name} className="group">
          <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
            <span className="truncate font-medium text-ink">{r.name}</span>
            <span className="shrink-0 tabular-nums text-slate-600">{r.value.toLocaleString()}{r.sub && <span className="ml-2 text-xs text-muted">{r.sub}</span>}</span>
          </div>
          <div className="h-2 rounded-full bg-slate-100" title={`${r.name}: ${r.value.toLocaleString()} ${valueLabel}`}>
            <div className="h-2 rounded-full bg-brand-500 transition-all group-hover:bg-brand-600" style={{ width: `${Math.max(2, (r.value / max) * 100)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Part-to-whole as one segmented bar with labels (status counts). Status tones carry text labels, never colour alone. */
export function SegmentBar({ parts }: { parts: { label: string; value: number; color: string }[] }) {
  const total = parts.reduce((a, p) => a + p.value, 0);
  if (!total) return <p className="text-sm text-muted">No chatbots yet.</p>;
  return (
    <div>
      <div className="flex h-3 gap-[2px] overflow-hidden rounded-full">
        {parts.filter((p) => p.value).map((p) => <div key={p.label} title={`${p.label}: ${p.value}`} style={{ width: `${(p.value / total) * 100}%`, background: p.color }} />)}
      </div>
      <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        {parts.map((p) => (
          <li key={p.label} className="flex items-center gap-2"><span className="size-2.5 rounded-sm" style={{ background: p.color }} />
            <span className="text-slate-600">{p.label}</span><span className="ml-auto font-medium tabular-nums text-ink">{p.value}</span></li>
        ))}
      </ul>
    </div>
  );
}

export { Cell };
