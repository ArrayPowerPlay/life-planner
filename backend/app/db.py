"""Database engine, session factory and declarative base.

SQLite is used by default with WAL journaling for good concurrent read
performance. ``init_db`` creates tables and seeds reference data.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""


def _make_engine() -> Engine:
    """Create the SQLAlchemy engine and enable SQLite pragmas when relevant."""
    url = get_settings().db_url
    is_sqlite = url.startswith("sqlite")
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False} if is_sqlite else {},
    )
    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):
            """Enable WAL mode and foreign keys on every new SQLite connection."""
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()

    return engine


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a database session that is always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables (if missing) and seed the exercise library."""
    from app import models  # noqa: F401  (register models on Base.metadata)
    from app.services.exercise_library import seed_exercises

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_exercises(db)
