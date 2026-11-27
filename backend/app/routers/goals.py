"""Goals for a day / week / month / year.

A goal is either a simple checkbox (no ``target_value``) or measurable
(``current_value`` out of ``target_value`` + ``unit``). Measurable goals switch
to ``done`` automatically when the target is reached. A goal may optionally be
linked to a parent goal of a longer period (e.g. a week goal serving a month
goal).
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Goal
from app.services.periods import PERIODS, PeriodKind, next_period_start, period_end, period_start

router = APIRouter(prefix="/goals", tags=["goals"])

_STATUSES = {"active", "done", "dropped"}


class GoalIn(BaseModel):
    """Create payload. ``date`` may be any day inside the wanted period."""

    title: str = Field(min_length=1, max_length=200)
    note: str = ""
    period: PeriodKind
    date: date
    target_value: float | None = Field(default=None, gt=0)
    current_value: float = Field(default=0, ge=0)
    unit: str = Field(default="", max_length=30)
    parent_id: int | None = None


class GoalPatch(BaseModel):
    """Partial update; only fields that are sent are changed."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    note: str | None = None
    target_value: float | None = Field(default=None, gt=0)
    clear_target: bool = False
    current_value: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=30)
    status: str | None = None
    parent_id: int | None = None
    clear_parent: bool = False


class GoalOut(BaseModel):
    """A goal with its computed progress (0–1)."""

    id: int
    title: str
    note: str
    period: str
    period_start: date
    period_end: date
    target_value: float | None
    current_value: float
    unit: str
    status: str
    progress: float
    parent_id: int | None


def goal_out(g: Goal) -> GoalOut:
    """Serialize a goal and compute its progress."""
    if g.target_value:
        progress = min(1.0, g.current_value / g.target_value)
    else:
        progress = 1.0 if g.status == "done" else 0.0
    return GoalOut(
        id=g.id,
        title=g.title,
        note=g.note,
        period=g.period,
        period_start=g.period_start,
        period_end=period_end(g.period, g.period_start),  # type: ignore[arg-type]
        target_value=g.target_value,
        current_value=g.current_value,
        unit=g.unit,
        status=g.status,
        progress=round(progress, 3),
        parent_id=g.parent_id,
    )


def goals_for_date(db: Session, d: date, period: PeriodKind | None = None) -> list[Goal]:
    """Return goals of the periods (all four, or just ``period``) that contain ``d``."""
    kinds = [period] if period else list(PERIODS)
    out: list[Goal] = []
    for k in kinds:
        out.extend(
            db.scalars(
                select(Goal)
                .where(Goal.period == k, Goal.period_start == period_start(k, d))
                .order_by(Goal.id)
            ).all()
        )
    return out


def _sync_status(g: Goal) -> None:
    """Mark measurable goals done/active according to their progress."""
    if g.target_value and g.status != "dropped":
        g.status = "done" if g.current_value >= g.target_value else "active"


def _check_parent(db: Session, period: str, parent_id: int | None, self_id: int | None) -> None:
    """Ensure a parent goal exists and belongs to a longer period."""
    if parent_id is None:
        return
    parent = db.get(Goal, parent_id)
    if parent is None or parent_id == self_id:
        raise HTTPException(400, "Invalid parent goal")
    if PERIODS.index(parent.period) <= PERIODS.index(period):  # type: ignore[arg-type]
        raise HTTPException(400, "Parent goal must belong to a longer period")


def _get(db: Session, goal_id: int) -> Goal:
    """Load a goal or raise 404."""
    g = db.get(Goal, goal_id)
    if g is None:
        raise HTTPException(404, "Goal not found")
    return g


@router.get("", response_model=list[GoalOut])
def list_goals(
    date_: date = Query(alias="date"),
    period: PeriodKind | None = None,
    db: Session = Depends(get_db),
) -> list[GoalOut]:
    """List goals of the period(s) containing ``date``."""
    return [goal_out(g) for g in goals_for_date(db, date_, period)]


@router.post("", response_model=GoalOut, status_code=201)
def create_goal(body: GoalIn, db: Session = Depends(get_db)) -> GoalOut:
    """Create a goal in the period containing ``body.date``."""
    _check_parent(db, body.period, body.parent_id, None)
    g = Goal(
        title=body.title,
        note=body.note,
        period=body.period,
        period_start=period_start(body.period, body.date),
        target_value=body.target_value,
        current_value=body.current_value,
        unit=body.unit,
        status="active",
        parent_id=body.parent_id,
    )
    _sync_status(g)
    db.add(g)
    db.commit()
    return goal_out(g)


@router.patch("/{goal_id}", response_model=GoalOut)
def update_goal(goal_id: int, body: GoalPatch, db: Session = Depends(get_db)) -> GoalOut:
    """Update some fields of a goal."""
    g = _get(db, goal_id)
    data = body.model_dump(exclude_unset=True)
    if "status" in data and data["status"] not in _STATUSES:
        raise HTTPException(400, "Invalid status")
    if data.get("parent_id") is not None:
        _check_parent(db, g.period, data["parent_id"], g.id)
    for k in ("title", "note", "target_value", "current_value", "unit", "status", "parent_id"):
        if data.get(k) is not None:
            setattr(g, k, data[k])
    if body.clear_target:
        g.target_value = None
    if body.clear_parent:
        g.parent_id = None
    if "status" not in data:
        _sync_status(g)
    db.commit()
    return goal_out(g)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(goal_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a goal (children keep existing, unlinked)."""
    db.delete(_get(db, goal_id))
    db.commit()


@router.post("/{goal_id}/carry-over", response_model=GoalOut, status_code=201)
def carry_over(goal_id: int, db: Session = Depends(get_db)) -> GoalOut:
    """Copy a goal into the next period.

    For measurable goals only the remaining amount is carried over.
    """
    g = _get(db, goal_id)
    remaining = None
    if g.target_value:
        remaining = max(g.target_value - g.current_value, 0) or g.target_value
    nxt = Goal(
        title=g.title,
        note=g.note,
        period=g.period,
        period_start=next_period_start(g.period, g.period_start),  # type: ignore[arg-type]
        target_value=remaining,
        current_value=0,
        unit=g.unit,
        status="active",
        parent_id=None,
    )
    db.add(nxt)
    db.commit()
    return goal_out(nxt)
