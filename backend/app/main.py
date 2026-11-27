"""FastAPI application entry point.

Serves the JSON API under ``/api`` (all routes except auth require login) and
the built Svelte frontend (``frontend/dist``) for every other path, falling
back to ``index.html`` so client-side routes work on reload. Also starts the
background reminder loop.

Run in development with::

    uv run fastapi dev app/main.py
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.auth import require_auth
from app.config import get_settings
from app.db import init_db
from app.routers import ai, body, events, goals, gym, ics, important_dates, settings, today
from app.routers import auth as auth_router
from app.services.reminders import reminder_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create tables, then run the reminder loop for the app's lifetime."""
    settings = get_settings()
    if settings.app_password == "changeme" or settings.secret_key == "dev-secret-change-me":
        logging.getLogger("app").warning(
            "APP_PASSWORD / SECRET_KEY still have default values - set them in backend/.env!"
        )
    init_db()
    stop = asyncio.Event()
    task = None
    if settings.reminder_poll_seconds > 0:
        task = asyncio.create_task(reminder_loop(stop))
    yield
    stop.set()
    if task:
        await task


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    app = FastAPI(title="Life Planner", lifespan=lifespan)

    api = APIRouter(prefix="/api")
    api.include_router(auth_router.router)
    api.include_router(ics.public_router)
    api.include_router(ics.private_router)
    protected = APIRouter(dependencies=[Depends(require_auth)])
    for r in (events, goals, important_dates, gym, body, ai, settings, today):
        protected.include_router(r.router)
    api.include_router(protected)

    @api.get("/health")
    def health() -> dict:
        """Liveness probe (no auth)."""
        return {"ok": True}

    app.include_router(api)

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def api_not_found(path: str) -> JSONResponse:
        """Unknown API paths return JSON 404 instead of the SPA page."""
        return JSONResponse({"detail": "Not found"}, status_code=404)

    dist = get_settings().frontend_dist
    if dist.is_dir():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            """Serve a built file if it exists, otherwise the SPA entry page."""
            target = (dist / path).resolve()
            if path and target.is_file() and dist.resolve() in target.parents:
                headers = {"Cache-Control": "no-cache"} if path in ("sw.js", "manifest.webmanifest") else None
                return FileResponse(target, headers=headers)
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
