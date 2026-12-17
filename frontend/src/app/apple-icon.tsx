import { ImageResponse } from "next/og";

export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", background: "#4b54b4" }}>
        <svg width="132" height="132" viewBox="6 6 20 20">
          <path d="M9 11.5A3.5 3.5 0 0 1 12.5 8h7A3.5 3.5 0 0 1 23 11.5v5a3.5 3.5 0 0 1-3.5 3.5H15l-4.2 3.3c-.5.4-1.3 0-1.3-.6V20.2A3.5 3.5 0 0 1 9 16.5z" fill="#fff" />
          <circle cx="13" cy="14" r="1.4" fill="#4b54b4" />
          <circle cx="16" cy="14" r="1.4" fill="#4b54b4" />
          <circle cx="19" cy="14" r="1.4" fill="#4b54b4" />
        </svg>
      </div>
    ),
    size,
  );
}
