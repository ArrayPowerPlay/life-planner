"""Single-password authentication.

The app has exactly one user. Logging in with ``APP_PASSWORD`` sets a signed,
httpOnly session cookie (valid 30 days). ``require_auth`` is a FastAPI
dependency that rejects requests without a valid cookie.
"""

import hmac
import time

from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import get_settings

COOKIE_NAME = "lp_session"
MAX_AGE_SEC = 30 * 24 * 3600
_SALT = "life-planner-session"

# Simple brute-force protection: remember recent failures per client IP.
_FAILED: dict[str, list[float]] = {}
_FAIL_WINDOW_SEC = 15 * 60
_FAIL_LIMIT = 10


def _serializer() -> URLSafeTimedSerializer:
    """Return the serializer used to sign/verify session cookies."""
    return URLSafeTimedSerializer(get_settings().secret_key, salt=_SALT)


def check_password(password: str) -> bool:
    """Compare ``password`` with the configured one in constant time."""
    return hmac.compare_digest(password.encode(), get_settings().app_password.encode())


def too_many_failures(ip: str) -> bool:
    """True when ``ip`` failed to log in too often recently."""
    now = time.monotonic()
    recent = [t for t in _FAILED.get(ip, []) if now - t < _FAIL_WINDOW_SEC]
    _FAILED[ip] = recent
    return len(recent) >= _FAIL_LIMIT


def record_failure(ip: str) -> None:
    """Remember a failed login attempt from ``ip``."""
    _FAILED.setdefault(ip, []).append(time.monotonic())


def clear_failures(ip: str) -> None:
    """Forget failed attempts after a successful login."""
    _FAILED.pop(ip, None)


def set_session_cookie(response: Response) -> None:
    """Attach a fresh signed session cookie to ``response``."""
    token = _serializer().dumps({"u": 1})
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=MAX_AGE_SEC,
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Remove the session cookie from the browser."""
    response.delete_cookie(COOKIE_NAME, path="/")


def is_authenticated(request: Request) -> bool:
    """Return True if the request carries a valid, unexpired session cookie."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return False
    try:
        _serializer().loads(token, max_age=MAX_AGE_SEC)
    except (BadSignature, SignatureExpired):
        return False
    return True


def require_auth(request: Request) -> None:
    """FastAPI dependency: raise 401 unless the user is logged in."""
    if not is_authenticated(request):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
