"""One-click 'URL -> working chatbot' pipeline with five named stages. Every status/detail reported to the UI comes from
the real work being done (crawler callbacks, page counters, DB counts) - nothing is simulated."""
from __future__ import annotations
import asyncio, copy, json, logging, re
from urllib.parse import urlparse
from ..api.auth import create_key
from ..chatbots import config as cb
from ..chatbots.config import ChatbotConfig
from ..config import settings
from ..crawler.engine import CrawlConfig, Crawler
from ..processing.processor import process_tenant
from ..vectorstore.indexer import index_tenant
from ..vectorstore.store import VectorStore
from .script_template import build_script

log = logging.getLogger("chatbot_ai.site_builder")

STAGES = [("crawl", "Crawling"), ("index", "Indexing"), ("process", "Processing"),
          ("endpoint", "API Endpoint Creation"), ("script", "JavaScript Script Generation")]


def tenant_for_url(url: str) -> str:
    p = urlparse(url)
    return re.sub(r"[^a-z0-9]+", "-", f"{p.hostname or 'site'}-{p.port or ''}".lower()).strip("-")[:48] or "site"


class Tracker:
    """Holds stage state and pushes a snapshot to the job store on every change."""
    def __init__(self, progress):
        self.push = progress
        self.stages = [{"id": i, "title": t, "status": "pending", "detail": "", "current": None, "total": None} for i, t in STAGES]
        self.active: dict | None = None

    def start(self, sid: str, detail: str = ""):
        self.active = next(s for s in self.stages if s["id"] == sid)
        self.active.update(status="running", detail=detail)
        self._emit()

    def update(self, detail: str, current: int | None = None, total: int | None = None):
        if self.active:
            self.active.update(detail=detail, current=current, total=total)
            self._emit()

    def done(self, detail: str):
        self.active.update(status="done", detail=detail)
        self._emit()

    def fail(self, message: str):
        if self.active:
            self.active.update(status="error", detail=message)
            self._emit()

    def _emit(self):
        self.push({"stages": copy.deepcopy(self.stages)})


def company_from_pages(tenant: str, fallback: str) -> str:
    best = None
    for f in (settings.tenant_dir(tenant) / "raw" / "pages").glob("*.json"):
        d = json.loads(f.read_text())
        if d.get("title") and (best is None or d["crawl"]["depth"] < best["crawl"]["depth"]):
            best = d
    if not best:
        return fallback
    return re.split(r"\s[–—|:-]\s", best["title"])[0].strip()[:60] or fallback


async def build_site(url: str, tenant: str, progress, store: VectorStore, llm,
                     max_pages: int | None = None, max_depth: int | None = None) -> dict:
    t = Tracker(progress)
    t._emit()
    try:
        # 1. Crawling -------------------------------------------------------------------------------------------
        t.start("crawl", "Starting crawler…")
        crawler = Crawler(url, tenant, CrawlConfig(max_pages=max_pages or settings.site_max_pages,
                                                   max_depth=max_depth or settings.site_max_depth),
                          on_progress=lambda p: t.update(f"Discovered {p['discovered']} URLs · crawled {p['crawled']} pages",
                                                         p["crawled"], p["discovered"]))
        rep = await crawler.run()
        usable = rep["successful_pages"] + len(rep["insufficient_content_pages"])
        if usable == 0:
            reason = (rep["failed_pages"] or rep["blocked_pages"] or [{"error": "no readable content found"}])[0]["error"]
            raise RuntimeError(f"Could not read any content from this website ({reason})")
        t.done(f"{rep['successful_pages']} pages crawled · {rep['dynamically_rendered_pages']} JavaScript-rendered · "
               f"{len(rep['found_only_via_links'])} found outside the sitemap")

        # 2. Indexing -------------------------------------------------------------------------------------------
        t.start("index", f"Chunking and embedding {usable} pages…")
        idx = await asyncio.to_thread(index_tenant, tenant, "default", store, True)
        t.done(f"{idx['chunks']} knowledge chunks indexed from {idx['pages']} pages")

        # 3. Processing -----------------------------------------------------------------------------------------
        t.start("process", "Analysing page content…")
        st = await process_tenant(tenant, llm, progress=lambda i, n, u: t.update(f"Structuring page {i} of {n}", i, n))
        t.done(f"{st['pages']} pages summarised and categorised")

        # 4. API endpoint ---------------------------------------------------------------------------------------
        t.start("endpoint", "Creating chatbot and access key…")
        company = company_from_pages(tenant, tenant)
        try:
            cfg = cb.load(tenant, "default")                       # never overwrite an existing, possibly customised bot
        except KeyError:
            cfg = cb.save(ChatbotConfig(tenant_id=tenant, company_name=company))
        vectors = await asyncio.to_thread(store.count, tenant, "default")
        if vectors == 0:
            raise RuntimeError("Indexing finished but no vectors were stored")
        key = create_key(f"site-{tenant}", [tenant])               # scoped: can reach this tenant only
        endpoint = f"{settings.api_public_url}/bot/{tenant}"
        t.done(endpoint)

        # 5. Script ---------------------------------------------------------------------------------------------
        t.start("script", "Generating integration script…")
        script = build_script(cfg.company_name, settings.api_public_url, tenant, key)
        t.done(f"{len(script.splitlines())} lines, ready to paste")
    except Exception as e:
        log.exception("site build failed for %s", url)
        t.fail(str(e) or type(e).__name__)
        raise
    return {"tenant_id": tenant, "chatbot_id": "default", "company": cfg.company_name, "endpoint": endpoint,
            "api_key": key, "script": script, "pages": rep["successful_pages"], "chunks": idx["chunks"]}
