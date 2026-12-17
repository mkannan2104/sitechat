"""URL normalization and scope helpers."""
from __future__ import annotations
import re
from urllib.parse import urljoin, urlparse, urlunparse, parse_qsl, urlencode

# query params that never change page content
TRACKING = re.compile(r"^(utm_.*|fbclid|gclid|msclkid|mc_cid|mc_eid|ref|source|_ga|sessionid|phpsessid|sid)$", re.I)
SKIP_EXT = re.compile(r"\.(jpg|jpeg|png|gif|svg|webp|ico|css|js|mjs|json|xml|pdf|zip|gz|tar|mp3|mp4|avi|mov|woff2?|ttf|eot|map|docx?|xlsx?|pptx?|exe|dmg)$", re.I)
PAGINATION_PARAMS = {"page", "p", "paged", "pg", "offset", "start"}


def normalize(url: str, base: str | None = None) -> str | None:
    """Canonical form used for de-duplication. Returns None for non-http(s) / junk."""
    if base:
        url = urljoin(base, url)
    url = url.strip()
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    host = p.hostname.lower() if p.hostname else ""
    port = f":{p.port}" if p.port and not ((p.scheme == "http" and p.port == 80) or (p.scheme == "https" and p.port == 443)) else ""
    path = re.sub(r"/{2,}", "/", p.path or "/")
    if path.endswith("/index.html") or path.endswith("/index.php"):
        path = path.rsplit("/", 1)[0] + "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    q = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=False) if not TRACKING.match(k))
    return urlunparse((p.scheme, host + port, path, "", urlencode(q), ""))  # fragment dropped


def same_site(a: str, b: str, allow_subdomains: bool = False) -> bool:
    ha, hb = (urlparse(a).hostname or "").lower(), (urlparse(b).hostname or "").lower()
    strip = lambda h: h[4:] if h.startswith("www.") else h
    ha, hb = strip(ha), strip(hb)
    if ha == hb:
        return True
    return allow_subdomains and (ha.endswith("." + hb) or hb.endswith("." + ha))


def is_crawlable(url: str) -> bool:
    return not SKIP_EXT.search(urlparse(url).path)


def is_pagination(url: str) -> bool:
    """Numeric page-ish query param (?page=2, ?offset=20) or /page/N path. ?page=about is NOT pagination."""
    for k, v in parse_qsl(urlparse(url).query):
        if k.lower() in PAGINATION_PARAMS and v.isdigit():
            return True
    return bool(re.search(r"/page/\d+/?$", urlparse(url).path))
