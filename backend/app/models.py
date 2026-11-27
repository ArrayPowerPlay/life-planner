"""ORM models.

Two feature areas:

* **Scheduling** – ``Event`` (time blocks / calendar entries with optional
  recurrence and reminder), ``Goal`` (day/week/month/year goals with progress),
  ``ImportantDate`` (marked days of the year) and ``ReminderLog`` (dedupe of
  sent reminders).
* **Gym** – ``Exercise`` (library), ``Program`` → ``ProgramDay`` →
  ``ProgramExercise`` (the user's training plan), ``WorkoutSession`` →
  ``WorkoutSet`` (what was actually done).

Plus ``AppSetting`` (key/value user preferences) and ``PushSubscription``.

All datetimes are *naive local time* in the configured timezone (see
``docs/DECISION_LOG.md``).
"""

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.services.clock import now_local


class TimestampMixin:
    """Adds ``created_at`` / ``updated_at`` columns maintained by the database."""

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


# ---------------------------------------------------------------------------
# Scheduling
# ---------------------------------------------------------------------------


class Event(TimestampMixin, Base):
    """A calendar entry or time block (e.g. "8–9h học bài").

    ``rrule`` holds an iCalendar recurrence rule *without* DTSTART
    (e.g. ``FREQ=WEEKLY;BYDAY=MO,WE``); ``None`` means a one-off event.
    ``remind_before_min`` is the number of minutes before start to send a push
    reminder; ``None`` disables the reminder. ``done_dates`` stores the ISO
    dates of occurrences the user ticked as done; ``skip_dates`` the ISO dates
    of single occurrences the user deleted from a recurring series.
    """

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    note: Mapped[str] = mapped_column(Text, default="")
    start: Mapped[datetime] = mapped_column(DateTime, index=True)
    end: Mapped[datetime] = mapped_column(DateTime)
    all_day: Mapped[bool] = mapped_column(Boolean, default=False)
    category: Mapped[str] = mapped_column(String(40), default="general")
    rrule: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rrule_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    remind_before_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    done_dates: Mapped[list[str]] = mapped_column(JSON, default=list)
    skip_dates: Mapped[list[str]] = mapped_column(JSON, default=list)


class Goal(TimestampMixin, Base):
    """A goal for a period (day/week/month/year).

    ``period_start`` is the first day of that period (Monday for weeks, the
    1st for months, Jan 1st for years). If ``target_value`` is set the goal
    is measurable (e.g. read 300 pages) and ``current_value`` tracks progress;
    otherwise it is a simple done/not-done goal.
    """

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    note: Mapped[str] = mapped_column(Text, default="")
    period: Mapped[str] = mapped_column(String(10), index=True)  # day|week|month|year
    period_start: Mapped[date] = mapped_column(Date, index=True)
    target_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_value: Mapped[float] = mapped_column(Float, default=0)
    unit: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(10), default="active")  # active|done|dropped
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("goals.id", ondelete="SET NULL"), nullable=True
    )


