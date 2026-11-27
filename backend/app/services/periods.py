"""Helpers for calendar periods (day / week / month / year).

A period is identified by its kind and its first day: the date itself for a
day, Monday for a week, the 1st for a month and January 1st for a year.
"""

from datetime import date, timedelta
from typing import Literal

PeriodKind = Literal["day", "week", "month", "year"]
PERIODS: tuple[PeriodKind, ...] = ("day", "week", "month", "year")


def period_start(kind: PeriodKind, d: date) -> date:
    """Return the first day of the ``kind`` period containing ``d``."""
    if kind == "day":
        return d
    if kind == "week":
        return d - timedelta(days=d.weekday())
    if kind == "month":
        return d.replace(day=1)
    if kind == "year":
        return d.replace(month=1, day=1)
    raise ValueError(kind)


def period_end(kind: PeriodKind, start: date) -> date:
    """Return the last day (inclusive) of the period beginning at ``start``."""
    return next_period_start(kind, start) - timedelta(days=1)


def next_period_start(kind: PeriodKind, start: date) -> date:
    """Return the first day of the period following the one starting at ``start``."""
    if kind == "day":
        return start + timedelta(days=1)
    if kind == "week":
        return start + timedelta(days=7)
    if kind == "month":
        return date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    if kind == "year":
        return date(start.year + 1, 1, 1)
    raise ValueError(kind)
