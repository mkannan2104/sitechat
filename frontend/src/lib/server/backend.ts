import "server-only";
import { cookies } from "next/headers";
import { SESSION_COOKIE } from "@/lib/site";
import type { NotificationPrefs } from "@/lib/types";

export const BACKEND_URL = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
export const PROXY_SECRET = process.env.PROXY_SECRET || "";

export function clientIp(headers: Headers): string {
  return (headers.get("x-forwarded-for") || "").split(",")[0].trim() || headers.get("x-real-ip") || "";
}

export type Me = {
  id: number;
  email: string;
  name: string;
  email_verified: boolean;
  created_at: string;
  notification_prefs: NotificationPrefs;
  timezone?: string;
};

/** Server Components: load the signed-in user (null when signed out / session expired). */
export async function getMe(): Promise<Me | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return null;
  try {
    const r = await fetch(`${BACKEND_URL}/api/me`, {
      headers: { Authorization: `Bearer ${token}`, "X-Proxy-Secret": PROXY_SECRET },
      cache: "no-store",
    });
    if (!r.ok) return null;
    return (await r.json()) as Me;
  } catch {
    return null;
  }
}
