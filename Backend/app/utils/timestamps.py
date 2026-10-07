"""Maruti FabriScan - Timezone-aware Timestamp Utilities.
Ensures all internal representations are UTC while supporting plant-local (IST UTC+05:30) reporting.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional

# Indian Standard Time (IST) offset +05:30 as specified by SRS FR-VND-01
IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30))


def now_utc() -> datetime:
    """Returns the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def now_ist() -> datetime:
    """Returns the current timezone-aware IST datetime."""
    return datetime.now(IST_TIMEZONE)


def to_utc(dt: datetime) -> datetime:
    """Ensures a datetime is timezone-aware and converted to UTC."""
    if dt.tzinfo is None:
        # Assume naive datetime is in UTC
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_ist(dt: datetime) -> datetime:
    """Converts a datetime to Indian Standard Time (UTC+05:30)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST_TIMEZONE)


def format_iso(dt: Optional[datetime]) -> Optional[str]:
    """Formats datetime to ISO-8601 string."""
    if dt is None:
        return None
    return to_utc(dt).isoformat()


def format_display_ist(dt: Optional[datetime]) -> str:
    """Formats datetime to human-readable IST string for PDF reports and shop-floor displays."""
    if dt is None:
        return "N/A"
    ist_dt = to_ist(dt)
    return ist_dt.strftime("%Y-%m-%d %H:%M:%S IST")