class ImportantDate(TimestampMixin, Base):
    """A marked day in the year (birthday, exam, anniversary...).

    When ``yearly`` is True the entry repeats every year on the same month/day;
    with ``lunar`` also True it repeats on the same *lunar* day/month instead
    (e.g. Tết, giỗ). ``date`` is always the Gregorian date of one occurrence.
    """

    __tablename__ = "important_dates"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    title: Mapped[str] = mapped_column(String(200))
    note: Mapped[str] = mapped_column(Text, default="")
    yearly: Mapped[bool] = mapped_column(Boolean, default=False)
    lunar: Mapped[bool] = mapped_column(Boolean, default=False)
    color: Mapped[str] = mapped_column(String(20), default="accent")
    remind_days_before: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ReminderLog(Base):
    """Remembers which reminders were already sent so none is sent twice."""

    __tablename__ = "reminder_log"
    __table_args__ = (UniqueConstraint("kind", "ref_id", "occurrence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))  # event|important_date
    ref_id: Mapped[int] = mapped_column(Integer)
    occurrence: Mapped[datetime] = mapped_column(DateTime)
    sent_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PushSubscription(Base):
    """A browser Web Push subscription (one per installed device/browser)."""

    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AppSetting(Base):
    """Simple key/value store for user preferences (language, LLM model...)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


# ---------------------------------------------------------------------------
# Gym
# ---------------------------------------------------------------------------


class Exercise(TimestampMixin, Base):
    """An exercise in the library (seeded + user-created).

    ``muscle_group`` is the primary target (chest, back, legs...);
    ``secondary`` lists helper muscle groups. ``is_lower_body`` drives the
    weight increment used by progression suggestions.
    """

    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    name_vi: Mapped[str] = mapped_column(String(120), default="")
    muscle_group: Mapped[str] = mapped_column(String(30), index=True)
    secondary: Mapped[list[str]] = mapped_column(JSON, default=list)
    equipment: Mapped[str] = mapped_column(String(30), default="")
    is_compound: Mapped[bool] = mapped_column(Boolean, default=False)
    is_lower_body: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    custom: Mapped[bool] = mapped_column(Boolean, default=False)


class Program(TimestampMixin, Base):
    """A training program (giáo án). Only one program is ``active`` at a time."""

    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    note: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    days_per_week: Mapped[int] = mapped_column(Integer, default=3)

    days: Mapped[list["ProgramDay"]] = relationship(
        back_populates="program",
        cascade="all, delete-orphan",
        order_by="ProgramDay.order",
    )


class ProgramDay(Base):
    """One training day in a program (e.g. "Push", "Legs").

    ``weekday`` (0=Mon … 6=Sun) is optional: when set the day is scheduled on
    that weekday, otherwise days are done in rotation.
    """

    __tablename__ = "program_days"

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80))
    weekday: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0)

    program: Mapped[Program] = relationship(back_populates="days")
    exercises: Mapped[list["ProgramExercise"]] = relationship(
        back_populates="day",
        cascade="all, delete-orphan",
        order_by="ProgramExercise.order",
    )


class ProgramExercise(Base):
    """A planned exercise inside a program day with its targets.

    Reps are a range ``reps_min..reps_max`` (use the same value for a fixed
    number). ``weight`` is in kg.
    """

    __tablename__ = "program_exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    day_id: Mapped[int] = mapped_column(ForeignKey("program_days.id", ondelete="CASCADE"))
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"))
    order: Mapped[int] = mapped_column(Integer, default=0)
    sets: Mapped[int] = mapped_column(Integer, default=3)
    reps_min: Mapped[int] = mapped_column(Integer, default=8)
    reps_max: Mapped[int] = mapped_column(Integer, default=12)
    weight: Mapped[float] = mapped_column(Float, default=0)
    rest_sec: Mapped[int] = mapped_column(Integer, default=90)
    note: Mapped[str] = mapped_column(Text, default="")

    day: Mapped[ProgramDay] = relationship(back_populates="exercises")
    exercise: Mapped[Exercise] = relationship()


class WorkoutSession(TimestampMixin, Base):
    """One gym session on a given date, optionally linked to a program day."""

    __tablename__ = "workout_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    program_day_id: Mapped[int | None] = mapped_column(
        ForeignKey("program_days.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str] = mapped_column(Text, default="")
    finished: Mapped[bool] = mapped_column(Boolean, default=False)

    program_day: Mapped[ProgramDay | None] = relationship()
    sets: Mapped[list["WorkoutSet"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="WorkoutSet.id",
    )


class WorkoutSet(Base):
    """A single set actually performed (or planned and ticked) in a session.

    ``planned_reps`` / ``planned_reps_max`` (target rep range) and
    ``planned_weight`` copy the program target at the time the session was
    created, so plan adherence can be computed even if the program changes
    later. Sets without a plan (extra work) have ``planned_reps = None``.
    """

    __tablename__ = "workout_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"), index=True)
    set_index: Mapped[int] = mapped_column(Integer, default=0)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    weight: Mapped[float] = mapped_column(Float, default=0)
    rpe: Mapped[float | None] = mapped_column(Float, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    planned_reps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    planned_reps_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    planned_weight: Mapped[float | None] = mapped_column(Float, nullable=True)

    session: Mapped[WorkoutSession] = relationship(back_populates="sets")
    exercise: Mapped[Exercise] = relationship()


class AiNote(Base):
    """A saved LLM answer (analysis, program draft…) so it can be re-read for free."""

    __tablename__ = "ai_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)  # analysis|program|exercises
    model: Mapped[str] = mapped_column(String(120), default="")
    request: Mapped[dict] = mapped_column(JSON, default=dict)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)


class BodyMetric(Base):
    """One body measurement per day (weight, optional waist), used in progress and AI analysis."""

    __tablename__ = "body_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, unique=True, index=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
