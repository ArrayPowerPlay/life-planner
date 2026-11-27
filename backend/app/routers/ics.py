"""Read-only iCalendar (.ics) feed so phone / Google calendars can subscribe.

The feed is public but protected by a secret token derived from
``SECRET_KEY`` (calendar apps cannot send our session cookie). Changing
``SECRET_KEY`` revokes old feed URLs.
"""

import hashlib
import hmac
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.config import get_settings
from app.db import get_db
from app.models import Event, ImportantDate
from app.services.clock import today_local
from app.services.recurrence import important_date_in_range

public_router = APIRouter(tags=["ics"])
private_router = APIRouter(tags=["ics"])

LUNAR_YEARS_AHEAD = 3


def feed_token() -> str:
    """Secret token identifying the calendar feed."""
    key = get_settings().secret_key.encode()
    return hmac.new(key, b"ics-feed", hashlib.sha256).hexdigest()[:32]


def _esc(text: str) -> str:
    """Escape text per RFC 5545."""
    return text.replace("\\", "\\\\").replace(";", r"\;").replace(",", "\\,").replace("\n", "\\n")


def _dt(d: datetime) -> str:
    """Local datetime in iCalendar basic format."""
    return d.strftime("%Y%m%dT%H%M%S")


def _fold(line: str) -> str:
    """Fold long lines at 74 octets as required by RFC 5545."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > 74:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def build_ics(db: Session) -> str:
    """Render every event and important date as an iCalendar document."""
    tz = get_settings().timezone
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")  # DTSTAMP must be UTC
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Life Planner//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Life Planner", f"X-WR-TIMEZONE:{tz}"]
    for ev in db.scalars(select(Event)).all():
        lines += ["BEGIN:VEVENT", f"UID:event-{ev.id}@life-planner", f"DTSTAMP:{stamp}", f"SUMMARY:{_esc(ev.title)}"]
        if ev.all_day:
            lines += [f"DTSTART;VALUE=DATE:{ev.start:%Y%m%d}", f"DTEND;VALUE=DATE:{ev.end:%Y%m%d}"]
        else:
            lines += [f"DTSTART;TZID={tz}:{_dt(ev.start)}", f"DTEND;TZID={tz}:{_dt(ev.end)}"]
        if ev.note:
            lines.append(f"DESCRIPTION:{_esc(ev.note)}")
        if ev.rrule:
            rule = ev.rrule
            if ev.rrule_until:
                rule += f";UNTIL={ev.rrule_until:%Y%m%d}T235959"
            lines.append(f"RRULE:{rule}")
            for s in ev.skip_dates or []:
                d = date.fromisoformat(s)
                if ev.all_day:
                    lines.append(f"EXDATE;VALUE=DATE:{d:%Y%m%d}")
                else:
                    lines.append(f"EXDATE;TZID={tz}:{_dt(datetime.combine(d, ev.start.time()))}")
        if ev.remind_before_min is not None:
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(ev.title)}",
                      f"TRIGGER:-PT{ev.remind_before_min}M", "END:VALARM"]
        lines.append("END:VEVENT")
    today = today_local()
    for item in db.scalars(select(ImportantDate)).all():
        if item.yearly and item.lunar:
            # Lunar anniversaries cannot be expressed as an RRULE: list the next few years.
            dates = important_date_in_range(item, today - timedelta(days=366),
                                            today + timedelta(days=366 * LUNAR_YEARS_AHEAD))
        else:
            dates = [item.date]
        for i, d in enumerate(dates):
            lines += ["BEGIN:VEVENT", f"UID:date-{item.id}-{i}@life-planner", f"DTSTAMP:{stamp}",
                      f"SUMMARY:★ {_esc(item.title)}", f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
                      f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}"]
            if item.yearly and not item.lunar:
                lines.append("RRULE:FREQ=YEARLY")
            if item.note:
                lines.append(f"DESCRIPTION:{_esc(item.note)}")
            lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


@public_router.get("/calendar.ics")
def calendar_feed(token: str = Query(...), db: Session = Depends(get_db)) -> Response:
    """The subscribable feed (token-protected, no cookie needed)."""
    if not hmac.compare_digest(token, feed_token()):
        raise HTTPException(404, "Not found")
    return Response(build_ics(db), media_type="text/calendar; charset=utf-8")


@private_router.get("/calendar/feed-url", dependencies=[Depends(require_auth)])
def feed_url(request: Request) -> dict:
    """URL to paste into Google Calendar / Apple Calendar ("subscribe by URL")."""
    return {"url": str(request.base_url).rstrip("/") + f"/api/calendar.ics?token={feed_token()}"}
