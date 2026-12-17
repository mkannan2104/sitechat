import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { AppShell } from "@/components/app/shell";
import { getMe } from "@/lib/server/backend";

export const metadata: Metadata = { title: { default: "Dashboard", template: "%s · SiteChat" }, robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const me = await getMe();
  if (!me) redirect("/signout?next=/app");
  return <AppShell user={me}>{children}</AppShell>;
}
