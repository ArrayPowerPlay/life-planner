"""Current local time helpers.

All stored datetimes are naive *local* times in the configured timezone, so
"now" must always be computed through these helpers (never ``datetime.now()``).
"""

from datetime import date, datetime

from app.config import get_settings


def now_local() -> datetime:
    """Return the current naive local time in the configured timezone."""
    return datetime.now(get_settings().tz).replace(tzinfo=None, microsecond=0)


def today_local() -> date:
    """Return today's date in the configured timezone."""
    return now_local().date()
