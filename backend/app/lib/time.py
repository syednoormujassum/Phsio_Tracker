from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.errors import AppError


def utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_instant(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Date-time values must include a time-zone offset.")
    return parsed.astimezone(UTC)


def local_date_to_utc(value: date, time_zone: str) -> datetime:
    return datetime.combine(value, time.min, tzinfo=ZoneInfo(time_zone)).astimezone(UTC)


def get_week_bounds(week_start_local: str, time_zone: str) -> dict[str, str]:
    try:
        start = date.fromisoformat(week_start_local)
        if start.isoformat() != week_start_local or start.weekday() != 0:
            raise ValueError
    except ValueError as error:
        raise ValueError("Week start must be a valid Monday date.") from error
    end = start + timedelta(days=6)
    next_monday = start + timedelta(days=7)
    return {
        "startLocal": start.isoformat(),
        "endLocal": end.isoformat(),
        "startUtc": utc_iso(local_date_to_utc(start, time_zone)),
        "endExclusiveUtc": utc_iso(local_date_to_utc(next_monday, time_zone)),
    }


def current_week_start(now: datetime, time_zone: str) -> str:
    local_today = now.astimezone(ZoneInfo(time_zone)).date()
    return (local_today - timedelta(days=local_today.weekday())).isoformat()


def previous_week_start(now: datetime, time_zone: str) -> str:
    start = date.fromisoformat(current_week_start(now, time_zone))
    return (start - timedelta(days=7)).isoformat()


def date_filter_bounds(
    from_date: str | None,
    to_date: str | None,
    time_zone: str,
) -> list[tuple[str, str]]:
    try:
        start = date.fromisoformat(from_date) if from_date else None
        end = date.fromisoformat(to_date) if to_date else None
        if (start and start.isoformat() != from_date) or (end and end.isoformat() != to_date):
            raise ValueError
    except ValueError as error:
        raise AppError(400, "INVALID_DATE", "Date filters must be valid YYYY-MM-DD dates.") from error
    if start and end and start > end:
        raise AppError(400, "INVALID_DATE_RANGE", "The start date must not be after the end date.")
    bounds = []
    if start:
        bounds.append(("s.starts_at >= ?", utc_iso(local_date_to_utc(start, time_zone))))
    if end:
        bounds.append(
            ("s.starts_at < ?", utc_iso(local_date_to_utc(end + timedelta(days=1), time_zone)))
        )
    return bounds
