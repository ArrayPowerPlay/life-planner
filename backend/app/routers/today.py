"""The "Today" dashboard: schedule, goals, important dates and gym in one call."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.routers import events as events_router
from app.routers import goals as goals_router
from app.routers import gym as gym_router
from app.routers import important_dates as dates_router
from app.services import gym_analytics as ga
from app.services.clock import today_local
from app.services.lunar import solar_to_lunar

router = APIRouter(tags=["today"])

UPCOMING_DAYS = 30


@router.get("/today")
def today(date_: date | None = Query(default=None, alias="date"), db: Session = Depends(get_db)) -> dict:
    """Everything the user needs for one day."""
    d = date_ or today_local()
    ld = solar_to_lunar(d)
    occ = events_router.occurrences_between(db, d, d)
    return {
        "date": d.isoformat(),
        "lunar": {"day": ld.day, "month": ld.month, "year": ld.year, "leap": ld.leap},
        "events": [events_router.occurrence_out(o).model_dump(mode="json") for o in occ],
        "goals": [goals_router.goal_out(g).model_dump(mode="json") for g in goals_router.goals_for_date(db, d)],
        "important_today": [
            o.model_dump(mode="json") for o in dates_router.occurrences_between(db, d, d)
        ],
        "important_upcoming": [
            o.model_dump(mode="json")
            for o in dates_router.occurrences_between(
                db, d + timedelta(days=1), d + timedelta(days=UPCOMING_DAYS)
            )
        ],
        "gym": gym_router.gym_today(d, db),
        "gym_week": ga.weekly_summary(db, d),
    }
