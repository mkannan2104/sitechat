"""Notifications: retry bookkeeping so failed alert emails are re-sent by the worker.

Revision ID: 0002_notification_retry
Revises: 0001_initial
Create Date: 2026-12-17
"""
from __future__ import annotations
from alembic import op
import sqlalchemy as sa

revision = "0002_notification_retry"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("notifications") as b:
        b.add_column(sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")))
        b.add_column(sa.Column("next_attempt_at", sa.DateTime(), nullable=True))
        b.add_column(sa.Column("text_body", sa.Text(), nullable=True))
        b.add_column(sa.Column("html_body", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("notifications") as b:
        for col in ("html_body", "text_body", "next_attempt_at", "attempts"):
            b.drop_column(col)
