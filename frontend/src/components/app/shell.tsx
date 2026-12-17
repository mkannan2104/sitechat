"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useRef, useState } from "react";
import { BarChart3, Bell, Bot, ChevronDown, LayoutDashboard, LogOut, Menu, MessagesSquare, Plus, Shield, User as UserIcon, X } from "lucide-react";
import { Logo } from "@/components/brand/logo";
import { ButtonLink } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { User } from "@/lib/types";

const UserCtx = createContext<User | null>(null);
export const useUser = () => useContext(UserCtx)!;

const NAV = [
  { href: "/app", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { href: "/app/chatbots", label: "Chatbots", icon: Bot },
  { href: "/app/conversations", label: "Conversations", icon: MessagesSquare },
  { href: "/app/analytics", label: "Analytics", icon: BarChart3 },
];
const ACCOUNT = [
  { href: "/app/account", label: "Profile", icon: UserIcon, exact: true },
  { href: "/app/account/security", label: "Account & security", icon: Shield },
  { href: "/app/account/notifications", label: "Notifications", icon: Bell },
];

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const item = (n: (typeof NAV)[number]) => {
    const active = n.exact ? path === n.href : path === n.href || path.startsWith(n.href + "/");
    return (
      <Link key={n.href} href={n.href} onClick={onNavigate} aria-current={active ? "page" : undefined}
        className={cn("flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
          active ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100 hover:text-ink")}>
        <n.icon className={cn("size-[18px]", active ? "text-brand-600" : "text-slate-400")} />{n.label}
      </Link>
    );
  };
  return (
    <nav className="flex flex-1 flex-col gap-6 px-3" aria-label="Main">
      <div className="space-y-0.5">{NAV.map(item)}</div>
      <div>
        <p className="px-3 pb-1.5 text-[11px] font-medium uppercase tracking-wider text-slate-400">Account</p>
        <div className="space-y-0.5">{ACCOUNT.map(item)}</div>
      </div>
    </nav>
  );
}

function UserMenu({ user }: { user: User }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const router = useRouter();
  useEffect(() => {
    const h = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", h); document.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", h); document.removeEventListener("keydown", k); };
  }, []);
  async function logout() {
    setBusy(true);
    try { await api("/auth/logout", { method: "POST" }); } catch { /* cookie is cleared by the proxy either way */ }
    router.replace("/login"); router.refresh();
  }
  const initials = user.name.split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}
        className="flex items-center gap-2 rounded-lg py-1 pl-1 pr-2 hover:bg-slate-100">
        <span className="grid size-8 place-items-center rounded-full bg-brand-600 text-xs font-medium text-white">{initials}</span>
        <span className="hidden max-w-[160px] truncate text-sm font-medium text-ink sm:block">{user.name}</span>
        <ChevronDown className="size-4 text-slate-400" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-40 mt-2 w-60 rounded-xl border border-line bg-white p-1.5 shadow-pop animate-pop-in">
          <div className="px-3 py-2"><p className="truncate text-sm font-medium text-ink">{user.name}</p><p className="truncate text-xs text-muted">{user.email}</p></div>
          <div className="my-1 h-px bg-line" />
          {ACCOUNT.map((a) => (
            <Link key={a.href} href={a.href} role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2.5 rounded-md px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
              <a.icon className="size-4 text-slate-400" />{a.label}</Link>
          ))}
          <div className="my-1 h-px bg-line" />
          <button role="menuitem" onClick={logout} disabled={busy} className="flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm text-red-600 hover:bg-red-50 disabled:opacity-60">
            <LogOut className="size-4" />{busy ? "Signing out…" : "Sign out"}</button>
        </div>
      )}
    </div>
  );
}

export function AppShell({ user, children }: { user: User; children: React.ReactNode }) {
  const [mobile, setMobile] = useState(false);
  const path = usePathname();
  useEffect(() => { setMobile(false); }, [path]);
  return (
    <UserCtx.Provider value={user}>
      <div className="min-h-dvh bg-surface">
        <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-line bg-white lg:flex">
          <div className="flex h-16 items-center px-5"><Logo href="/app" /></div>
          <div className="px-3 pb-4"><ButtonLink href="/app/chatbots/new" className="w-full"><Plus className="size-4" />New chatbot</ButtonLink></div>
          <NavLinks />
          <p className="px-5 py-4 text-xs text-muted">Signed in as<br /><span className="font-medium text-slate-700 break-all">{user.email}</span></p>
        </aside>
        {mobile && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
            <div className="absolute inset-0 bg-slate-900/40 animate-fade-in" onClick={() => setMobile(false)} />
            <div className="absolute inset-y-0 left-0 flex w-72 flex-col bg-white shadow-pop animate-pop-in">
              <div className="flex h-16 items-center justify-between px-5"><Logo href="/app" />
                <button onClick={() => setMobile(false)} aria-label="Close navigation" className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100"><X className="size-5" /></button></div>
              <div className="px-3 pb-4"><ButtonLink href="/app/chatbots/new" className="w-full"><Plus className="size-4" />New chatbot</ButtonLink></div>
              <NavLinks onNavigate={() => setMobile(false)} />
            </div>
          </div>
        )}
        <div className="lg:pl-64">
          <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-line bg-white/85 px-4 backdrop-blur sm:px-6">
            <div className="flex items-center gap-2">
              <button onClick={() => setMobile(true)} className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden" aria-label="Open navigation"><Menu className="size-5" /></button>
              <span className="lg:hidden"><Logo href="/app" /></span>
            </div>
            <UserMenu user={user} />
          </header>
          <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</main>
        </div>
      </div>
    </UserCtx.Provider>
  );
}

export function PageHeader({ title, description, actions, back }: { title: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode; back?: React.ReactNode }) {
  return (
    <div className="mb-6">
      {back}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">{title}</h1>
          {description && <div className="mt-1 text-sm text-muted">{description}</div>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </div>
  );
}
