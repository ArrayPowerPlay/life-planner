"""Rule-based gym analytics (no LLM).

Provides:

* ``e1rm`` – estimated one-rep max (Epley formula).
* ``session_adherence`` – how closely a session followed the plan.
* ``weekly_summary`` – sessions vs. target, sets per muscle group, flags.
* ``progression_suggestions`` – double-progression advice per planned exercise.
* ``exercise_history`` – per-session top set / e1RM / volume for one exercise.
* ``next_program_day`` – which program day to train today.

These results are also fed to the LLM as compact context for deeper analysis.
"""

from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    BodyMetric,
    Exercise,
    Program,
    ProgramDay,
    ProgramExercise,
    WorkoutSession,
    WorkoutSet,
)
from app.services.clock import today_local

# Weekly hard-set guideline per muscle group (common hypertrophy recommendation).
WEEKLY_SETS_MIN = 10
WEEKLY_SETS_MAX = 20
SECONDARY_SET_WEIGHT = 0.5
UPPER_INCREMENT_KG = 2.5
LOWER_INCREMENT_KG = 5.0
DELOAD_FACTOR = 0.9


def e1rm(weight: float, reps: int) -> float:
    """Estimated 1-rep max using Epley: ``w * (1 + reps / 30)``; 0 if no reps."""
    if reps <= 0 or weight <= 0:
        return 0.0
    if reps == 1:
        return weight
    return round(weight * (1 + reps / 30), 1)


def week_start(d: date) -> date:
    """Return the Monday of the week containing ``d``."""
    return d - timedelta(days=d.weekday())


def active_program(db: Session) -> Program | None:
    """Return the active program with days and exercises eagerly loaded."""
    return db.scalars(
        select(Program)
        .where(Program.active.is_(True))
        .options(
            selectinload(Program.days)
            .selectinload(ProgramDay.exercises)
            .selectinload(ProgramExercise.exercise)
        )
    ).first()


@dataclass
class Adherence:
    """Plan adherence of one session.

    Attributes:
        planned_sets: Sets that had a target from the program.
        done_sets: Sets ticked as done.
        on_target_sets: Done sets meeting both planned reps and weight.
        percent: ``on_target_sets / planned_sets`` (0–100).
        missed_exercises: Names of planned exercises with no done set.
        extra_exercises: Names of done exercises that were not in the plan.
    """

    planned_sets: int = 0
    done_sets: int = 0
    on_target_sets: int = 0
    percent: float = 0.0
    missed_exercises: list[str] = field(default_factory=list)
    extra_exercises: list[str] = field(default_factory=list)


def session_adherence(session: WorkoutSession) -> Adherence:
    """Compare what was done in ``session`` against the planned targets."""
    a = Adherence()
    planned_ex: dict[int, str] = {}
    done_ex: dict[int, str] = {}
    for s in session.sets:
        name = s.exercise.name if s.exercise else str(s.exercise_id)
        is_planned = s.planned_reps is not None
        if is_planned:
            a.planned_sets += 1
            planned_ex[s.exercise_id] = name
        if s.done:
            a.done_sets += 1
            done_ex[s.exercise_id] = name
            if is_planned and s.reps >= (s.planned_reps or 0) and s.weight >= (
                s.planned_weight or 0
            ):
                a.on_target_sets += 1
    a.percent = round(100 * a.on_target_sets / a.planned_sets, 1) if a.planned_sets else 0.0
    a.missed_exercises = [n for i, n in planned_ex.items() if i not in done_ex]
    a.extra_exercises = [n for i, n in done_ex.items() if i not in planned_ex]
    return a


def _sessions_between(db: Session, start: date, end: date) -> list[WorkoutSession]:
    """Load sessions with sets+exercises for dates in ``[start, end]``."""
    return list(
        db.scalars(
            select(WorkoutSession)
            .where(WorkoutSession.date >= start, WorkoutSession.date <= end)
            .options(selectinload(WorkoutSession.sets).selectinload(WorkoutSet.exercise))
            .order_by(WorkoutSession.date)
        ).all()
    )


