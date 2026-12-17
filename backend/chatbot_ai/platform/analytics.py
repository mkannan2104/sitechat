"""Analytics from tracked rows only (no sampling, no dummy data).

Definitions
- conversation: a widget chat session (preview chats from the dashboard are excluded).
- returning visitor: a visitor id that already had an earlier conversation with the same chatbot.
- conversion: a ConversionEvent attributed to a conversation; conversion rate = converted conversations / conversations.
- unanswered question: a visitor message whose reply was the fallback (the knowledge base had no answer).
"""
from __future__ import annotations
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import utcnow
from .models import Chatbot, Conversation, Message


def parse_range(frm: str | None, to: str | None) -> tuple[datetime, datetime]:
    end = datetime.fromisoformat(to) if to else utcnow()
    if to and len(to) == 10:
        end = end + timedelta(days=1)                         # inclusive end date
    start = datetime.fromisoformat(frm) if frm else end - timedelta(days=30)
    if start >= end:
        raise ValueError("'from' must be before 'to'")
    if (end - start).days > 731:
        raise ValueError("Date range is limited to 2 years")
    return start, end


def _bucket(d: datetime, g: str) -> date:
    d0 = d.date()
    if g == "week":
        return d0 - timedelta(days=d0.weekday())
    if g == "month":
        return d0.replace(day=1)
    return d0


def _buckets(start: datetime, end: datetime, g: str) -> list[date]:
    out, cur = [], _bucket(start, g)
    last = _bucket(end - timedelta(seconds=1), g)
    while cur <= last:
        out.append(cur)
        if g == "day":
            cur += timedelta(days=1)
        elif g == "week":
            cur += timedelta(weeks=1)
        else:
            cur = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
    return out


def _norm(q: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", q.lower())).strip()


def compute(db: Session, chatbot_ids: list[str], start: datetime, end: datetime, granularity: str = "day") -> dict:
    if granularity not in ("day", "week", "month"):
        raise ValueError("granularity must be day, week or month")
    if not chatbot_ids:
        chatbot_ids = ["__none__"]
    convs = db.execute(select(Conversation.id, Conversation.chatbot_id, Conversation.visitor_id, Conversation.started_at,
                              Conversation.last_message_at, Conversation.message_count, Conversation.converted_at,
                              Conversation.returning_visitor, Conversation.unanswered_count)
                       .where(Conversation.chatbot_id.in_(chatbot_ids), Conversation.is_preview.is_(False),
                              Conversation.started_at >= start, Conversation.started_at < end)).all()
    n = len(convs)
    converted = [c for c in convs if c.converted_at]
    durations = [(c.last_message_at - c.started_at).total_seconds() for c in convs if c.message_count >= 2]
    buckets = _buckets(start, end, granularity)
    series = {b: {"conversations": 0, "messages": 0, "conversions": 0, "visitors": set()} for b in buckets}
    per_bot = defaultdict(lambda: {"conversations": 0, "messages": 0, "conversions": 0})
    for c in convs:
        s = series.get(_bucket(c.started_at, granularity))
        if s is not None:
            s["conversations"] += 1; s["messages"] += c.message_count; s["visitors"].add(c.visitor_id)
            s["conversions"] += 1 if c.converted_at else 0
        pb = per_bot[c.chatbot_id]
        pb["conversations"] += 1; pb["messages"] += c.message_count; pb["conversions"] += 1 if c.converted_at else 0
    cumulative, out_series = 0, []
    prior = db.scalar(select(func.count(Conversation.id)).where(Conversation.chatbot_id.in_(chatbot_ids),
                                                                 Conversation.is_preview.is_(False), Conversation.started_at < start)) or 0
    cumulative = prior
    for b in buckets:
        s = series[b]
        cumulative += s["conversations"]
        out_series.append({"date": b.isoformat(), "conversations": s["conversations"], "messages": s["messages"],
                           "conversions": s["conversions"], "visitors": len(s["visitors"]),
                           "conversion_rate": round(s["conversions"] / s["conversations"] * 100, 1) if s["conversations"] else 0.0,
                           "cumulative_conversations": cumulative})
    # questions
    ids = [c.id for c in convs]
    top, unanswered = Counter(), Counter()
    example, last_asked = {}, {}
    for i in range(0, len(ids), 500):
        for m in db.execute(select(Message.content, Message.fallback, Message.created_at)
                            .where(Message.conversation_id.in_(ids[i:i + 500]), Message.role == "user")).all():
            k = _norm(m.content)
            if not k:
                continue
            top[k] += 1
            example.setdefault(k, m.content.strip()[:300])
            if m.fallback:
                unanswered[k] += 1
                last_asked[k] = max(last_asked.get(k, m.created_at), m.created_at)
    visitors = {c.visitor_id for c in convs}
    returning = {c.visitor_id for c in convs if c.returning_visitor}
    total_msgs = sum(c.message_count for c in convs)
    return {
        "range": {"from": start.isoformat(), "to": end.isoformat(), "granularity": granularity},
        "totals": {"conversations": n, "messages": total_msgs, "unique_visitors": len(visitors),
                   "returning_visitors": len(returning), "new_visitors": len(visitors - returning),
                   "conversions": len(converted), "conversion_rate": round(len(converted) / n * 100, 1) if n else 0.0,
                   "avg_duration_seconds": round(sum(durations) / len(durations)) if durations else 0,
                   "avg_messages_per_conversation": round(total_msgs / n, 1) if n else 0.0,
                   "unanswered_messages": sum(unanswered.values())},
        "series": out_series,
        "per_chatbot": dict(per_bot),
        "top_questions": [{"question": example[k], "count": v} for k, v in top.most_common(10)],
        "unanswered_questions": [{"question": example[k], "count": v, "last_asked": last_asked[k].isoformat() + "Z"}
                                 for k, v in unanswered.most_common(10)],
    }
