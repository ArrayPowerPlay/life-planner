"""Login / logout endpoints for the single-user password auth."""

import asyncio

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel

from app import auth

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    """Login request body."""

    password: str


@router.post("/login")
async def login(body: LoginIn, request: Request, response: Response) -> dict:
    """Check the password and set the session cookie.

    Failed attempts are slowed down (1 s) and limited per client IP.
    """
    ip = request.client.host if request.client else "?"
    if auth.too_many_failures(ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts, try later")
    if not auth.check_password(body.password):
        auth.record_failure(ip)
        await asyncio.sleep(1)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong password")
    auth.clear_failures(ip)
    auth.set_session_cookie(response)
    return {"ok": True}


@router.post("/logout")
def logout(response: Response) -> dict:
    """Clear the session cookie."""
    auth.clear_session_cookie(response)
    return {"ok": True}


@router.get("/me")
def me(request: Request) -> dict:
    """Tell the frontend whether the current browser is logged in."""
    return {"authenticated": auth.is_authenticated(request)}
