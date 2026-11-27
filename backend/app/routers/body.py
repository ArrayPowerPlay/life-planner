"""Body measurements (weight, waist) – one entry per day."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BodyMetric

router = APIRouter(prefix="/body", tags=["body"])


class BodyIn(BaseModel):
    """Values for one day (at least one measurement is required)."""

    weight_kg: float | None = Field(default=None, gt=0, lt=500)
    waist_cm: float | None = Field(default=None, gt=0, lt=300)
    note: str = Field(default="", max_length=500)


class BodyOut(BodyIn):
    """A stored measurement."""

    date: date


def body_out(m: BodyMetric) -> BodyOut:
    """Serialize a measurement."""
    return BodyOut(date=m.date, weight_kg=m.weight_kg, waist_cm=m.waist_cm, note=m.note)


def recent_metrics(db: Session, limit: int) -> list[BodyMetric]:
    """Return the latest ``limit`` measurements, oldest first."""
    rows = db.scalars(select(BodyMetric).order_by(BodyMetric.date.desc()).limit(limit)).all()
    return list(reversed(rows))


@router.get("", response_model=list[BodyOut])
def list_metrics(limit: int = Query(default=90, ge=1, le=1000), db: Session = Depends(get_db)) -> list[BodyOut]:
    """Latest measurements, oldest first (ready for charts)."""
    return [body_out(m) for m in recent_metrics(db, limit)]


@router.put("/{day}", response_model=BodyOut)
def upsert_metric(day: date, body: BodyIn, db: Session = Depends(get_db)) -> BodyOut:
    """Create or replace the measurement of ``day``."""
    if body.weight_kg is None and body.waist_cm is None:
        raise HTTPException(400, "Provide weight or waist")
    m = db.scalar(select(BodyMetric).where(BodyMetric.date == day))
    if m is None:
        m = BodyMetric(date=day)
        db.add(m)
    m.weight_kg, m.waist_cm, m.note = body.weight_kg, body.waist_cm, body.note
    db.commit()
    return body_out(m)


@router.delete("/{day}", status_code=204)
def delete_metric(day: date, db: Session = Depends(get_db)) -> None:
    """Delete the measurement of ``day``."""
    m = db.scalar(select(BodyMetric).where(BodyMetric.date == day))
    if m is None:
        raise HTTPException(404, "Not found")
    db.delete(m)
    db.commit()
