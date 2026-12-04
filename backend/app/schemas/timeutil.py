"""UTC timestamp handling for canonical records (M3)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Tuple


class TimestampError(ValueError):
    """Raised when a timestamp cannot be interpreted unambiguously."""


def parse_timestamp(value, assume_tz: Optional[timezone] = None) -> Tuple[datetime, bool]:
    """Parse an ISO-8601 string/datetime into an aware UTC datetime.

    Returns ``(utc_datetime, tz_was_assumed)``. A timestamp with no offset is
    rejected unless the caller passes ``assume_tz`` (e.g. because the request
    explicitly asked the provider for ``timezone=UTC``). Epoch numbers and
    date-only strings are rejected as ambiguous.
    """
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise TimestampError("timestamp is empty")
        if len(text) < 16:
            raise TimestampError(f"timestamp {text!r} has no time-of-day component")
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise TimestampError(f"timestamp {text!r} is not valid ISO-8601") from exc
    else:
        raise TimestampError(f"unsupported timestamp type {type(value).__name__}")

    assumed = False
    if dt.tzinfo is None or dt.utcoffset() is None:
        if assume_tz is None:
            raise TimestampError("timestamp has no timezone offset and none may be assumed")
        dt = dt.replace(tzinfo=assume_tz)
        assumed = True
    return dt.astimezone(timezone.utc), assumed


def to_utc_iso(dt: datetime) -> str:
    """Format an aware datetime as ``YYYY-MM-DDTHH:MM:SSZ`` (UTC)."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
