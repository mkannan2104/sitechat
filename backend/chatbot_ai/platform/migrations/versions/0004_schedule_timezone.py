"""Chatbots: time zone for custom update schedules ("Mondays at 09:00" in the owner's local time).

Revision ID: 0004_schedule_timezone
Revises: 0003_integrity_and_indexes
Create Date: 2026-12-17
"""
from __future__ import annotations
from alembic import op
import sqlalchemy as sa

revision = "0004_schedule_timezone"
down_revision = "0003_integrity_and_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("chatbots") as b:
        b.add_column(sa.Column("schedule_timezone", sa.String(64), nullable=False, server_default=sa.text("'UTC'")))


def downgrade() -> None:
    with op.batch_alter_table("chatbots") as b:
        b.drop_column("schedule_timezone")
