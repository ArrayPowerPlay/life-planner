"""Test fixtures: an isolated SQLite database and a logged-in API client.

Environment variables are set *before* the app is imported so the engine
points at a temporary folder and the reminder loop is disabled.
"""

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="lp-test-")
os.environ["DATA_DIR"] = _TMP
os.environ["APP_PASSWORD"] = "secret"
os.environ["REMINDER_POLL_SECONDS"] = "0"
os.environ["GEMINI_API_KEY"] = ""  # never call a real LLM from tests
os.environ["FRONTEND_DIST"] = os.path.join(_TMP, "no-dist")

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine, init_db
from app.main import app


@pytest.fixture()
def client() -> TestClient:
    """A TestClient on a fresh database, already logged in."""
    Base.metadata.drop_all(engine)
    init_db()
    with TestClient(app) as c:
        r = c.post("/api/auth/login", json={"password": "secret"})
        assert r.status_code == 200
        yield c
