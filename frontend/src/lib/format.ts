const toDate = (v: string | Date) => (v instanceof Date ? v : new Date(v));

export function fmtDateTime(v?: string | null) {
  if (!v) return "—";
  return toDate(v).toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
}
export function fmtDate(v?: string | null) {
  if (!v) return "—";
  return toDate(v).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
export function fmtTime(v?: string | null) {
  if (!v) return "";
  return toDate(v).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}
export function timeAgo(v?: string | null) {
  if (!v) return "—";
  const s = (Date.now() - toDate(v).getTime()) / 1000;
  const fut = s < 0, a = Math.abs(s);
  const [n, u] = a < 45 ? [0, "now"] : a < 3600 ? [Math.round(a / 60), "min"] : a < 86400 ? [Math.round(a / 3600), "h"] : a < 86400 * 30 ? [Math.round(a / 86400), "d"] : [0, "date"];
  if (u === "now") return fut ? "in a moment" : "just now";
  if (u === "date") return fmtDate(v);
  return fut ? `in ${n}${u === "min" ? " min" : u}` : `${n}${u === "min" ? " min" : u} ago`;
}
export function fmtDuration(sec?: number | null) {
  if (sec === null || sec === undefined) return "—";
  if (sec < 60) return `${Math.round(sec)}s`;
  const m = Math.floor(sec / 60), s = Math.round(sec % 60);
  if (m < 60) return s ? `${m}m ${s}s` : `${m}m`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}
export const fmtNum = (n?: number | null) => (n === null || n === undefined ? "—" : n.toLocaleString());
export const fmtPct = (n?: number | null) => (n === null || n === undefined ? "—" : `${n.toFixed(1)}%`);
export function hostOf(url: string) {
  try { return new URL(url).host.replace(/^www\./, ""); } catch { return url; }
}
export const SCHEDULE_LABEL: Record<string, string> = {
  off: "Off", "30m": "Every 30 minutes", hourly: "Every hour", "6h": "Every 6 hours", "12h": "Every 12 hours", daily: "Every day", weekly: "Every week", custom: "Custom",
};
export const TRIGGER_LABEL: Record<string, string> = { initial: "Setup", manual: "Manual update", scheduled: "Automatic update" };

/** The browser's IANA time zone (e.g. "Europe/London"), or undefined if it can't be read. */
export function browserTimeZone(): string | undefined {
  try { return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined; } catch { return undefined; }
}
