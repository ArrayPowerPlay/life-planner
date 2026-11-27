"""End-to-end API tests covering the main user flows."""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.services.lunar import lunar_to_solar, solar_to_lunar


def test_auth_required() -> None:
    """Protected endpoints reject anonymous requests; wrong password fails."""
    from app.main import app

    with TestClient(app) as c:
        assert c.get("/api/today").status_code == 401
        assert c.post("/api/auth/login", json={"password": "nope"}).status_code == 401
        assert c.get("/api/auth/me").json() == {"authenticated": False}


def test_recurring_event_flow(client: TestClient) -> None:
    """Weekly event expands, can be ticked and a single occurrence skipped."""
    r = client.post(
        "/api/events",
        json={
            "title": "Học bài",
            "start": "2026-11-23T08:00:00",
            "end": "2026-11-23T09:00:00",
            "rrule": "FREQ=WEEKLY;BYDAY=MO,WE",
            "remind_before_min": 10,
        },
    )
    assert r.status_code == 201, r.text
    eid = r.json()["id"]
    occ = client.get("/api/events", params={"start": "2026-11-23", "end": "2026-11-29"}).json()
    assert [o["start"][:10] for o in occ] == ["2026-11-23", "2026-11-25"]
    client.post(f"/api/events/{eid}/done", json={"date": "2026-11-25"})
    client.post(f"/api/events/{eid}/skip", json={"date": "2026-11-23"})
    occ = client.get("/api/events", params={"start": "2026-11-23", "end": "2026-11-29"}).json()
    assert len(occ) == 1 and occ[0]["done"] is True
    bad = client.post(
        "/api/events",
        json={"title": "x", "start": "2026-11-23T08:00:00", "end": "2026-11-23T07:00:00"},
    )
    assert bad.status_code == 422


def test_goals_progress_and_carry(client: TestClient) -> None:
    """Measurable goals auto-complete; carry-over moves the remainder."""
    g = client.post(
        "/api/goals",
        json={"title": "Đọc sách", "period": "week", "date": "2026-11-27", "target_value": 300, "unit": "trang"},
    ).json()
    assert g["period_start"] == "2026-11-23"
    g = client.patch(f"/api/goals/{g['id']}", json={"current_value": 100}).json()
    assert g["progress"] == round(100 / 300, 3) and g["status"] == "active"
    nxt = client.post(f"/api/goals/{g['id']}/carry-over").json()
    assert nxt["period_start"] == "2026-11-30" and nxt["target_value"] == 200
    g = client.patch(f"/api/goals/{g['id']}", json={"current_value": 300}).json()
    assert g["status"] == "done"
    assert len(client.get("/api/goals", params={"date": "2026-11-25"}).json()) == 1


def test_lunar_important_date(client: TestClient) -> None:
    """A yearly lunar date (Tết) lands on the right solar day each year."""
    assert lunar_to_solar(1, 1, 2026) == date(2026, 2, 17)
    assert solar_to_lunar(date(2025, 1, 29)).month == 1
    r = client.post(
        "/api/important-dates",
        json={"date": "2025-01-29", "title": "Tết", "yearly": True, "lunar": True},
    )
    assert r.status_code == 201
    occ = client.get(
        "/api/important-dates/occurrences", params={"start": "2027-01-01", "end": "2027-12-31"}
    ).json()
    assert [o["date"] for o in occ] == ["2027-02-06"]


