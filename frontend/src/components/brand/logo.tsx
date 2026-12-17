import Link from "next/link";
import { cn } from "@/lib/cn";
import { SITE } from "@/lib/site";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8", className)} aria-hidden>
      <rect width="32" height="32" rx="9" fill="#4b54b4" />
      <path d="M9 11.5A3.5 3.5 0 0 1 12.5 8h7A3.5 3.5 0 0 1 23 11.5v5a3.5 3.5 0 0 1-3.5 3.5H15l-4.2 3.3c-.5.4-1.3 0-1.3-.6V20.2A3.5 3.5 0 0 1 9 16.5z" fill="#fff" />
      <circle cx="13" cy="14" r="1.4" fill="#4b54b4" /><circle cx="16" cy="14" r="1.4" fill="#4b54b4" /><circle cx="19" cy="14" r="1.4" fill="#4b54b4" />
    </svg>
  );
}

export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2 font-semibold tracking-tight text-ink", className)} aria-label={`${SITE.name} home`}>
      <LogoMark className="size-7" /><span className="text-[17px]">{SITE.name}</span>
    </Link>
  );
}
