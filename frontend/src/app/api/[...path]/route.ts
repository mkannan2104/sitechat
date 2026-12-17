/**
 * Backend-for-frontend: the browser only talks to this origin. The session token lives in an httpOnly cookie
 * (never readable by JavaScript) and is attached here as a Bearer token for the FastAPI backend.
 */
import { NextRequest, NextResponse } from "next/server";
import { BACKEND_URL, PROXY_SECRET, clientIp } from "@/lib/server/backend";
import { SESSION_COOKIE } from "@/lib/site";

const SESSION_DAYS = 14;
/**
 * Endpoints whose success response may carry a session `token`. "auth/login" is kept so a one-step sign-in still works;
 * with the emailed-code sign-in it returns no token and its body is passed through unchanged.
 */
const ISSUES_TOKEN = new Set(["auth/login", "auth/login/verify", "auth/verify-email"]);

async function handle(req: NextRequest, ctx: RouteContext<"/api/[...path]">) {
  const { path } = await ctx.params;
  const sub = path.join("/");
  if (!/^[A-Za-z0-9_\-/.]+$/.test(sub) || sub.includes("..")) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }
  const token = req.cookies.get(SESSION_COOKIE)?.value;
  const headers: Record<string, string> = {
    "X-Proxy-Secret": PROXY_SECRET,
    "X-Real-IP": clientIp(req.headers),
    "User-Agent": req.headers.get("user-agent") || "",
  };
  const ct = req.headers.get("content-type");
  if (ct) headers["Content-Type"] = ct;
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let upstream: Response;
  try {
    upstream = await fetch(`${BACKEND_URL}/api/${sub}${req.nextUrl.search}`, {
      method: req.method,
      headers,
      body: ["GET", "HEAD"].includes(req.method) ? undefined : await req.arrayBuffer(),
      cache: "no-store",
      redirect: "manual",
    });
  } catch {
    return NextResponse.json(
      { detail: "The service is temporarily unavailable. Please try again in a moment." },
      { status: 503 },
    );
  }

  // sign-in / email verification: move the token into an httpOnly cookie and keep it out of the browser
  if (req.method === "POST" && ISSUES_TOKEN.has(sub) && upstream.ok) {
    let data: Record<string, unknown>;
    try { data = (await upstream.json()) as Record<string, unknown>; } catch { data = {}; }
    const { token: issued, ...rest } = data;
    if (typeof issued !== "string" || !issued) {
      return NextResponse.json(rest, { status: upstream.status }); // e.g. "code sent" step: nothing to store
    }
    const res = NextResponse.json({ user: rest.user });
    res.cookies.set(SESSION_COOKIE, issued, {
      httpOnly: true,
      sameSite: "lax",
      secure: req.nextUrl.protocol === "https:",
      path: "/",
      maxAge: SESSION_DAYS * 86400,
    });
    return res;
  }

  const outHeaders = new Headers();
  for (const h of ["content-type", "retry-after", "cache-control"]) {
    const v = upstream.headers.get(h);
    if (v) outHeaders.set(h, v);
  }
  if ((upstream.headers.get("content-type") || "").includes("text/event-stream")) {
    outHeaders.set("X-Accel-Buffering", "no");
  }
  const res = new NextResponse(upstream.body, { status: upstream.status, headers: outHeaders });
  const signOut = sub === "auth/logout" || (sub === "me" && req.method === "DELETE" && upstream.ok)
    || sub === "auth/reset-password" && upstream.ok;
  if (signOut || (upstream.status === 401 && token)) {
    res.cookies.set(SESSION_COOKIE, "", { httpOnly: true, path: "/", maxAge: 0 });
  }
  return res;
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
export const DELETE = handle;
export const dynamic = "force-dynamic";
