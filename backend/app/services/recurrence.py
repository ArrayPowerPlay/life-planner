"""Expansion of (possibly recurring) events into concrete occurrences.

An ``Event`` stores its first occurrence (``start``/``end``) and an optional
iCalendar RRULE. This module turns events into the list of occurrences that
fall inside a time window, which powers calendar views and reminders.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from dateutil.rrule import rrulestr

from app.models import Event, ImportantDate
from app.services.lunar import lunar_anniversary, solar_to_lunar


@dataclass(frozen=True)
class Occurrence:
    """One concrete occurrence of an event.

    Attributes:
        event: The source event.
        start: Start of this occurrence (naive local time).
        end: End of this occurrence.
    """

    event: Event
    start: datetime
    end: datetime

    @property
    def done(self) -> bool:
        """True when the user ticked this specific occurrence as done."""
        return self.start.date().isoformat() in (self.event.done_dates or [])


def validate_rrule(rule: str) -> None:
    """Raise ``ValueError`` if ``rule`` is not a valid RRULE string."""
    rrulestr(rule, dtstart=datetime(2000, 1, 1))


def expand_event(event: Event, window_start: datetime, window_end: datetime) -> list[Occurrence]:
    """Return occurrences of ``event`` overlapping ``[window_start, window_end)``.

    Args:
        event: Event to expand.
        window_start: Inclusive start of the window.
        window_end: Exclusive end of the window.
    """
    duration = event.end - event.start
    if not event.rrule:
        if event.start < window_end and event.end > window_start:
            return [Occurrence(event, event.start, event.end)]
        return []

    rule = rrulestr(event.rrule, dtstart=event.start)
    if event.rrule_until:
        rule = rule.replace(until=datetime.combine(event.rrule_until, time.max))
    # Include occurrences that started before the window but still overlap it.
    starts = rule.between(window_start - duration, window_end, inc=True)
    skipped = set(event.skip_dates or [])
    return [
        Occurrence(event, s, s + duration)
        for s in starts
        if s < window_end and s + duration > window_start and s.date().isoformat() not in skipped
    ]


def expand_events(
    events: list[Event], window_start: datetime, window_end: datetime
) -> list[Occurrence]:
    """Expand many events and return all occurrences sorted by start time."""
    out: list[Occurrence] = []
    for ev in events:
        out.extend(expand_event(ev, window_start, window_end))
    out.sort(key=lambda o: (o.start, o.event.id))
    return out


def important_date_in_range(item: ImportantDate, start: date, end: date) -> list[date]:
    """Return the dates on which ``item`` falls inside ``[start, end]`` (inclusive).

    Yearly items repeat on the same month/day each year (Feb 29 falls back to
    Feb 28 in non-leap years). Yearly *lunar* items repeat on the same lunar
    day/month (day 30 falls back to 29 in short months).
    """
    if not item.yearly:
        return [item.date] if start <= item.date <= end else []
    if item.lunar:
        ld = solar_to_lunar(item.date)
        out: list[date] = []
        # A lunar year overlaps two Gregorian years, so check one extra year.
        for year in range(start.year - 1, end.year + 1):
            d = lunar_anniversary(ld.day, ld.month, year)
            if start <= d <= end:
                out.append(d)
        return out
    hits: list[date] = []
    for year in range(start.year, end.year + 1):
        try:
            d = item.date.replace(year=year)
        except ValueError:  # Feb 29 on a non-leap year
            d = date(year, 2, 28)
        if start <= d <= end:
            hits.append(d)
    return hits


def day_bounds(d: date) -> tuple[datetime, datetime]:
    """Return ``(00:00 of d, 00:00 of the next day)``."""
    s = datetime.combine(d, time.min)
    return s, s + timedelta(days=1)