def weekly_summary(db: Session, any_day: date) -> dict:
    """Summarize the training week containing ``any_day``.

    Returns a dict with: ``week_start``, ``target_sessions``, ``sessions``
    (count of sessions with ≥1 done set), ``enough`` (bool), ``sets_by_muscle``
    (weighted hard sets), ``volume_kg``, ``avg_adherence`` and ``flags``
    (human-readable keys the UI translates, e.g. ``low_volume:chest``).
    """
    start = week_start(any_day)
    end = start + timedelta(days=6)
    program = active_program(db)
    target = program.days_per_week if program else 0
    sessions = _sessions_between(db, start, end)

    sets_by_muscle: dict[str, float] = defaultdict(float)
    volume = 0.0
    trained = 0
    adherences: list[float] = []
    for sess in sessions:
        done = [s for s in sess.sets if s.done]
        if not done:
            continue
        trained += 1
        adh = session_adherence(sess)
        if adh.planned_sets:
            adherences.append(adh.percent)
        for s in done:
            volume += s.weight * s.reps
            if s.exercise:
                sets_by_muscle[s.exercise.muscle_group] += 1
                for m in s.exercise.secondary or []:
                    sets_by_muscle[m] += SECONDARY_SET_WEIGHT

    flags: list[str] = []
    # Days left in the week (including today) during which sessions can still happen.
    days_left = (end - today_local()).days + 1 if start <= today_local() <= end else 0
    if target and trained < target and target - trained > days_left:
        flags.append(f"missing_sessions:{target - trained}")
    # Only judge volume for muscles the active program actually trains.
    planned_muscles = (
        {pe.exercise.muscle_group for d in program.days for pe in d.exercises}
        if program
        else set()
    )
    for m in sorted(planned_muscles):
        n = sets_by_muscle.get(m, 0)
        # "Too little" is only judged once the week is over; "too much" right away.
        if n < WEEKLY_SETS_MIN and days_left == 0:
            flags.append(f"low_volume:{m}")
        elif n > WEEKLY_SETS_MAX:
            flags.append(f"high_volume:{m}")

    return {
        "week_start": start.isoformat(),
        "target_sessions": target,
        "sessions": trained,
        "enough": bool(target) and trained >= target,
        "sets_by_muscle": {k: round(v, 1) for k, v in sorted(sets_by_muscle.items())},
        "volume_kg": round(volume, 1),
        "avg_adherence": round(sum(adherences) / len(adherences), 1) if adherences else None,
        "weekly_sets_range": [WEEKLY_SETS_MIN, WEEKLY_SETS_MAX],
        "flags": flags,
    }


def _recent_sets_for(db: Session, exercise_id: int, limit_sessions: int = 2) -> list[list[WorkoutSet]]:
    """Return done sets of ``exercise_id`` grouped by session, newest session first."""
    rows = db.scalars(
        select(WorkoutSet)
        .join(WorkoutSession)
        .where(WorkoutSet.exercise_id == exercise_id, WorkoutSet.done.is_(True))
        .order_by(WorkoutSession.date.desc(), WorkoutSet.id)
    ).all()
    grouped: dict[int, list[WorkoutSet]] = {}
    for r in rows:
        if r.session_id not in grouped and len(grouped) >= limit_sessions:
            break
        grouped.setdefault(r.session_id, []).append(r)
    return list(grouped.values())


def suggest_for(db: Session, pe: ProgramExercise) -> dict:
    """Double-progression suggestion for one planned exercise.

    Rules (based on the most recent session(s) that included the exercise):

    * every planned set done with ``reps >= reps_max`` at ``>= target weight``
      → increase weight (2.5 kg upper body / 5 kg lower body), reset reps to min;
    * every set reached ``reps_min`` → keep weight, aim for +1 rep per set;
    * missed ``reps_min`` in the last **two** sessions → deload ~10 %;
    * otherwise → repeat the same target.
    """
    ex = pe.exercise
    base = {
        "program_exercise_id": pe.id,
        "exercise_id": pe.exercise_id,
        "exercise": ex.name if ex else "",
        "current": {"sets": pe.sets, "reps_min": pe.reps_min, "reps_max": pe.reps_max, "weight": pe.weight},
    }
    history = _recent_sets_for(db, pe.exercise_id)
    if not history:
        return {**base, "action": "no_data", "next": base["current"]}

    last = history[0]
    # Only sets performed at (or above) the target weight count toward progression.
    working = [s for s in last if s.weight >= pe.weight]
    enough_sets = len(working) >= pe.sets
    all_top = enough_sets and all(s.reps >= pe.reps_max for s in working[: pe.sets])
    all_min = enough_sets and all(s.reps >= pe.reps_min for s in working[: pe.sets])

    def failed(sets: list[WorkoutSet]) -> bool:
        """True when fewer sets than planned at target weight, or any of them below reps_min."""
        at_target = [s for s in sets if s.weight >= pe.weight]
        return len(at_target) < pe.sets or any(s.reps < pe.reps_min for s in at_target)

    nxt = dict(base["current"])
    if all_top:
        inc = LOWER_INCREMENT_KG if ex and ex.is_lower_body else UPPER_INCREMENT_KG
        nxt["weight"] = round(pe.weight + inc, 2)
        action = "increase_weight"
    elif all_min:
        action = "increase_reps"
    elif len(history) >= 2 and failed(history[0]) and failed(history[1]):
        nxt["weight"] = round(pe.weight * DELOAD_FACTOR / 2.5) * 2.5
        action = "deload"
    else:
        action = "repeat"
    best = max((e1rm(s.weight, s.reps) for s in last), default=0)
    return {**base, "action": action, "next": nxt, "last_best_e1rm": best,
            "last_sets": [{"reps": s.reps, "weight": s.weight} for s in last]}


