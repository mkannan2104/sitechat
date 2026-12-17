export const SITE = {
  name: "SiteChat",
  tagline: "An AI chatbot that knows your website",
  description:
    "SiteChat turns your website into a helpful AI assistant. Paste your website address, we learn your pages, and you add the chatbot to your site with one line of code.",
  url: (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, ""),
};

export const SESSION_COOKIE = "sc_session";
