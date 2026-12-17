"""Initial platform schema: accounts, chatbots, crawls, pages, conversations, analytics, notifications, rate limits.

This is the schema as first released (previously created with create_all). Databases created that way are
adopted by stamping this revision - see chatbot_ai.platform.schema.adopt_legacy().

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-17
"""
from __future__ import annotations
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _pk(table: str, col: str = "id") -> sa.PrimaryKeyConstraint:
    return sa.PrimaryKeyConstraint(col, name=f"pk_{table}")


def _fk(table: str, col: str, ref: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([col], [f"{ref}.id"], name=f"fk_{table}_{col}_{ref}", ondelete="CASCADE")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(), nullable=True),
        sa.Column("notification_prefs", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _pk("users"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "rate_hits",
        sa.Column("key", sa.String(200), nullable=False),
        sa.Column("window_start", sa.Float(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        _pk("rate_hits", "key"),
    )

    op.create_table(
        "otp_codes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("code_hash", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _pk("otp_codes"),
        _fk("otp_codes", "user_id", "users"),
    )
    op.create_index("ix_otp_codes_user_id", "otp_codes", ["user_id"])

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("user_agent", sa.String(300), nullable=False),
        sa.Column("ip", sa.String(64), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        _pk("auth_sessions"),
        _fk("auth_sessions", "user_id", "users"),
    )
    op.create_index("ix_auth_sessions_token_hash", "auth_sessions", ["token_hash"], unique=True)
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])

    op.create_table(
        "chatbots",
        sa.Column("id", sa.String(40), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("website_url", sa.String(2048), nullable=False),
        sa.Column("build_status", sa.String(20), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("pages_indexed", sa.Integer(), nullable=False),
        sa.Column("chunks_indexed", sa.Integer(), nullable=False),
        sa.Column("last_crawled_at", sa.DateTime(), nullable=True),
        sa.Column("schedule_type", sa.String(16), nullable=False),
        sa.Column("schedule_cron", sa.String(120), nullable=False),
        sa.Column("schedule_paused", sa.Boolean(), nullable=False),
        sa.Column("next_crawl_at", sa.DateTime(), nullable=True),
        sa.Column("max_pages", sa.Integer(), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("widget", sa.JSON(), nullable=False),
        sa.Column("allowed_domains", sa.JSON(), nullable=False),
        sa.Column("conversion_rules", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        _pk("chatbots"),
        _fk("chatbots", "user_id", "users"),
    )
    op.create_index("ix_chatbots_user_id", "chatbots", ["user_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("dedupe_key", sa.String(200), nullable=False),
        sa.Column("to_email", sa.String(254), nullable=False),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        _pk("notifications"),
        _fk("notifications", "user_id", "users"),
        sa.UniqueConstraint("dedupe_key", name="uq_notifications_dedupe_key"),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

    op.create_table(
        "crawl_executions",
        sa.Column("id", sa.String(40), nullable=False),
        sa.Column("chatbot_id", sa.String(40), nullable=False),
        sa.Column("trigger", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("stages", sa.JSON(), nullable=False),
        sa.Column("current_stage", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        *[sa.Column(c, sa.Integer(), nullable=False) for c in (
            "pages_discovered", "pages_crawled", "pages_new", "pages_updated", "pages_unchanged", "pages_removed", "pages_failed")],
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("report", sa.JSON(), nullable=False),
        _pk("crawl_executions"),
        _fk("crawl_executions", "chatbot_id", "chatbots"),
    )
    op.create_index("ix_crawl_executions_chatbot_id", "crawl_executions", ["chatbot_id"])
    op.create_index("ix_crawl_executions_status", "crawl_executions", ["status"])

    op.create_table(
        "pages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("chatbot_id", sa.String(40), nullable=False),
        sa.Column("page_id", sa.String(32), nullable=False),
        sa.Column("url", sa.String(2048), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("render_method", sa.String(16), nullable=False),
        sa.Column("words", sa.Integer(), nullable=False),
        sa.Column("chunks", sa.Integer(), nullable=False),
        sa.Column("failures", sa.Integer(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_crawled_at", sa.DateTime(), nullable=True),
        sa.Column("last_changed_at", sa.DateTime(), nullable=True),
        _pk("pages"),
        sa.UniqueConstraint("chatbot_id", "url", name="uq_pages_chatbot_id_url"),
        _fk("pages", "chatbot_id", "chatbots"),
    )
    op.create_index("ix_pages_chatbot_id", "pages", ["chatbot_id"])

    op.create_table(
        "conversations",
        sa.Column("id", sa.String(40), nullable=False),
        sa.Column("chatbot_id", sa.String(40), nullable=False),
        sa.Column("visitor_id", sa.String(64), nullable=False),
        sa.Column("returning_visitor", sa.Boolean(), nullable=False),
        sa.Column("is_preview", sa.Boolean(), nullable=False),
        sa.Column("page_url", sa.String(2048), nullable=False),
        sa.Column("user_agent", sa.String(300), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("last_message_at", sa.DateTime(), nullable=False),
        sa.Column("message_count", sa.Integer(), nullable=False),
        sa.Column("unanswered_count", sa.Integer(), nullable=False),
        sa.Column("converted_at", sa.DateTime(), nullable=True),
        _pk("conversations"),
        _fk("conversations", "chatbot_id", "chatbots"),
    )
    op.create_index("ix_conversations_visitor_id", "conversations", ["visitor_id"])
    op.create_index("ix_conv_bot_started", "conversations", ["chatbot_id", "started_at"])
    op.create_index("ix_conversations_chatbot_id", "conversations", ["chatbot_id"])

    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.String(40), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("grounded", sa.Boolean(), nullable=False),
        sa.Column("fallback", sa.Boolean(), nullable=False),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _pk("messages"),
        _fk("messages", "conversation_id", "conversations"),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])

    op.create_table(
        "conversion_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("chatbot_id", sa.String(40), nullable=False),
        sa.Column("conversation_id", sa.String(40), nullable=False),
        sa.Column("visitor_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("rule_type", sa.String(20), nullable=False),
        sa.Column("page_url", sa.String(2048), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _pk("conversion_events"),
        sa.UniqueConstraint("conversation_id", "name", name="uq_conversion_events_conversation_id_name"),
        _fk("conversion_events", "chatbot_id", "chatbots"),
        _fk("conversion_events", "conversation_id", "conversations"),
    )
    op.create_index("ix_conversion_events_chatbot_id", "conversion_events", ["chatbot_id"])
    op.create_index("ix_conversion_events_conversation_id", "conversion_events", ["conversation_id"])


def downgrade() -> None:
    for t in ("conversion_events", "messages", "conversations", "pages", "crawl_executions", "notifications",
              "chatbots", "auth_sessions", "otp_codes", "rate_hits", "users"):
        op.drop_table(t)
