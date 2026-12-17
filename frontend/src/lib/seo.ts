import type { Metadata } from "next";
import { SITE } from "@/lib/site";

export const OG_IMAGE = { url: "/opengraph-image", width: 1200, height: 630, alt: `${SITE.name} — ${SITE.tagline}` };

/** Absolute URL for a site path ("/" → SITE.url). */
export const absUrl = (path = "/") => (path === "/" ? SITE.url : `${SITE.url}${path}`);

/**
 * Per-page metadata with a canonical URL plus Open Graph and Twitter cards.
 * `title` goes through the root layout's "%s · SiteChat" template unless `absoluteTitle` is set.
 */
export function pageMetadata({ title, description, path, absoluteTitle = false }:
  { title: string; description: string; path: string; absoluteTitle?: boolean }): Metadata {
  const fullTitle = absoluteTitle ? title : `${title} · ${SITE.name}`;
  return {
    title: absoluteTitle ? { absolute: title } : title,
    description,
    alternates: { canonical: path },
    openGraph: {
      type: "website",
      siteName: SITE.name,
      locale: "en_US",
      url: path,
      title: fullTitle,
      description,
      images: [OG_IMAGE],
    },
    twitter: { card: "summary_large_image", title: fullTitle, description, images: [OG_IMAGE.url] },
  };
}
