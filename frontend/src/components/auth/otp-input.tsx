"use client";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";

export function OtpInput({ value, onChange, disabled, invalid, onComplete }: {
  value: string; onChange: (v: string) => void; disabled?: boolean; invalid?: boolean; onComplete?: (v: string) => void }) {
  const refs = useRef<(HTMLInputElement | null)[]>([]);
  const digits = Array.from({ length: 6 }, (_, i) => value[i] || "");
  const set = (v: string) => {
    const clean = v.replace(/\D/g, "").slice(0, 6);
    onChange(clean);
    if (clean.length === 6) onComplete?.(clean);
    return clean;
  };
  return (
    <div className="flex justify-between gap-2" role="group" aria-label="6-digit verification code">
      {digits.map((d, i) => (
        <input key={i} ref={(el) => { refs.current[i] = el; }} value={d} disabled={disabled} inputMode="numeric" autoComplete={i === 0 ? "one-time-code" : "off"}
          aria-label={`Digit ${i + 1}`} aria-invalid={invalid || undefined} maxLength={6}
          className={cn("h-12 w-full min-w-0 rounded-lg border bg-white text-center text-xl font-semibold text-ink shadow-sm focus:outline-none focus:ring-3",
            invalid ? "border-red-400 focus:ring-red-100" : "border-line focus:border-brand-500 focus:ring-brand-100")}
          onChange={(e) => {
            const raw = e.target.value.replace(/\D/g, "");
            if (raw.length > 1) { const v = set(raw); refs.current[Math.min(v.length, 5)]?.focus(); return; }
            const arr = digits.slice(); arr[i] = raw; const v = set(arr.join(""));
            if (raw && i < 5) refs.current[i + 1]?.focus();
            void v;
          }}
          onKeyDown={(e) => {
            if (e.key === "Backspace" && !digits[i] && i > 0) refs.current[i - 1]?.focus();
            if (e.key === "ArrowLeft" && i > 0) refs.current[i - 1]?.focus();
            if (e.key === "ArrowRight" && i < 5) refs.current[i + 1]?.focus();
          }}
          onPaste={(e) => { e.preventDefault(); const v = set(e.clipboardData.getData("text")); refs.current[Math.min(v.length, 5)]?.focus(); }}
          onFocus={(e) => e.target.select()} />
      ))}
    </div>
  );
}

/** Seconds left on a resend cooldown, persisted per email so a reload doesn't reset it. */
export function cooldownKey(purpose: string, email: string) { return `sc:cooldown:${purpose}:${email.toLowerCase()}`; }
export function startCooldown(purpose: string, email: string, seconds: number) {
  try { sessionStorage.setItem(cooldownKey(purpose, email), String(Date.now() + seconds * 1000)); } catch { /* ignore */ }
}
export function readCooldown(purpose: string, email: string) {
  try { const t = Number(sessionStorage.getItem(cooldownKey(purpose, email)) || 0); return Math.max(0, Math.ceil((t - Date.now()) / 1000)); } catch { return 0; }
}

/** Live countdown (seconds) for a resend cooldown started with startCooldown. */
export function useCooldown(purpose: string, email: string) {
  const [left, setLeft] = useState(0);
  useEffect(() => {
    const tick = () => setLeft(readCooldown(purpose, email));
    tick();
    const t = setInterval(tick, 1000);
    return () => clearInterval(t);
  }, [purpose, email]);
  return left;
}
