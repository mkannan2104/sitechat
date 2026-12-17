"""Automatic update schedules.

Presets are fixed intervals. A custom schedule is "these weekdays at this time" in the owner's time zone; it is
stored as a cron expression (minute hour * * days) plus an IANA time zone, and evaluated in that zone so daylight
saving changes keep the local time.
"""
from __future__ import annotations
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from croniter import croniter
from ..config import settings

INTERVALS = {"30m": timedelta(minutes=30), "hourly": timedelta(hours=1), "6h": timedelta(hours=6), "12h": timedelta(hours=12),
             "daily": timedelta(days=1), "weekly": timedelta(weeks=1)}
TYPES = ["off", *INTERVALS, "custom"]
DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]   # cron numbering: 0 = Sunday
PRESET_SUMMARY = {"off": "Off", "30m": "Every 30 minutes", "hourly": "Every hour", "6h": "Every 6 hours", "12h": "Every 12 hours",
                  "daily": "Every day", "weekly": "Every week"}
_SIMPLE = re.compile(r"^(\d{1,2}) (\d{1,2}) \* \* ([0-6](?:,[0-6])*|\*)$")


def zone(tz: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def valid_timezone(tz: str) -> bool:
    try:
        ZoneInfo(tz)
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def cron_from_days(days: list[int], time_hhmm: str) -> str:
    """Build the stored expression from the friendly form. Raises ValueError with a message for the user."""
    days = sorted(set(days or []))
    if not days:
        raise ValueError("Choose at least one day.")
    if any(d < 0 or d > 6 for d in days):
        raise ValueError("Choose days from Sunday to Saturday.")
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", (time_hhmm or "").strip())
    if not m:
        raise ValueError("Choose a time, for example 09:00.")
    return f"{int(m.group(2))} {int(m.group(1))} * * {','.join(map(str, days)) if len(days) < 7 else '*'}"


def days_from_cron(cron: str) -> dict | None:
    """The friendly form of a stored expression, or None if it was set some other way."""
    m = _SIMPLE.match((cron or "").strip())
    if not m:
        return None
    days = list(range(7)) if m.group(3) == "*" else sorted({int(d) for d in m.group(3).split(",")})
    return {"days": days, "time": f"{int(m.group(2)):02d}:{int(m.group(1)):02d}"}


def summary(schedule_type: str, cron: str, tz: str) -> str:
    """One plain sentence describing the schedule, e.g. "Mondays and Thursdays at 09:00"."""
    if schedule_type != "custom":
        return PRESET_SUMMARY.get(schedule_type, "Off")
    f = days_from_cron(cron)
    if not f:
        return "Custom schedule"
    days = f["days"]
    if len(days) == 7:
        when = "Every day"
    elif days == [1, 2, 3, 4, 5]:
        when = "Weekdays"
    elif days == [0, 6]:
        when = "Weekends"
    else:
        names = [DAY_NAMES[d] + "s" for d in days]
        when = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"{when} at {f['time']}"


def validate_cron(expr: str) -> str | None:
    if not croniter.is_valid(expr or ""):
        return "Choose the days and time for automatic updates."
    it = croniter(expr, datetime(2026, 1, 1))
    runs = [it.get_next(datetime) for _ in range(6)]
    gap = min((b - a for a, b in zip(runs, runs[1:])), default=timedelta(days=1))
    if gap < timedelta(minutes=settings.min_custom_interval_minutes):
        return f"Automatic updates can run at most every {settings.min_custom_interval_minutes} minutes."
    return None


def next_run(schedule_type: str, cron: str, after: datetime, tz: str = "UTC") -> datetime | None:
    """Next run after `after` (naive UTC in, naive UTC out)."""
    if schedule_type in INTERVALS:
        return after + INTERVALS[schedule_type]
    if schedule_type == "custom" and croniter.is_valid(cron or ""):
        local = after.replace(tzinfo=timezone.utc).astimezone(zone(tz))
        return croniter(cron, local).get_next(datetime).astimezone(timezone.utc).replace(tzinfo=None)
    return None
