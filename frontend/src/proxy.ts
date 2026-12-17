import { NextRequest, NextResponse } from "next/server";
import { SESSION_COOKIE } from "@/lib/site";

/** Optimistic routing only: the real check happens server-side in the /app layout and in the backend. */
export function proxy(req: NextRequest) {
  const has = Boolean(req.cookies.get(SESSION_COOKIE)?.value);
  const { pathname, search } = req.nextUrl;
  if (pathname.startsWith("/app") && !has) {
    return redirectTo(req, `/login?${new URLSearchParams({ next: pathname + search })}`);
  }
  if ((pathname === "/login" || pathname === "/register") && has) {
    return redirectTo(req, "/app");
  }
  const res = NextResponse.next();
  if (pathname.startsWith("/app")) res.headers.set("X-Robots-Tag", "noindex, nofollow");
  return res;
}

/** Redirect on the host the browser actually used (req.url can report "localhost" behind 127.0.0.1 or a proxy). */
function redirectTo(req: NextRequest, path: string) {
  const host = req.headers.get("x-forwarded-host") || req.headers.get("host") || req.nextUrl.host;
  const proto = req.headers.get("x-forwarded-proto") || req.nextUrl.protocol.replace(":", "");
  return NextResponse.redirect(new URL(path, `${proto}://${host}`));
}

export const config = { matcher: ["/app/:path*", "/login", "/register"] };
