"""Scheduled emails sent by the worker.

* Summary emails: daily or weekly (each person's choice), at 08:00 in their own time zone; weekly ones on Mondays.
  Each covers the period that just ended: updates run, changes learned, conversations, problems, next update.
* "Still setting up" email: once per setup that has been running for more than SLOW_SETUP_MIN minutes.

Both are safe to run from several workers at once: every email has a fixed dedupe key, so it is sent once.
"""
from __future__ import annotations
import logging
from datetime import datetime, time, timedelta, timezone
from sqlalchemy import func, select
from .db import SessionLocal, utcnow
from .email import notify
from .models import DEFAULT_NOTIFICATIONS, Chatbot, Conversation, CrawlExecution, Notification, User
from .schedule import zone

log = logging.getLogger("chatbot_ai.digest")
DIGEST_HOUR = 8
SLOW_SETUP_MIN = 10
STALE_AFTER = timedelta(hours=20)       # after a long outage, skip a summary that is this late rather than send it
STATUS_LABEL = {"active": "Live", "inactive": "Paused", "processing": "Setting up", "failed": "Setup didn't finish"}


def digest_period(frequency: str, tz: str, now: datetime) -> tuple[datetime, datetime, str] | None:
    """(start, end, period id) of the latest summary period that has ended, in naive UTC; None when summaries are off."""
    if frequency not in ("daily", "weekly"):
        return None
    z = zone(tz)
    local = now.replace(tzinfo=timezone.utc).astimezone(z)
    day = local.date() if local.time() >= time(DIGEST_HOUR) else local.date() - timedelta(days=1)
    if frequency == "weekly":
        day -= timedelta(days=day.weekday())                       # back to Monday
    length = timedelta(days=1 if frequency == "daily" else 7)
    end = datetime.combine(day, time(DIGEST_HOUR), tzinfo=z)
    start = datetime.combine(day - length, time(DIGEST_HOUR), tzinfo=z)
    utc = lambda d: d.astimezone(timezone.utc).replace(tzinfo=None)
    return utc(start), utc(end), f"{frequency}:{day.isoformat()}"


def digest_context(db, user: User, start: datetime, end: datetime, frequency: str) -> dict | None:
    """Values for the summary email, or None when the person has no chatbots to report on."""
    bots = db.scalars(select(Chatbot).where(Chatbot.user_id == user.id, Chatbot.deleted_at.is_(None),
                                            Chatbot.archived_at.is_(None), Chatbot.created_at < end)
                      .order_by(Chatbot.created_at)).all()
    if not bots:
        return None
    out = []
    for bot in bots:
        exs = db.scalars(select(CrawlExecution).where(CrawlExecution.chatbot_id == bot.id, CrawlExecution.completed_at >= start,
                                                      CrawlExecution.completed_at < end,
                                                      CrawlExecution.status.in_(("completed", "failed")))
                         .order_by(CrawlExecution.completed_at)).all()
        done = [e for e in exs if e.status == "completed"]
        failed = [e for e in exs if e.status == "failed"]
        convs = db.scalar(select(func.count(Conversation.id)).where(
            Conversation.chatbot_id == bot.id, Conversation.is_preview.is_(False),
            Conversation.started_at >= start, Conversation.started_at < end)) or 0
        upcoming = None if (bot.schedule_paused or bot.schedule_type == "off") else bot.next_crawl_at
        out.append({"name": bot.name, "status_label": STATUS_LABEL.get(bot.status, "Live"),
                    "updates_ok": len(done), "updates_failed": len(failed),
                    "new": sum(e.pages_new for e in done), "updated": sum(e.pages_updated for e in done),
                    "removed": sum(e.pages_removed for e in done), "conversations": convs, "next_update": upcoming,
                    "last_problem": failed[-1].error if failed and (not done or failed[-1].completed_at > done[-1].completed_at) else None})
    return {"frequency": frequency, "period_start": start, "period_end": end, "bots": out}


def send_digests(now: datetime | None = None) -> int:
    """Send every summary email that is due. Returns how many were sent."""
    now = now or utcnow()
    sent = 0
    with SessionLocal() as db:
        users = db.scalars(select(User).where(User.email_verified_at.is_not(None))).all()
        for user in users:
            freq = {**DEFAULT_NOTIFICATIONS, **(user.notification_prefs or {})}.get("update_digest", "off")
            period = digest_period(freq, user.timezone or "UTC", now)
            if not period:
                continue
            start, end, pid = period
            key = f"digest:{user.id}:{pid}"
            if now - end > STALE_AFTER or user.created_at >= end:
                continue
            if db.scalar(select(Notification.id).where(Notification.dedupe_key == key)):
                continue
            ctx = digest_context(db, user, start, end, freq)
            if ctx is None:
                continue
            if notify(db, kind="update_digest", dedupe_key=key, user=user, ctx=ctx) == "sent":
                sent += 1
    if sent:
        log.info("sent %d summary email(s)", sent)
    return sent


def notify_slow_setups(now: datetime | None = None) -> int:
    """Tell the owner once when a first-time setup is taking much longer than usual."""
    from .sync import STAGES
    titles = dict(STAGES)
    now = now or utcnow()
    n = 0
    with SessionLocal() as db:
        rows = db.execute(select(CrawlExecution, Chatbot).join(Chatbot).where(
            CrawlExecution.trigger == "initial", CrawlExecution.status == "running", Chatbot.deleted_at.is_(None),
            CrawlExecution.started_at < now - timedelta(minutes=SLOW_SETUP_MIN))).all()
        for ex, bot in rows:
            key = f"chatbot_in_progress:{ex.id}"
            if db.scalar(select(Notification.id).where(Notification.dedupe_key == key)):
                continue
            st = notify(db, kind="chatbot_in_progress", dedupe_key=key, user=bot.owner,
                        ctx={"chatbot_id": bot.id, "bot_name": bot.name, "website": bot.website_url,
                             "started_at": ex.started_at, "reason": "slow", "step": titles.get(ex.current_stage, ""),
                             "pages_found": ex.pages_discovered, "pages_read": ex.pages_crawled})
            n += st == "sent"
    return n
