"""Shared-password authentication helpers for the intranet web app."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import Request

COOKIE_NAME = "video2robot_session"
SESSION_MAX_AGE_SECONDS = int(os.environ.get("VIDEO2ROBOT_SESSION_MAX_AGE", str(7 * 24 * 3600)))
WEB_PASSWORD = os.environ.get("VIDEO2ROBOT_WEB_PASSWORD", "video2robot")
_SECRET = os.environ.get("VIDEO2ROBOT_COOKIE_SECRET", WEB_PASSWORD)


def _sign(payload: str) -> str:
    return hmac.new(_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def create_session_cookie() -> str:
    """Create a signed cookie value."""
    payload = str(int(time.time()))
    token = f"{payload}.{_sign(payload)}"
    return base64.urlsafe_b64encode(token.encode("utf-8")).decode("ascii")


def validate_session_cookie(value: str | None) -> bool:
    """Validate a signed session cookie."""
    if not value:
        return False
    try:
        token = base64.urlsafe_b64decode(value.encode("ascii")).decode("utf-8")
        issued_at, signature = token.split(".", 1)
        expected = _sign(issued_at)
        if not hmac.compare_digest(signature, expected):
            return False
        age = time.time() - int(issued_at)
        return 0 <= age <= SESSION_MAX_AGE_SECONDS
    except Exception:
        return False


def is_authenticated(request: "Request") -> bool:
    """Return whether the request has a valid web session."""
    return validate_session_cookie(request.cookies.get(COOKIE_NAME))


def password_matches(password: str) -> bool:
    """Constant-time shared password comparison."""
    return hmac.compare_digest(password, WEB_PASSWORD)
