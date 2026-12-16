"""Date and time tools."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext


def parse_date(text: str) -> dt.datetime:
    text = text.strip()
    if text.lower() in {"today", "hoy", "now", "ahora"}:
        return dt.datetime.now()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ToolError(f"Unrecognised date '{text}'. Use YYYY-MM-DD.")


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ToolError(f"Unknown time zone '{name}' (use e.g. America/El_Salvador)") from exc


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def days_between(ctx: ToolContext, start: str, end: str) -> str:
        """Count days (and weeks) between two dates.

        Args:
            start: YYYY-MM-DD or "today".
            end: YYYY-MM-DD or "today".
        """
        days = (parse_date(end).date() - parse_date(start).date()).days
        return f"{days} days ({days / 7:.1f} weeks)"

    @reg.tool()
    def add_to_date(ctx: ToolContext, date: str, days: int = 0, weeks: int = 0,
                    hours: int = 0) -> str:
        """Add or subtract days/weeks/hours from a date.

        Args:
            date: YYYY-MM-DD or "today".
            days: Days to add (negative to subtract).
            weeks: Weeks to add.
            hours: Hours to add.
        """
        out = parse_date(date) + dt.timedelta(days=days, weeks=weeks, hours=hours)
        return out.strftime("%A %Y-%m-%d %H:%M")

    @reg.tool()
    def weekday_of(ctx: ToolContext, date: str) -> str:
        """Which day of the week a date falls on.

        Args:
            date: YYYY-MM-DD.
        """
        return parse_date(date).strftime("%A")

    @reg.tool()
    def time_in_zone(ctx: ToolContext, timezone: str) -> str:
        """Current time in a time zone.

        Args:
            timezone: IANA name, e.g. "Europe/Madrid", "Asia/Tokyo".
        """
        return dt.datetime.now(zone(timezone)).strftime("%A %Y-%m-%d %H:%M %Z")

    @reg.tool()
    def convert_timezone(ctx: ToolContext, time: str, from_zone: str, to_zone: str) -> str:
        """Convert a date-time from one time zone to another.

        Args:
            time: "YYYY-MM-DD HH:MM".
            from_zone: Source IANA zone.
            to_zone: Target IANA zone.
        """
        src = parse_date(time).replace(tzinfo=zone(from_zone))
        return src.astimezone(zone(to_zone)).strftime("%Y-%m-%d %H:%M %Z")

    @reg.tool()
    def unix_timestamp(ctx: ToolContext, date: str = "now") -> str:
        """Unix timestamp of a date (or now).

        Args:
            date: "YYYY-MM-DD HH:MM" or "now".
        """
        return str(int(parse_date(date).timestamp()))

    @reg.tool()
    def from_timestamp(ctx: ToolContext, timestamp: float) -> str:
        """Human date for a Unix timestamp (seconds or milliseconds).

        Args:
            timestamp: The timestamp.
        """
        if timestamp > 1e12:
            timestamp /= 1000
        return dt.datetime.fromtimestamp(timestamp).strftime("%A %Y-%m-%d %H:%M:%S")

    @reg.tool()
    def countdown_to(ctx: ToolContext, date: str) -> str:
        """Time left until a date (birthdays, deadlines, holidays).

        Args:
            date: "YYYY-MM-DD" or "YYYY-MM-DD HH:MM".
        """
        delta = parse_date(date) - dt.datetime.now()
        if delta.total_seconds() < 0:
            return f"That was {-delta.days} days ago."
        hours, rem = divmod(delta.seconds, 3600)
        return f"{delta.days} days, {hours} hours, {rem // 60} minutes"

    @reg.tool()
    def age_from_birthdate(ctx: ToolContext, birthdate: str) -> str:
        """Exact age and days until the next birthday.

        Args:
            birthdate: YYYY-MM-DD.
        """
        b = parse_date(birthdate).date()
        today = dt.date.today()
        age = today.year - b.year - ((today.month, today.day) < (b.month, b.day))
        nxt = b.replace(year=today.year)
        if nxt < today:
            nxt = nxt.replace(year=today.year + 1)
        return f"{age} years old; next birthday in {(nxt - today).days} days"

    @reg.tool()
    def week_number(ctx: ToolContext, date: str = "today") -> str:
        """ISO week number and day of the year.

        Args:
            date: YYYY-MM-DD or "today".
        """
        d = parse_date(date)
        return f"ISO week {d.isocalendar().week}, day {d.timetuple().tm_yday} of the year"
