"""Application configuration.

All settings are read from environment variables (or a ``.env`` file next to
``pyproject.toml``). See ``.env.example`` for the full list.
"""

from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed settings loaded from the environment.

    Attributes:
        app_password: The single password used to log in (single-user app).
        secret_key: Key used to sign session cookies. Change it in production.
        database_url: SQLAlchemy URL. Defaults to a SQLite file in ``data/``.
        data_dir: Folder for the database, VAPID keys and other runtime files.
        timezone: IANA timezone in which all stored local datetimes are interpreted.
        gemini_api_key: API key for Google Gemini (default LLM provider).
        openai_api_key: API key for any OpenAI-compatible provider (optional).
        openai_base_url: Base URL of the OpenAI-compatible provider.
        vapid_subject: Contact URI required by the Web Push protocol.
        frontend_dist: Folder with the built frontend, served at ``/``.
        cookie_secure: Set True when served over HTTPS so cookies are Secure-only.
    """

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_password: str = "changeme"
    secret_key: str = "dev-secret-change-me"
    data_dir: Path = BACKEND_DIR / "data"
    database_url: str = ""
    timezone: str = "Asia/Ho_Chi_Minh"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    vapid_subject: str = "mailto:admin@localhost"
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"
    cookie_secure: bool = False
    reminder_poll_seconds: int = 30

    @property
    def db_url(self) -> str:
        """Return the effective database URL, defaulting to SQLite in ``data_dir``."""
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.data_dir / 'life_planner.db'}"

    @property
    def tz(self) -> ZoneInfo:
        """Return the configured timezone as a ``ZoneInfo`` object."""
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings singleton (cached)."""
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
