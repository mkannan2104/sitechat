"""One crawl execution = 9 tracked stages. Initial builds and re-crawls share the same pipeline; re-crawls are incremental:
only new/changed pages are LLM-processed and re-embedded, removed pages are deleted from the index, and a crawl that finds
nothing never wipes existing knowledge."""
from __future__ import annotations
import asyncio, hashlib, json, logging, re, socket, time
from urllib.parse import urlparse
import httpx
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from ..chatbots import config as cb
from ..chatbots.config import ChatbotConfig
from ..config import settings
from ..crawler.engine import CrawlConfig, Crawler
from ..embedding.embedder import embedder
from ..inference.client import LLMClient
from ..processing.chunker import chunk_page
from ..processing.processor import process_page
from ..vectorstore.store import VectorStore
from .db import SessionLocal, utcnow
from .models import Chatbot, CrawlExecution, Page
from .schedule import next_run

log = logging.getLogger("chatbot_ai.sync")
# Step titles shown to customers: plain words, no internals.
STAGES = [("validate", "Website checked"), ("crawl_start", "Started reading your website"), ("discover", "Pages found"),
          ("extract", "Content gathered"), ("index", "Content learned"), ("generate", "Chatbot set up"),
          ("endpoint", "Chat ready"), ("widget", "Website code ready"), ("complete", "Ready")]
GENERIC_FAILURE = ("Something went wrong on our side while working on your chatbot. Please try again in a few minutes; "
                   "your chatbot keeps answering with what it already knows.")


class UserFacingError(Exception):
    """A failure whose message is written for the customer (shown in the dashboard and in emails)."""


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _took(seconds: float) -> str:
    s = max(1, round(seconds))
    return f"Finished in {_plural(s, 'second')}" if s < 90 else f"Finished in about {_plural(round(s / 60), 'minute')}"


class Cancelled(Exception):
    pass


def blank_stages() -> list[dict]:
    return [{"id": i, "title": t, "status": "pending", "detail": "", "started_at": None, "completed_at": None} for i, t in STAGES]


