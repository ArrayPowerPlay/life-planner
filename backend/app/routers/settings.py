"""User preferences, LLM model listing, Web Push subscriptions and backup download."""

import sqlite3
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import engine, get_db
from app.models import PushSubscription
from app.services import llm, push, settings_store
from app.services.clock import now_local

router = APIRouter(tags=["settings"])


class SettingsPatch(BaseModel):
    """Preferences to change (only sent keys are updated)."""

    language: str | None = None
    llm_provider: str | None = None
    llm_model: str | None = None


class PushSubIn(BaseModel):
    """A browser PushSubscription serialized with ``toJSON()``."""

    endpoint: str
    keys: dict[str, str]
    user_agent: str = ""


class EndpointIn(BaseModel):
    """Identifies a push subscription."""

    endpoint: str


def _settings_out(db: Session) -> dict:
    """Return preferences plus read-only server info for the settings page."""
    s = get_settings()
    provider, model = llm.current_choice(db)
    return {
        **settings_store.get_all(db),
        "llm_provider": provider,
        "llm_model": model,
        "providers": [
            {"name": "gemini", "configured": bool(s.gemini_api_key)},
            {"name": "openai", "configured": bool(s.openai_api_key) or "localhost" in s.openai_base_url},
        ],
        "timezone": s.timezone,
    }


@router.get("/settings")
def read_settings(db: Session = Depends(get_db)) -> dict:
    """Return all preferences."""
    return _settings_out(db)


@router.patch("/settings")
def update_settings(body: SettingsPatch, db: Session = Depends(get_db)) -> dict:
    """Update preferences."""
    data = body.model_dump(exclude_unset=True)
    if "llm_provider" in data and data["llm_provider"] not in llm.PROVIDERS:
        raise HTTPException(400, "Unknown provider")
    try:
        for k, v in data.items():
            if v is not None:
                settings_store.set_setting(db, k, v)
    except (KeyError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    db.commit()
    return _settings_out(db)


@router.get("/llm/models")
async def list_models(provider: str) -> list[str]:
    """List models available from ``provider`` (fetched live from its API)."""
    if provider not in llm.PROVIDERS:
        raise HTTPException(400, "Unknown provider")
    try:
        return await llm.PROVIDERS[provider].list_models()
    except (llm.LLMError, Exception) as exc:  # network errors become a clean 502
        raise HTTPException(502, str(exc)) from exc


@router.get("/push/public-key")
def push_public_key() -> dict:
    """Return the VAPID public key used by the browser to subscribe."""
    return {"key": push.public_key_b64()}


@router.post("/push/subscribe", status_code=201)
def push_subscribe(body: PushSubIn, db: Session = Depends(get_db)) -> dict:
    """Store (or refresh) a device's push subscription."""
    if "p256dh" not in body.keys or "auth" not in body.keys:
        raise HTTPException(400, "Missing keys")
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint)
        db.add(sub)
    sub.p256dh, sub.auth = body.keys["p256dh"], body.keys["auth"]
    sub.user_agent = body.user_agent[:300]
    db.commit()
    return {"ok": True}


@router.post("/push/unsubscribe")
def push_unsubscribe(body: EndpointIn, db: Session = Depends(get_db)) -> dict:
    """Forget a device's push subscription."""
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if sub:
        db.delete(sub)
        db.commit()
    return {"ok": True}


@router.post("/push/test")
def push_test(db: Session = Depends(get_db)) -> dict:
    """Send a test notification to every subscribed device."""
    lang = settings_store.get_setting(db, "language")
    title = "Life Planner"
    body = "Thông báo hoạt động tốt!" if lang == "vi" else "Notifications work!"
    return {"delivered": push.send_to_all(db, title, body, url="/settings", tag="test")}


@router.get("/backup")
def backup(tasks: BackgroundTasks) -> FileResponse:
    """Download a consistent copy of the SQLite database (online backup API)."""
    url = engine.url
    if url.get_backend_name() != "sqlite" or not url.database:
        raise HTTPException(400, "Backup download is only available for SQLite")
    tmp = Path(tempfile.mkdtemp(prefix="lp-backup-")) / "backup.db"
    src = sqlite3.connect(url.database)
    dst = sqlite3.connect(tmp)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    tasks.add_task(lambda: (tmp.unlink(missing_ok=True), tmp.parent.rmdir()))
    name = f"life-planner-{now_local():%Y%m%d-%H%M}.db"
    return FileResponse(tmp, filename=name, media_type="application/x-sqlite3")
