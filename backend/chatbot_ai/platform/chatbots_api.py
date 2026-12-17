"""Chatbot management API (owner-scoped): CRUD + lifecycle, crawl executions, pages, schedule, integration,
conversations, analytics and the dashboard."""
from __future__ import annotations
import re
from datetime import timedelta
from typing import Literal, Optional
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session
from ..chatbots.config import PERSONALITIES, Industry
from ..config import settings
from . import analytics
from .db import get_db, utcnow
from .email import notify
from .models import Chatbot, ConversionEvent, Conversation, CrawlExecution, Message, Page, User
from .schedule import TYPES, cron_from_days, days_from_cron, next_run, summary, valid_timezone, validate_cron
from .security import current_user
from .sync import STAGES, sync_chatbot_config, widget_endpoint, widget_snippet
from .worker import enqueue

router = APIRouter(prefix="/api", tags=["chatbots"])
MAX_CHATBOTS = 100


def iso(d):
    return d.isoformat() + "Z" if d else None


# ---------------------------------------------------------------- defaults / validation
DEFAULT_SETTINGS = {"industry": "general", "personality": "professional", "language": "English", "instructions": "",
                    "welcome_message": "Hi! How can I help you today?",
                    "fallback_message": "I'm sorry, I don't have that information. Please contact us directly.",
                    "max_response_tokens": 300, "knowledge_only": True}
DEFAULT_WIDGET = {"title": "", "subtitle": "Typically replies instantly", "color": "#4b54b4", "position": "right",
                  "launcher_label": "Chat with us", "show_sources": True, "open_on_load": False}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DOMAIN = re.compile(r"^(\*\.)?([a-z0-9-]+\.)*[a-z0-9-]+(:\d+)?$")


def normalize_url(v: str) -> str:
    v = (v or "").strip()
    if not v:
        raise ValueError("Enter your website URL.")
    if not re.match(r"^https?://", v, re.I):
        v = "https://" + v
    p = urlparse(v)
    if p.scheme not in ("http", "https") or not p.hostname or " " in v:
        raise ValueError("Enter a valid website URL, for example https://example.com")
    if "." not in p.hostname and p.hostname != "localhost":
        raise ValueError("Enter a valid website URL, for example https://example.com")
    if p.username or p.password:
        raise ValueError("Enter the website address without a username or password in it.")
    return v.split("#")[0]


class SettingsIn(BaseModel):
    industry: Optional[Industry] = None
    personality: Optional[Literal[tuple(PERSONALITIES)]] = None  # type: ignore[valid-type]
    language: Optional[str] = Field(default=None, min_length=2, max_length=40)
    instructions: Optional[str] = Field(default=None, max_length=2000)
    welcome_message: Optional[str] = Field(default=None, min_length=1, max_length=500)
    fallback_message: Optional[str] = Field(default=None, min_length=1, max_length=500)
    max_response_tokens: Optional[int] = Field(default=None, ge=64, le=800)
    knowledge_only: Optional[bool] = None


class WidgetIn(BaseModel):
    title: Optional[str] = Field(default=None, max_length=60)
    subtitle: Optional[str] = Field(default=None, max_length=80)
    color: Optional[str] = None
    position: Optional[Literal["right", "left"]] = None
    launcher_label: Optional[str] = Field(default=None, max_length=40)
    show_sources: Optional[bool] = None
    open_on_load: Optional[bool] = None

    @field_validator("color")
    @classmethod
    def _c(cls, v):
        if v is not None and not HEX.match(v):
            raise ValueError("Choose a colour from the picker, or enter one like #4b54b4.")
        return v


class Rule(BaseModel):
    type: Literal["url_visit", "custom_event", "source_link_click"]
    name: str = Field(min_length=1, max_length=80)
    value: str = Field(default="", max_length=300)     # url_visit: path/substring; custom_event: event name