def text_hash(text: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", " ", text).lower().strip().encode()).hexdigest()


def widget_snippet(chatbot_id: str) -> str:
    return f'<script src="{settings.app_url.rstrip("/")}/widget.js" data-chatbot-id="{chatbot_id}" async></script>'


def widget_endpoint(chatbot_id: str) -> str:
    return f"{settings.app_url.rstrip('/')}/api/widget/{chatbot_id}/chat"


def sync_chatbot_config(bot: Chatbot) -> ChatbotConfig:
    """The RAG engine reads its per-chatbot JSON config; keep it in step with the DB row."""
    st = bot.settings or {}
    cfg = ChatbotConfig(tenant_id=bot.id, chatbot_id="default", company_name=st.get("company_name") or bot.name,
                        industry=st.get("industry", "general"), personality=st.get("personality", "professional"),
                        language=st.get("language", "English"), system_instructions=st.get("instructions", ""),
                        welcome_message=st.get("welcome_message") or "Hi! How can I help you today?",
                        fallback_message=st.get("fallback_message") or "I'm sorry, I don't have that information. Please contact us directly.",
                        max_response_tokens=int(st.get("max_response_tokens", 300)), knowledge_only=bool(st.get("knowledge_only", True)))
    cb.save(cfg, overwrite=True)
    return cfg


class Tracker:
    def __init__(self, db, ex: CrawlExecution):
        self.db, self.ex, self._last = db, ex, 0.0
        if not ex.stages:
            ex.stages = blank_stages()

    def _save(self, force=True):
        now = time.monotonic()
        if not force and now - self._last < 0.7:
            return
        self._last = now
        self.ex.stages = [dict(s) for s in self.ex.stages]
        flag_modified(self.ex, "stages")              # in-place dict edits are invisible to change tracking otherwise
        self.db.commit()
        self.db.refresh(self.ex, ["status"])
        if self.ex.status == "cancelled":
            raise Cancelled()

    def _st(self, sid):
        return next(s for s in self.ex.stages if s["id"] == sid)

    def start(self, sid, detail=""):
        s = self._st(sid); s.update(status="running", detail=detail, started_at=utcnow().isoformat() + "Z")
        self.ex.current_stage = sid; self._save()

    def update(self, detail):
        s = self._st(self.ex.current_stage); s["detail"] = detail; self._save(force=False)

    def done(self, detail=""):
        s = self._st(self.ex.current_stage); s.update(status="done", detail=detail or s["detail"], completed_at=utcnow().isoformat() + "Z")
        self._save()

    def fail(self, msg):
        if self.ex.current_stage:
            s = self._st(self.ex.current_stage); s.update(status="error", detail=msg, completed_at=utcnow().isoformat() + "Z")


async def _validate_url(url: str) -> str:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise UserFacingError("Enter the full website address, starting with http:// or https://")
    try:
        await asyncio.to_thread(socket.getaddrinfo, p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror:
        raise UserFacingError(f"We couldn't find the website {p.hostname}. Please check the address for typos.")
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15, headers={"User-Agent": settings.crawl_user_agent}) as c:
            r = await c.get(url)
    except httpx.HTTPError as e:
        raise UserFacingError("We couldn't reach your website. Please check that it's online and try again.") from e
    if r.status_code >= 500:
        raise UserFacingError("Your website is having problems right now and didn't respond properly. Please try again later.")
    return "Your website is online"


async def run_execution(ex_id: str, llm: LLMClient | None = None, store: VectorStore | None = None) -> None:
    db = SessionLocal()
    llm, store = llm or LLMClient(), store or VectorStore()
    ex = db.get(CrawlExecution, ex_id)
    bot = db.get(Chatbot, ex.chatbot_id)
    t = Tracker(db, ex)
    first_build = bot.build_status != "ready"
    period_start = bot.last_crawled_at             # the update covers changes since the previous successful one
    try:
        # 1 ---------------------------------------------------------------- URL validated
        t.start("validate", "Checking your website…")
        t.done(await _validate_url(bot.website_url))

        # 2/3 -------------------------------------------------------------- crawl
        t.start("crawl_start", "Looking for your pages…")
        state = {"started": False}

        def on_progress(p):
            if not state["started"]:
                state["started"] = True
                t.done("Reading your pages")
                t.start("discover", "")
            ex.pages_discovered, ex.pages_crawled = p["discovered"], p["crawled"]
            t.update(f"{_plural(p['discovered'], 'page')} found · {p['crawled']} read so far")

        crawler = Crawler(bot.website_url, bot.id, CrawlConfig(max_pages=bot.max_pages, max_depth=settings.crawl_max_depth),
                          on_progress=on_progress)
        rep = await crawler.run()
        if not state["started"]:
            t.done("Reading your pages"); t.start("discover")
        ex.pages_discovered, ex.pages_crawled = rep["total_discovered_urls"], rep["total_crawled_attempts"]
        ex.report = {k: rep[k] for k in ("failed_pages", "blocked_pages", "duplicate_pages", "insufficient_content_pages",
                                         "skipped_reasons", "found_only_via_links", "dynamically_rendered_pages",
                                         "static_or_server_rendered_pages", "seconds")}
        raw = {}
        for f in (settings.tenant_dir(bot.id) / "raw" / "pages").glob("*.json"):
            d = json.loads(f.read_text())
            if len(d.get("text", "")) >= 20:
                raw[d["page_id"]] = d
        if not raw:
            log.warning("no readable content for %s: %s", bot.website_url, (rep["failed_pages"] or rep["blocked_pages"])[:3])
            raise UserFacingError("We couldn't find any readable text on your website. This happens when pages are mostly "
                                  "images, need a login, or the website doesn't allow automatic visits.")
        t.done(f"{_plural(len(raw), 'page')} with useful content")

        # 4 ---------------------------------------------------------------- extraction + change detection
        t.start("extract", "Checking what's new or changed…")
        known = {p.page_id: p for p in db.scalars(select(Page).where(Page.chatbot_id == bot.id))}
        failed_urls = {f["url"] for f in rep["failed_pages"]}
        gone_urls = {f["url"] for f in rep["failed_pages"] if re.search(r"HTTP (404|410)", f.get("error", ""))}
        truncated = rep["skipped_reasons"].get("max_pages_reached", 0) > 0
        new, updated, unchanged, removed = [], [], [], []
        for pid, d in raw.items():
            h = text_hash(d["text"])
            old = known.get(pid)
            if old is None or old.status == "removed":
                new.append(pid)
            elif old.content_hash != h:
                updated.append(pid)
            else:
                unchanged.append(pid)
        for pid, old in known.items():
            if pid in raw or old.status == "removed":
                continue
            if old.url in gone_urls:
                removed.append(pid)                                  # 404/410: really gone
            elif old.url in failed_urls:
                old.failures += 1; old.status = "unavailable"        # transient: keep content, retry next time
                if old.failures >= 3:
                    removed.append(pid)
            elif not truncated:
                removed.append(pid)                                  # no longer linked anywhere on the site
        changed = new + updated
        for i, pid in enumerate(changed, 1):
            t.update(f"Reading page {i} of {len(changed)}…")
            d = raw[pid]
            res = await process_page({"page_id": pid, "url": d["url"], "title": d.get("title", ""), "text": d["text"],
                                      "description": d.get("description", ""), "headings": d.get("headings", [])}, llm)
            pdir = settings.tenant_dir(bot.id) / "processed"; pdir.mkdir(parents=True, exist_ok=True)
            (pdir / f"{pid}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
            raw[pid]["_summary"], raw[pid]["_category"] = res["summary"], res["category"]
        ex.pages_new, ex.pages_updated, ex.pages_unchanged, ex.pages_removed = len(new), len(updated), len(unchanged), len(removed)
        ex.pages_failed = len(rep["failed_pages"])
        t.done(f"{_plural(len(new), 'new page')} · {len(updated)} updated · {len(unchanged)} unchanged · {len(removed)} removed")

        # 5 ---------------------------------------------------------------- index (only what changed)
        t.start("index", "Learning your content…")
        await asyncio.to_thread(store.delete_pages, bot.id, "default", updated + removed)
        items = []
        chunk_counts: dict[str, int] = {}
        for pid in changed:
            d = raw[pid]
            cs = chunk_page(d.get("title") or d["url"], d["text"])
            chunk_counts[pid] = len(cs)
            items += [{"page_id": pid, "chunk_idx": c.idx, "text": c.text, "url": d["url"], "title": d.get("title", ""),
                       "heading": c.heading, "kind": "content", "category": d.get("_category", "")} for c in cs]
        if items:
            vecs = await asyncio.to_thread(embedder.embed_documents, [i["text"] for i in items])
            await asyncio.to_thread(store.upsert, bot.id, "default", items, vecs)
        now = utcnow()
        for pid in raw:
            d = raw[pid]
            row = known.get(pid)
            if row is None:
                row = Page(chatbot_id=bot.id, page_id=pid, url=d["url"]); db.add(row)
            row.url, row.title, row.status, row.failures = d["url"], (d.get("title") or "")[:500], "active", 0
            row.render_method, row.words, row.last_crawled_at = d["crawl"].get("method", ""), len(d["text"].split()), now
            if pid in changed:
                row.content_hash, row.last_changed_at, row.chunks = text_hash(d["text"]), now, chunk_counts.get(pid, 0)
                row.summary, row.category = d.get("_summary", "")[:2000], d.get("_category", "")
        for pid in removed:
            known[pid].status = "removed"
            (settings.tenant_dir(bot.id) / "processed" / f"{pid}.json").unlink(missing_ok=True)
        total_vectors = await asyncio.to_thread(store.count, bot.id, "default")
        if total_vectors == 0:
            raise UserFacingError("We couldn't learn anything useful from your website's pages. Please check that they contain text.")
        db.commit()
        bot.pages_indexed = db.query(Page).filter(Page.chatbot_id == bot.id, Page.status != "removed").count()
        bot.chunks_indexed = total_vectors
        t.done(f"Your chatbot now knows {_plural(bot.pages_indexed, 'page')}" if items
               else "Nothing changed since the last update")

        # 6 ---------------------------------------------------------------- chatbot generated + smoke test
        t.start("generate", "Setting up your chatbot…")
        cfg = await asyncio.to_thread(sync_chatbot_config, bot)
        probe = (bot.name or "") + " " + (next(iter(raw.values())).get("title") or "")
        hits = await asyncio.to_thread(store.search, bot.id, "default", await asyncio.to_thread(embedder.embed_query, probe), 1)
        if not hits:
            raise RuntimeError("Retrieval self-test failed: the knowledge base returned nothing")
        t.done(f"Ready to answer questions about {cfg.company_name}")

        # 7/8 -------------------------------------------------------------- endpoint + widget
        t.start("endpoint")
        t.done("Visitors can chat as soon as the code is on your website")
        t.start("widget")
        t.done("Find it under “Add to your website”")

        # 9 ---------------------------------------------------------------- done
        t.start("complete")
        bot.build_status = "ready"
        bot.last_crawled_at = utcnow()
        bot.next_crawl_at = None if bot.schedule_paused else next_run(bot.schedule_type, bot.schedule_cron, bot.last_crawled_at, bot.schedule_timezone)
        ex.status, ex.completed_at = "completed", utcnow()
        t.done(_took((ex.completed_at - ex.started_at).total_seconds()))
        db.commit()
        _notify(db, bot, ex, ok=True, first=first_build, period_start=period_start)
    except Cancelled:
        log.info("execution %s cancelled", ex_id)
        db.rollback()
    except Exception as e:
        log.exception("execution %s failed", ex_id)
        db.rollback()
        ex = db.get(CrawlExecution, ex_id); bot = db.get(Chatbot, ex.chatbot_id)
        t.db, t.ex = db, ex
        msg = str(e) if isinstance(e, UserFacingError) else GENERIC_FAILURE   # technical detail stays in the log
        t.fail(msg)
        ex.stages = [dict(s) for s in ex.stages]
        flag_modified(ex, "stages")
        ex.status, ex.error, ex.completed_at = "failed", msg[:2000], utcnow()
        if first_build:
            bot.build_status = "failed"
        elif bot.schedule_type != "off" and not bot.schedule_paused:
            bot.next_crawl_at = next_run(bot.schedule_type, bot.schedule_cron, utcnow(), bot.schedule_timezone)
        db.commit()
        _notify(db, bot, ex, ok=False, first=first_build, period_start=period_start)
    finally:
        db.close()


def _notify(db, bot: Chatbot, ex: CrawlExecution, ok: bool, first: bool, period_start=None) -> None:
    from .email import notify
    from .schedule import summary
    user = bot.owner
    base = {"chatbot_id": bot.id, "bot_name": bot.name, "website": bot.website_url}
    upcoming = None if (bot.schedule_paused or bot.schedule_type == "off") else bot.next_crawl_at
    if first:
        if ok:
            kind = "chatbot_completed"
            ctx = {**base, "pages": bot.pages_indexed, "finished_at": ex.completed_at,
                   "seconds": (ex.completed_at - ex.started_at).total_seconds() if ex.started_at and ex.completed_at else None,
                   "schedule_summary": "Paused" if bot.schedule_paused else summary(bot.schedule_type, bot.schedule_cron, bot.schedule_timezone),
                   "next_update": upcoming}
        else:
            kind = "chatbot_failed"
            ctx = {**base, "reason": ex.error or GENERIC_FAILURE, "failed_at": ex.completed_at}
    else:
        common = {**base, "trigger_label": "automatic" if ex.trigger == "scheduled" else "started by you",
                  "period_start": period_start, "period_end": ex.completed_at, "next_update": upcoming}
        if ok:
            kind = "update_completed"
            ctx = {**common, "new": ex.pages_new, "updated": ex.pages_updated, "unchanged": ex.pages_unchanged,
                   "removed": ex.pages_removed, "failed_pages": ex.pages_failed, "total_pages": bot.pages_indexed}
        else:
            kind = "update_failed"
            ctx = {**common, "reason": ex.error or GENERIC_FAILURE}
    notify(db, kind=kind, dedupe_key=f"{kind}:{ex.id}", user=user, ctx=ctx)
