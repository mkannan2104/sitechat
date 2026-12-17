import { ImageResponse } from "next/og";
import { SITE } from "@/lib/site";

export const alt = `${SITE.name} — ${SITE.tagline}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div style={{
        width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
        padding: "72px 80px", color: "#0f172a",
        background: "radial-gradient(circle at 85% 0%, #dfe2f5 0%, rgba(238,242,255,0.6) 35%, #ffffff 70%)",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
          <svg width="72" height="72" viewBox="0 0 32 32">
            <rect width="32" height="32" rx="9" fill="#4b54b4" />
            <path d="M9 11.5A3.5 3.5 0 0 1 12.5 8h7A3.5 3.5 0 0 1 23 11.5v5a3.5 3.5 0 0 1-3.5 3.5H15l-4.2 3.3c-.5.4-1.3 0-1.3-.6V20.2A3.5 3.5 0 0 1 9 16.5z" fill="#fff" />
            <circle cx="13" cy="14" r="1.4" fill="#4b54b4" />
            <circle cx="16" cy="14" r="1.4" fill="#4b54b4" />
            <circle cx="19" cy="14" r="1.4" fill="#4b54b4" />
          </svg>
          <div style={{ fontSize: 44, fontWeight: 600, letterSpacing: -1 }}>{SITE.name}</div>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 68, fontWeight: 600, lineHeight: 1.08, letterSpacing: -2, maxWidth: 960 }}>
            An AI chatbot that knows your website
          </div>
          <div style={{ marginTop: 24, fontSize: 30, color: "#475569", maxWidth: 940, lineHeight: 1.35 }}>
            Paste your website address and get a chatbot that answers visitors using only your website.
          </div>
        </div>
        <div style={{ display: "flex", gap: 16 }}>
          {["Free to use", "Shows its sources", "One line of code"].map((t) => (
            <div key={t} style={{ display: "flex", padding: "10px 22px", borderRadius: 999, background: "#f3f4fb", color: "#3f4797", fontSize: 24, fontWeight: 600, border: "1px solid #dfe2f5" }}>{t}</div>
          ))}
        </div>
      </div>
    ),
    size,
  );
}
