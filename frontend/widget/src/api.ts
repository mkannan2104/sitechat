// Network layer: JSON calls, SSE streaming over fetch, fire-and-forget events. Never sends credentials.
import type { Source } from "./storage";

export interface Config {
  id: string;
  available: boolean;
  unavailable_message: string;
  welcome_message: string;
  title: string;
  subtitle: string;
  color: string;
  position: "right" | "left";
  launcher_label: string;
  show_sources: boolean;
  open_on_load: boolean;
  track_page_views: boolean;
  brand: string;
}

export class ApiError extends Error {
  status: number; // 0 = network failure
  retryAfter: number;
  constructor(status: number, message: string, retryAfter = 0) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

async function fail(res: Response): Promise<ApiError> {
  let detail = "";
  try {
    const j = await res.json();
    if (j && typeof j.detail === "string") detail = j.detail;
  } catch {
    /* not JSON */
  }
  const ra = parseInt(res.headers.get("retry-after") || "", 10);
  return new ApiError(res.status, detail, isNaN(ra) ? 0 : ra);
}

const base: RequestInit = { credentials: "omit", mode: "cors", cache: "no-store" };

export async function getConfig(api: string, id: string): Promise<Config> {
  let res: Response;
  try {
    res = await fetch(`${api}/${id}/config`, { ...base, method: "GET" });
  } catch {
    throw new ApiError(0, "");
  }
  if (!res.ok) throw await fail(res);
  return res.json();
}

export interface StreamEvent {
  type: "meta" | "token" | "replace" | "done" | "error";
  conversation_id?: string;
  new_conversation?: boolean;
  text?: string;
  fallback?: boolean;
  sources?: Source[];
  message?: string;
}

/** Parse complete SSE events out of `buf`; returns the unconsumed remainder. */
export function parseSSE(buf: string, onEvent: (e: StreamEvent) => void): string {
  buf = buf.replace(/\r\n?/g, "\n");
  let i: number;
  while ((i = buf.indexOf("\n\n")) >= 0) {
    const block = buf.slice(0, i);
    buf = buf.slice(i + 2);
    const data = block
      .split("\n")
      .filter((l) => l.indexOf("data:") === 0)
      .map((l) => l.slice(5).replace(/^ /, ""))
      .join("\n");
    if (!data) continue;
    try {
      onEvent(JSON.parse(data));
    } catch {
      /* ignore malformed event */
    }
  }
  return buf;
}

export async function chatStream(
  api: string,
  id: string,
  body: Record<string, unknown>,
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${api}/${id}/chat`, {
      ...base,
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body),
      signal,
    });
  } catch {
    throw new ApiError(0, "");
  }
  if (!res.ok) throw await fail(res);
  const ct = res.headers.get("content-type") || "";
  if (ct.indexOf("text/event-stream") < 0 || !res.body) {
    // non-streaming JSON fallback
    const j = await res.json();
    if (j.conversation_id) onEvent({ type: "meta", conversation_id: j.conversation_id });
    onEvent({ type: "replace", text: j.answer || "" });
    onEvent({ type: "done", fallback: !!j.fallback, sources: j.sources || [] });
    return;
  }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf = parseSSE(buf + dec.decode(value, { stream: true }), onEvent);
    }
  } catch {
    throw new ApiError(0, "");
  }
  parseSSE(buf + dec.decode() + "\n\n", onEvent);
}

export function sendEvent(api: string, id: string, body: Record<string, unknown>): void {
  try {
    fetch(`${api}/${id}/events`, {
      ...base,
      method: "POST",
      keepalive: true,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).catch(() => {});
  } catch {
    /* ignore */
  }
}
