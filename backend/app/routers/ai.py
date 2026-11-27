"""LLM-powered gym features.

* ``POST /ai/gym/analyze`` – analyse recent training (markdown answer).
* ``POST /ai/gym/program`` – draft a new program (JSON that maps to the library).
* ``POST /ai/gym/exercises`` – suggest exercises for one muscle group.

Every answer is stored as an ``AiNote`` so it can be re-read without paying
for another call (``GET /ai/notes``).
"""

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AiNote, Exercise
from app.services import gym_analytics as ga
from app.services import llm, settings_store
from app.services.clock import today_local
from app.services.exercise_library import MUSCLE_GROUPS

router = APIRouter(prefix="/ai", tags=["ai"])

_SYSTEM = (
    "You are an experienced, evidence-based strength & hypertrophy coach. "
    "Be concise, concrete and practical. Answer in {lang}."
)


class ProgramRequest(BaseModel):
    """What the user wants from a generated program."""

    goal: str = Field(default="hypertrophy", max_length=200)
    days_per_week: int = Field(default=3, ge=1, le=7)
    session_minutes: int = Field(default=60, ge=20, le=180)
    notes: str = Field(default="", max_length=1000)


class ExercisesRequest(BaseModel):
    """Ask for exercise ideas for a muscle group."""

    muscle: str
    notes: str = Field(default="", max_length=500)


def _lang(db: Session) -> str:
    """Language name for the system prompt."""
    return "Vietnamese" if settings_store.get_setting(db, "language") == "vi" else "English"


def _save(db: Session, kind: str, request: dict, content: str) -> AiNote:
    """Persist an LLM answer."""
    _, model = llm.current_choice(db)
    note = AiNote(kind=kind, model=model, request=request, content=content)
    db.add(note)
    db.commit()
    return note


def _note_out(n: AiNote) -> dict:
    """Serialize an AiNote (JSON contents are decoded)."""
    content: object = n.content
    if n.kind in ("program", "exercises"):
        try:
            content = json.loads(n.content)
        except json.JSONDecodeError:
            pass
    return {
        "id": n.id,
        "kind": n.kind,
        "model": n.model,
        "request": n.request,
        "content": content,
        "created_at": n.created_at.isoformat(),
    }


async def _call(coro):
    """Await an LLM call, turning provider errors into HTTP 502."""
    try:
        return await coro
    except llm.LLMError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/gym/analyze")
async def analyze(db: Session = Depends(get_db)) -> dict:
    """Analyse the last 4 weeks of training and give recommendations."""
    snap = ga.training_snapshot(db, today_local())
    prompt = (
        "Here is my training data for the last 4 weeks as JSON (weights in kg, "
        "weekly sets per muscle are hard sets, secondary muscles count 0.5):\n"
        f"{json.dumps(snap, ensure_ascii=False, default=str)}\n\n"
        "Analyse: 1) consistency vs. target sessions, 2) volume balance across muscle "
        "groups, 3) strength trends (e1RM), 4) progression problems/plateaus. "
        "Then give at most 6 prioritized, actionable recommendations. Use short "
        "markdown sections and bullet points."
    )
    text = await _call(llm.complete(db, _SYSTEM.format(lang=_lang(db)), prompt))
    return _note_out(_save(db, "analysis", {}, text))