class CreateReq(BaseModel):
    website_url: str
    name: Optional[str] = Field(default=None, max_length=120)
    industry: Industry = Industry.general
    max_pages: int = Field(default=50, ge=1, le=500)
    schedule_type: str = "daily"

    @field_validator("website_url")
    @classmethod
    def _u(cls, v):
        return normalize_url(v)


class PatchReq(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    max_pages: Optional[int] = Field(default=None, ge=1, le=500)
    settings: Optional[SettingsIn] = None
    widget: Optional[WidgetIn] = None
    allowed_domains: Optional[list[str]] = Field(default=None, max_length=50)
    conversion_rules: Optional[list[Rule]] = Field(default=None, max_length=20)

    @field_validator("allowed_domains")
    @classmethod
    def _d(cls, v):
        if v is None:
            return v
        out = []
        for d in v:
            d = re.sub(r"^https?://", "", d.strip().lower()).split("/")[0]
            if not d:
                continue
            if not DOMAIN.match(d):
                raise ValueError(f"'{d}' doesn't look like a website address. Use something like example.com, or *.example.com to include its subdomains.")
            out.append(d)
        return sorted(set(out))


class ScheduleReq(BaseModel):
    type: str
    days: Optional[list[int]] = None          # custom: weekdays, 0 = Sunday
    time: Optional[str] = Field(default=None, max_length=5)        # custom: "HH:MM" in `timezone`
    timezone: Optional[str] = Field(default=None, max_length=64)   # IANA name from the browser, e.g. Asia/Kolkata
    cron: str = Field(default="", max_length=120)                  # legacy/advanced form of a custom schedule


# ---------------------------------------------------------------- serialisation
def _status_cond(status: str):
    live = Chatbot.archived_at.is_(None)
    return {"archived": Chatbot.archived_at.is_not(None),
            "processing": and_(live, Chatbot.build_status == "processing"),
            "failed": and_(live, Chatbot.build_status == "failed"),
            "active": and_(live, Chatbot.build_status == "ready", Chatbot.enabled.is_(True)),
            "inactive": and_(live, Chatbot.build_status == "ready", Chatbot.enabled.is_(False))}[status]


def _progress(ex: CrawlExecution | None) -> dict | None:
    if not ex:
        return None
    done = sum(1 for s in ex.stages or [] if s["status"] == "done")
    cur = next((s for s in ex.stages or [] if s["id"] == ex.current_stage), None)
    return {"id": ex.id, "trigger": ex.trigger, "status": ex.status, "stage": ex.current_stage,
            "stage_title": cur["title"] if cur else "", "stage_detail": cur["detail"] if cur else "",
            "done": done, "total": len(STAGES), "created_at": iso(ex.created_at), "error": ex.error}


def bot_out(bot: Chatbot, conversations: int = 0, latest: CrawlExecution | None = None) -> dict:
    return {"id": bot.id, "name": bot.name, "website_url": bot.website_url, "status": bot.status, "build_status": bot.build_status,
            "enabled": bot.enabled, "archived_at": iso(bot.archived_at), "pages_indexed": bot.pages_indexed,
            "chunks_indexed": bot.chunks_indexed, "conversations": conversations, "last_crawled_at": iso(bot.last_crawled_at),
            "next_crawl_at": iso(bot.next_crawl_at) if bot.schedule_type != "off" and not bot.schedule_paused and not bot.archived_at else None,
            "schedule": {"type": bot.schedule_type, "cron": bot.schedule_cron, "paused": bot.schedule_paused,
                         "timezone": bot.schedule_timezone, "summary": summary(bot.schedule_type, bot.schedule_cron, bot.schedule_timezone)},
            "max_pages": bot.max_pages, "created_at": iso(bot.created_at), "updated_at": iso(bot.updated_at),
            "settings": {**DEFAULT_SETTINGS, **(bot.settings or {})},
            "widget": {**DEFAULT_WIDGET, "title": bot.name, **{k: v for k, v in (bot.widget or {}).items() if v not in (None, "")}},
            "allowed_domains": bot.allowed_domains or [], "conversion_rules": bot.conversion_rules or [],
            "latest_execution": _progress(latest)}


def ex_out(ex: CrawlExecution, full=False) -> dict:
    d = {"id": ex.id, "trigger": ex.trigger, "status": ex.status, "current_stage": ex.current_stage,
         "created_at": iso(ex.created_at), "started_at": iso(ex.started_at), "completed_at": iso(ex.completed_at),
         "duration_seconds": round((ex.completed_at - ex.started_at).total_seconds()) if ex.completed_at and ex.started_at else None,
         "pages_discovered": ex.pages_discovered, "pages_crawled": ex.pages_crawled, "pages_new": ex.pages_new,
         "pages_updated": ex.pages_updated, "pages_unchanged": ex.pages_unchanged, "pages_removed": ex.pages_removed,
         "pages_failed": ex.pages_failed, "error": ex.error}
    if full:
        d["stages"] = ex.stages or []
        d["report"] = ex.report or {}
    return d


def _own(db: Session, user: User, bot_id: str) -> Chatbot:
    bot = db.get(Chatbot, bot_id)
    if not bot or bot.user_id != user.id or bot.deleted_at:
        raise HTTPException(404, "We couldn't find this chatbot.")
    return bot


def _latest(db: Session, ids: list[str]) -> dict[str, CrawlExecution]:
    if not ids:
        return {}
    sub = select(CrawlExecution.chatbot_id, func.max(CrawlExecution.created_at).label("m")).where(
        CrawlExecution.chatbot_id.in_(ids)).group_by(CrawlExecution.chatbot_id).subquery()
    rows = db.scalars(select(CrawlExecution).join(sub, and_(CrawlExecution.chatbot_id == sub.c.chatbot_id,
                                                            CrawlExecution.created_at == sub.c.m))).all()
    return {r.chatbot_id: r for r in rows}


def _conv_counts(db: Session, ids: list[str]) -> dict[str, int]:
    if not ids:
        return {}
    return dict(db.execute(select(Conversation.chatbot_id, func.count(Conversation.id)).where(
        Conversation.chatbot_id.in_(ids), Conversation.is_preview.is_(False)).group_by(Conversation.chatbot_id)).all())


# ---------------------------------------------------------------- chatbots
@router.get("/chatbots")
def list_chatbots(q: str = "", status: str = "all", sort: str = "created_at", order: Literal["asc", "desc"] = "desc",
                  page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv_n = (select(func.count(Conversation.id)).where(Conversation.chatbot_id == Chatbot.id, Conversation.is_preview.is_(False))
              .correlate(Chatbot).scalar_subquery())
    stmt = select(Chatbot, conv_n.label("cn")).where(Chatbot.user_id == user.id, Chatbot.deleted_at.is_(None))
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Chatbot.name.ilike(like), Chatbot.website_url.ilike(like)))
    if status != "all":
        if status not in ("active", "inactive", "processing", "failed", "archived"):
            raise HTTPException(422, "We couldn't apply this filter. Please refresh the page.")
        stmt = stmt.where(_status_cond(status))
    cols = {"name": func.lower(Chatbot.name), "created_at": Chatbot.created_at, "last_crawled_at": Chatbot.last_crawled_at,
            "pages_indexed": Chatbot.pages_indexed, "conversations": conv_n, "next_crawl_at": Chatbot.next_crawl_at}
    if sort not in cols:
        raise HTTPException(422, "We couldn't sort the list this way. Please refresh the page.")
    col = cols[sort]
    stmt = stmt.order_by(col.asc().nulls_last() if order == "asc" else col.desc().nulls_last(), Chatbot.id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    latest = _latest(db, [r[0].id for r in rows])
    base = select(func.count(Chatbot.id)).where(Chatbot.user_id == user.id, Chatbot.deleted_at.is_(None))
    counts = {s: db.scalar(base.where(_status_cond(s))) for s in ("active", "inactive", "processing", "failed", "archived")}
    counts["all"] = db.scalar(base)
    return {"items": [bot_out(b, cn or 0, latest.get(b.id)) for b, cn in rows], "total": total, "page": page,
            "page_size": page_size, "pages": max(1, -(-total // page_size)), "counts": counts}


@router.post("/chatbots", status_code=201)
def create_chatbot(req: CreateReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if req.schedule_type not in TYPES or req.schedule_type == "custom":
        raise HTTPException(422, "Choose how often to update: never, every 30 minutes, hourly, every 6 hours, every 12 hours, daily or weekly.")
    n = db.scalar(select(func.count(Chatbot.id)).where(Chatbot.user_id == user.id, Chatbot.deleted_at.is_(None)))
    if n >= MAX_CHATBOTS:
        raise HTTPException(409, f"You can have at most {MAX_CHATBOTS} chatbots. Delete one to create another.")
    host = urlparse(req.website_url).hostname or "Website"
    name = (req.name or "").strip() or re.sub(r"^www\.", "", host)
    bot = Chatbot(user_id=user.id, name=name, website_url=req.website_url, max_pages=req.max_pages,
                  schedule_type=req.schedule_type, settings={**DEFAULT_SETTINGS, "industry": req.industry.value},
                  widget={}, allowed_domains=[], conversion_rules=[])
    db.add(bot); db.commit()
    sync_chatbot_config(bot)
    ex = enqueue(db, bot, "initial")
    notify(db, kind="chatbot_created", dedupe_key=f"chatbot_created:{bot.id}", user=user,
           ctx={"chatbot_id": bot.id, "bot_name": bot.name, "website": bot.website_url, "created_at": bot.created_at})
    return bot_out(bot, 0, ex)


@router.get("/chatbots/{bot_id}")
def get_chatbot(bot_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    out = bot_out(bot, _conv_counts(db, [bot.id]).get(bot.id, 0), _latest(db, [bot.id]).get(bot.id))
    out["integration"] = {"snippet": widget_snippet(bot.id), "endpoint": widget_endpoint(bot.id),
                          "widget_url": f"{settings.app_url.rstrip('/')}/widget.js"}
    out["page_counts"] = dict(db.execute(select(Page.status, func.count(Page.id)).where(Page.chatbot_id == bot.id)
                                         .group_by(Page.status)).all())
    return out


@router.patch("/chatbots/{bot_id}")
def patch_chatbot(bot_id: str, req: PatchReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    if req.name is not None:
        bot.name = req.name.strip()
    if req.max_pages is not None:
        bot.max_pages = req.max_pages
    if req.settings is not None:
        upd = {k: (v.value if isinstance(v, Industry) else v) for k, v in req.settings.model_dump(exclude_none=True).items()}
        bot.settings = {**DEFAULT_SETTINGS, **(bot.settings or {}), **upd}
    if req.widget is not None:
        bot.widget = {**(bot.widget or {}), **req.widget.model_dump(exclude_none=True)}
    if req.allowed_domains is not None:
        bot.allowed_domains = req.allowed_domains
    if req.conversion_rules is not None:
        rules = [r.model_dump() for r in req.conversion_rules]
        for r in rules:
            if r["type"] in ("url_visit", "custom_event") and not r["value"].strip():
                raise HTTPException(422, f"Rule '{r['name']}' needs a value.")
        bot.conversion_rules = rules
    db.commit()
    sync_chatbot_config(bot)
    return get_chatbot(bot_id, user, db)


@router.post("/chatbots/{bot_id}/actions/{action}")
def lifecycle(bot_id: str, action: Literal["activate", "deactivate", "archive", "restore", "retry"],
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    if action == "activate":
        if bot.archived_at:
            raise HTTPException(409, "Restore the chatbot before activating it.")
        bot.enabled = True
    elif action == "deactivate":
        bot.enabled = False
    elif action == "archive":
        bot.archived_at = utcnow()
        db.execute(update(CrawlExecution).where(CrawlExecution.chatbot_id == bot.id, CrawlExecution.status == "queued")
                   .values(status="cancelled", completed_at=utcnow(), error="Chatbot archived"))
    elif action == "restore":
        bot.archived_at = None
        if bot.schedule_type != "off" and not bot.schedule_paused and bot.build_status == "ready":
            bot.next_crawl_at = next_run(bot.schedule_type, bot.schedule_cron, utcnow(), bot.schedule_timezone)
    elif action == "retry":
        if bot.build_status != "failed":
            raise HTTPException(409, "This chatbot is already set up. Use “Update now” to check your website for changes.")
        bot.build_status = "processing"
        db.commit()
        ex = enqueue(db, bot, "initial")
        if not ex:
            raise HTTPException(409, "This chatbot is already being updated.")
        notify(db, kind="chatbot_in_progress", dedupe_key=f"chatbot_in_progress:{ex.id}", user=user,
               ctx={"chatbot_id": bot.id, "bot_name": bot.name, "website": bot.website_url, "started_at": ex.created_at,
                    "reason": "retry"})
    db.commit()
    return get_chatbot(bot_id, user, db)


@router.delete("/chatbots/{bot_id}")
def delete_chatbot(bot_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    bot.deleted_at = utcnow()
    db.execute(update(CrawlExecution).where(CrawlExecution.chatbot_id == bot.id, CrawlExecution.status.in_(("queued", "running")))
               .values(status="cancelled", completed_at=utcnow(), error="Chatbot deleted"))
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- crawling
@router.post("/chatbots/{bot_id}/crawl", status_code=202)
def crawl_now(bot_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    if bot.archived_at:
        raise HTTPException(409, "Restore the chatbot before updating it.")
    if bot.build_status == "failed":
        raise HTTPException(409, "Setup didn't finish yet. Try setting the chatbot up again first.")
    ex = enqueue(db, bot, "manual" if bot.build_status == "ready" else "initial")
    if not ex:
        raise HTTPException(409, "An update for this chatbot is already in progress.")
    return ex_out(ex, full=True)


@router.get("/chatbots/{bot_id}/executions")
def executions(bot_id: str, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), status: str = "all",
               trigger: str = "all", user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    stmt = select(CrawlExecution).where(CrawlExecution.chatbot_id == bot.id)
    if status != "all":
        stmt = stmt.where(CrawlExecution.status == status)
    if trigger != "all":
        stmt = stmt.where(CrawlExecution.trigger == trigger)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(CrawlExecution.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [ex_out(e) for e in rows], "total": total, "page": page, "page_size": page_size,
            "pages": max(1, -(-total // page_size))}


@router.get("/chatbots/{bot_id}/executions/{ex_id}")
def execution(bot_id: str, ex_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    ex = db.get(CrawlExecution, ex_id)
    if not ex or ex.chatbot_id != bot.id:
        raise HTTPException(404, "We couldn't find this update.")
    return ex_out(ex, full=True)


@router.post("/chatbots/{bot_id}/executions/{ex_id}/cancel")
def cancel_execution(bot_id: str, ex_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    ex = db.get(CrawlExecution, ex_id)
    if not ex or ex.chatbot_id != bot.id:
        raise HTTPException(404, "We couldn't find this update.")
    if ex.status not in ("queued", "running"):
        raise HTTPException(409, "Only an update that is still in progress can be cancelled.")
    if ex.trigger == "initial" and bot.build_status != "ready":
        bot.build_status = "failed"
    ex.status, ex.completed_at, ex.error = "cancelled", utcnow(), "Cancelled by user"
    db.commit()
    return ex_out(ex, full=True)


@router.get("/chatbots/{bot_id}/pages")
def pages(bot_id: str, q: str = "", status: str = "all", page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
          user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    stmt = select(Page).where(Page.chatbot_id == bot.id)
    if status != "all":
        stmt = stmt.where(Page.status == status)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Page.url.ilike(like), Page.title.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Page.url).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"id": p.id, "url": p.url, "title": p.title, "summary": p.summary, "category": p.category,
                       "status": p.status, "render_method": p.render_method, "words": p.words, "chunks": p.chunks,
                       "first_seen_at": iso(p.first_seen_at), "last_crawled_at": iso(p.last_crawled_at),
                       "last_changed_at": iso(p.last_changed_at)} for p in rows],
            "total": total, "page": page, "page_size": page_size, "pages": max(1, -(-total // page_size))}


# ---------------------------------------------------------------- schedule
def _schedule_out(db, bot: Chatbot) -> dict:
    upcoming = []
    if bot.schedule_type != "off" and not bot.schedule_paused and not bot.archived_at and bot.next_crawl_at:
        t = bot.next_crawl_at
        for _ in range(5):
            upcoming.append(iso(t))
            t = next_run(bot.schedule_type, bot.schedule_cron, t, bot.schedule_timezone)
            if not t:
                break
    last = db.scalars(select(CrawlExecution).where(CrawlExecution.chatbot_id == bot.id, CrawlExecution.trigger == "scheduled")
                      .order_by(CrawlExecution.created_at.desc()).limit(10)).all()
    friendly = days_from_cron(bot.schedule_cron) if bot.schedule_type == "custom" else None
    return {"type": bot.schedule_type, "cron": bot.schedule_cron, "paused": bot.schedule_paused,
            "timezone": bot.schedule_timezone, "days": friendly["days"] if friendly else None,
            "time": friendly["time"] if friendly else None,
            "summary": summary(bot.schedule_type, bot.schedule_cron, bot.schedule_timezone),
            "next_crawl_at": upcoming[0] if upcoming else None, "upcoming": upcoming, "last_crawled_at": iso(bot.last_crawled_at),
            "recent_scheduled_runs": [ex_out(e) for e in last], "available_types": TYPES,
            "min_custom_interval_minutes": settings.min_custom_interval_minutes}


@router.get("/chatbots/{bot_id}/schedule")
def get_schedule(bot_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _schedule_out(db, _own(db, user, bot_id))


@router.put("/chatbots/{bot_id}/schedule")
def put_schedule(bot_id: str, req: ScheduleReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    if req.type not in TYPES:
        raise HTTPException(422, "Choose how often to update.")
    tz = (req.timezone or bot.schedule_timezone or "UTC").strip()
    if not valid_timezone(tz):
        raise HTTPException(422, "We don't recognise this time zone.")
    cron = ""
    if req.type == "custom":
        if req.days is not None or req.time is not None:      # friendly form: weekdays + local time
            try:
                cron = cron_from_days(req.days or [], req.time or "")
            except ValueError as e:
                raise HTTPException(422, str(e))
        else:
            cron = (req.cron or "").strip()
            if err := validate_cron(cron):
                raise HTTPException(422, err)
    bot.schedule_type, bot.schedule_cron, bot.schedule_timezone = req.type, cron, tz
    base = bot.last_crawled_at if req.type != "custom" and bot.last_crawled_at else utcnow()
    nxt = next_run(bot.schedule_type, cron, base, tz)
    if nxt and nxt < utcnow():
        nxt = next_run(bot.schedule_type, cron, utcnow(), tz)
    bot.next_crawl_at = nxt if bot.build_status == "ready" else None
    db.commit()
    return _schedule_out(db, bot)


@router.post("/chatbots/{bot_id}/schedule/{action}")
def schedule_action(bot_id: str, action: Literal["pause", "resume"], user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    bot.schedule_paused = action == "pause"
    if action == "resume" and bot.build_status == "ready":
        bot.next_crawl_at = next_run(bot.schedule_type, bot.schedule_cron, utcnow(), bot.schedule_timezone)
    db.commit()
    return _schedule_out(db, bot)


# ---------------------------------------------------------------- conversations
def _conv_out(c: Conversation, bot_name: str = "", first: str = "") -> dict:
    return {"id": c.id, "chatbot_id": c.chatbot_id, "chatbot_name": bot_name, "visitor_id": c.visitor_id,
            "visitor_type": "returning" if c.returning_visitor else "new", "page_url": c.page_url,
            "started_at": iso(c.started_at), "last_message_at": iso(c.last_message_at), "message_count": c.message_count,
            "unanswered_count": c.unanswered_count, "converted": bool(c.converted_at), "converted_at": iso(c.converted_at),
            "status": ("active" if (utcnow() - c.last_message_at) < timedelta(minutes=30) else "ended"),
            "duration_seconds": round((c.last_message_at - c.started_at).total_seconds()), "first_message": first,
            "is_preview": c.is_preview}


@router.get("/conversations")
def list_conversations(chatbot_id: str = "", q: str = "", visitor: Literal["all", "new", "returning"] = "all",
                       outcome: Literal["all", "converted", "unanswered", "answered"] = "all",
                       include_preview: bool = False, date_from: str = Query("", alias="from"), date_to: str = Query("", alias="to"),
                       page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                       user: User = Depends(current_user), db: Session = Depends(get_db)):
    bots = {b.id: b.name for b in db.scalars(select(Chatbot).where(Chatbot.user_id == user.id, Chatbot.deleted_at.is_(None)))}
    if chatbot_id and chatbot_id not in bots:
        raise HTTPException(404, "We couldn't find this chatbot.")
    stmt = select(Conversation).where(Conversation.chatbot_id.in_([chatbot_id] if chatbot_id else list(bots) or ["__none__"]))
    if not include_preview:
        stmt = stmt.where(Conversation.is_preview.is_(False))
    if visitor != "all":
        stmt = stmt.where(Conversation.returning_visitor.is_(visitor == "returning"))
    if outcome == "converted":
        stmt = stmt.where(Conversation.converted_at.is_not(None))
    elif outcome == "unanswered":
        stmt = stmt.where(Conversation.unanswered_count > 0)
    elif outcome == "answered":
        stmt = stmt.where(Conversation.unanswered_count == 0)
    if date_from or date_to:
        try:
            s, e = analytics.parse_range(date_from or None, date_to or None)
        except ValueError as ex:
            raise HTTPException(422, str(ex))
        stmt = stmt.where(Conversation.started_at >= s, Conversation.started_at < e)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Conversation.visitor_id.ilike(like), Conversation.page_url.ilike(like),
                              Conversation.id.in_(select(Message.conversation_id).where(Message.content.ilike(like)))))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Conversation.last_message_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    firsts = {}
    if rows:
        sub = select(func.min(Message.id)).where(Message.conversation_id.in_([r.id for r in rows]), Message.role == "user") \
            .group_by(Message.conversation_id)
        firsts = {m.conversation_id: m.content[:160] for m in db.scalars(select(Message).where(Message.id.in_(sub)))}
    return {"items": [_conv_out(c, bots.get(c.chatbot_id, ""), firsts.get(c.id, "")) for c in rows], "total": total,
            "page": page, "page_size": page_size, "pages": max(1, -(-total // page_size))}


@router.get("/conversations/{conv_id}")
def get_conversation(conv_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Conversation, conv_id)
    bot = db.get(Chatbot, c.chatbot_id) if c else None
    if not c or not bot or bot.user_id != user.id or bot.deleted_at:
        raise HTTPException(404, "We couldn't find this conversation.")
    prev = db.scalar(select(func.count(Conversation.id)).where(Conversation.chatbot_id == c.chatbot_id,
                                                               Conversation.visitor_id == c.visitor_id))
    events = db.scalars(select(ConversionEvent).where(ConversionEvent.conversation_id == c.id)).all()
    return {**_conv_out(c, bot.name), "user_agent": c.user_agent, "visitor_conversations": prev,
            "messages": [{"id": m.id, "role": m.role, "content": m.content, "grounded": m.grounded, "fallback": m.fallback,
                          "sources": m.sources or [], "latency_ms": m.latency_ms, "created_at": iso(m.created_at)} for m in c.messages],
            "conversions": [{"name": e.name, "rule_type": e.rule_type, "page_url": e.page_url, "created_at": iso(e.created_at)} for e in events]}


# ---------------------------------------------------------------- analytics
def _range(date_from, date_to):
    try:
        return analytics.parse_range(date_from or None, date_to or None)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/chatbots/{bot_id}/analytics")
def bot_analytics(bot_id: str, date_from: str = Query("", alias="from"), date_to: str = Query("", alias="to"),
                  granularity: Literal["day", "week", "month"] = "day", user: User = Depends(current_user), db: Session = Depends(get_db)):
    bot = _own(db, user, bot_id)
    s, e = _range(date_from, date_to)
    out = analytics.compute(db, [bot.id], s, e, granularity)
    out.pop("per_chatbot", None)
    out["conversion_definition"] = ("A conversation reaches a goal when, after chatting, the visitor opens a page you chose, "
                                    "completes an action your website reports, or clicks a link in one of the answers.")
    out["conversion_rules"] = bot.conversion_rules or []
    return out


@router.get("/dashboard")
def dashboard(date_from: str = Query("", alias="from"), date_to: str = Query("", alias="to"),
              granularity: Literal["day", "week", "month"] = "day", user: User = Depends(current_user), db: Session = Depends(get_db)):
    s, e = _range(date_from, date_to)
    bots = db.scalars(select(Chatbot).where(Chatbot.user_id == user.id, Chatbot.deleted_at.is_(None))).all()
    a = analytics.compute(db, [b.id for b in bots], s, e, granularity)
    statuses = {"active": 0, "inactive": 0, "processing": 0, "failed": 0, "archived": 0}
    for b in bots:
        statuses[b.status] += 1
    all_time = db.execute(select(func.count(Conversation.id), func.coalesce(func.sum(Conversation.message_count), 0))
                          .where(Conversation.chatbot_id.in_([b.id for b in bots] or ["__none__"]), Conversation.is_preview.is_(False))).one()
    per = a.pop("per_chatbot")
    names = {b.id: b for b in bots}
    performance = sorted(({"id": bid, "name": names[bid].name, "status": names[bid].status, **v,
                           "conversion_rate": round(v["conversions"] / v["conversations"] * 100, 1) if v["conversations"] else 0.0}
                          for bid, v in per.items() if bid in names), key=lambda x: -x["conversations"])
    # chatbot growth: cumulative chatbots created per bucket
    created = sorted(b.created_at for b in bots)
    for pt in a["series"]:
        from datetime import datetime as _dt
        edge = _dt.fromisoformat(pt["date"])
        nxt = {"day": edge + timedelta(days=1), "week": edge + timedelta(weeks=1),
               "month": (edge.replace(day=28) + timedelta(days=4)).replace(day=1)}[granularity]
        pt["chatbots_total"] = sum(1 for c in created if c < nxt)
    latest = _latest(db, [b.id for b in bots])
    running = [bot_out(b, 0, latest.get(b.id)) for b in bots if b.id in latest and latest[b.id].status in ("queued", "running")]
    active_n = statuses["active"]
    return {**a, "stats": {"total_chatbots": len(bots), "active_chatbots": active_n, "archived_chatbots": statuses["archived"],
                           "processing_chatbots": statuses["processing"], "failed_chatbots": statuses["failed"],
                           "inactive_chatbots": statuses["inactive"],
                           "total_conversations": all_time[0], "total_messages": int(all_time[1]),
                           "conversion_rate": a["totals"]["conversion_rate"],
                           "avg_conversations_per_chatbot": round(all_time[0] / len(bots), 1) if bots else 0.0},
            "status_breakdown": statuses, "performance": performance[:20], "in_progress": running}
