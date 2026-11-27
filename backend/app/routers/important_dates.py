"""Important dates (birthdays, exams, anniversaries, Tết, giỗ...).

Items may repeat yearly on the same Gregorian or lunar day. Also exposes a
small lunar-calendar endpoint the calendar views use to print lunar dates.
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ImportantDate
from app.services.clock import today_local as _today
from app.services.lunar import solar_to_lunar
from app.services.recurrence import important_date_in_range

router = APIRouter(tags=["important-dates"])

MAX_WINDOW_DAYS = 400


class ImportantDateIn(BaseModel):
    """Create/update payload."""

    date: date
    title: str = Field(min_length=1, max_length=200)
    note: str = ""
    yearly: bool = False
    lunar: bool = False
    color: str = Field(default="accent", max_length=20)
    remind_days_before: int | None = Field(default=None, ge=0, le=60)


class ImportantDateOut(ImportantDateIn):
    """A stored item plus helpful computed fields."""

    id: int
    lunar_label: str
    next_date: date | None


class ImportantOccurrence(BaseModel):
    """One occurrence of an important date in a window."""

    id: int
    date: date
    title: str
    note: str
    color: str
    yearly: bool
    lunar: bool
    lunar_label: str
    years: int | None  # e.g. 3rd anniversary; None for one-off items


def _lunar_label(d: date) -> str:
    """Return ``"day/month"`` (with ``"N"`` suffix for leap months) for ``d``."""
    ld = solar_to_lunar(d)
    return f"{ld.day}/{ld.month}{'N' if ld.leap else ''}"


def next_occurrence(item: ImportantDate, today: date) -> date | None:
    """Return the next date (≥ today) on which ``item`` happens, if any."""
    hits = important_date_in_range(item, today, today + timedelta(days=400))
    return hits[0] if hits else None


def _out(item: ImportantDate, today: date) -> ImportantDateOut:
    """Serialize an item."""
    return ImportantDateOut(
        id=item.id,
        date=item.date,
        title=item.title,
        note=item.note,
        yearly=item.yearly,
        lunar=item.lunar,
        color=item.color,
        remind_days_before=item.remind_days_before,
        lunar_label=_lunar_label(item.date),
        next_date=next_occurrence(item, today),
    )


def occurrences_between(db: Session, start: date, end: date) -> list[ImportantOccurrence]:
    """Return every important-date occurrence in ``[start, end]`` sorted by date."""
    out: list[ImportantOccurrence] = []
    for item in db.scalars(select(ImportantDate)).all():
        for d in important_date_in_range(item, start, end):
            years = None
            if item.yearly:
                years = d.year - item.date.year
            out.append(
                ImportantOccurrence(
                    id=item.id,
                    date=d,
                    title=item.title,
                    note=item.note,
                    color=item.color,
                    yearly=item.yearly,
                    lunar=item.lunar,
                    lunar_label=_lunar_label(d),
                    years=years,
                )
            )
    out.sort(key=lambda o: (o.date, o.id))
    return out


def _get(db: Session, item_id: int) -> ImportantDate:
    """Load an item or raise 404."""
    item = db.get(ImportantDate, item_id)
    if item is None:
        raise HTTPException(404, "Important date not found")
    return item


@router.get("/important-dates", response_model=list[ImportantDateOut])
def list_items(db: Session = Depends(get_db)) -> list[ImportantDateOut]:
    """List all important dates, soonest upcoming first."""
    today = _today()
    items = [_out(i, today) for i in db.scalars(select(ImportantDate)).all()]
    items.sort(key=lambda i: (i.next_date is None, i.next_date or i.date))
    return items


@router.get("/important-dates/occurrences", response_model=list[ImportantOccurrence])
def list_occurrences(
    start: date = Query(...), end: date = Query(...), db: Session = Depends(get_db)
) -> list[ImportantOccurrence]:
    """List occurrences of all important dates in ``[start, end]``."""
    if end < start or (end - start).days > MAX_WINDOW_DAYS:
        raise HTTPException(400, "invalid window")
    return occurrences_between(db, start, end)


@router.post("/important-dates", response_model=ImportantDateOut, status_code=201)
def create_item(body: ImportantDateIn, db: Session = Depends(get_db)) -> ImportantDateOut:
    """Create an important date."""
    item = ImportantDate(**body.model_dump())
    db.add(item)
    db.commit()
    return _out(item, _today())


@router.put("/important-dates/{item_id}", response_model=ImportantDateOut)
def update_item(
    item_id: int, body: ImportantDateIn, db: Session = Depends(get_db)
) -> ImportantDateOut:
    """Replace an important date's fields."""
    item = _get(db, item_id)
    for k, v in body.model_dump().items():
        setattr(item, k, v)
    db.commit()
    return _out(item, _today())


@router.delete("/important-dates/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db)) -> None:
    """Delete an important date."""
    db.delete(_get(db, item_id))
    db.commit()


@router.get("/lunar")
def lunar_dates(start: date = Query(...), end: date = Query(...)) -> dict[str, str]:
    """Map each ISO date in ``[start, end]`` to its lunar ``"day/month"`` label."""
    if end < start or (end - start).days > MAX_WINDOW_DAYS:
        raise HTTPException(400, "invalid window")
    out: dict[str, str] = {}
    d = start
    while d <= end:
        out[d.isoformat()] = _lunar_label(d)
        d += timedelta(days=1)
    return out
