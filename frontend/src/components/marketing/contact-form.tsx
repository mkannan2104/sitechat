"use client";
import { useRef, useState } from "react";
import { CheckCircle2, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { Field, Input, Textarea } from "@/components/ui/field";

type Values = { name: string; email: string; subject: string; message: string };
type Errors = Partial<Record<keyof Values, string>>;

const EMPTY: Values = { name: "", email: "", subject: "", message: "" };
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function validate(v: Values): Errors {
  const e: Errors = {};
  const name = v.name.trim(), email = v.email.trim(), subject = v.subject.trim(), message = v.message.trim();
  if (!name) e.name = "Please enter your name.";
  else if (name.length > 120) e.name = "Name must be 120 characters or fewer.";
  if (!email) e.email = "Please enter your email address.";
  else if (!EMAIL_RE.test(email) || email.length > 254) e.email = "Please enter a valid email address.";
  if (!subject) e.subject = "Please add a subject.";
  else if (subject.length > 200) e.subject = "Subject must be 200 characters or fewer.";
  if (message.length < 10) e.message = "Please write at least 10 characters.";
  else if (message.length > 5000) e.message = "Message must be 5,000 characters or fewer.";
  return e;
}

function errorText(status: number, body: unknown): string {
  if (status === 429) return "You've sent several messages recently. Please wait a while before trying again.";
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail)) {
    const first = detail[0] as { msg?: string } | undefined;
    if (first?.msg) return first.msg;
  }
  return "We couldn't send your message right now. Please try again shortly.";
}

export function ContactForm() {
  const [values, setValues] = useState<Values>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});
  const [touched, setTouched] = useState(false);
  const [status, setStatus] = useState<"idle" | "sending" | "sent">("idle");
  const [serverError, setServerError] = useState<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  const set = (k: keyof Values) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const next = { ...values, [k]: e.target.value };
    setValues(next);
    if (touched) setErrors(validate(next));
  };

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setTouched(true);
    setServerError(null);
    const errs = validate(values);
    setErrors(errs);
    const firstBad = (Object.keys(errs) as (keyof Values)[])[0];
    if (firstBad) {
      formRef.current?.querySelector<HTMLElement>(`[name="${firstBad}"]`)?.focus();
      return;
    }
    setStatus("sending");
    try {
      const res = await fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: values.name.trim(), email: values.email.trim(), subject: values.subject.trim(), message: values.message.trim(),
        }),
      });
      const body = await res.json().catch(() => null);
      if (res.ok && (body as { ok?: boolean } | null)?.ok !== false) {
        setStatus("sent");
        return;
      }
      setServerError(errorText(res.status, body));
      setStatus("idle");
    } catch {
      setServerError("We couldn't connect. Please check your internet connection and try again.");
      setStatus("idle");
    }
  }

  if (status === "sent") {
    return (
      <div role="status" className="flex flex-col items-center px-4 py-12 text-center">
        <div className="grid size-12 place-items-center rounded-full bg-emerald-50 text-emerald-600"><CheckCircle2 className="size-6" aria-hidden /></div>
        <h2 className="mt-4 text-lg font-semibold text-ink">Message sent</h2>
        <p className="mt-2 max-w-sm text-sm text-slate-600">Thanks, {values.name.trim().split(/\s+/)[0]}. We&apos;ll reply to <strong>{values.email.trim()}</strong> as soon as we can.</p>
        <Button variant="outline" className="mt-6" onClick={() => { setValues(EMPTY); setErrors({}); setTouched(false); setStatus("idle"); }}>
          Send another message
        </Button>
      </div>
    );
  }

  const sending = status === "sending";
  return (
    <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Contact form">
      {serverError && <Alert tone="error" title="Message not sent">{serverError}</Alert>}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Name" error={errors.name}>
          {(id, d) => <Input id={id} name="name" autoComplete="name" value={values.name} onChange={set("name")} invalid={!!errors.name} aria-describedby={d} maxLength={120} required disabled={sending} />}
        </Field>
        <Field label="Email" error={errors.email}>
          {(id, d) => <Input id={id} name="email" type="email" autoComplete="email" inputMode="email" value={values.email} onChange={set("email")} invalid={!!errors.email} aria-describedby={d} maxLength={254} required disabled={sending} />}
        </Field>
      </div>
      <Field label="Subject" error={errors.subject}>
        {(id, d) => <Input id={id} name="subject" value={values.subject} onChange={set("subject")} invalid={!!errors.subject} aria-describedby={d} maxLength={200} required disabled={sending} />}
      </Field>
      <Field label="Message" error={errors.message} hint={`${values.message.trim().length.toLocaleString("en-US")} / 5,000 characters`}>
        {(id, d) => <Textarea id={id} name="message" rows={7} value={values.message} onChange={set("message")} invalid={!!errors.message} aria-describedby={d} maxLength={5000} required disabled={sending}
          placeholder="How can we help? If it's about a specific chatbot, include its name and the website address." />}
      </Field>
      <div className="flex flex-col-reverse items-start gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-[13px] text-muted">We only use your details to reply to this message.</p>
        <Button type="submit" size="lg" loading={sending} className="w-full sm:w-auto">
          {!sending && <Send className="size-4" aria-hidden />}{sending ? "Sending…" : "Send message"}
        </Button>
      </div>
    </form>
  );
}
