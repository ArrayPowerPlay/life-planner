"""Gym endpoints: exercise library, programs, workout logging and analytics.

Rule-based analytics live in ``app.services.gym_analytics``; LLM-powered
features live in ``app.routers.ai``.
"""

import datetime as dt
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import (
    Exercise,
    Program,
    ProgramDay,
    ProgramExercise,
    WorkoutSession,
    WorkoutSet,
)
from app.services import gym_analytics as ga
from app.services.clock import today_local
from app.services.exercise_library import MUSCLE_GROUPS

router = APIRouter(prefix="/gym", tags=["gym"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class ExerciseIn(BaseModel):
    """Create/update payload for a custom exercise."""

    name: str = Field(min_length=1, max_length=120)
    name_vi: str = Field(default="", max_length=120)
    muscle_group: str
    secondary: list[str] = []
    equipment: str = Field(default="", max_length=30)
    is_compound: bool = False
    is_lower_body: bool = False
    notes: str = ""

    @field_validator("muscle_group")
    @classmethod
    def _muscle(cls, v: str) -> str:
        """Only known muscle groups are allowed."""
        if v not in MUSCLE_GROUPS:
            raise ValueError(f"unknown muscle group {v}")
        return v

    @field_validator("secondary")
    @classmethod
    def _secondary(cls, v: list[str]) -> list[str]:
        """Secondary muscles must be known groups too (duplicates removed)."""
        bad = [m for m in v if m not in MUSCLE_GROUPS]
        if bad:
            raise ValueError(f"unknown muscle groups {bad}")
        return list(dict.fromkeys(v))


class ExerciseOut(ExerciseIn):
    """An exercise from the library."""

    id: int
    custom: bool


class ProgramExerciseIn(BaseModel):
    """A planned exercise. ``id`` is sent back when editing an existing row."""

    id: int | None = None
    exercise_id: int
    sets: int = Field(default=3, ge=1, le=20)
    reps_min: int = Field(default=8, ge=1, le=100)
    reps_max: int = Field(default=12, ge=1, le=100)
    weight: float = Field(default=0, ge=0, le=1000)
    rest_sec: int = Field(default=90, ge=0, le=900)
    note: str = ""

    @field_validator("reps_max")
    @classmethod
    def _range(cls, v: int, info) -> int:
        """``reps_max`` is raised to ``reps_min`` if smaller."""
        return max(v, info.data.get("reps_min", v))


class ProgramDayIn(BaseModel):
    """A training day. ``weekday``: 0=Mon … 6=Sun, or None for rotation."""

    id: int | None = None
    name: str = Field(min_length=1, max_length=80)
    weekday: int | None = Field(default=None, ge=0, le=6)
    exercises: list[ProgramExerciseIn] = []


class ProgramIn(BaseModel):
    """Create/update payload for a whole program."""

    name: str = Field(min_length=1, max_length=120)
    note: str = ""
    days_per_week: int = Field(default=3, ge=1, le=7)
    days: list[ProgramDayIn] = []


class ProgramExerciseOut(ProgramExerciseIn):
    """A planned exercise with its library entry."""

    id: int
    exercise: ExerciseOut


class ProgramDayOut(BaseModel):
    """A training day with its exercises."""

    id: int
    name: str
    weekday: int | None
    order: int
    exercises: list[ProgramExerciseOut]


class ProgramOut(BaseModel):
    """A full program."""

    id: int
    name: str
    note: str
    active: bool
    days_per_week: int
    days: list[ProgramDayOut]


class SetOut(BaseModel):
    """One set in a workout session."""

    id: int
    exercise_id: int
    set_index: int
    reps: int
    weight: float
    rpe: float | None
    done: bool
    planned_reps: int | None
    planned_reps_max: int | None
    planned_weight: float | None


class SessionExerciseOut(BaseModel):
    """Sets of one exercise in a session, with context for the logger UI."""

    exercise: ExerciseOut
    rest_sec: int
    note: str
    sets: list[SetOut]
    previous: list[dict]  # [{reps, weight}] from the last session with this exercise


class SessionOut(BaseModel):
    """A workout session grouped by exercise, with plan adherence."""

    id: int
    date: date
    program_day_id: int | None
    program_day_name: str | None
    note: str
    finished: bool
    exercises: list[SessionExerciseOut]
    adherence: dict


class SessionSummary(BaseModel):
    """Compact session row for history lists."""

    id: int
    date: date
    program_day_name: str | None
    finished: bool
    done_sets: int
    volume_kg: float
    adherence_percent: float | None


class SessionCreate(BaseModel):
    """Start a session; prefilled from ``program_day_id`` when given."""

    date: dt.date | None = None
    program_day_id: int | None = None


class SessionPatch(BaseModel):
    """Partial session update."""

    date: dt.date | None = None
    note: str | None = None
    finished: bool | None = None


class SetCreate(BaseModel):
    """Add a set (extra work or an extra exercise) to a session."""

    exercise_id: int
    reps: int = Field(default=0, ge=0, le=1000)
    weight: float = Field(default=0, ge=0, le=1000)
    done: bool = False


class SwapIn(BaseModel):
    """Replace one exercise of a session by another (e.g. machine busy)."""

    from_exercise_id: int
    to_exercise_id: int


class SetPatch(BaseModel):
    """Partial update of a set."""

    reps: int | None = Field(default=None, ge=0, le=1000)
    weight: float | None = Field(default=None, ge=0, le=1000)
    rpe: float | None = Field(default=None, ge=1, le=10)
    done: bool | None = None


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------


def exercise_out(ex: Exercise) -> ExerciseOut:
    """Serialize a library exercise."""
    return ExerciseOut(
        id=ex.id,
        name=ex.name,
        name_vi=ex.name_vi,
        muscle_group=ex.muscle_group,
        secondary=ex.secondary or [],
        equipment=ex.equipment,
        is_compound=ex.is_compound,
        is_lower_body=ex.is_lower_body,
        notes=ex.notes,
        custom=ex.custom,
    )


def program_out(p: Program) -> ProgramOut:
    """Serialize a program with nested days and exercises."""
    return ProgramOut(
        id=p.id,
        name=p.name,
        note=p.note,
        active=p.active,
        days_per_week=p.days_per_week,
        days=[day_out(d) for d in p.days],
    )


def day_out(d: ProgramDay) -> ProgramDayOut:
    """Serialize a program day."""
    return ProgramDayOut(
        id=d.id,
        name=d.name,
        weekday=d.weekday,
        order=d.order,
        exercises=[
            ProgramExerciseOut(
                id=pe.id,
                exercise_id=pe.exercise_id,
                sets=pe.sets,
                reps_min=pe.reps_min,
                reps_max=pe.reps_max,
                weight=pe.weight,
                rest_sec=pe.rest_sec,
                note=pe.note,
                exercise=exercise_out(pe.exercise),
            )
            for pe in d.exercises
        ],
    )


def _load_session(db: Session, session_id: int) -> WorkoutSession:
    """Load a session with sets, exercises and program day, or raise 404."""
    s = db.scalars(
        select(WorkoutSession)
        .where(WorkoutSession.id == session_id)
        .options(
            selectinload(WorkoutSession.sets).selectinload(WorkoutSet.exercise),
            selectinload(WorkoutSession.program_day)
            .selectinload(ProgramDay.exercises)
            .selectinload(ProgramExercise.exercise),
        )
    ).first()
    if s is None:
        raise HTTPException(404, "Session not found")
    return s


def _previous_sets(db: Session, exercise_id: int, before: date, exclude_session: int) -> list[dict]:
    """Done sets of ``exercise_id`` from the most recent earlier session."""
    last_session_id = db.scalar(
        select(WorkoutSession.id)
        .join(WorkoutSet)
        .where(
            WorkoutSet.exercise_id == exercise_id,
            WorkoutSet.done.is_(True),
            WorkoutSession.date <= before,
            WorkoutSession.id != exclude_session,
        )
        .order_by(WorkoutSession.date.desc(), WorkoutSession.id.desc())
        .limit(1)
    )
    if last_session_id is None:
        return []
    rows = db.scalars(
        select(WorkoutSet)
        .where(
            WorkoutSet.session_id == last_session_id,
            WorkoutSet.exercise_id == exercise_id,
            WorkoutSet.done.is_(True),
        )
        .order_by(WorkoutSet.set_index, WorkoutSet.id)
    ).all()
    return [{"reps": r.reps, "weight": r.weight} for r in rows]


def session_out(db: Session, s: WorkoutSession) -> SessionOut:
    """Serialize a session grouped by exercise (in first-appearance order)."""
    plan = {pe.exercise_id: pe for pe in (s.program_day.exercises if s.program_day else [])}
    groups: dict[int, list[WorkoutSet]] = {}
    for st in sorted(s.sets, key=lambda x: (x.id,)):
        groups.setdefault(st.exercise_id, []).append(st)
    exercises: list[SessionExerciseOut] = []
    for ex_id, sets in groups.items():
        pe = plan.get(ex_id)
        exercises.append(
            SessionExerciseOut(
                exercise=exercise_out(sets[0].exercise),
                rest_sec=pe.rest_sec if pe else 90,
                note=pe.note if pe else "",
                sets=[
                    SetOut(
                        id=x.id,
                        exercise_id=x.exercise_id,
                        set_index=x.set_index,
                        reps=x.reps,
                        weight=x.weight,
                        rpe=x.rpe,
                        done=x.done,
                        planned_reps=x.planned_reps,
                        planned_reps_max=x.planned_reps_max,
                        planned_weight=x.planned_weight,
                    )
                    for x in sorted(sets, key=lambda x: (x.set_index, x.id))
                ],
                previous=_previous_sets(db, ex_id, s.date, s.id),
            )
        )
    return SessionOut(
        id=s.id,
        date=s.date,
        program_day_id=s.program_day_id,
        program_day_name=s.program_day.name if s.program_day else None,
        note=s.note,
        finished=s.finished,
        exercises=exercises,
        adherence=ga.adherence_dict(s),
    )


def _program(db: Session, program_id: int) -> Program:
    """Load a program with all nested rows, or raise 404."""
    p = db.scalars(
        select(Program)
        .where(Program.id == program_id)
        .options(
            selectinload(Program.days)
            .selectinload(ProgramDay.exercises)
            .selectinload(ProgramExercise.exercise)
        )
    ).first()
    if p is None:
        raise HTTPException(404, "Program not found")
    return p


def _check_exercises_exist(db: Session, body: ProgramIn) -> None:
    """Raise 400 if the program references unknown exercise ids."""
    ids = {pe.exercise_id for d in body.days for pe in d.exercises}
    if not ids:
        return
    found = set(db.scalars(select(Exercise.id).where(Exercise.id.in_(ids))).all())
    missing = ids - found
    if missing:
        raise HTTPException(400, f"Unknown exercise ids: {sorted(missing)}")


def apply_program(db: Session, p: Program, body: ProgramIn) -> None:
    """Write ``body`` into ``p``, updating rows that keep their id.

    Days/exercises sent with an existing ``id`` are updated in place (so
    workout history stays linked to them); others are created; rows not sent
    are deleted.
    """
    p.name, p.note, p.days_per_week = body.name, body.note, body.days_per_week
    old_days = {d.id: d for d in p.days}
    new_days: list[ProgramDay] = []
    for di, dbody in enumerate(body.days):
        day = old_days.get(dbody.id) if dbody.id else None
        if day is None:
            day = ProgramDay(name=dbody.name)
        day.name, day.weekday, day.order = dbody.name, dbody.weekday, di
        old_ex = {pe.id: pe for pe in day.exercises}
        new_ex: list[ProgramExercise] = []
        for ei, ebody in enumerate(dbody.exercises):
            pe = old_ex.get(ebody.id) if ebody.id else None
            if pe is None:
                pe = ProgramExercise(exercise_id=ebody.exercise_id)
            for k in ("exercise_id", "sets", "reps_min", "reps_max", "weight", "rest_sec", "note"):
                setattr(pe, k, getattr(ebody, k))
            pe.order = ei
            new_ex.append(pe)
        day.exercises = new_ex
        new_days.append(day)
    p.days = new_days


# ---------------------------------------------------------------------------
# Exercise library
# ---------------------------------------------------------------------------


@router.get("/muscle-groups")
def muscle_groups() -> list[str]:
    """List the supported muscle groups (keys translated by the UI)."""
    return MUSCLE_GROUPS


@router.get("/exercises", response_model=list[ExerciseOut])
def list_exercises(
    muscle: str | None = None, q: str | None = None, db: Session = Depends(get_db)
) -> list[ExerciseOut]:
    """List library exercises, optionally filtered by muscle group and text."""
    stmt = select(Exercise).order_by(Exercise.muscle_group, Exercise.is_compound.desc(), Exercise.name)
    if muscle:
        stmt = stmt.where(Exercise.muscle_group == muscle)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Exercise.name.ilike(like) | Exercise.name_vi.ilike(like))
    return [exercise_out(e) for e in db.scalars(stmt).all()]


@router.post("/exercises", response_model=ExerciseOut, status_code=201)
def create_exercise(body: ExerciseIn, db: Session = Depends(get_db)) -> ExerciseOut:
    """Add a custom exercise to the library."""
    if db.scalar(select(Exercise.id).where(func.lower(Exercise.name) == body.name.lower())):
        raise HTTPException(409, "An exercise with this name already exists")
    ex = Exercise(**body.model_dump(), custom=True)
    db.add(ex)
    db.commit()
    return exercise_out(ex)


@router.put("/exercises/{exercise_id}", response_model=ExerciseOut)
def update_exercise(
    exercise_id: int, body: ExerciseIn, db: Session = Depends(get_db)
) -> ExerciseOut:
    """Edit an exercise (built-in ones too, e.g. to fix a translation)."""
    ex = db.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(404, "Exercise not found")
    clash = db.scalar(
        select(Exercise.id).where(
            func.lower(Exercise.name) == body.name.lower(), Exercise.id != exercise_id
        )
    )
    if clash:
        raise HTTPException(409, "An exercise with this name already exists")
    for k, v in body.model_dump().items():
        setattr(ex, k, v)
    db.commit()
    return exercise_out(ex)


@router.delete("/exercises/{exercise_id}", status_code=204)
def delete_exercise(exercise_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a custom exercise that is not used by any program or workout."""
    ex = db.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(404, "Exercise not found")
    if not ex.custom:
        raise HTTPException(400, "Built-in exercises cannot be deleted")
    used = db.scalar(
        select(ProgramExercise.id).where(ProgramExercise.exercise_id == exercise_id).limit(1)
    ) or db.scalar(select(WorkoutSet.id).where(WorkoutSet.exercise_id == exercise_id).limit(1))
    if used:
        raise HTTPException(409, "Exercise is used in a program or workout")
    db.delete(ex)
    db.commit()


@router.get("/exercises/{exercise_id}/history")
def exercise_history(exercise_id: int, db: Session = Depends(get_db)) -> dict:
    """Per-session best e1RM / top weight / volume for one exercise."""
    ex = db.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(404, "Exercise not found")
    hist = ga.exercise_history(db, exercise_id, limit=200)
    best = max(hist, key=lambda h: h["best_e1rm"], default=None)
    return {"exercise": exercise_out(ex), "history": hist, "best": best}


@router.get("/suggest", response_model=list[ExerciseOut])
def suggest_exercises(muscle: str, db: Session = Depends(get_db)) -> list[ExerciseOut]:
    """Rule-based suggestions: library exercises for ``muscle`` not yet in the plan.

    Compound movements come first. Exercises already in the active program are
    listed last.
    """
    if muscle not in MUSCLE_GROUPS:
        raise HTTPException(400, "Unknown muscle group")
    program = ga.active_program(db)
    in_plan = {pe.exercise_id for d in program.days for pe in d.exercises} if program else set()
    rows = db.scalars(select(Exercise).where(Exercise.muscle_group == muscle)).all()
    rows = sorted(rows, key=lambda e: (e.id in in_plan, not e.is_compound, e.name))
    return [exercise_out(e) for e in rows]


@router.get("/lifts")
def lifts(db: Session = Depends(get_db)) -> list[dict]:
    """Exercises that have logged history, with latest and best estimated 1RM."""
    ids = db.scalars(
        select(WorkoutSet.exercise_id).where(WorkoutSet.done.is_(True)).distinct()
    ).all()
    out = []
    for ex in db.scalars(select(Exercise).where(Exercise.id.in_(ids))).all():
        hist = ga.exercise_history(db, ex.id, limit=200)
        # Bodyweight-only work (0 kg) has no meaningful 1RM estimate.
        if not hist or max(h["best_e1rm"] for h in hist) <= 0:
            continue
        out.append(
            {
                "exercise": exercise_out(ex).model_dump(),
                "sessions": len(hist),
                "last_date": hist[-1]["date"],
                "last_e1rm": hist[-1]["best_e1rm"],
                "best_e1rm": max(h["best_e1rm"] for h in hist),
                "first_e1rm": hist[0]["best_e1rm"],
            }
        )
    out.sort(key=lambda r: r["last_date"], reverse=True)
    return out


# ---------------------------------------------------------------------------
# Programs
# ---------------------------------------------------------------------------


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(db: Session = Depends(get_db)) -> list[ProgramOut]:
    """List all programs (active first)."""
    rows = db.scalars(
        select(Program)
        .options(
            selectinload(Program.days)
            .selectinload(ProgramDay.exercises)
            .selectinload(ProgramExercise.exercise)
        )
        .order_by(Program.active.desc(), Program.id.desc())
    ).all()
    return [program_out(p) for p in rows]


@router.get("/programs/{program_id}", response_model=ProgramOut)
def get_program(program_id: int, db: Session = Depends(get_db)) -> ProgramOut:
    """Return one program."""
    return program_out(_program(db, program_id))


@router.post("/programs", response_model=ProgramOut, status_code=201)
def create_program(body: ProgramIn, db: Session = Depends(get_db)) -> ProgramOut:
    """Create a program. The first program ever created becomes active."""
    _check_exercises_exist(db, body)
    has_active = db.scalar(select(Program.id).where(Program.active.is_(True)).limit(1))
    p = Program(name=body.name, active=not has_active)
    apply_program(db, p, body)
    db.add(p)
    db.commit()
    return program_out(_program(db, p.id))


@router.put("/programs/{program_id}", response_model=ProgramOut)
def update_program(program_id: int, body: ProgramIn, db: Session = Depends(get_db)) -> ProgramOut:
    """Replace a program's content (rows keeping their ids are updated in place)."""
    _check_exercises_exist(db, body)
    p = _program(db, program_id)
    apply_program(db, p, body)
    db.commit()
    db.expire_all()
    return program_out(_program(db, program_id))


@router.delete("/programs/{program_id}", status_code=204)
def delete_program(program_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a program (workout history is kept, just unlinked)."""
    db.delete(_program(db, program_id))
    db.commit()


@router.post("/programs/{program_id}/activate", response_model=ProgramOut)
def activate_program(program_id: int, db: Session = Depends(get_db)) -> ProgramOut:
    """Make this the only active program."""
    p = _program(db, program_id)
    for other in db.scalars(select(Program).where(Program.active.is_(True))).all():
        other.active = False
    p.active = True
    db.commit()
    return program_out(p)


# ---------------------------------------------------------------------------
# Workout sessions
# ---------------------------------------------------------------------------


@router.get("/today")
def gym_today(date_: date | None = Query(default=None, alias="date"), db: Session = Depends(get_db)) -> dict:
    """What to train today: the planned program day and today's session if started."""
    d = date_ or today_local()
    program = ga.active_program(db)
    planned = ga.next_program_day(db, d)
    sess_id = db.scalar(
        select(WorkoutSession.id)
        .where(WorkoutSession.date == d)
        .order_by(WorkoutSession.id.desc())
        .limit(1)
    )
    return {
        "date": d.isoformat(),
        "program": {"id": program.id, "name": program.name} if program else None,
        "planned_day": day_out(planned).model_dump() if planned else None,
        "rest_day": bool(program and program.days and planned is None),
        "session": session_out(db, _load_session(db, sess_id)).model_dump() if sess_id else None,
        "days": [{"id": dd.id, "name": dd.name} for dd in program.days] if program else [],
    }


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions(
    limit: int = Query(default=30, ge=1, le=500), db: Session = Depends(get_db)
) -> list[SessionSummary]:
    """Recent sessions, newest first."""
    rows = db.scalars(
        select(WorkoutSession)
        .options(
            selectinload(WorkoutSession.sets).selectinload(WorkoutSet.exercise),
            selectinload(WorkoutSession.program_day),
        )
        .order_by(WorkoutSession.date.desc(), WorkoutSession.id.desc())
        .limit(limit)
    ).all()
    out = []
    for s in rows:
        adh = ga.session_adherence(s)
        done = [x for x in s.sets if x.done]
        out.append(
            SessionSummary(
                id=s.id,
                date=s.date,
                program_day_name=s.program_day.name if s.program_day else None,
                finished=s.finished,
                done_sets=len(done),
                volume_kg=round(sum(x.reps * x.weight for x in done), 1),
                adherence_percent=adh.percent if adh.planned_sets else None,
            )
        )
    return out


@router.post("/sessions", response_model=SessionOut, status_code=201)
def create_session(body: SessionCreate, db: Session = Depends(get_db)) -> SessionOut:
    """Start a session; planned sets are prefilled from the program day.

    Reps/weight are prefilled with the program target so the user only has to
    adjust and tick.
    """
    d = body.date or today_local()
    s = WorkoutSession(date=d, program_day_id=body.program_day_id)
    if body.program_day_id is not None:
        day = db.get(ProgramDay, body.program_day_id)
        if day is None:
            raise HTTPException(400, "Unknown program day")
        for pe in day.exercises:
            for i in range(pe.sets):
                s.sets.append(
                    WorkoutSet(
                        exercise_id=pe.exercise_id,
                        set_index=i,
                        reps=pe.reps_min,
                        weight=pe.weight,
                        planned_reps=pe.reps_min,
                        planned_reps_max=pe.reps_max,
                        planned_weight=pe.weight,
                    )
                )
    db.add(s)
    db.commit()
    return session_out(db, _load_session(db, s.id))


@router.get("/sessions/{session_id}", response_model=SessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)) -> SessionOut:
    """Return one session with sets grouped by exercise."""
    return session_out(db, _load_session(db, session_id))


@router.patch("/sessions/{session_id}", response_model=SessionOut)
def update_session(
    session_id: int, body: SessionPatch, db: Session = Depends(get_db)
) -> SessionOut:
    """Change a session's date, note or finished flag."""
    s = _load_session(db, session_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(s, k, v)
    db.commit()
    return session_out(db, _load_session(db, session_id))


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a session and its sets."""
    db.delete(_load_session(db, session_id))
    db.commit()


@router.post("/sessions/{session_id}/sets", response_model=SessionOut, status_code=201)
def add_set(session_id: int, body: SetCreate, db: Session = Depends(get_db)) -> SessionOut:
    """Append a set for ``exercise_id`` (an extra set or a new exercise)."""
    s = _load_session(db, session_id)
    if db.get(Exercise, body.exercise_id) is None:
        raise HTTPException(400, "Unknown exercise")
    same = [x for x in s.sets if x.exercise_id == body.exercise_id]
    last = max(same, key=lambda x: (x.set_index, x.id), default=None)
    s.sets.append(
        WorkoutSet(
            exercise_id=body.exercise_id,
            set_index=(last.set_index + 1) if last else 0,
            reps=body.reps or (last.reps if last else 0),
            weight=body.weight or (last.weight if last else 0),
            done=body.done,
        )
    )
    db.commit()
    db.expire_all()
    return session_out(db, _load_session(db, session_id))


@router.post("/sessions/{session_id}/swap", response_model=SessionOut)
def swap_exercise(session_id: int, body: SwapIn, db: Session = Depends(get_db)) -> SessionOut:
    """Move the not-yet-done sets of one exercise to another exercise.

    Planned targets are kept, so adherence still counts the sets; the
    original exercise is reported as "missed" only if none of its sets
    were done.
    """
    s = _load_session(db, session_id)
    if db.get(Exercise, body.to_exercise_id) is None:
        raise HTTPException(400, "Unknown exercise")
    moved = 0
    for st in s.sets:
        if st.exercise_id == body.from_exercise_id and not st.done:
            st.exercise_id = body.to_exercise_id
            moved += 1
    if not moved:
        raise HTTPException(400, "Nothing to swap")
    db.commit()
    db.expire_all()
    return session_out(db, _load_session(db, session_id))


@router.patch("/sets/{set_id}", response_model=SetOut)
def update_set(set_id: int, body: SetPatch, db: Session = Depends(get_db)) -> SetOut:
    """Update reps / weight / RPE / done of one set."""
    st = db.get(WorkoutSet, set_id)
    if st is None:
        raise HTTPException(404, "Set not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None or k == "rpe":
            setattr(st, k, v)
    db.commit()
    return SetOut.model_validate(st, from_attributes=True)


@router.delete("/sets/{set_id}", status_code=204)
def delete_set(set_id: int, db: Session = Depends(get_db)) -> None:
    """Delete one set."""
    st = db.get(WorkoutSet, set_id)
    if st is None:
        raise HTTPException(404, "Set not found")
    db.delete(st)
    db.commit()


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


@router.get("/weekly")
def weekly(date_: date | None = Query(default=None, alias="date"), db: Session = Depends(get_db)) -> dict:
    """Training summary of the week containing ``date`` (default: this week)."""
    return ga.weekly_summary(db, date_ or today_local())


@router.get("/weekly/history")
def weekly_history(
    weeks: int = Query(default=8, ge=1, le=52), db: Session = Depends(get_db)
) -> list[dict]:
    """Weekly summaries for the last ``weeks`` weeks, oldest first."""
    today = today_local()
    return [ga.weekly_summary(db, today - timedelta(weeks=i)) for i in range(weeks - 1, -1, -1)]


@router.get("/progression")
def progression(db: Session = Depends(get_db)) -> list[dict]:
    """Double-progression suggestion for every exercise in the active program."""
    return ga.progression_suggestions(db)


@router.post("/progression/{program_exercise_id}/apply")
def apply_progression(program_exercise_id: int, db: Session = Depends(get_db)) -> dict:
    """Apply the current suggestion to one planned exercise."""
    pe = db.get(ProgramExercise, program_exercise_id)
    if pe is None:
        raise HTTPException(404, "Planned exercise not found")
    sug = ga.suggest_for(db, pe)
    ga.apply_suggestion(db, pe, sug["next"])
    return ga.suggest_for(db, pe)
