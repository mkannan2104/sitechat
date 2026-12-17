import { forwardRef, useId } from "react";
import { cn } from "@/lib/cn";

export const inputCls =
  "block w-full rounded-lg border border-line bg-white px-3 h-10 text-sm text-ink placeholder:text-slate-400 shadow-sm " +
  "focus:border-brand-500 focus:outline-none focus:ring-3 focus:ring-brand-100 disabled:bg-slate-50 disabled:text-slate-500 " +
  "aria-[invalid=true]:border-red-400 aria-[invalid=true]:focus:ring-red-100";

type FieldProps = { label?: React.ReactNode; hint?: React.ReactNode; error?: string | null; children: (id: string, describedBy?: string) => React.ReactNode; className?: string };

export function Field({ label, hint, error, children, className }: FieldProps) {
  const id = useId();
  const descId = error || hint ? `${id}-desc` : undefined;
  return (
    <div className={cn("space-y-1.5", className)}>
      {label && <label htmlFor={id} className="block text-sm font-medium text-slate-800">{label}</label>}
      {children(id, descId)}
      {error ? <p id={descId} role="alert" className="text-[13px] text-red-600">{error}</p>
        : hint ? <p id={descId} className="text-[13px] text-muted">{hint}</p> : null}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }>(
  function Input({ className, invalid, ...rest }, ref) {
    return <input ref={ref} aria-invalid={invalid || undefined} className={cn(inputCls, className)} {...rest} />;
  });

export const Textarea = forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean }>(
  function Textarea({ className, invalid, ...rest }, ref) {
    return <textarea ref={ref} aria-invalid={invalid || undefined} className={cn(inputCls, "h-auto py-2 min-h-24", className)} {...rest} />;
  });

export const Select = forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  function Select({ className, children, ...rest }, ref) {
    return <select ref={ref} className={cn(inputCls, "select-chevron pr-9", className)} {...rest}>{children}</select>;
  });

export function Switch({ checked, onChange, label, description, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; description?: string; disabled?: boolean }) {
  const id = useId();
  return (
    <div className="flex items-start justify-between gap-4">
      <div>
        <label htmlFor={id} className="text-sm font-medium text-slate-800">{label}</label>
        {description && <p className="text-[13px] text-muted mt-0.5">{description}</p>}
      </div>
      <button id={id} type="button" role="switch" aria-checked={checked} disabled={disabled} onClick={() => onChange(!checked)}
        className={cn("relative mt-0.5 inline-flex h-6 w-11 shrink-0 rounded-full transition-colors disabled:opacity-50",
          checked ? "bg-brand-600" : "bg-slate-300")}>
        <span className={cn("absolute top-0.5 left-0.5 size-5 rounded-full bg-white shadow transition-transform", checked && "translate-x-5")} />
      </button>
    </div>
  );
}
