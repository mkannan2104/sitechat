/**
 * Public widget API, called cross-origin by widget.js on customer websites. No cookies; CORS open; the visitor's
 * page origin is forwarded so the backend can enforce each chatbot's allowed domains. SSE responses are streamed.
 */
import { NextRequest, NextResponse } from "next/server";
import { BACKEND_URL, PROXY_SECRET, clientIp } from "@/lib/server/backend";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
  "Access-Control-Max-Age": "86400",
  "Access-Control-Expose-Headers": "Retry-After",
};

async function handle(req: NextRequest, ctx: RouteContext<"/api/widget/[...path]">) {
  const { path } = await ctx.params;
  const [botId, action] = path;
  if (path.length !== 2 || !/^cb_[0-9a-f]{16}$/.test(botId) || !["config", "chat", "events"].includes(action)) {
    return NextResponse.json({ detail: "Not found" }, { status: 404, headers: CORS });
  }
  let upstream: Response;
  try {
    upstream = await fetch(`${BACKEND_URL}/widget/${botId}/${action}`, {
      method: req.method,
      headers: {
        "Content-Type": "application/json",
        "X-Proxy-Secret": PROXY_SECRET,
        "X-Real-IP": clientIp(req.headers),
        "X-Widget-Origin": req.headers.get("origin") || "",
        "User-Agent": req.headers.get("user-agent") || "",
      },
      body: req.method === "POST" ? await req.text() : undefined,
      cache: "no-store",
    });
  } catch {
    return NextResponse.json({ detail: "The assistant is temporarily unavailable." }, { status: 503, headers: CORS });
  }
  const headers = new Headers(CORS);
  headers.set("Content-Type", upstream.headers.get("content-type") || "application/json");
  headers.set("Cache-Control", "no-store");
  const ra = upstream.headers.get("retry-after");
  if (ra) headers.set("Retry-After", ra);
  if (headers.get("Content-Type")!.includes("text/event-stream")) headers.set("X-Accel-Buffering", "no");
  return new NextResponse(upstream.body, { status: upstream.status, headers });
}

export function OPTIONS() {
  return new NextResponse(null, { status: 204, headers: CORS });
}
export const GET = handle;
export const POST = handle;
export const dynamic = "force-dynamic";
