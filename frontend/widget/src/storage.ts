// Storage helpers that never throw (storage can be blocked by privacy settings / sandboxed iframes).
const mem: Record<string, string> = {};

function store(kind: "localStorage" | "sessionStorage"): Storage | null {
  try {
    const s = window[kind];
    const k = "__sc_t";
    s.setItem(k, "1");
    s.removeItem(k);
    return s;
  } catch {
    return null;
  }
}

function get(kind: "localStorage" | "sessionStorage", key: string): string | null {
  const s = store(kind);
  try {
    if (s) return s.getItem(key);
  } catch {
    /* fall through */
  }
  return key in mem ? mem[key] : null;
}

function set(kind: "localStorage" | "sessionStorage", key: string, val: string | null): void {
  const s = store(kind);
  try {
    if (s) {
      if (val === null) s.removeItem(key);
      else s.setItem(key, val);
      return;
    }
  } catch {
    /* quota / blocked: fall back to memory */
  }
  if (val === null) delete mem[key];
  else mem[key] = val;
}

export const local = {
  get: (k: string) => get("localStorage", k),
  set: (k: string, v: string | null) => set("localStorage", k, v),
};
export const session = {
  get: (k: string) => get("sessionStorage", k),
  set: (k: string, v: string | null) => set("sessionStorage", k, v),
};

export function randomId(bytes = 24): string {
  const a = new Uint8Array(bytes);
  if (window.crypto && crypto.getRandomValues) crypto.getRandomValues(a);
  else for (let i = 0; i < bytes; i++) a[i] = Math.floor(Math.random() * 256);
  let s = "";
  for (let i = 0; i < a.length; i++) s += String.fromCharCode(a[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function visitorId(botId: string): string {
  const key = "sitechat:v:" + botId;
  let v = local.get(key);
  if (!v || !/^[A-Za-z0-9_-]{24,64}$/.test(v)) {
    v = randomId();
    local.set(key, v);
  }
  return v;
}

export interface StoredMsg {
  r: "u" | "b";
  t: string;
  ts: number;
  src?: Source[];
}
export interface Source {
  url: string;
  title?: string;
  score?: number;
}
export interface SessionState {
  cid: string | null;
  msgs: StoredMsg[];
  open: boolean;
  at: number; // last activity (ms)
}

export const IDLE_MS = 30 * 60 * 1000;

export function loadSession(botId: string): SessionState | null {
  const raw = session.get("sitechat:s:" + botId);
  if (!raw) return null;
  try {
    const s = JSON.parse(raw) as SessionState;
    if (!s || !Array.isArray(s.msgs)) return null;
    if (Date.now() - (s.at || 0) > IDLE_MS) {
      // server starts a new conversation after 30 min idle; drop the stale transcript, keep open state
      return { cid: null, msgs: [], open: !!s.open, at: Date.now() };
    }
    return s;
  } catch {
    return null;
  }
}

export function saveSession(botId: string, s: SessionState): void {
  const copy: SessionState = { cid: s.cid, open: s.open, at: s.at, msgs: s.msgs.slice(-60) };
  session.set("sitechat:s:" + botId, JSON.stringify(copy));
}
