"use client";
/** Browser -> same-origin BFF (/api/*). Errors carry the backend's human-readable `detail`. */
export class ApiError extends Error {
  constructor(public status: number, message: string, public retryAfter?: number) { super(message); }
}

const FALLBACK: Record<number, string> = {
  400: "Something wasn't quite right. Please check and try again.",
  401: "You've been signed out. Please sign in again.",
  403: "You don't have access to this.",
  404: "We couldn't find what you were looking for.",
  409: "This was changed somewhere else. Refresh the page and try again.",
  422: "Please check the highlighted fields.",
  429: "You're going a little fast. Please wait a moment and try again.",
  500: "Something went wrong. Please try again.",
  502: "Something went wrong. Please try again.",
  503: "This is temporarily unavailable. Please try again in a few minutes.",
};

export async function api<T = unknown>(path: string, opts: { method?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: opts.method || (opts.body !== undefined ? "POST" : "GET"),
      headers: opts.body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
      credentials: "same-origin",
      cache: "no-store",
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, "Can't connect right now. Check your internet connection and try again.");
  }
  if (res.status === 401 && typeof window !== "undefined" && window.location.pathname.startsWith("/app")) {
    window.location.href = `/signout?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
  }
  const text = await res.text();
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* non-JSON */ }
  if (!res.ok) {
    const d = (data as { detail?: unknown; error?: unknown } | null);
    const msg = typeof d?.detail === "string" ? d.detail : typeof d?.error === "string" ? d.error : FALLBACK[res.status] || "Something went wrong. Please try again.";
    throw new ApiError(res.status, msg, Number(res.headers.get("retry-after")) || undefined);
  }
  return data as T;
}

export const fetcher = <T,>(path: string) => api<T>(path);

export function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : "";
}
