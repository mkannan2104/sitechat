"""Public widget API (no login): config, chat (SSE streaming), conversion events.
Every conversation and message is stored server-side; visitors are anonymous random ids kept in the browser."""
from __future__ import annotations
import asyncio, hmac, json, logging, re, time
from datetime import timedelta
from typing import Literal, Optional
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..config import settings
from .chatbots_api import DEFAULT_SETTINGS, DEFAULT_WIDGET, _own
from .db import SessionLocal, get_db, utcnow
from .models import Chatbot, ConversionEvent, Conversation, Message, User
from .security import client_ip, current_user, hit

log = logging.getLogger("chatbot_ai.widget")
router = APIRouter(tags=["widget"])
runtime: dict = {}                      # {"engine": RAGEngine} - set by the API app at startup
VISITOR = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
SESSION_IDLE = timedelta(minutes=30)
ATTRIBUTION_WINDOW = timedelta(days=7)


def _origin(request: Request) -> str:
    if settings.proxy_secret and hmac.compare_digest(request.headers.get("x-proxy-secret", ""), settings.proxy_secret):
        o = request.headers.get("x-widget-origin")
        if o is not None:
            return o
    return request.headers.get("origin", "")


def _origin_allowed(bot: Chatbot, origin: str) -> bool:
    if not bot.allowed_domains:
        return True
    host = (urlparse(origin).netloc or "").lower()
    if not host:
        return False
    app_host = urlparse(settings.app_url).netloc.lower()
    if host == app_host:
        return True                      # the dashboard's own test page
    bare = host.split(":")[0]
    for d in bot.allowed_domains:
        if d.startswith("*."):
            base = d[2:].split(":")[0]
            if bare == base or bare.endswith("." + base):
                return True
        elif host == d or bare == d:
            return True
    return False


def _public_bot(db: Session, bot_id: str, request: Request) -> Chatbot:
    bot = db.get(Chatbot, bot_id) if re.fullmatch(r"cb_[0-9a-f]{16}", bot_id or "") else None
    if not bot or bot.deleted_at:
        raise HTTPException(404, "Chatbot not found")
    if not _origin_allowed(bot, _origin(request)):
        raise HTTPException(403, "This website is not allowed to use this chatbot.")
    return bot


def _available(bot: Chatbot) -> tuple[bool, str]:
    if bot.archived_at or not bot.enabled:
        return False, "This assistant is currently offline."
    if bot.build_status != "ready":
        return False, "This assistant is still being set up. Please check back soon."
    return True, ""


@router.get("/widget/{bot_id}/config")
def widget_config(bot_id: str, request: Request, db: Session = Depends(get_db)):
    bot = _public_bot(db, bot_id, request)
    ok, msg = _available(bot)
    st = {**DEFAULT_SETTINGS, **(bot.settings or {})}
    w = {**DEFAULT_WIDGET, "title": bot.name, **{k: v for k, v in (bot.widget or {}).items() if v not in (None, "")}}
    return {"id": bot.id, "available": ok, "unavailable_message": msg, "welcome_message": st["welcome_message"],
            "title": w["title"], "subtitle": w["subtitle"], "color": w["color"], "position": w["position"],
            "launcher_label": w["launcher_label"], "show_sources": w["show_sources"], "open_on_load": w["open_on_load"],
            "track_page_views": any(r.get("type") == "url_visit" for r in bot.conversion_rules or []),
            "brand": settings.brand_name}


class ChatIn(BaseModel):
    visitor_id: str
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=40)
    page_url: str = Field(default="", max_length=2048)
    stream: bool = True


def _sse(obj) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


