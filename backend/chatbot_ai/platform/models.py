from __future__ import annotations
import secrets
from datetime import datetime
from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base, utcnow


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def _one_of(col: str, values) -> str:
    """SQL for a CHECK that keeps an enum-like string column to its known values."""
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


# Allowed values for the enum-like columns. Changing one of these needs a migration (the database enforces them).
BUILD_STATUSES = ("processing", "ready", "failed")
SCHEDULE_TYPES = ("off", "30m", "hourly", "6h", "12h", "daily", "weekly", "custom")
EXECUTION_STATUSES = ("queued", "running", "completed", "failed", "cancelled")
EXECUTION_TRIGGERS = ("initial", "manual", "scheduled")
PAGE_STATUSES = ("active", "unavailable", "removed")
MESSAGE_ROLES = ("user", "assistant")
OTP_PURPOSES = ("verify_email", "reset_password", "login")
NOTIFICATION_STATUSES = ("pending", "sent", "failed", "skipped")
CONVERSION_RULE_TYPES = ("url_visit", "custom_event", "source_link_click")

DEFAULT_NOTIFICATIONS = {"chatbot_started": True, "chatbot_completed": True, "chatbot_failed": True,
                         "crawl_completed": False, "crawl_failed": True, "account_alerts": True,
                         "update_digest": "weekly"}                  # summary email: off | daily | weekly
DIGEST_CHOICES = ("off", "daily", "weekly")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default=text("'UTC'"))   # IANA zone for times in emails
    notification_prefs: Mapped[dict] = mapped_column(JSON, default=lambda: dict(DEFAULT_NOTIFICATIONS))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    chatbots: Mapped[list["Chatbot"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class OtpCode(Base):
    __tablename__ = "otp_codes"
    __table_args__ = (
        Index("ix_otp_codes_user_purpose", "user_id", "purpose"),
        CheckConstraint(_one_of("purpose", OTP_PURPOSES), name="purpose"),
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(32))               # verify_email | reset_password | login
    code_hash: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)


class Chatbot(Base):
    __tablename__ = "chatbots"
    __table_args__ = (
        CheckConstraint(_one_of("build_status", BUILD_STATUSES), name="build_status"),
        CheckConstraint(_one_of("schedule_type", SCHEDULE_TYPES), name="schedule_type"),
        CheckConstraint("max_pages BETWEEN 1 AND 500", name="max_pages_range"),
        CheckConstraint("pages_indexed >= 0 AND chunks_indexed >= 0", name="counters_non_negative"),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("cb"))   # also the vector-store tenant id
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    website_url: Mapped[str] = mapped_column(String(2048))
    build_status: Mapped[str] = mapped_column(String(20), default="processing")   # processing | ready | failed
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)                 # soft delete; worker purges data
    # knowledge
    pages_indexed: Mapped[int] = mapped_column(Integer, default=0)
    chunks_indexed: Mapped[int] = mapped_column(Integer, default=0)
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime)
    # schedule
    schedule_type: Mapped[str] = mapped_column(String(16), default="daily")       # off | 30m | hourly | 6h | 12h | daily | weekly | custom
    schedule_cron: Mapped[str] = mapped_column(String(120), default="")
    schedule_timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default=text("'UTC'"))  # IANA zone for custom schedules
    schedule_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    next_crawl_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)    # scheduler scans due bots
    max_pages: Mapped[int] = mapped_column(Integer, default=50)
    # assistant behaviour
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
    # widget
    widget: Mapped[dict] = mapped_column(JSON, default=dict)
    allowed_domains: Mapped[list] = mapped_column(JSON, default=list)
    conversion_rules: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    owner: Mapped[User] = relationship(back_populates="chatbots")

    @property
    def status(self) -> str:
        if self.archived_at:
            return "archived"
        if self.build_status != "ready":
            return self.build_status                      # processing | failed
        return "active" if self.enabled else "inactive"