@router.post("/gym/program")
async def draft_program(body: ProgramRequest, db: Session = Depends(get_db)) -> dict:
    """Ask the LLM for a program built only from library exercises.

    The answer is mapped to exercise ids; unknown names are dropped and listed
    in ``unknown``. The result can be saved through ``POST /gym/programs``.
    """
    library = db.scalars(select(Exercise).order_by(Exercise.muscle_group)).all()
    names = [f"{e.name} [{e.muscle_group}]" for e in library]
    snap = ga.training_snapshot(db, today_local(), weeks=2)
    prompt = (
        f"Design a {body.days_per_week}-day/week gym program. Goal: {body.goal}. "
        f"Session length about {body.session_minutes} minutes. Notes: {body.notes or 'none'}.\n"
        f"My recent training for context: {json.dumps(snap, ensure_ascii=False, default=str)}\n"
        "Use ONLY exercises from this list (copy names exactly, without the [group]):\n"
        + "\n".join(names)
        + "\n\nAnswer with JSON: {\"name\": str, \"note\": str (short rationale), "
        "\"days_per_week\": int, \"days\": [{\"name\": str, \"exercises\": "
        "[{\"exercise\": str, \"sets\": int, \"reps_min\": int, \"reps_max\": int, "
        "\"weight\": number (kg, use my recent weights when known, else 0), \"rest_sec\": int}]}]}. "
        "Aim for 10-20 weekly hard sets for each major muscle group."
    )
    data = await _call(llm.complete_json(db, _SYSTEM.format(lang=_lang(db)), prompt))
    by_name = {e.name.lower(): e for e in library}
    unknown: list[str] = []
    days = []
    for d in data.get("days", []) if isinstance(data, dict) else []:
        exs = []
        for item in d.get("exercises", []):
            ex = by_name.get(str(item.get("exercise", "")).strip().lower())
            if ex is None:
                unknown.append(str(item.get("exercise")))
                continue
            rmin = int(item.get("reps_min", 8) or 8)
            exs.append(
                {
                    "exercise_id": ex.id,
                    "sets": max(1, min(20, int(item.get("sets", 3) or 3))),
                    "reps_min": rmin,
                    "reps_max": max(rmin, int(item.get("reps_max", rmin) or rmin)),
                    "weight": max(0.0, float(item.get("weight", 0) or 0)),
                    "rest_sec": max(0, min(900, int(item.get("rest_sec", 90) or 90))),
                    "note": "",
                }
            )
        days.append({"name": str(d.get("name", "Day"))[:80], "weekday": None, "exercises": exs})
    if not days:
        raise HTTPException(502, "The model did not return a usable program")
    program = {
        "name": str(data.get("name", "AI program"))[:120],
        "note": str(data.get("note", "")),
        "days_per_week": max(1, min(7, int(data.get("days_per_week", body.days_per_week) or 3))),
        "days": days,
    }
    result = {"program": program, "unknown": unknown}
    note = _save(db, "program", body.model_dump(), json.dumps(result, ensure_ascii=False))
    return _note_out(note)


@router.post("/gym/exercises")
async def suggest_exercises(body: ExercisesRequest, db: Session = Depends(get_db)) -> dict:
    """Ask the LLM which library exercises best train ``muscle`` and why."""
    if body.muscle not in MUSCLE_GROUPS:
        raise HTTPException(400, "Unknown muscle group")
    library = [
        e
        for e in db.scalars(select(Exercise)).all()
        if e.muscle_group == body.muscle or body.muscle in (e.secondary or [])
    ]
    prompt = (
        f"Suggest the 4 best exercises to grow my {body.muscle}. Notes: {body.notes or 'none'}. "
        "Prefer exercises from this list: " + ", ".join(e.name for e in library) + ". "
        "Answer with JSON: {\"exercises\": [{\"name\": str, \"why\": str, \"sets\": int, "
        "\"reps\": str, \"tips\": str}]}"
    )
    data = await _call(llm.complete_json(db, _SYSTEM.format(lang=_lang(db)), prompt))
    by_name = {e.name.lower(): e.id for e in library}
    items = data.get("exercises", []) if isinstance(data, dict) else []
    for it in items:
        it["exercise_id"] = by_name.get(str(it.get("name", "")).strip().lower())
    note = _save(db, "exercises", body.model_dump(), json.dumps({"exercises": items}, ensure_ascii=False))
    return _note_out(note)


@router.get("/notes")
def list_notes(kind: str | None = None, db: Session = Depends(get_db)) -> list[dict]:
    """Previously saved LLM answers, newest first."""
    stmt = select(AiNote).order_by(AiNote.id.desc()).limit(30)
    if kind:
        stmt = stmt.where(AiNote.kind == kind)
    return [_note_out(n) for n in db.scalars(stmt).all()]


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a saved answer."""
    n = db.get(AiNote, note_id)
    if n is None:
        raise HTTPException(404, "Not found")
    db.delete(n)
    db.commit()