def _prepare(bot_id: str, req: ChatIn, preview: bool, ua: str) -> tuple[str, list[dict], bool]:
    """Find/create the conversation, store the visitor message, return (conversation_id, history, is_new)."""
    with SessionLocal() as db:
        now = utcnow()
        conv = db.get(Conversation, req.conversation_id) if req.conversation_id else None
        if conv and (conv.chatbot_id != bot_id or conv.visitor_id != req.visitor_id or conv.is_preview != preview
                     or now - conv.last_message_at > SESSION_IDLE):
            conv = None
        new = conv is None
        if new:
            before = db.scalar(select(func.count(Conversation.id)).where(Conversation.chatbot_id == bot_id,
                                                                         Conversation.visitor_id == req.visitor_id))
            conv = Conversation(chatbot_id=bot_id, visitor_id=req.visitor_id, returning_visitor=bool(before), is_preview=preview,
                                page_url=req.page_url[:2048], user_agent=ua[:300], started_at=now, last_message_at=now)
            db.add(conv); db.flush()
        hist = [] if new else [{"role": m.role, "content": m.content} for m in db.scalars(
            select(Message).where(Message.conversation_id == conv.id).order_by(Message.id.desc()).limit(6)).all()][::-1]
        db.add(Message(conversation_id=conv.id, role="user", content=req.message.strip()))
        conv.message_count = Conversation.message_count + 1        # incremented in SQL: no lost updates
        conv.last_message_at = now
        db.commit()
        return conv.id, hist, new


def _record(conv_id: str, answer: str, res: dict, latency_ms: int) -> None:
    with SessionLocal() as db:
        conv = db.get(Conversation, conv_id)
        if not conv:
            return
        fallback = bool(res.get("fallback"))
        db.add(Message(conversation_id=conv_id, role="assistant", content=answer, grounded=bool(res.get("grounded")),
                       fallback=fallback, sources=res.get("sources") or [], latency_ms=latency_ms))
        if fallback:                    # mark the question as unanswered for analytics
            q = db.scalars(select(Message).where(Message.conversation_id == conv_id, Message.role == "user")
                           .order_by(Message.id.desc()).limit(1)).first()
            if q:
                q.fallback = True
            conv.unanswered_count = Conversation.unanswered_count + 1
        conv.message_count = Conversation.message_count + 1
        conv.last_message_at = utcnow()
        db.commit()


async def _chat(bot: Chatbot, req: ChatIn, request: Request, preview: bool):
    engine = runtime.get("engine")
    if engine is None:
        raise HTTPException(503, "The assistant is starting up. Please try again in a moment.")
    if engine.in_flight >= 32:
        raise HTTPException(429, "The assistant is busy. Please try again in a few seconds.", headers={"Retry-After": "3"})
    conv_id, hist, new = await asyncio.to_thread(_prepare, bot.id, req, preview, request.headers.get("user-agent", ""))
    show_sources = {**DEFAULT_WIDGET, **(bot.widget or {})}.get("show_sources", True)
    t0 = time.perf_counter()

    if not req.stream:
        try:
            r = (await engine.chat(bot.id, "default", req.message, hist)).dict()
        except Exception:
            log.exception("widget chat failed")
            raise HTTPException(502, "Sorry, something went wrong. Please try again.")
        await asyncio.to_thread(_record, conv_id, r["answer"], r, round((time.perf_counter() - t0) * 1000))
        return {"conversation_id": conv_id, "answer": r["answer"], "fallback": r["fallback"],
                "sources": r["sources"] if show_sources else []}

    async def gen():
        yield _sse({"type": "meta", "conversation_id": conv_id, "new_conversation": new})
        text, final = "", None
        try:
            async for ev in engine.chat_stream(bot.id, "default", req.message, hist):
                if await request.is_disconnected():
                    break
                if ev["type"] == "token":
                    text += ev["text"]; yield _sse({"type": "token", "text": ev["text"]})
                elif ev["type"] == "replace":
                    text = ev["text"]; yield _sse({"type": "replace", "text": ev["text"]})
                elif ev["type"] == "done":
                    final = ev
            if final is not None:
                yield _sse({"type": "done", "fallback": final["fallback"], "sources": final["sources"] if show_sources else []})
        except Exception:
            log.exception("widget stream failed")
            yield _sse({"type": "error", "message": "Sorry, something went wrong. Please try again."})
        finally:
            if final is not None:
                answer = final.get("answer") or text
                await asyncio.to_thread(_record, conv_id, answer.strip(), final, round((time.perf_counter() - t0) * 1000))
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/widget/{bot_id}/chat")
async def widget_chat(bot_id: str, req: ChatIn, request: Request):
    if not VISITOR.match(req.visitor_id):
        raise HTTPException(422, "Please refresh the page and try again.")
    if not req.message.strip():
        raise HTTPException(422, "Type a message first.")
    with SessionLocal() as db:
        bot = _public_bot(db, bot_id, request)
        ok, msg = _available(bot)
        if not ok:
            raise HTTPException(503, msg)
        if not hit(db, f"w:{bot.id}:{req.visitor_id}", settings.widget_rate_per_minute, 60) or \
                not hit(db, f"wip:{client_ip(request)}", settings.widget_rate_per_minute * 3, 60):
            raise HTTPException(429, "You're sending messages too quickly. Please wait a moment.", headers={"Retry-After": "20"})
        db.expunge(bot)
    return await _chat(bot, req, request, preview=False)


class PreviewIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[str] = None
    stream: bool = True


@router.post("/api/chatbots/{bot_id}/preview-chat")
async def preview_chat(bot_id: str, req: PreviewIn, request: Request, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    """Owner test chat from the dashboard. Stored, but flagged as preview and excluded from analytics."""
    bot = _own(db, user, bot_id)
    if bot.build_status != "ready":
        raise HTTPException(409, "This chatbot isn't ready yet. Please wait until setup has finished.")
    if not hit(db, f"pv:{user.id}", 30, 60):
        raise HTTPException(429, "Too many test messages. Please wait a moment.")
    db.expunge(bot)
    return await _chat(bot, ChatIn(visitor_id=f"owner-{user.id:06d}", message=req.message, conversation_id=req.conversation_id,
                                   page_url=f"{settings.app_url}/app/chatbots/{bot_id}", stream=req.stream), request, preview=True)


class EventIn(BaseModel):
    visitor_id: str
    type: Literal["page_view", "custom_event", "source_link_click"]
    name: str = Field(default="", max_length=80)
    page_url: str = Field(default="", max_length=2048)
    conversation_id: Optional[str] = Field(default=None, max_length=40)


def _matches(rule: dict, ev: EventIn) -> bool:
    t, v = rule.get("type"), (rule.get("value") or "").strip().lower()
    if t == "url_visit" and ev.type == "page_view" and v:
        p = urlparse(ev.page_url)
        return v in (p.path + ("?" + p.query if p.query else "")).lower() or v in ev.page_url.lower()
    if t == "custom_event" and ev.type == "custom_event":
        return v == ev.name.strip().lower()
    if t == "source_link_click":
        return ev.type == "source_link_click"
    return False


@router.post("/widget/{bot_id}/events")
def widget_event(bot_id: str, ev: EventIn, request: Request, db: Session = Depends(get_db)):
    if not VISITOR.match(ev.visitor_id):
        raise HTTPException(422, "Please refresh the page and try again.")
    bot = _public_bot(db, bot_id, request)
    if not hit(db, f"wev:{bot.id}:{ev.visitor_id}", 60, 60):
        raise HTTPException(429, "Please slow down and try again in a moment.")
    rules = [r for r in bot.conversion_rules or [] if _matches(r, ev)]
    if not rules:
        return {"converted": False, "matched": []}
    conv = None
    if ev.conversation_id:
        conv = db.get(Conversation, ev.conversation_id)
        if conv and (conv.chatbot_id != bot.id or conv.visitor_id != ev.visitor_id):
            conv = None
    if conv is None:                        # attribute to the visitor's latest conversation in the window
        conv = db.scalar(select(Conversation).where(Conversation.chatbot_id == bot.id, Conversation.visitor_id == ev.visitor_id,
                                                    Conversation.is_preview.is_(False),
                                                    Conversation.started_at >= utcnow() - ATTRIBUTION_WINDOW)
                         .order_by(Conversation.started_at.desc()))
    if conv is None or conv.is_preview:
        return {"converted": False, "matched": [r["name"] for r in rules], "reason": "no conversation to attribute"}
    added = []
    for r in rules:
        db.add(ConversionEvent(chatbot_id=bot.id, conversation_id=conv.id, visitor_id=ev.visitor_id, name=r["name"],
                               rule_type=r["type"], page_url=ev.page_url[:2048]))
        try:
            db.commit(); added.append(r["name"])
        except IntegrityError:
            db.rollback()                   # already recorded for this conversation
    if added and not conv.converted_at:
        conv.converted_at = utcnow(); db.commit()
    return {"converted": bool(conv.converted_at), "matched": [r["name"] for r in rules], "recorded": added}
