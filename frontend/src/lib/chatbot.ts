export const INDUSTRIES: [string, string][] = [["general", "General business"], ["saas", "Software / SaaS"], ["ecommerce", "E-commerce & retail"],
  ["healthcare", "Healthcare"], ["education", "Education"], ["finance", "Finance"], ["real_estate", "Real estate"], ["manufacturing", "Manufacturing"]];

export function normalizeUrl(v: string): string | null {
  let s = v.trim();
  if (!s) return null;
  if (!/^https?:\/\//i.test(s)) s = "https://" + s;
  try {
    const u = new URL(s);
    if (!["http:", "https:"].includes(u.protocol) || (!u.hostname.includes(".") && u.hostname !== "localhost") || u.username || u.password) return null;
    return u.toString().split("#")[0];
  } catch { return null; }
}

export const PERSONALITIES: [string, string][] = [["professional", "Professional"], ["friendly", "Friendly"], ["formal", "Formal"], ["concise", "Concise"], ["enthusiastic", "Enthusiastic"]];
