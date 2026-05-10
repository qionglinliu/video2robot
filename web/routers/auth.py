"""Authentication API."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from ..auth import COOKIE_NAME, SESSION_MAX_AGE_SECONDS, create_session_cookie, password_matches

router = APIRouter()


class LoginRequest(BaseModel):
    password: str


@router.post("/login")
async def login(request: LoginRequest, response: Response):
    """Log in with the shared intranet password."""
    if not password_matches(request.password):
        raise HTTPException(status_code=401, detail="Invalid password")

    response.set_cookie(
        COOKIE_NAME,
        create_session_cookie(),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
    )
    return {"status": "ok"}


@router.post("/logout")
async def logout(response: Response):
    """Clear the current web session."""
    response.delete_cookie(COOKIE_NAME)
    return {"status": "ok"}
