from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# The only place the default timezone is defined; will become a per-server setting
DEFAULT_TIMEZONE = "Europe/Bucharest"


def local_to_utc(local_time: datetime, tz_name: str = DEFAULT_TIMEZONE) -> str:
    """Convert a local time to a UTC string ready to save: YYYY-MM-DDTHH:MM:SS+00:00.

    A datetime without a timezone is read as local time in tz_name.
    One that already has a timezone keeps it, so it is never shifted twice.
    """
    if local_time.tzinfo is None:
        local_time = local_time.replace(tzinfo=ZoneInfo(tz_name))
    # timespec drops microseconds, so every saved value has the same length
    return local_time.astimezone(timezone.utc).isoformat(timespec="seconds")


def utc_to_local(utc_time: str, tz_name: str = DEFAULT_TIMEZONE) -> datetime:
    """Convert a saved UTC string to a local datetime ready to display."""
    return datetime.fromisoformat(utc_time).astimezone(ZoneInfo(tz_name))
