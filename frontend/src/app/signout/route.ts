import { NextRequest, NextResponse } from "next/server";
import { SESSION_COOKIE } from "@/lib/site";

/** Clears a stale/expired session cookie and sends the user to sign in (avoids redirect loops).
 *  Uses a relative Location so the browser stays on the exact host it used (127.0.0.1 vs localhost vs domain). */
export function GET(req: NextRequest) {
  const next = req.nextUrl.searchParams.get("next") || "/app";
  const q = new URLSearchParams({ expired: "1" });
  if (next.startsWith("/") && !next.startsWith("//")) q.set("next", next);
  const res = new NextResponse(null, { status: 307, headers: { Location: `/login?${q}` } });
  res.cookies.set(SESSION_COOKIE, "", { httpOnly: true, path: "/", maxAge: 0 });
  return res;
}
