// SiteChat embeddable widget.
// <script src="https://APP/widget.js" data-chatbot-id="cb_..." async></script>
import { ApiError, chatStream, Config, getConfig, sendEvent, StreamEvent } from "./api";
import { el, link, renderText, safeUrl } from "./format";
import { CSS } from "./styles";
import { IDLE_MS, loadSession, local, saveSession, SessionState, Source, StoredMsg, visitorId } from "./storage";

const MAX = 2000;
const ID_RE = /^cb_[0-9a-f]{16}$/;
const W = window as any;

interface Registry {
  bots: Record<string, Widget | "dead">;
  order: string[];
  warned: Record<string, 1>;
}
const reg: Registry = W.__sitechat || (W.__sitechat = { bots: {}, order: [], warned: {} });

const ICON = {
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  min: '<path d="m6 9 6 6 6-6"/>',
  send: '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>',
};
function icon(d: string, cls = ""): string {
  return `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${d}</svg>`;
}

function btn(cls: string, label: string, html: string): HTMLButtonElement {
  const b = el("button", cls);
  b.type = "button";
  b.setAttribute("aria-label", label);
  b.title = label;
  b.innerHTML = html; // static, trusted icon markup only
  return b;
}

function warnOnce(id: string, msg: string): void {
  if (reg.warned[id]) return;
  reg.warned[id] = 1;
  try {
    console.warn("[SiteChat] " + msg);
  } catch {
    /* no console */
  }
}

function hhmm(ts: number): string {
  const d = new Date(ts);
  try {
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
  }
}