def progression_suggestions(db: Session) -> list[dict]:
    """Return a suggestion for every exercise in the active program."""
    program = active_program(db)
    if not program:
        return []
    return [suggest_for(db, pe) for d in program.days for pe in d.exercises]


def apply_suggestion(db: Session, pe: ProgramExercise, nxt: dict) -> None:
    """Write the suggested next targets back into the program exercise."""
    pe.weight = float(nxt.get("weight", pe.weight))
    pe.sets = int(nxt.get("sets", pe.sets))
    pe.reps_min = int(nxt.get("reps_min", pe.reps_min))
    pe.reps_max = int(nxt.get("reps_max", pe.reps_max))
    db.commit()


def exercise_history(db: Session, exercise_id: int, limit: int = 30) -> list[dict]:
    """Per-session stats for one exercise, oldest first (for charts)."""
    rows = db.execute(
        select(WorkoutSession.date, WorkoutSet.reps, WorkoutSet.weight)
        .join(WorkoutSession)
        .where(WorkoutSet.exercise_id == exercise_id, WorkoutSet.done.is_(True))
        .order_by(WorkoutSession.date)
    ).all()
    by_day: dict[date, dict] = {}
    for d, reps, weight in rows:
        cur = by_day.setdefault(d, {"date": d.isoformat(), "best_e1rm": 0.0, "top_weight": 0.0,
                                    "volume": 0.0, "sets": 0})
        cur["best_e1rm"] = max(cur["best_e1rm"], e1rm(weight, reps))
        cur["top_weight"] = max(cur["top_weight"], weight)
        cur["volume"] += weight * reps
        cur["sets"] += 1
    return list(by_day.values())[-limit:]


def next_program_day(db: Session, today: date) -> ProgramDay | None:
    """Pick today's program day.

    A day pinned to today's weekday wins; otherwise rotate to the day after
    the most recently trained one (or the first day if nothing was trained).
    """
    program = active_program(db)
    if not program or not program.days:
        return None
    for d in program.days:
        if d.weekday is not None and d.weekday == today.weekday():
            return d
    if any(d.weekday is not None for d in program.days):
        return None  # fixed schedule and today is a rest day
    day_ids = [d.id for d in program.days]
    last = db.scalars(
        select(WorkoutSession)
        .where(WorkoutSession.program_day_id.in_(day_ids), WorkoutSession.date < today)
        .order_by(WorkoutSession.date.desc())
    ).first()
    if not last:
        return program.days[0]
    idx = day_ids.index(last.program_day_id)
    return program.days[(idx + 1) % len(program.days)]


def training_snapshot(db: Session, today: date, weeks: int = 4) -> dict:
    """Compact data bundle describing recent training, used as LLM context."""
    program = active_program(db)
    plan = None
    if program:
        plan = {
            "name": program.name,
            "days_per_week": program.days_per_week,
            "days": [
                {
                    "name": d.name,
                    "weekday": d.weekday,
                    "exercises": [
                        f"{pe.exercise.name} {pe.sets}x{pe.reps_min}-{pe.reps_max} @ {pe.weight}kg"
                        for pe in d.exercises
                    ],
                }
                for d in program.days
            ],
        }
    weeks_data = [
        weekly_summary(db, today - timedelta(weeks=i)) for i in range(weeks - 1, -1, -1)
    ]
    lifts: dict[str, list] = {}
    for ex in db.scalars(select(Exercise).where(Exercise.is_compound.is_(True))).all():
        hist = exercise_history(db, ex.id, limit=8)
        if hist:
            lifts[ex.name] = [(h["date"], h["best_e1rm"]) for h in hist]
    body = [
        {"date": m.date.isoformat(), "weight_kg": m.weight_kg, "waist_cm": m.waist_cm}
        for m in db.scalars(select(BodyMetric).order_by(BodyMetric.date.desc()).limit(12)).all()
    ][::-1]
    return {
        "program": plan,
        "body_measurements": body,
        "weeks": weeks_data,
        "e1rm_trends": lifts,
        "progression": [
            {k: v for k, v in s.items() if k in ("exercise", "action", "current", "last_sets")}
            for s in progression_suggestions(db)
        ],
    }


def adherence_dict(session: WorkoutSession) -> dict:
    """Serialize ``session_adherence`` for JSON responses."""
    return asdict(session_adherence(session))
