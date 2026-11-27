"""Built-in exercise library.

Seeds a curated list of common gym exercises grouped by primary muscle group.
Used both for building programs and for rule-based "suggest exercises for
muscle X" (no LLM needed). Seeding is idempotent: existing names are skipped.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Exercise

MUSCLE_GROUPS: list[str] = [
    "chest",
    "back",
    "shoulders",
    "biceps",
    "triceps",
    "forearms",
    "quads",
    "hamstrings",
    "glutes",
    "calves",
    "abs",
]

# (name, name_vi, primary, secondary, equipment, compound, lower_body)
_SEED: list[tuple[str, str, str, list[str], str, bool, bool]] = [
    # Chest
    ("Barbell Bench Press", "Đẩy ngực ngang tạ đòn", "chest", ["triceps", "shoulders"], "barbell", True, False),
    ("Incline Barbell Bench Press", "Đẩy ngực dốc lên tạ đòn", "chest", ["shoulders", "triceps"], "barbell", True, False),
    ("Dumbbell Bench Press", "Đẩy ngực ngang tạ đơn", "chest", ["triceps", "shoulders"], "dumbbell", True, False),
    ("Incline Dumbbell Press", "Đẩy ngực dốc lên tạ đơn", "chest", ["shoulders", "triceps"], "dumbbell", True, False),
    ("Chest Dip", "Xà kép (ngực)", "chest", ["triceps", "shoulders"], "bodyweight", True, False),
    ("Push-up", "Hít đất", "chest", ["triceps", "shoulders"], "bodyweight", True, False),
    ("Cable Fly", "Ép ngực cáp", "chest", [], "cable", False, False),
    ("Pec Deck", "Ép ngực máy", "chest", [], "machine", False, False),
    # Back
    ("Deadlift", "Deadlift", "back", ["hamstrings", "glutes", "forearms"], "barbell", True, True),
    ("Pull-up", "Hít xà đơn", "back", ["biceps"], "bodyweight", True, False),
    ("Lat Pulldown", "Kéo xà máy", "back", ["biceps"], "cable", True, False),
    ("Barbell Row", "Chèo tạ đòn", "back", ["biceps", "forearms"], "barbell", True, False),
    ("One-arm Dumbbell Row", "Chèo tạ đơn một tay", "back", ["biceps"], "dumbbell", True, False),
    ("Seated Cable Row", "Kéo cáp ngồi", "back", ["biceps"], "cable", True, False),
    ("Chest-supported T-Bar Row", "Chèo T-bar tựa ngực", "back", ["biceps"], "machine", True, False),
    ("Straight-arm Pulldown", "Kéo cáp tay thẳng", "back", [], "cable", False, False),
    # Shoulders
    ("Overhead Press", "Đẩy vai tạ đòn đứng", "shoulders", ["triceps"], "barbell", True, False),
    ("Seated Dumbbell Shoulder Press", "Đẩy vai tạ đơn ngồi", "shoulders", ["triceps"], "dumbbell", True, False),
    ("Lateral Raise", "Dang tạ sang ngang", "shoulders", [], "dumbbell", False, False),
    ("Cable Lateral Raise", "Dang cáp sang ngang", "shoulders", [], "cable", False, False),
    ("Face Pull", "Face pull", "shoulders", ["back"], "cable", False, False),
    ("Reverse Pec Deck", "Ép vai sau máy", "shoulders", ["back"], "machine", False, False),
    # Biceps
    ("Barbell Curl", "Cuốn tạ đòn", "biceps", ["forearms"], "barbell", False, False),
    ("Dumbbell Curl", "Cuốn tạ đơn", "biceps", ["forearms"], "dumbbell", False, False),
    ("Hammer Curl", "Cuốn búa", "biceps", ["forearms"], "dumbbell", False, False),
    ("Incline Dumbbell Curl", "Cuốn tạ đơn ghế dốc", "biceps", [], "dumbbell", False, False),
    ("Preacher Curl", "Cuốn ghế preacher", "biceps", [], "machine", False, False),
    # Triceps
    ("Close-grip Bench Press", "Đẩy ngực tay hẹp", "triceps", ["chest"], "barbell", True, False),
    ("Triceps Pushdown", "Đẩy cáp tay sau", "triceps", [], "cable", False, False),
    ("Overhead Cable Triceps Extension", "Duỗi tay sau qua đầu cáp", "triceps", [], "cable", False, False),
    ("Skull Crusher", "Skull crusher", "triceps", [], "barbell", False, False),
    ("Bench Dip", "Chống ghế tay sau", "triceps", [], "bodyweight", False, False),
    # Forearms
    ("Wrist Curl", "Cuốn cổ tay", "forearms", [], "dumbbell", False, False),
    ("Farmer's Walk", "Farmer's walk", "forearms", ["back", "abs"], "dumbbell", True, False),
    # Quads
    ("Back Squat", "Squat tạ đòn sau", "quads", ["glutes", "hamstrings"], "barbell", True, True),
    ("Front Squat", "Squat tạ đòn trước", "quads", ["glutes", "abs"], "barbell", True, True),
    ("Leg Press", "Đạp đùi máy", "quads", ["glutes"], "machine", True, True),
    ("Bulgarian Split Squat", "Bulgarian split squat", "quads", ["glutes"], "dumbbell", True, True),
    ("Walking Lunge", "Chùng chân bước", "quads", ["glutes"], "dumbbell", True, True),
    ("Leg Extension", "Đá đùi máy", "quads", [], "machine", False, True),
    ("Hack Squat", "Hack squat", "quads", ["glutes"], "machine", True, True),
    # Hamstrings
    ("Romanian Deadlift", "Romanian deadlift", "hamstrings", ["glutes", "back"], "barbell", True, True),
    ("Lying Leg Curl", "Móc đùi nằm", "hamstrings", [], "machine", False, True),
    ("Seated Leg Curl", "Móc đùi ngồi", "hamstrings", [], "machine", False, True),
    ("Nordic Curl", "Nordic curl", "hamstrings", [], "bodyweight", False, True),
    # Glutes
    ("Hip Thrust", "Hip thrust", "glutes", ["hamstrings"], "barbell", True, True),
    ("Cable Kickback", "Đá mông cáp", "glutes", [], "cable", False, True),
    ("Hip Abduction Machine", "Dạng hông máy", "glutes", [], "machine", False, True),
    # Calves
    ("Standing Calf Raise", "Nhón bắp chân đứng", "calves", [], "machine", False, True),
    ("Seated Calf Raise", "Nhón bắp chân ngồi", "calves", [], "machine", False, True),
    # Abs
    ("Plank", "Plank", "abs", [], "bodyweight", False, False),
    ("Hanging Leg Raise", "Treo người nâng chân", "abs", ["forearms"], "bodyweight", False, False),
    ("Cable Crunch", "Gập bụng cáp", "abs", [], "cable", False, False),
    ("Ab Wheel Rollout", "Lăn bánh xe bụng", "abs", ["shoulders"], "other", False, False),
]


def seed_exercises(db: Session) -> int:
    """Insert library exercises that are not in the database yet.

    Returns:
        Number of exercises inserted.
    """
    existing = set(db.scalars(select(Exercise.name)).all())
    added = 0
    for name, name_vi, group, secondary, equipment, compound, lower in _SEED:
        if name in existing:
            continue
        db.add(
            Exercise(
                name=name,
                name_vi=name_vi,
                muscle_group=group,
                secondary=secondary,
                equipment=equipment,
                is_compound=compound,
                is_lower_body=lower,
            )
        )
        added += 1
    db.commit()
    return added
