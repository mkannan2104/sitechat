"""Data integrity and query indexes.

* CHECK constraints for every enum-like column and for counters/ranges, so invalid values are rejected by the
  database itself, whichever code path writes them.
* Composite indexes matching the real query patterns (worker queue, crawl history, transcripts, analytics,
  conversion attribution, email retry sweep, rate-limit housekeeping); single-column indexes that became a
  prefix of a composite one are dropped.

On SQLite each table is rebuilt (batch mode) inside the migration transaction; the naming convention gives
constraints of databases created before migrations existed the same names a fresh database has.

Revision ID: 0003_integrity_and_indexes
Revises: 0002_notification_retry
Create Date: 2026-12-17
"""
from __future__ import annotations
from alembic import op

revision = "0003_integrity_and_indexes"
down_revision = "0002_notification_retry"
branch_labels = None
depends_on = None

# frozen copy of the convention in force when this migration was written
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _in(col: str, *values: str) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


# table -> (checks {name: sql}, indexes to drop, indexes to create {name: columns})
CHANGES = {
    "otp_codes": ({"purpose": _in("purpose", "verify_email", "reset_password"), "attempts_non_negative": "attempts >= 0"},
                  ["ix_otp_codes_user_id"], {"ix_otp_codes_user_purpose": ["user_id", "purpose"]}),
    "chatbots": ({"build_status": _in("build_status", "processing", "ready", "failed"),
                  "schedule_type": _in("schedule_type", "off", "hourly", "6h", "12h", "daily", "weekly", "custom"),
                  "max_pages_range": "max_pages BETWEEN 1 AND 500",
                  "counters_non_negative": "pages_indexed >= 0 AND chunks_indexed >= 0"},
                 [], {"ix_chatbots_next_crawl_at": ["next_crawl_at"]}),
    "crawl_executions": ({"status": _in("status", "queued", "running", "completed", "failed", "cancelled"),
                          "trigger": _in("trigger", "initial", "manual", "scheduled")},
                         ["ix_crawl_executions_chatbot_id", "ix_crawl_executions_status"],
                         {"ix_crawl_executions_chatbot_created": ["chatbot_id", "created_at"],
                          "ix_crawl_executions_status_created": ["status", "created_at"]}),
    "pages": ({"status": _in("status", "active", "unavailable", "removed")}, ["ix_pages_chatbot_id"], {}),
    "conversations": ({"counters_non_negative": "message_count >= 0 AND unanswered_count >= 0"},
                      ["ix_conversations_chatbot_id"], {"ix_conv_bot_visitor": ["chatbot_id", "visitor_id"]}),
    "messages": ({"role": _in("role", "user", "assistant")},
                 ["ix_messages_conversation_id"], {"ix_messages_conversation_order": ["conversation_id", "id"]}),
    "conversion_events": ({"rule_type": _in("rule_type", "url_visit", "custom_event", "source_link_click")},
                          ["ix_conversion_events_conversation_id"], {}),
    "notifications": ({"status": _in("status", "pending", "sent", "failed", "skipped"), "attempts_non_negative": "attempts >= 0"},
                      [], {"ix_notifications_retry": ["status", "next_attempt_at"]}),
    "rate_hits": ({}, [], {"ix_rate_hits_window_start": ["window_start"]}),
}

# the single-column indexes dropped above, restored on downgrade
OLD_INDEXES = {"ix_otp_codes_user_id": ("otp_codes", ["user_id"]),
               "ix_crawl_executions_chatbot_id": ("crawl_executions", ["chatbot_id"]),
               "ix_crawl_executions_status": ("crawl_executions", ["status"]),
               "ix_pages_chatbot_id": ("pages", ["chatbot_id"]),
               "ix_conversations_chatbot_id": ("conversations", ["chatbot_id"]),
               "ix_messages_conversation_id": ("messages", ["conversation_id"]),
               "ix_conversion_events_conversation_id": ("conversion_events", ["conversation_id"])}


def _batch(table: str):
    sqlite = op.get_bind().dialect.name == "sqlite"
    return op.batch_alter_table(table, recreate="always" if sqlite else "auto", naming_convention=NAMING)


def upgrade() -> None:
    for table, (checks, drop, create) in CHANGES.items():
        with _batch(table) as b:
            for name in drop:
                b.drop_index(name)
            for name, cols in create.items():
                b.create_index(op.f(name), cols)
            for name, sql in checks.items():
                b.create_check_constraint(op.f(f"ck_{table}_{name}"), sql)


def downgrade() -> None:
    for table, (checks, _drop, create) in reversed(CHANGES.items()):
        with _batch(table) as b:
            for name in checks:
                b.drop_constraint(op.f(f"ck_{table}_{name}"), type_="check")
            for name in create:
                b.drop_index(op.f(name))
            for name, (t, cols) in OLD_INDEXES.items():
                if t == table:
                    b.create_index(op.f(name), cols)
