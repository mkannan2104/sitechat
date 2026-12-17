"""Email system: each user's time zone (times in emails are shown in it), sign-in codes, and a 30-minute update option.

* users.timezone - IANA zone, default 'UTC'.
* otp_codes.purpose may now be 'login' (a code is emailed on every sign-in).
* chatbots.schedule_type may now be '30m'.

Revision ID: 0005_email_system
Revises: 0004_schedule_timezone
Create Date: 2026-12-17
"""
from __future__ import annotations
from alembic import op
import sqlalchemy as sa

revision = "0005_email_system"
down_revision = "0004_schedule_timezone"
branch_labels = None
depends_on = None

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _in(col: str, *values: str) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


OTP_OLD = _in("purpose", "verify_email", "reset_password")
OTP_NEW = _in("purpose", "verify_email", "reset_password", "login")
SCHED_OLD = _in("schedule_type", "off", "hourly", "6h", "12h", "daily", "weekly", "custom")
SCHED_NEW = _in("schedule_type", "off", "30m", "hourly", "6h", "12h", "daily", "weekly", "custom")


def _batch(table: str):
    sqlite = op.get_bind().dialect.name == "sqlite"
    return op.batch_alter_table(table, recreate="always" if sqlite else "auto", naming_convention=NAMING)


def _swap_check(table: str, name: str, sql: str) -> None:
    with _batch(table) as b:
        b.drop_constraint(op.f(f"ck_{table}_{name}"), type_="check")
        b.create_check_constraint(op.f(f"ck_{table}_{name}"), sql)


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("timezone", sa.String(64), nullable=False, server_default=sa.text("'UTC'")))
    _swap_check("otp_codes", "purpose", OTP_NEW)
    _swap_check("chatbots", "schedule_type", SCHED_NEW)


def downgrade() -> None:
    # rows using the new values cannot satisfy the old checks: map them to the closest older meaning first
    op.execute("DELETE FROM otp_codes WHERE purpose = 'login'")
    op.execute("UPDATE chatbots SET schedule_type = 'hourly' WHERE schedule_type = '30m'")
    _swap_check("chatbots", "schedule_type", SCHED_OLD)
    _swap_check("otp_codes", "purpose", OTP_OLD)
    with op.batch_alter_table("users") as b:
        b.drop_column("timezone")
