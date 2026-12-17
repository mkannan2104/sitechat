"""Hybrid crawl engine: sitemap + recursive link discovery, HTTP first, Playwright when needed."""
from __future__ import annotations
import asyncio, gzip, hashlib, json, logging, re, time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from ..config import settings
from .extract import Extracted, extract
from .render import Renderer
from .robots import Robots
from .urls import is_crawlable, is_pagination, normalize, same_site

log = logging.getLogger("chatbot_ai.crawler")
RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}
INSUFFICIENT_CHARS = 80


@dataclass
class CrawlConfig:
    max_pages: int = settings.crawl_max_pages
    max_depth: int = settings.crawl_max_depth
    concurrency: int = settings.crawl_concurrency
    delay: float = settings.crawl_delay
    timeout: float = settings.crawl_timeout
    retries: int = settings.crawl_retries
    min_text_chars: int = settings.min_text_chars
    use_browser: bool = True                  # allow Level-2 rendering
    force_browser: bool = False               # render every page (debug / hostile SPAs)
    interact: bool = True
    allow_subdomains: bool = False
    extra_domains: list[str] = field(default_factory=list)
    user_agent: str = settings.crawl_user_agent
    respect_robots: bool = True


@dataclass
class PageRecord:
    url: str
    final_url: str = ""
    status: int | None = None
    method: str = ""                  # http | browser | ""
    rendering: str = ""               # static_or_ssr | client_rendered
    title: str = ""
    text_length: int = 0
    internal_links: int = 0
    depth: int = 0
    success: bool = False
    outcome: str = ""                 # ok | insufficient_content | duplicate | failed | blocked
    error: str = ""
    duplicate_of: str | None = None
    crawled_at: str = ""
    discovered_via: str = ""
    page_id: str = ""


def page_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:16]


