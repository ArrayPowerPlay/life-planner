"""Typed access to user preferences stored in the ``app_settings`` table.

Every preference has a default in ``DEFAULTS``; unknown keys are rejected so
the table cannot fill up with junk.
"""

from sqlalchemy.orm import Session

from app.models import AppSetting

DEFAULTS: dict[str, str] = {
    "language": "vi",  # vi | en
    "llm_provider": "gemini",
    "llm_model": "",  # empty = provider default
    "week_start": "1",  # 1 = Monday (only Monday supported for now)
}

ALLOWED_VALUES: dict[str, set[str]] = {
    "language": {"vi", "en"},
}


def get_setting(db: Session, key: str) -> str:
    """Return the stored value of ``key`` or its default."""
    row = db.get(AppSetting, key)
    return row.value if row is not None else DEFAULTS[key]


def get_all(db: Session) -> dict[str, str]:
    """Return every known preference (stored value or default)."""
    return {k: get_setting(db, k) for k in DEFAULTS}


def set_setting(db: Session, key: str, value: str) -> None:
    """Validate and store one preference (without committing).

    Raises:
        KeyError: unknown key.
        ValueError: value not allowed for this key.
    """
    if key not in DEFAULTS:
        raise KeyError(key)
    allowed = ALLOWED_VALUES.get(key)
    if allowed is not None and value not in allowed:
        raise ValueError(f"Invalid value for {key}: {value}")
    row = db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value = value