/** Pick black or white text for the brand colour, whichever has more contrast. */
function textOn(hex: string): string {
  let h = hex.slice(1);
  if (h.length === 3) h = h.replace(/./g, "$&$&");
  const ch = [0, 2, 4].map((i) => {
    const c = parseInt(h.substr(i, 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  const L = 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  return 1.05 / (L + 0.05) >= (L + 0.05) / 0.05 ? "#fff" : "#111";
}

const DEFAULTS: Config = {
  id: "",
  available: true,
  unavailable_message: "",
  welcome_message: "Hi! How can I help you today?",
  title: "Chat",
  subtitle: "",
  color: "#4b54b4",
  position: "right",
  launcher_label: "",
  show_sources: true,
  open_on_load: false,
  track_page_views: false,
  brand: "SiteChat",
};

function errorText(e: unknown): string {
  const err = e instanceof ApiError ? e : new ApiError(0, "");
  if (err.status === 0)
    return navigator.onLine === false
      ? "You seem to be offline. Check your internet connection and try again."
      : "Sorry, I can't reply right now. Please try again in a moment.";
  if (err.status === 429) return "You're sending messages quickly — please wait a moment.";
  if (err.status === 503 || err.status === 502 || err.status === 504 || err.status === 403 || err.status === 404)
    return "Chat is unavailable right now.";
  if (err.status === 422) return "That message couldn't be sent. Please shorten it and try again.";
  return "Sorry, I can't reply right now. Please try again in a moment.";
}

class Widget {
  id: string;
  api: string;
  home: string;
  vid: string;
  cfg: Config = DEFAULTS;
  cfgOk = false;
  st: SessionState;
  hadState: boolean;
  openAttr: boolean;
  host!: HTMLElement;
  r!: HTMLDivElement;
  win!: HTMLDivElement;
  ln!: HTMLButtonElement;
  pill!: HTMLButtonElement;
  list!: HTMLDivElement;
  ta!: HTMLTextAreaElement;
  sd!: HTMLButtonElement;
  cnt!: HTMLSpanElement;
  jump!: HTMLButtonElement;
  ti!: HTMLDivElement;
  sub!: HTMLDivElement;
  av!: HTMLDivElement;
  pw!: HTMLSpanElement;
  rendered = false;
  streaming = false;
  stick = true;
  last = "";
  href = location.href;
  tracking = false;

  constructor(id: string, api: string, home: string, openAttr: boolean) {
    this.id = id;
    this.api = api;
    this.home = home;
    this.openAttr = openAttr;
    this.vid = visitorId(id);
    const s = loadSession(id);
    this.hadState = !!s;
    this.st = s || { cid: null, msgs: [], open: false, at: Date.now() };
  }

  async start(): Promise<void> {
    try {
      this.cfg = { ...DEFAULTS, ...(await getConfig(this.api, this.id)) };
      this.cfgOk = true;
    } catch (e) {
      const s = e instanceof ApiError ? e.status : 0;
      if (s === 404 || s === 403 || s === 400) {
        warnOnce(
          this.id,
          s === 403
            ? `Chatbot ${this.id} is not allowed on this website (${location.host}). Add it to the chatbot's allowed domains.`
            : `Chatbot ${this.id} was not found.`,
        );
        reg.bots[this.id] = "dead";
        return;
      }
      // network / 5xx: still show the launcher and let the visitor retry
      warnOnce(this.id, "Could not load chatbot config; will retry when opened.");
    }
    whenBody(() => this.mount());
  }

  // ---------- DOM ----------
  mount(): void {
    if (this.rendered) return;
    this.rendered = true;
    const host = (this.host = document.createElement("sitechat-widget"));
    host.setAttribute("data-chatbot-id", this.id);
    host.setAttribute(
      "style",
      "all:initial;position:fixed;right:0;bottom:0;width:0;height:0;z-index:2147483000;display:block",
    );
    const root = host.attachShadow({ mode: "open" });
    const style = el("style");
    style.textContent = CSS;
    root.appendChild(style);
    const r = (this.r = el("div", "r"));
    root.appendChild(r);
    this.syncFont();

    // launcher
    const lw = el("div", "lw");
    this.ln = btn("ln", "Open chat", icon(ICON.chat, "ch") + icon(ICON.x, "x"));
    this.ln.setAttribute("aria-expanded", "false");
    this.ln.setAttribute("aria-haspopup", "dialog");
    this.pill = btn("pill", "Open chat", "");
    this.pill.addEventListener("click", () => this.open());
    this.ln.addEventListener("click", () => this.toggle());
    lw.append(this.ln, this.pill);

    // window
    const win = (this.win = el("div", "win"));
    win.setAttribute("role", "dialog");
    win.id = "sc-win";
    this.ln.setAttribute("aria-controls", "sc-win");
    const hd = el("div", "hd");
    this.av = el("div", "av");
    this.av.setAttribute("aria-hidden", "true");
    const ht = el("div", "ht");
    this.ti = el("div", "ti");
    this.sub = el("div", "st");
    ht.append(this.ti, this.sub);
    const mn = btn("hb", "Minimize chat", icon(ICON.min));
    const cl = btn("hb", "Close chat", icon(ICON.x));
    mn.addEventListener("click", () => this.close());
    cl.addEventListener("click", () => this.close());
    hd.append(this.av, ht, mn, cl);

    const list = (this.list = el("div", "ls"));
    list.setAttribute("role", "log");
    list.setAttribute("aria-live", "polite");
    list.setAttribute("aria-label", "Chat messages");
    list.tabIndex = 0;
    list.addEventListener("scroll", () => {
      this.stick = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
      if (this.stick) this.jump.classList.remove("on");
    });
    this.jump = btn("jump", "Jump to latest message", "");
    this.jump.textContent = "↓ Latest";
    this.jump.addEventListener("click", () => {
      this.stick = true;
      this.scroll(true);
    });

    const ft = el("div", "ft");
    const fm = el("form", "fm");
    fm.setAttribute("novalidate", "");
    fm.addEventListener("submit", (e) => {
      e.preventDefault();
      this.submit();
    });
    const ta = (this.ta = el("textarea"));
    ta.rows = 1;
    ta.maxLength = MAX;
    ta.placeholder = "Type your message…";
    ta.setAttribute("aria-label", "Message");
    ta.setAttribute("enterkeyhint", "send");
    ta.addEventListener("input", () => this.onInput());
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
        e.preventDefault();
        this.submit();
      }
    });
    this.sd = btn("sd", "Send message", icon(ICON.send));
    this.sd.addEventListener("click", () => this.submit());
    fm.append(ta, this.sd);
    const meta = el("div", "meta");
    this.pw = el("span", "pw");
    this.cnt = el("span", "cnt");
    this.cnt.setAttribute("aria-live", "polite");
    meta.append(this.pw, this.cnt);
    ft.append(fm, meta);
    win.append(hd, list, this.jump, ft);
    r.append(win, lw);

    // keyboard: Esc closes, Tab stays inside the open window
    r.addEventListener("keydown", (e: KeyboardEvent) => {
      if (!r.classList.contains("open")) return;
      if (e.key === "Escape") {
        e.stopPropagation();
        this.close();
      } else if (e.key === "Tab") {
        const f = Array.prototype.filter.call(
          win.querySelectorAll("button,textarea,a[href],[tabindex='0']"),
          (n: HTMLElement) => !(n as HTMLButtonElement).disabled && n.offsetParent !== null,
        ) as HTMLElement[];
        if (!f.length) return;
        const a = root.activeElement;
        if (e.shiftKey && (a === f[0] || !win.contains(a))) {
          e.preventDefault();
          f[f.length - 1].focus();
        } else if (!e.shiftKey && (a === f[f.length - 1] || !win.contains(a))) {
          e.preventDefault();
          f[0].focus();
        }
      }
    });
    // keep clicks/keys inside the widget from triggering host-page shortcuts
    ["keydown", "keyup", "keypress"].forEach((t) => r.addEventListener(t, (e) => e.stopPropagation()));

    document.body.appendChild(host);
    // some SPAs wipe body children on hydration / route changes: re-attach if removed
    try {
      new MutationObserver(() => {
        if (!host.isConnected && document.body && reg.bots[this.id] === this) document.body.appendChild(host);
      }).observe(document.body, { childList: true });
    } catch {
      /* old browser */
    }

    this.apply();
    const shouldOpen = this.hadState ? this.st.open : this.cfg.open_on_load || this.openAttr;
    if (shouldOpen) this.open(false);
    if (this.cfgOk) this.afterConfig();
    window.addEventListener("online", () => {
      if (!this.cfgOk) this.retryConfig();
    });
  }

  afterConfig(): void {
    if (this.tracking) return;
    this.tracking = true;
    this.pageView();
    setInterval(() => {
      if (location.href !== this.href) {
        this.href = location.href;
        this.pageView();
      }
    }, 1000);
  }

  pageView(): void {
    if (this.cfg.track_page_views && local.get("sitechat:c:" + this.id))
      this.event({ type: "page_view", conversation_id: this.st.cid });
  }

  event(body: Record<string, unknown>): void {
    if (reg.bots[this.id] === "dead") return;
    sendEvent(this.api, this.id, { visitor_id: this.vid, page_url: location.href, ...body });
  }

  // The shadow root resets inherited styles, so copy the embedding site's own font family in explicitly.
  syncFont(): void {
    const pick = (n: Element | null) => (n ? getComputedStyle(n).fontFamily : "");
    const f = pick(document.body) || pick(document.documentElement);
    if (f) this.r.style.setProperty("--sc-font", f);
  }

  apply(): void {
    this.syncFont();
    const c = this.cfg;
    const color = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(c.color) ? c.color : DEFAULTS.color;
    const fg = textOn(color);
    this.r.style.setProperty("--c", color);
    this.r.style.setProperty("--ct", fg);
    this.r.classList.toggle("dark", fg !== "#fff");
    this.r.classList.toggle("left", c.position === "left");
    this.ti.textContent = c.title || "Chat";
    this.sub.textContent = c.subtitle || "";
    this.av.textContent = (c.title || "C").trim().charAt(0) || "C";
    this.win.setAttribute("aria-label", c.title || "Chat");
    this.pill.textContent = c.launcher_label || "";
    this.pw.textContent = "";
    const homeUrl = safeUrl(this.home);
    this.pw.append("Powered by ", homeUrl ? link(homeUrl, c.brand || "SiteChat") : (c.brand || "SiteChat"));
    const off = !this.cfgOk || !c.available;
    this.ta.disabled = off;
    this.ta.placeholder = !this.cfgOk ? "Connecting…" : c.available ? "Type your message…" : "Chat is unavailable";
    this.renderAll();
    this.onInput();
  }

  renderAll(): void {
    this.list.textContent = "";
    if (!this.cfgOk) {
      this.showError(new ApiError(0, ""), () => this.retryConfig());
      return;
    }
    const first = this.st.msgs.length ? this.st.msgs[0].ts : Date.now();
    if (!this.cfg.available) {
      this.bubble({ r: "b", t: this.cfg.unavailable_message || "Chat is unavailable right now.", ts: first });
      return;
    }
    if (this.cfg.welcome_message) this.bubble({ r: "b", t: this.cfg.welcome_message, ts: first });
    for (const m of this.st.msgs) this.bubble(m);
    this.scroll(true);
  }

  async retryConfig(): Promise<void> {
    try {
      this.cfg = { ...DEFAULTS, ...(await getConfig(this.api, this.id)) };
      this.cfgOk = true;
      this.apply();
      this.afterConfig();
      if (this.r.classList.contains("open")) this.focusInput();
    } catch (e) {
      const s = e instanceof ApiError ? e.status : 0;
      if (s === 404 || s === 403) {
        reg.bots[this.id] = "dead";
        this.host.remove();
        return;
      }
      this.renderAll();
    }
  }

  /** Render one message; returns the wrapper. */
  bubble(m: StoredMsg, typing = false): HTMLDivElement {
    const w = el("div", "m " + m.r);
    const b = el("div", "bb");
    w.appendChild(b);
    if (typing) {
      w.setAttribute("aria-busy", "true");
      const d = el("div", "dots");
      d.setAttribute("aria-label", "Typing");
      d.append(el("i"), el("i"), el("i"));
      b.appendChild(d);
    } else this.fill(w, m);
    this.list.appendChild(w);
    this.scroll();
    return w;
  }

  fill(w: HTMLDivElement, m: StoredMsg): void {
    const b = w.firstChild as HTMLDivElement;
    b.textContent = "";
    if (m.r === "u") b.textContent = m.t;
    else b.appendChild(renderText(m.t));
    while (w.childNodes.length > 1) w.removeChild(w.lastChild!);
    const t = el("div", "tm", hhmm(m.ts));
    if (m.r === "b" && this.cfg.show_sources && m.src && m.src.length) w.appendChild(this.sources(m.src));
    w.appendChild(t);
  }

  sources(src: Source[]): HTMLDivElement {
    const d = el("div", "src");
    d.appendChild(el("b", "", "From these pages"));
    const seen: Record<string, 1> = {};
    for (const s of src) {
      const href = safeUrl(s.url || "");
      if (!href || seen[href]) continue;
      seen[href] = 1;
      let label = (s.title || "").trim();
      if (!label) {
        const u = new URL(href);
        label = u.hostname + (u.pathname === "/" ? "" : u.pathname);
      }
      const a = link(href, label);
      a.title = href;
      a.addEventListener("click", () => this.event({ type: "source_link_click", conversation_id: this.st.cid }));
      d.appendChild(a);
    }
    return d;
  }

  showError(e: unknown, retry: (() => void) | null): void {
    this.list.querySelectorAll(".err").forEach((n) => n.remove());
    const w = el("div", "m b err");
    w.setAttribute("role", "alert");
    w.appendChild(el("div", "bb", errorText(e)));
    const st = e instanceof ApiError ? e.status : 0;
    if (retry && st !== 403 && st !== 404) {
      const rb = el("button", "rt", "Try again");
      rb.type = "button";
      rb.setAttribute("aria-label", "Try again");
      rb.addEventListener("click", () => {
        w.remove();
        retry();
      });
      if (e instanceof ApiError && e.retryAfter > 0) {
        rb.disabled = true;
        setTimeout(() => (rb.disabled = false), Math.min(e.retryAfter, 120) * 1000);
      }
      w.appendChild(rb);
    }
    this.list.appendChild(w);
    this.scroll(true);
  }

  scroll(force = false): void {
    if (force) this.stick = true;
    if (this.stick) {
      this.list.scrollTop = this.list.scrollHeight;
      this.jump.classList.remove("on");
    } else this.jump.classList.add("on");
  }

  onInput(): void {
    const ta = this.ta;
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight + 2, 116) + "px";
    const n = ta.value.length;
    this.cnt.textContent = n >= MAX - 200 ? `${n}/${MAX}` : "";
    this.cnt.className = "cnt" + (n >= MAX ? " over" : "");
    this.sd.disabled = this.streaming || !ta.value.trim() || ta.disabled;
    this.sd.setAttribute("aria-disabled", String(this.sd.disabled));
  }

  save(): void {
    this.st.at = Date.now();
    saveSession(this.id, this.st);
  }

  // ---------- open / close ----------
  isOpen(): boolean {
    return !!this.r && this.r.classList.contains("open");
  }

  open(focus = true): void {
    if (!this.rendered) {
      this.openAttr = true;
      this.hadState = false;
      return;
    }
    this.r.classList.add("open");
    this.ln.setAttribute("aria-expanded", "true");
    this.ln.setAttribute("aria-label", "Close chat");
    this.ln.title = "Close chat";
    this.st.open = true;
    this.save();
    if (!this.cfgOk) this.retryConfig();
    this.scroll(true);
    if (focus) this.focusInput();
  }

  focusInput(): void {
    setTimeout(() => {
      if (!this.ta.disabled) this.ta.focus({ preventScroll: true } as FocusOptions);
      else (this.win.querySelector(".hb") as HTMLElement).focus();
    }, 30);
  }

  close(): void {
    if (!this.rendered) {
      this.openAttr = false;
      return;
    }
    const hadFocus = !!(this.host.shadowRoot && this.host.shadowRoot.activeElement);
    this.r.classList.remove("open");
    this.ln.setAttribute("aria-expanded", "false");
    this.ln.setAttribute("aria-label", "Open chat");
    this.ln.title = "Open chat";
    this.st.open = false;
    this.save();
    if (hadFocus) setTimeout(() => this.ln.focus(), 0);
  }

  toggle(): void {
    this.isOpen() ? this.close() : this.open();
  }

  // ---------- chat ----------
  submit(): void {
    const text = this.ta.value.trim();
    if (!text || this.streaming || this.ta.disabled) return;
    this.ta.value = "";
    this.onInput();
    this.send(text.slice(0, MAX), false);
  }

  async send(text: string, retry: boolean): Promise<void> {
    if (this.streaming) return;
    this.list.querySelectorAll(".err").forEach((n) => n.remove());
    // conversations expire server-side after 30 min idle; drop our id so we don't resume a stale one
    if (this.st.cid && Date.now() - this.st.at > IDLE_MS) this.st.cid = null;
    if (!retry) {
      const m: StoredMsg = { r: "u", t: text, ts: Date.now() };
      this.st.msgs.push(m);
      this.save();
      this.bubble(m);
    }
    this.last = text;
    this.streaming = true;
    this.onInput();
    this.scroll(true);
    const w = this.bubble({ r: "b", t: "", ts: Date.now() }, true);
    let answer = "";
    let done: StreamEvent | null = null;
    let err = "";
    let raf = 0;
    const paint = () => {
      raf = 0;
      if (!answer) return;
      this.fill(w, { r: "b", t: answer, ts: Date.now() });
      this.scroll();
    };
    try {
      await chatStream(
        this.api,
        this.id,
        {
          visitor_id: this.vid,
          message: text,
          conversation_id: this.st.cid,
          page_url: location.href.slice(0, 2048),
          stream: true,
        },
        (ev) => {
          if (ev.type === "meta" && ev.conversation_id) {
            this.st.cid = ev.conversation_id;
            local.set("sitechat:c:" + this.id, "1");
            this.save();
          } else if (ev.type === "token") {
            answer += ev.text || "";
            if (!raf) raf = requestAnimationFrame(paint);
          } else if (ev.type === "replace") {
            answer = ev.text || "";
            if (!raf) raf = requestAnimationFrame(paint);
          } else if (ev.type === "done") done = ev;
          else if (ev.type === "error") err = "error";
        },
      );
      if (raf) cancelAnimationFrame(raf);
      if (err || (!done && !answer.trim())) {
        w.remove();
        this.showError(new ApiError(500, ""), () =>
          this.send(text, true),
        );
      } else {
        const d = done as StreamEvent | null;
        const m: StoredMsg = { r: "b", t: answer.trim(), ts: Date.now(), src: (d && d.sources) || [] };
        this.st.msgs.push(m);
        this.save();
        this.fill(w, m);
        w.removeAttribute("aria-busy");
        this.scroll();
      }
    } catch (e) {
      if (raf) cancelAnimationFrame(raf);
      w.remove();
      this.showError(e, () => this.send(text, true));
    } finally {
      this.streaming = false;
      this.onInput();
    }
  }
}

