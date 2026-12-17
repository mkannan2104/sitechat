"""HTML -> structured, clean text. Framework-agnostic (works on any final DOM)."""
from __future__ import annotations
import hashlib, re
from dataclasses import dataclass, field
from bs4 import BeautifulSoup, Tag
from .urls import normalize

JUNK_TAGS = ["script", "style", "noscript", "template", "svg", "iframe", "canvas", "form", "button", "select",
             "nav", "footer", "header", "aside", "dialog"]
JUNK_ATTR = re.compile(r"(^|[\s_-])(ads?|advert\w*|sponsor\w*|cookie\w*|consent|gdpr|popup|modal|newsletter|"
                       r"breadcrumbs?|sidebar|menu|navbar|skip-link|share|social)($|[\s_-])", re.I)
JUNK_ROLES = {"navigation", "banner", "contentinfo", "complementary", "search", "dialog", "alert"}
CHALLENGE = re.compile(r"(g-recaptcha|h-captcha|cf-challenge|cf-turnstile|verify you are (a )?human|"
                       r"checking your browser before accessing|attention required! \| cloudflare)", re.I)


@dataclass
class Extracted:
    title: str = ""
    description: str = ""
    canonical: str | None = None
    lang: str | None = None
    headings: list[str] = field(default_factory=list)
    text: str = ""
    links: list[str] = field(default_factory=list)          # normalized, absolute, ALL anchors (nav/footer included)
    next_links: list[str] = field(default_factory=list)     # rel=next / pagination
    tables: int = 0
    lists: int = 0
    spa_shell: bool = False                                 # looks like an un-hydrated JS shell
    has_script_src: bool = False
    challenge: bool = False
    content_hash: str = ""


def _text_of(el: Tag) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def _render_blocks(root: Tag) -> tuple[str, int, int]:
    """Walk the cleaned DOM emitting markdown-ish lines; keeps table/list structure."""
    out: list[str] = []
    tables = lists = 0
    seen_ids: set[int] = set()

    def walk(el: Tag):
        nonlocal tables, lists
        for ch in el.children:
            if not isinstance(ch, Tag) or id(ch) in seen_ids:
                continue
            n = ch.name
            if n in ("h1", "h2", "h3", "h4", "h5", "h6"):
                t = _text_of(ch)
                if t:
                    out.append("\n" + "#" * int(n[1]) + " " + t)
            elif n == "table":
                tables += 1
                rows = []
                for tr in ch.find_all("tr"):
                    cells = [_text_of(c) for c in tr.find_all(["th", "td"])]
                    if any(cells):
                        rows.append(" | ".join(cells))
                if rows:
                    out.append("\n" + "\n".join(rows))
                seen_ids.update(id(d) for d in ch.descendants if isinstance(d, Tag))
            elif n in ("ul", "ol"):
                lists += 1
                for i, li in enumerate(ch.find_all("li", recursive=False), 1):
                    t = _text_of(li)
                    if t:
                        out.append(("- " if n == "ul" else f"{i}. ") + t)
                seen_ids.update(id(d) for d in ch.descendants if isinstance(d, Tag))
            elif n == "dl":
                for dt in ch.find_all(["dt", "dd"]):
                    out.append(_text_of(dt))
                seen_ids.update(id(d) for d in ch.descendants if isinstance(d, Tag))
            elif n in ("p", "pre", "blockquote", "figcaption", "address", "summary"):
                t = _text_of(ch)
                if t:
                    out.append(t)
                seen_ids.update(id(d) for d in ch.descendants if isinstance(d, Tag))
            else:
                # container (div/section/main/article/span...) - recurse; leaf text blocks handled below
                if ch.find(["h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "table", "dl", "li", "pre", "blockquote"]):
                    walk(ch)
                else:
                    t = _text_of(ch)
                    if t:
                        out.append(t)
                    seen_ids.update(id(d) for d in ch.descendants if isinstance(d, Tag))

    walk(root)
    # direct text nodes of root (rare)
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, tables, lists


def extract(html: str, base_url: str) -> Extracted:
    soup = BeautifulSoup(html, "lxml")
    ex = Extracted()
    ex.challenge = bool(CHALLENGE.search(html[:200_000]))
    ex.lang = (soup.html.get("lang") if soup.html else None) or None
    ex.title = _text_of(soup.title) if soup.title else ""
    md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)}) or \
        soup.find("meta", attrs={"property": "og:description"})
    ex.description = (md.get("content") or "").strip() if md else ""
    can = soup.find("link", rel=lambda v: v and "canonical" in (v if isinstance(v, list) else [v]))
    if can and can.get("href"):
        ex.canonical = normalize(can["href"], base_url)

    # ---- links from the FULL dom (nav/footer included) for discovery ----
    seen = set()
    for a in soup.find_all("a", href=True):
        n = normalize(a["href"], base_url)
        if n and n not in seen:
            seen.add(n); ex.links.append(n)
    for l in soup.find_all(["a", "link"], rel=True, href=True):
        rel = l["rel"] if isinstance(l["rel"], list) else [l["rel"]]
        if "next" in rel or "prev" in rel:
            n = normalize(l["href"], base_url)
            if n:
                ex.next_links.append(n)
                if n not in seen: seen.add(n); ex.links.append(n)
    ex.has_script_src = bool(soup.find("script", src=True))

    # ---- SPA shell detection: empty mount container + scripts ----
    body = soup.body
    if body:
        for el in body.find_all(attrs={"id": re.compile(r"^(root|app|__next|__nuxt|app-root|svelte)$", re.I)}):
            if len(_text_of(el)) < 20 and ex.has_script_src:
                ex.spa_shell = True
        if body.find(re.compile("^app-root$")) is not None and ex.has_script_src and len(_text_of(body)) < 40:
            ex.spa_shell = True   # Angular

    # ---- clean ----
    for t in soup.find_all(JUNK_TAGS):
        t.decompose()
    for el in list(soup.find_all(True)):
        if el.decomposed if hasattr(el, "decomposed") else False:
            continue
        attrs = el.attrs or {}
        cls = " ".join(attrs.get("class", [])) if isinstance(attrs.get("class"), list) else str(attrs.get("class") or "")
        ident = f"{cls} {attrs.get('id', '')}"
        if attrs.get("role") in JUNK_ROLES or attrs.get("aria-hidden") == "true" or "hidden" in attrs \
                or JUNK_ATTR.search(ident):
            if el.name not in ("html", "body", "main", "article"):
                el.decompose()
    for c in soup.find_all(string=lambda s: s.__class__.__name__ == "Comment"):
        c.extract()

    root = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"}) or soup.body or soup
    text, ex.tables, ex.lists = _render_blocks(root)
    if len(text) < 100 and root is not soup.body and soup.body:      # <main> was a stub; use whole body
        t2, tb, ls = _render_blocks(soup.body)
        if len(t2) > len(text):
            text, ex.tables, ex.lists = t2, tb, ls
    ex.text = text
    ex.headings = [m.group(2) for m in re.finditer(r"^(#{1,6}) (.+)$", text, re.M)]
    ex.content_hash = hashlib.sha1(re.sub(r"\W+", " ", text).lower().strip().encode()).hexdigest()
    return ex
