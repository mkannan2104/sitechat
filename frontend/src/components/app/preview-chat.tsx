"use client";
import { useEffect, useRef, useState } from "react";
import { RotateCcw, Send } from "lucide-react";
import { cn } from "@/lib/cn";
import { fmtTime } from "@/lib/format";

type Msg = { role: "user" | "assistant"; text: string; at: string; sources?: { url: string; title: string }[]; fallback?: boolean; error?: boolean };

/** Owner test chat. Same answers as the widget; stored as "preview" and excluded from analytics. */
export function PreviewChat({ botId, welcome, disabled }: { botId: string; welcome: string; disabled?: string }) {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const conv = useRef<string | null>(null);
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => { list.current?.scrollTo({ top: list.current.scrollHeight, behavior: "smooth" }); }, [msgs]);

  async function send(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setInput(""); setBusy(true);
    const now = new Date().toISOString();
    setMsgs((m) => [...m, { role: "user", text: q, at: now }, { role: "assistant", text: "", at: now }]);
    const patch = (fn: (m: Msg) => Msg) => setMsgs((all) => { const c = all.slice(); c[c.length - 1] = fn(c[c.length - 1]); return c; });
    try {
      const res = await fetch(`/api/chatbots/${botId}/preview-chat`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: q, conversation_id: conv.current, stream: true }) });
      if (!res.ok || !res.body) {
        const j = await res.json().catch(() => ({}));
        throw new Error(typeof j.detail === "string" ? j.detail : "Sorry, your chatbot couldn't reply right now. Please try again.");
      }
      const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf("\n\n")) >= 0) {
          const line = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
          if (!line.startsWith("data:")) continue;
          const ev = JSON.parse(line.slice(5));
          if (ev.type === "meta") conv.current = ev.conversation_id;
          else if (ev.type === "token") patch((m) => ({ ...m, text: m.text + ev.text }));
          else if (ev.type === "replace") patch((m) => ({ ...m, text: ev.text }));
          else if (ev.type === "done") patch((m) => ({ ...m, sources: ev.sources, fallback: ev.fallback, at: new Date().toISOString() }));
          else if (ev.type === "error") throw new Error(ev.message);
        }
      }
    } catch (e) {
      const err = e as Error;
      const text = err instanceof TypeError ? "Can't connect right now. Check your internet connection and try again."
        : err.name === "Error" && err.message ? err.message : "Sorry, your chatbot couldn't reply right now. Please try again.";
      patch((m) => ({ ...m, text, error: true }));
    } finally { setBusy(false); }
  }

  return (
    <div className="flex h-[460px] flex-col">
      <div ref={list} className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        <Bubble m={{ role: "assistant", text: welcome, at: "" }} />
        {msgs.map((m, i) => <Bubble key={i} m={m} typing={busy && i === msgs.length - 1 && !m.text} />)}
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex items-end gap-2 border-t border-line p-3">
        {msgs.length > 0 && <button type="button" onClick={() => { setMsgs([]); conv.current = null; }} disabled={busy} title="New conversation"
          className="grid size-10 shrink-0 place-items-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600" aria-label="Start a new test conversation"><RotateCcw className="size-4" /></button>}
        <textarea value={input} onChange={(e) => setInput(e.target.value)} rows={1} maxLength={2000} disabled={!!disabled}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
          placeholder={disabled || "Ask a question about your website…"} aria-label="Test message"
          className="max-h-28 min-h-10 flex-1 resize-none rounded-lg border border-line px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-3 focus:ring-brand-100 disabled:bg-slate-50" />
        <button type="submit" disabled={busy || !input.trim() || !!disabled} aria-label="Send"
          className="grid size-10 shrink-0 place-items-center rounded-lg bg-brand-600 text-white hover:bg-brand-700 disabled:bg-slate-200 disabled:text-slate-400"><Send className="size-4" /></button>
      </form>
    </div>
  );
}

function Bubble({ m, typing }: { m: Msg; typing?: boolean }) {
  const me = m.role === "user";
  return (
    <div className={cn("flex flex-col", me ? "items-end" : "items-start")}>
      <div className={cn("max-w-[85%] whitespace-pre-wrap break-words rounded-2xl px-3.5 py-2 text-sm",
        me ? "rounded-br-sm bg-brand-600 text-white" : m.error ? "rounded-bl-sm bg-red-50 text-red-700" : "rounded-bl-sm bg-slate-100 text-ink")}>
        {typing ? <span className="inline-flex gap-1 py-1" aria-label="Typing">{[0, 1, 2].map((i) => <span key={i} className="size-1.5 animate-bounce rounded-full bg-slate-400" style={{ animationDelay: `${i * 120}ms` }} />)}</span> : m.text}
      </div>
      {!!m.sources?.length && (
        <div className="mt-1 flex max-w-[85%] flex-wrap gap-1">
          {m.sources.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noopener noreferrer" className="truncate rounded-full border border-line bg-white px-2 py-0.5 text-[11px] text-slate-600 hover:border-brand-300 hover:text-brand-700">{s.title || s.url}</a>)}
        </div>)}
      {(m.at || m.fallback) && <span className="mt-0.5 text-[11px] text-muted">{fmtTime(m.at)}{m.fallback ? " · not found on your website (counted as unanswered)" : ""}</span>}
    </div>
  );
}