class CrawlExecution(Base):
    __tablename__ = "crawl_executions"
    __table_args__ = (
        Index("ix_crawl_executions_chatbot_created", "chatbot_id", "created_at"),   # history per chatbot, newest first
        Index("ix_crawl_executions_status_created", "status", "created_at"),        # worker queue (oldest queued first)
        CheckConstraint(_one_of("status", EXECUTION_STATUSES), name="status"),
        CheckConstraint(_one_of("trigger", EXECUTION_TRIGGERS), name="trigger"),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("ex"))
    chatbot_id: Mapped[str] = mapped_column(ForeignKey("chatbots.id", ondelete="CASCADE"))
    trigger: Mapped[str] = mapped_column(String(16))                 # initial | manual | scheduled
    status: Mapped[str] = mapped_column(String(16), default="queued")   # queued | running | completed | failed | cancelled
    stages: Mapped[list] = mapped_column(JSON, default=list)
    current_stage: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    pages_discovered: Mapped[int] = mapped_column(Integer, default=0)
    pages_crawled: Mapped[int] = mapped_column(Integer, default=0)
    pages_new: Mapped[int] = mapped_column(Integer, default=0)
    pages_updated: Mapped[int] = mapped_column(Integer, default=0)
    pages_unchanged: Mapped[int] = mapped_column(Integer, default=0)
    pages_removed: Mapped[int] = mapped_column(Integer, default=0)
    pages_failed: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    report: Mapped[dict] = mapped_column(JSON, default=dict)


class Page(Base):
    __tablename__ = "pages"
    __table_args__ = (
        UniqueConstraint("chatbot_id", "url"),                       # also serves lookups by chatbot_id
        CheckConstraint(_one_of("status", PAGE_STATUSES), name="status"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chatbot_id: Mapped[str] = mapped_column(ForeignKey("chatbots.id", ondelete="CASCADE"))
    page_id: Mapped[str] = mapped_column(String(32))                  # sha1(url)[:16] - same id the vector store uses
    url: Mapped[str] = mapped_column(String(2048))
    title: Mapped[str] = mapped_column(String(500), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(40), default="")
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | unavailable | removed
    render_method: Mapped[str] = mapped_column(String(16), default="")
    words: Mapped[int] = mapped_column(Integer, default=0)
    chunks: Mapped[int] = mapped_column(Integer, default=0)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_changed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conv_bot_started", "chatbot_id", "started_at"),          # analytics ranges + lists per chatbot
        Index("ix_conv_bot_visitor", "chatbot_id", "visitor_id"),          # returning visitors, conversion attribution
        CheckConstraint("message_count >= 0 AND unanswered_count >= 0", name="counters_non_negative"),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("cv"))
    chatbot_id: Mapped[str] = mapped_column(ForeignKey("chatbots.id", ondelete="CASCADE"))
    visitor_id: Mapped[str] = mapped_column(String(64), index=True)
    returning_visitor: Mapped[bool] = mapped_column(Boolean, default=False)
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False)   # dashboard preview: excluded from analytics
    page_url: Mapped[str] = mapped_column(String(2048), default="")
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_message_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    unanswered_count: Mapped[int] = mapped_column(Integer, default=0)
    converted_at: Mapped[datetime | None] = mapped_column(DateTime)
    messages: Mapped[list["Message"]] = relationship(cascade="all, delete-orphan", order_by="Message.id")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_conversation_order", "conversation_id", "id"),  # transcript in order, latest N for context
        CheckConstraint(_one_of("role", MESSAGE_ROLES), name="role"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    grounded: Mapped[bool] = mapped_column(Boolean, default=False)
    fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ConversionEvent(Base):
    __tablename__ = "conversion_events"
    __table_args__ = (
        UniqueConstraint("conversation_id", "name"),                  # a conversation converts on each rule once
        CheckConstraint(_one_of("rule_type", CONVERSION_RULE_TYPES), name="rule_type"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chatbot_id: Mapped[str] = mapped_column(ForeignKey("chatbots.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))   # covered by the unique index
    visitor_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(80))
    rule_type: Mapped[str] = mapped_column(String(20))
    page_url: Mapped[str] = mapped_column(String(2048), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_retry", "status", "next_attempt_at"),      # worker retry sweep
        CheckConstraint(_one_of("status", NOTIFICATION_STATUSES), name="status"),
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    dedupe_key: Mapped[str] = mapped_column(String(200), unique=True)   # one email per event, ever
    to_email: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending | sent | failed | skipped
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime)   # set while a failed send is waiting to be retried
    text_body: Mapped[str | None] = mapped_column(Text)                  # kept only until delivered, so it can be retried
    html_body: Mapped[str | None] = mapped_column(Text)


class RateHit(Base):
    """Fixed-window counters shared by API processes (login attempts, OTP sends, widget messages)."""
    __tablename__ = "rate_hits"
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    window_start: Mapped[float] = mapped_column(Float, index=True)       # housekeeping deletes stale windows
    count: Mapped[int] = mapped_column(Integer, default=0)