function whenBody(fn: () => void): void {
  if (document.body) fn();
  else document.addEventListener("DOMContentLoaded", fn, { once: true });
}

function init(s: HTMLScriptElement): void {
  const id = (s.getAttribute("data-chatbot-id") || "").trim();
  if (!ID_RE.test(id)) {
    warnOnce("bad:" + id, `Invalid data-chatbot-id "${id}".`);
    return;
  }
  if (reg.bots[id]) return; // double-init guard
  let home = location.origin;
  try {
    home = new URL(s.src, location.href).origin;
  } catch {
    /* inline script? */
  }
  const api = (s.getAttribute("data-api-base") || home + "/api/widget").replace(/\/+$/, "");
  const w = new Widget(id, api, home, s.getAttribute("data-open") === "true");
  reg.bots[id] = w;
  reg.order.push(id);
  w.start();
}

function pick(id?: string): Widget | null {
  const ids = id ? [id] : reg.order;
  for (const i of ids) {
    const w = reg.bots[i];
    if (w && w !== "dead") return w;
  }
  return null;
}

function api(w: Widget | null) {
  return {
    open: () => w && w.open(),
    close: () => w && w.close(),
    toggle: () => w && w.toggle(),
    isOpen: () => !!w && w.isOpen(),
    track: (name: string) => {
      const n = String(name || "").trim().slice(0, 80);
      if (w && n) w.event({ type: "custom_event", name: n, conversation_id: w.st.cid });
    },
  };
}

if (!W.SiteChat || !W.SiteChat.__sc) {
  W.SiteChat = {
    __sc: 1,
    version: "1.0.0",
    open: () => api(pick()).open(),
    close: () => api(pick()).close(),
    toggle: () => api(pick()).toggle(),
    isOpen: () => api(pick()).isOpen(),
    track: (name: string) => api(pick()).track(name),
    get: (id: string) => (pick(id) ? api(pick(id)) : null),
  };
}

(function boot() {
  const cs = document.currentScript as HTMLScriptElement | null;
  if (cs && cs.getAttribute("data-chatbot-id")) init(cs);
  else
    Array.prototype.forEach.call(document.querySelectorAll('script[data-chatbot-id][src*="widget.js"]'), (s: HTMLScriptElement) =>
      init(s),
    );
})();