def _program(client: TestClient) -> dict:
    """Create a small program and return it."""
    ex = {e["name"]: e["id"] for e in client.get("/api/gym/exercises").json()}
    body = {
        "name": "PPL",
        "days_per_week": 3,
        "days": [
            {"name": "Push", "exercises": [
                {"exercise_id": ex["Barbell Bench Press"], "sets": 2, "reps_min": 8, "reps_max": 10, "weight": 60},
            ]},
            {"name": "Legs", "exercises": [
                {"exercise_id": ex["Back Squat"],
                 "sets": 2, "reps_min": 5, "reps_max": 8, "weight": 100},
            ]},
        ],
    }
    r = client.post("/api/gym/programs", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_gym_session_and_progression(client: TestClient) -> None:
    """Log a session hitting the top of the range → weight increase suggested."""
    p = _program(client)
    assert p["active"] is True
    push = p["days"][0]
    today = client.get("/api/gym/today").json()
    assert today["planned_day"]["name"] == "Push"
    s = client.post("/api/gym/sessions", json={"program_day_id": push["id"]}).json()
    sets = s["exercises"][0]["sets"]
    assert len(sets) == 2
    for st in sets:
        client.patch(f"/api/gym/sets/{st['id']}", json={"reps": 10, "done": True})
    s = client.get(f"/api/gym/sessions/{s['id']}").json()
    assert s["adherence"]["percent"] == 100.0
    sug = client.get("/api/gym/progression").json()
    bench = next(x for x in sug if x["program_exercise_id"] == push["exercises"][0]["id"])
    assert bench["action"] == "increase_weight" and bench["next"]["weight"] == 62.5
    client.post(f"/api/gym/progression/{bench['program_exercise_id']}/apply")
    p2 = client.get(f"/api/gym/programs/{p['id']}").json()
    assert p2["days"][0]["exercises"][0]["weight"] == 62.5
    # Rotation: next day after Push is Legs (tomorrow).
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert client.get("/api/gym/today", params={"date": tomorrow}).json()["planned_day"]["name"] == "Legs"
    week = client.get("/api/gym/weekly").json()
    assert week["sessions"] >= 0
    lifts = client.get("/api/gym/lifts").json()
    assert lifts and lifts[0]["best_e1rm"] > 60


def test_program_update_keeps_ids(client: TestClient) -> None:
    """Editing a program keeps day ids that were sent back."""
    p = _program(client)
    p["days"][0]["name"] = "Push A"
    p["days"].pop()
    r = client.put(f"/api/gym/programs/{p['id']}", json=p).json()
    assert len(r["days"]) == 1 and r["days"][0]["id"] == p["days"][0]["id"]


def test_today_and_settings(client: TestClient) -> None:
    """Today endpoint aggregates; settings validate language."""
    t = client.get("/api/today").json()
    assert {"events", "goals", "gym", "lunar"} <= t.keys()
    assert client.patch("/api/settings", json={"language": "en"}).json()["language"] == "en"
    assert client.patch("/api/settings", json={"language": "fr"}).status_code == 400
    assert client.get("/api/push/public-key").json()["key"]


def test_body_metrics(client: TestClient) -> None:
    """Body measurements are upserted per day and listed oldest first."""
    assert client.put("/api/body/2026-11-20", json={"weight_kg": 70.5}).status_code == 200
    client.put("/api/body/2026-11-27", json={"weight_kg": 70.0, "waist_cm": 80})
    client.put("/api/body/2026-11-20", json={"weight_kg": 71})
    rows = client.get("/api/body").json()
    assert [r["weight_kg"] for r in rows] == [71, 70.0]
    assert client.put("/api/body/2026-11-28", json={}).status_code == 400


def test_ics_feed(client: TestClient) -> None:
    """The .ics feed needs the token and contains events and dates."""
    client.post("/api/events", json={"title": "Học, bài", "start": "2026-11-23T08:00:00",
                                     "end": "2026-11-23T09:00:00", "rrule": "FREQ=DAILY"})
    client.post("/api/important-dates", json={"date": "2025-01-29", "title": "Tết", "yearly": True, "lunar": True})
    url = client.get("/api/calendar/feed-url").json()["url"]
    token = url.split("token=")[1]
    assert client.get("/api/calendar.ics", params={"token": "bad"}).status_code == 404
    body = client.get("/api/calendar.ics", params={"token": token}).text
    assert "SUMMARY:Học\\, bài" in body and "RRULE:FREQ=DAILY" in body and "20270206" in body


def test_swap_exercise(client: TestClient) -> None:
    """Swapping moves the remaining sets to the new exercise."""
    p = _program(client)
    ex = {e["name"]: e["id"] for e in client.get("/api/gym/exercises").json()}
    s = client.post("/api/gym/sessions", json={"program_day_id": p["days"][0]["id"]}).json()
    r = client.post(f"/api/gym/sessions/{s['id']}/swap",
                    json={"from_exercise_id": ex["Barbell Bench Press"], "to_exercise_id": ex["Dumbbell Bench Press"]})
    assert r.status_code == 200
    assert [e["exercise"]["name"] for e in r.json()["exercises"]] == ["Dumbbell Bench Press"]


def test_backup_download(client: TestClient) -> None:
    """The backup endpoint returns a valid SQLite file."""
    r = client.get("/api/backup")
    assert r.status_code == 200 and r.content.startswith(b"SQLite format 3")
