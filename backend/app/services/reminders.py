"""Background reminder loop.

Every ``reminder_poll_seconds`` the loop:

1. finds event occurrences whose reminder time (``start - remind_before_min``)
   fell inside the last poll window, and
2. finds important dates whose reminder day (``date - remind_days_before``) is
   today and whose 08:00 notification time has passed,

then sends a Web Push notification for each, recording it in ``ReminderLog``
so that nothing is sent twice (even across restarts).
"""

import asyncio
import logging
from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import AppSetting, Event, ImportantDate, ReminderLog
from app.services import push
from app.services.clock import now_local
from app.services.recurrence import expand_event, important_date_in_range

log = logging.getLogger(__name__)

IMPORTANT_DATE_NOTIFY_AT = time(8, 0)
# On startup, look this far back so reminders due during a short restart are not lost.
STARTUP_GRACE = timedelta(minutes=5)

_TEXT = {
    "vi": {"starts_in": "Bắt đầu lúc {t}", "now": "Đến giờ rồi!", "date_in": "Còn {n} ngày", "today": "Hôm nay"},
    "en": {"starts_in": "Starts at {t}", "now": "It's time!", "date_in": "In {n} days", "today": "Today"},
}


def _lang(db: Session) -> str:
    """Return the user's UI language ("vi" or "en") for notification texts."""
    row = db.get(AppSetting, "language")
    return row.value if row and row.value in _TEXT else "vi"


def _claim(db: Session, kind: str, ref_id: int, occurrence: datetime) -> bool:
    """Record that a reminder is being sent. Returns False if it was already sent."""
    db.add(ReminderLog(kind=kind, ref_id=ref_id, occurrence=occurrence))
    try:
        db.commit()
        return True
    except IntegrityError:
        db.rollback()
        return False


def check_event_reminders(db: Session, since: datetime, until: datetime) -> int:
    """Send reminders whose fire time is in ``(since, until]``. Returns count sent."""
    texts = _TEXT[_lang(db)]
    sent = 0
    events = db.scalars(select(Event).where(Event.remind_before_min.is_not(None))).all()
    for ev in events:
        lead = timedelta(minutes=ev.remind_before_min or 0)
        # Occurrences starting in (since + lead, until + lead] fire in (since, until].
        for occ in expand_event(ev, since + lead, until + lead + timedelta(seconds=1)):
            fire_at = occ.start - lead
            if not (since < fire_at <= until) or occ.done:
                continue
            if not _claim(db, "event", ev.id, occ.start):
                continue
            body = texts["now"] if lead.total_seconds() == 0 else texts["starts_in"].format(
                t=occ.start.strftime("%H:%M")
            )
            if ev.note:
                body += f" — {ev.note[:120]}"
            push.send_to_all(db, ev.title, body, url="/", tag=f"event-{ev.id}")
            sent += 1
    return sent


def check_important_date_reminders(db: Session, now: datetime) -> int:
    """Send reminders for important dates due today (after 08:00). Returns count sent."""
    if now.time() < IMPORTANT_DATE_NOTIFY_AT:
        return 0
    texts = _TEXT[_lang(db)]
    sent = 0
    items = db.scalars(
        select(ImportantDate).where(ImportantDate.remind_days_before.is_not(None))
    ).all()
    today = now.date()
    for item in items:
        lead = item.remind_days_before or 0
        target = today + timedelta(days=lead)
        for d in important_date_in_range(item, target, target):
            if not _claim(db, "important_date", item.id, datetime.combine(d, time.min)):
                continue
            body = texts["today"] if lead == 0 else texts["date_in"].format(n=lead)
            push.send_to_all(db, item.title, body, url="/calendar", tag=f"date-{item.id}")
            sent += 1
    return sent


async def reminder_loop(stop: asyncio.Event) -> None:
    """Run reminder checks forever until ``stop`` is set.

    The blocking DB / HTTP work runs in a worker thread so the event loop
    serving API requests is never blocked.
    """
    interval = get_settings().reminder_poll_seconds
    last = now_local() - STARTUP_GRACE
    log.info("Reminder loop started (every %ss)", interval)
    while not stop.is_set():
        current = now_local()
        try:
            await asyncio.to_thread(_run_once, last, current)
        except Exception:  # keep the loop alive whatever happens
            log.exception("Reminder check failed")
        last = current
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            pass


def _run_once(since: datetime, until: datetime) -> None:
    """Perform one reminder check in its own DB session."""
    with SessionLocal() as db:
        n = check_event_reminders(db, since, until)
        n += check_important_date_reminders(db, until)
        if n:
            log.info("Sent %d reminder(s)", n)
