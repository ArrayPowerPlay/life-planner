"""Calendar events / time blocks.

Events may recur (RRULE). Listing endpoints return *occurrences* inside a
date window so the frontend never has to understand recurrence rules.
"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Event
from app.services.recurrence import Occurrence, expand_events, validate_rrule

router = APIRouter(prefix="/events", tags=["events"])

MAX_WINDOW_DAYS = 400


class EventIn(BaseModel):
    """Create/update payload for an event."""

    title: str = Field(min_length=1, max_length=200)
    note: str = ""
    start: datetime
    end: datetime
    all_day: bool = False
    category: str = Field(default="general", max_length=40)
    rrule: str | None = Field(default=None, max_length=200)
    rrule_until: date | None = None
    remind_before_min: int | None = Field(default=None, ge=0, le=7 * 24 * 60)

    @model_validator(mode="after")
    def _check(self) -> "EventIn":
        """Ensure the time range and recurrence rule are valid."""
        self.start = self.start.replace(tzinfo=None, microsecond=0)
        self.end = self.end.replace(tzinfo=None, microsecond=0)
        if self.end <= self.start:
            raise ValueError("end must be after start")
        if self.rrule:
            self.rrule = self.rrule.strip().removeprefix("RRULE:")
            try:
                validate_rrule(self.rrule)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"invalid rrule: {exc}") from exc
            if "DTSTART" in self.rrule.upper():
                raise ValueError("rrule must not contain DTSTART")
        else:
            self.rrule = None
            self.rrule_until = None
        return self


class EventOut(EventIn):
    """A stored event."""

    id: int
    done_dates: list[str]
    skip_dates: list[str]


class OccurrenceOut(BaseModel):
    """One concrete occurrence of an event in a window."""

    key: str
    event_id: int
    title: str
    note: str
    start: datetime
    end: datetime
    all_day: bool
    category: str
    recurring: bool
    done: bool
    remind_before_min: int | None


class DoneIn(BaseModel):
    """Tick/untick one occurrence (identified by its start date)."""

    date: date
    done: bool = True


class SkipIn(BaseModel):
    """Remove a single occurrence (identified by its start date) of a series."""

    date: date


def occurrence_out(o: Occurrence) -> OccurrenceOut:
    """Convert an ``Occurrence`` into its API representation."""
    ev = o.event
    return OccurrenceOut(
        key=f"{ev.id}:{o.start.date().isoformat()}",
        event_id=ev.id,
        title=ev.title,
        note=ev.note,
        start=o.start,
        end=o.end,
        all_day=ev.all_day,
        category=ev.category,
        recurring=bool(ev.rrule),
        done=o.done,
        remind_before_min=ev.remind_before_min,
    )


def occurrences_between(db: Session, start: date, end: date) -> list[Occurrence]:
    """Return all occurrences for days in ``[start, end]`` (inclusive)."""
    ws = datetime.combine(start, datetime.min.time())
    we = datetime.combine(end + timedelta(days=1), datetime.min.time())
    # One-off events outside the window are filtered cheaply in SQL;
    # recurring ones are always expanded (their first start may be long ago).
    events = db.scalars(
        select(Event).where((Event.rrule.is_not(None)) | ((Event.start < we) & (Event.end > ws)))
    ).all()
    return expand_events(list(events), ws, we)


def _get(db: Session, event_id: int) -> Event:
    """Load an event or raise 404."""
    ev = db.get(Event, event_id)
    if ev is None:
        raise HTTPException(404, "Event not found")
    return ev


def _out(ev: Event) -> EventOut:
    """Serialize a stored event."""
    return EventOut.model_validate(
        {
            "id": ev.id,
            "title": ev.title,
            "note": ev.note,
            "start": ev.start,
            "end": ev.end,
            "all_day": ev.all_day,
            "category": ev.category,
            "rrule": ev.rrule,
            "rrule_until": ev.rrule_until,
            "remind_before_min": ev.remind_before_min,
            "done_dates": ev.done_dates or [],
            "skip_dates": ev.skip_dates or [],
        }
    )


@router.get("", response_model=list[OccurrenceOut])
def list_occurrences(
    start: date = Query(...), end: date = Query(...), db: Session = Depends(get_db)
) -> list[OccurrenceOut]:
    """List occurrences on days ``start..end`` (inclusive), sorted by time."""
    if end < start:
        raise HTTPException(400, "end before start")
    if (end - start).days > MAX_WINDOW_DAYS:
        raise HTTPException(400, "window too large")
    return [occurrence_out(o) for o in occurrences_between(db, start, end)]


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)) -> EventOut:
    """Return one stored event (with its recurrence rule)."""
    return _out(_get(db, event_id))


@router.post("", response_model=EventOut, status_code=201)
def create_event(body: EventIn, db: Session = Depends(get_db)) -> EventOut:
    """Create an event."""
    ev = Event(**body.model_dump(), done_dates=[], skip_dates=[])
    db.add(ev)
    db.commit()
    return _out(ev)


@router.put("/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventIn, db: Session = Depends(get_db)) -> EventOut:
    """Replace an event's fields (ticks and skipped dates are kept)."""
    ev = _get(db, event_id)
    for k, v in body.model_dump().items():
        setattr(ev, k, v)
    db.commit()
    return _out(ev)


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, db: Session = Depends(get_db)) -> None:
    """Delete an event and all of its occurrences."""
    db.delete(_get(db, event_id))
    db.commit()


@router.post("/{event_id}/done", response_model=EventOut)
def set_done(event_id: int, body: DoneIn, db: Session = Depends(get_db)) -> EventOut:
    """Tick or untick the occurrence that starts on ``body.date``."""
    ev = _get(db, event_id)
    key = body.date.isoformat()
    dates = set(ev.done_dates or [])
    if body.done:
        dates.add(key)
    else:
        dates.discard(key)
    ev.done_dates = sorted(dates)  # reassign so SQLAlchemy sees the change
    db.commit()
    return _out(ev)


@router.post("/{event_id}/skip", response_model=EventOut)
def skip_occurrence(event_id: int, body: SkipIn, db: Session = Depends(get_db)) -> EventOut:
    """Delete only the occurrence on ``body.date`` of a recurring event."""
    ev = _get(db, event_id)
    if not ev.rrule:
        raise HTTPException(400, "Event is not recurring; delete it instead")
    ev.skip_dates = sorted({*(ev.skip_dates or []), body.date.isoformat()})
    db.commit()
    return _out(ev)