class Crawler:
    def __init__(self, base_url: str, tenant: str, cfg: CrawlConfig | None = None,
                 on_progress: Callable[[dict], None] | None = None):
        self.cfg = cfg or CrawlConfig()
        base = normalize(base_url)
        if not base:
            raise ValueError(f"invalid url: {base_url}")
        self.base = base
        self.tenant = tenant
        self.out = settings.tenant_dir(tenant) / "raw"
        self.on_progress = on_progress
        self.robots = Robots(self.cfg.user_agent)
        self.renderer = Renderer(self.cfg.user_agent, max_pages=2, timeout=self.cfg.timeout + 5)
        self.queue: asyncio.Queue = asyncio.Queue()
        self.discovered: dict[str, str] = {}        # url -> how discovered
        self.records: dict[str, PageRecord] = {}
        self.skipped: list[dict] = []
        self.external: set[str] = set()
        self.hashes: dict[str, str] = {}            # content hash -> first url
        self.fetched = 0
        self.sitemap_urls: set[str] = set()
        self._rate_lock = asyncio.Lock()
        self._next_slot = 0.0
        self.delay = self.cfg.delay

    # ---------------- scope / queueing ----------------
    def _in_scope(self, url: str) -> bool:
        if same_site(url, self.base, self.cfg.allow_subdomains):
            return True
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in self.cfg.extra_domains)

    def _skip(self, url: str, reason: str):
        self.skipped.append({"url": url, "reason": reason})

    def _enqueue(self, url: str, depth: int, via: str, same_depth_ok: bool = False) -> None:
        if url in self.discovered or url in self.external:
            return
        if not self._in_scope(url):
            self.external.add(url); self._skip(url, "external_domain"); return   # reported, but not a "discovered page"
        if not is_crawlable(url):
            self.discovered[url] = via; self._skip(url, "non_page_extension"); return
        if self.cfg.respect_robots and not self.robots.allowed(url):
            self.discovered[url] = via; self._skip(url, "robots_disallowed"); return
        self.discovered[url] = via
        if depth > self.cfg.max_depth:
            self._skip(url, "max_depth_exceeded"); return
        self.queue.put_nowait((url, depth, via))

    # ---------------- http ----------------
    async def _throttle(self):
        async with self._rate_lock:
            now = time.monotonic()
            wait = self._next_slot - now
            self._next_slot = max(now, self._next_slot) + self.delay
        if wait > 0:
            await asyncio.sleep(wait)

    async def _get(self, client: httpx.AsyncClient, url: str) -> httpx.Response:
        last: Exception | None = None
        for attempt in range(self.cfg.retries + 1):
            await self._throttle()
            try:
                r = await client.get(url)
                if r.status_code in RETRY_STATUS and attempt < self.cfg.retries:
                    ra = r.headers.get("retry-after")
                    await asyncio.sleep(min(float(ra), 10) if ra and ra.isdigit() else 0.5 * 2 ** attempt)
                    continue
                return r
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last = e
                await asyncio.sleep(0.5 * 2 ** attempt)
        raise last or RuntimeError("request failed")

    # ---------------- sitemaps ----------------
    async def _sitemaps(self, client: httpx.AsyncClient) -> None:
        p = urlparse(self.base)
        todo = list(dict.fromkeys(self.robots.sitemaps + [f"{p.scheme}://{p.netloc}/sitemap.xml"]))
        seen: set[str] = set()
        while todo and len(seen) < 25:
            sm = todo.pop(0)
            if sm in seen:
                continue
            seen.add(sm)
            try:
                r = await self._get(client, sm)
                if r.status_code != 200:
                    continue
                raw = r.content
                if sm.endswith(".gz") or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                soup = BeautifulSoup(raw, "xml")
                if soup.find("sitemapindex"):
                    todo += [l.text.strip() for l in soup.find_all("loc")]
                else:
                    for l in soup.find_all("loc"):
                        u = normalize(l.text.strip())
                        if u:
                            self.sitemap_urls.add(u)
            except Exception as e:
                log.info("sitemap %s unreadable: %s", sm, e)

    # ---------------- one page ----------------
    def _needs_browser(self, ex: Extracted, status: int) -> bool:
        if not self.cfg.use_browser:
            return False
        if self.cfg.force_browser:
            return True
        if ex.spa_shell:
            return True
        # script-driven page whose HTTP body looks thin -> validate with a real render
        if ex.has_script_src and len(ex.text) < self.cfg.min_text_chars:
            return True
        if len(ex.text) < INSUFFICIENT_CHARS and not ex.links:
            return True
        return False

    async def _process(self, client: httpx.AsyncClient, url: str, depth: int, via: str) -> None:
        rec = PageRecord(url=url, depth=depth, discovered_via=via, page_id=page_id(url),
                         crawled_at=datetime.now(timezone.utc).isoformat())
        self.records[url] = rec
        html = ""
        ex: Extracted | None = None
        extra_links: list[str] = []
        try:
            r = await self._get(client, url)
            rec.status = r.status_code
            rec.final_url = normalize(str(r.url)) or str(r.url)
            ctype = r.headers.get("content-type", "").lower()
            if not self._in_scope(rec.final_url):
                rec.outcome, rec.error = "blocked", "redirected to external domain"
                self._skip(url, "redirected_offsite"); return
            if r.status_code >= 400:
                rec.outcome, rec.error = "failed", f"HTTP {r.status_code}"; return
            if ctype and "html" not in ctype and "xml" not in ctype:
                rec.outcome, rec.error = "blocked", f"non-html content-type {ctype}"
                self._skip(url, "non_html"); return
            html = r.text
            ex = extract(html, rec.final_url)
            rec.method, rec.rendering = "http", "static_or_ssr"

            if ex.challenge:      # we never try to defeat these
                rec.outcome, rec.error = "blocked", "bot challenge / captcha detected (not bypassed)"; return

            if self._needs_browser(ex, r.status_code):
                try:
                    rd = await self.renderer.render(rec.final_url, interact=self.cfg.interact)
                    bex = extract(rd.html, rd.final_url)
                    extra_links = rd.extra_links
                    # Level 3 validation: only trust the browser if it really added content/links
                    gained_text = len(bex.text) > max(len(ex.text) * 1.2, len(ex.text) + 40)
                    gained_links = len(set(bex.links) - set(ex.links)) > 0
                    if gained_text or (gained_links and ex.spa_shell):
                        ex, html = bex, rd.html
                        rec.method, rec.rendering = "browser", "client_rendered"
                        if rd.final_url and normalize(rd.final_url):
                            rec.final_url = normalize(rd.final_url)
                    # else: server-rendered content was already complete -> keep HTTP result
                except Exception as e:
                    log.warning("browser render failed for %s: %s", url, e)
                    rec.error = f"browser_render_failed: {e}"[:200]

            rec.title, rec.text_length = ex.title, len(ex.text)

            # ---- duplicates (canonical + content hash) ----
            canon = ex.canonical
            if canon and canon != rec.final_url and canon != url and self._in_scope(canon):
                self._enqueue(canon, depth, "canonical")
                if canon in self.records and self.records[canon].success:
                    rec.outcome, rec.duplicate_of = "duplicate", canon
            owner = self.hashes.get(ex.content_hash)
            if not rec.outcome and ex.text and owner and owner != url:
                rec.outcome, rec.duplicate_of = "duplicate", owner
            elif ex.text and ex.content_hash not in self.hashes:
                self.hashes[ex.content_hash] = url

            # ---- link discovery (always, even from duplicates) ----
            all_links = list(dict.fromkeys(ex.links + extra_links))
            rec.internal_links = sum(1 for l in all_links if self._in_scope(l))
            nxt = set(ex.next_links)
            for l in all_links:
                pag = l in nxt or is_pagination(l)
                self._enqueue(l, depth if pag else depth + 1, f"link:{url}")

            if rec.outcome == "duplicate":
                rec.success = False
                return
            if len(ex.text) < INSUFFICIENT_CHARS:
                rec.outcome, rec.success = "insufficient_content", False
                rec.error = rec.error or f"only {len(ex.text)} chars extracted"
            else:
                rec.outcome, rec.success = "ok", True
            self._save(rec, ex, html)
        except Exception as e:
            rec.outcome, rec.error, rec.success = "failed", f"{type(e).__name__}: {e}"[:300], False
            log.warning("failed %s: %s", url, rec.error)
        finally:
            if self.on_progress:
                self.on_progress(self.progress())

    def _save(self, rec: PageRecord, ex: Extracted, html: str) -> None:
        (self.out / "pages").mkdir(parents=True, exist_ok=True)
        doc = {"page_id": rec.page_id, "url": rec.final_url or rec.url, "requested_url": rec.url,
               "title": ex.title, "description": ex.description, "lang": ex.lang, "canonical": ex.canonical,
               "headings": ex.headings, "text": ex.text, "crawl": asdict(rec)}
        (self.out / "pages" / f"{rec.page_id}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
        (self.out / "pages" / f"{rec.page_id}.html.gz").write_bytes(gzip.compress(html.encode("utf-8", "replace")))

    # ---------------- driver ----------------
    def progress(self) -> dict:
        ok = sum(1 for r in self.records.values() if r.success)
        return {"discovered": len(self.discovered), "crawled": len(self.records), "ok": ok,
                "queued": self.queue.qsize(), "skipped": len(self.skipped)}

    async def run(self) -> dict:
        (self.out / "pages").mkdir(parents=True, exist_ok=True)
        for old in (self.out / "pages").glob("*"):     # a re-crawl replaces the previous snapshot of this tenant
            old.unlink()
        started = time.time()
        headers = {"User-Agent": self.cfg.user_agent, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.5"}
        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=self.cfg.timeout,
                                     limits=httpx.Limits(max_connections=self.cfg.concurrency * 2)) as client:
            if self.cfg.respect_robots:
                await self.robots.load(client, self.base)
                cd = self.robots.crawl_delay()
                if cd:
                    self.delay = max(self.delay, cd)
                    log.info("honouring robots crawl-delay %.2fs", cd)
            self._enqueue(self.base, 0, "seed")
            await self._sitemaps(client)
            for u in sorted(self.sitemap_urls):
                self._enqueue(u, 0, "sitemap")

            async def worker():
                while True:
                    url, depth, via = await self.queue.get()
                    try:
                        if self.fetched >= self.cfg.max_pages:
                            self._skip(url, "max_pages_reached")
                            continue
                        self.fetched += 1
                        await self._process(client, url, depth, via)
                    finally:
                        self.queue.task_done()

            workers = [asyncio.create_task(worker()) for _ in range(self.cfg.concurrency)]
            await self.queue.join()
            for w in workers:
                w.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        await self.renderer.close()
        report = self.report(time.time() - started)
        (self.out / "crawl_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
        with (self.out / "crawl_pages.jsonl").open("w") as f:
            for r in self.records.values():
                f.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
        return report

    def report(self, seconds: float) -> dict:
        recs = list(self.records.values())
        reasons: dict[str, int] = {}
        for s in self.skipped:
            reasons[s["reason"]] = reasons.get(s["reason"], 0) + 1
        ok = [r for r in recs if r.success]
        return {
            "base_url": self.base, "tenant": self.tenant, "seconds": round(seconds, 1),
            "total_discovered_urls": len(self.discovered),
            "total_crawled_attempts": len(recs),
            "successful_pages": len(ok),
            "dynamically_rendered_pages": sum(1 for r in ok if r.method == "browser"),
            "static_or_server_rendered_pages": sum(1 for r in ok if r.method == "http"),
            "failed_pages": [{"url": r.url, "error": r.error, "status": r.status} for r in recs if r.outcome == "failed"],
            "blocked_pages": [{"url": r.url, "error": r.error} for r in recs if r.outcome == "blocked"],
            "duplicate_pages": [{"url": r.url, "duplicate_of": r.duplicate_of} for r in recs if r.outcome == "duplicate"],
            "insufficient_content_pages": [{"url": r.url, "chars": r.text_length} for r in recs if r.outcome == "insufficient_content"],
            "skipped_count": len(self.skipped), "skipped_reasons": reasons,
            "skipped": self.skipped[:200],
            "found_in_sitemap": len(self.sitemap_urls),
            "found_only_via_links": sorted(r.url for r in ok if r.url not in self.sitemap_urls),
            "crawl_delay_used": self.delay,
            "pages": [asdict(r) for r in recs],
        }


async def crawl(base_url: str, tenant: str, cfg: CrawlConfig | None = None, on_progress=None) -> dict:
    return await Crawler(base_url, tenant, cfg, on_progress).run()
