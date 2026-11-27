"""Tests for reminders (with push mocked) and LLM features (with a fake provider)."""

from datetime import datetime

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.services import llm, push, reminders


def test_event_reminder_sent_once(client: TestClient, monkeypatch) -> None:
    """A reminder fires once inside its window and never twice."""
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(push, "send_to_all", lambda db, title, body, **kw: sent.append((title, body)) or 1)
    client.post(
        "/api/events",
        json={"title": "Gym", "start": "2026-11-27T18:00:00", "end": "2026-11-27T19:00:00",
              "rrule": "FREQ=DAILY", "remind_before_min": 15},
    )
    with SessionLocal() as db:
        n = reminders.check_event_reminders(db, datetime(2026, 11, 28, 17, 44), datetime(2026, 11, 28, 17, 45, 30))
        again = reminders.check_event_reminders(db, datetime(2026, 11, 28, 17, 44), datetime(2026, 11, 28, 17, 46))
        none = reminders.check_event_reminders(db, datetime(2026, 11, 28, 17, 0), datetime(2026, 11, 28, 17, 30))
    assert (n, again, none) == (1, 0, 0)
    assert sent[0][0] == "Gym" and "18:00" in sent[0][1]


def test_important_date_reminder(client: TestClient, monkeypatch) -> None:
    """Important-date reminders fire on the lead day after 08:00."""
    sent: list[str] = []
    monkeypatch.setattr(push, "send_to_all", lambda db, title, body, **kw: sent.append(body) or 1)
    client.post("/api/important-dates", json={"date": "2026-12-05", "title": "Sinh nhật", "remind_days_before": 3})
    with SessionLocal() as db:
        assert reminders.check_important_date_reminders(db, datetime(2026, 12, 2, 7, 0)) == 0
        assert reminders.check_important_date_reminders(db, datetime(2026, 12, 2, 8, 1)) == 1
        assert reminders.check_important_date_reminders(db, datetime(2026, 12, 2, 9, 0)) == 0
    assert sent == ["Còn 3 ngày"]


class FakeProvider(llm.LLMProvider):
    """Returns canned answers instead of calling a real LLM."""

    name = "gemini"

    def __init__(self, answer: str) -> None:
        self.answer = answer

    async def generate(self, model, system, prompt, json_mode):
        """Return the canned answer."""
        return self.answer

    async def list_models(self):
        """Return a fixed model list."""
        return ["fake-1"]


def test_ai_program_maps_library(client: TestClient, monkeypatch) -> None:
    """Program drafts keep known exercises, report unknown ones and can be saved."""
    answer = (
        '```json\n{"name": "Upper/Lower", "note": "ok", "days_per_week": 2, "days": ['
        '{"name": "Upper", "exercises": [{"exercise": "Barbell Bench Press", "sets": 3, "reps_min": 6, '
        '"reps_max": 10, "weight": 50, "rest_sec": 120}, {"exercise": "Made Up Move", "sets": 3}]}]}\n```'
    )
    monkeypatch.setitem(llm.PROVIDERS, "gemini", FakeProvider(answer))
    r = client.post("/api/ai/gym/program", json={"days_per_week": 2})
    assert r.status_code == 200, r.text
    content = r.json()["content"]
    assert content["unknown"] == ["Made Up Move"]
    assert len(content["program"]["days"][0]["exercises"]) == 1
    saved = client.post("/api/gym/programs", json=content["program"])
    assert saved.status_code == 201
    assert len(client.get("/api/ai/notes").json()) == 1
    assert client.get("/api/llm/models", params={"provider": "gemini"}).json() == ["fake-1"]


def test_ai_analyze_error_is_502(client: TestClient) -> None:
    """Without an API key the analysis endpoint fails cleanly with 502."""
    r = client.post("/api/ai/gym/analyze")
    assert r.status_code == 502 and "GEMINI_API_KEY" in r.json()["detail"]
