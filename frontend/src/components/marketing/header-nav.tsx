"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Menu, X } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import { NAV_LINKS } from "./nav-links";

const isActive = (pathname: string, href: string) => pathname === href || pathname.startsWith(`${href}/`);

export function HeaderNav() {
  const pathname = usePathname() || "/";
  const [open, setOpen] = useState(false);
  const [openedAt, setOpenedAt] = useState(pathname);
  const panelId = useId();
  const toggleRef = useRef<HTMLButtonElement>(null);

  // Close the mobile menu whenever the route changes (derived during render, no effect needed).
  if (open && openedAt !== pathname) {
    setOpen(false);
  }

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpen(false); toggleRef.current?.focus(); }
    };
    const mq = window.matchMedia("(min-width: 768px)");
    const onMq = () => { if (mq.matches) setOpen(false); };
    document.addEventListener("keydown", onKey);
    mq.addEventListener("change", onMq);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      mq.removeEventListener("change", onMq);
      document.body.style.overflow = prevOverflow;
    };
  }, [open]);

  return (
    <>
      <nav aria-label="Main" className="hidden md:block">
        <ul className="flex items-center gap-1">
          {NAV_LINKS.map((l) => {
            const active = isActive(pathname, l.href);
            return (
              <li key={l.href}>
                <Link href={l.href} aria-current={active ? "page" : undefined}
                  className={cn("rounded-md px-3 py-2 text-sm font-medium transition-colors",
                    active ? "text-ink" : "text-slate-600 hover:text-ink")}>
                  {l.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="hidden items-center gap-2 md:flex">
        <ButtonLink href="/login" variant="ghost" size="sm">Sign in</ButtonLink>
        <ButtonLink href="/register" size="sm">Get started</ButtonLink>
      </div>

      <button ref={toggleRef} type="button"
        className="-mr-2 inline-flex size-10 items-center justify-center rounded-lg text-slate-700 hover:bg-slate-100 md:hidden"
        aria-expanded={open} aria-controls={panelId} aria-label={open ? "Close menu" : "Open menu"}
        onClick={() => { setOpenedAt(pathname); setOpen((v) => !v); }}>
        {open ? <X className="size-5" aria-hidden /> : <Menu className="size-5" aria-hidden />}
      </button>

      <div id={panelId} hidden={!open}
        className="fixed inset-x-0 top-16 bottom-0 z-40 overflow-y-auto border-t border-line bg-white animate-fade-in md:hidden">
        <nav aria-label="Mobile" className="container-page py-4">
          <ul className="divide-y divide-line">
            {NAV_LINKS.map((l) => {
              const active = isActive(pathname, l.href);
              return (
                <li key={l.href}>
                  <Link href={l.href} onClick={() => setOpen(false)} aria-current={active ? "page" : undefined}
                    className={cn("block py-3.5 text-base font-medium", active ? "text-brand-700" : "text-ink")}>
                    {l.label}
                  </Link>
                </li>
              );
            })}
          </ul>
          <div className="mt-6 grid gap-3">
            <ButtonLink href="/register" size="lg" onClick={() => setOpen(false)}>Get started</ButtonLink>
            <ButtonLink href="/login" size="lg" variant="outline" onClick={() => setOpen(false)}>Sign in</ButtonLink>
          </div>
        </nav>
      </div>
    </>
  );
}
