from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field

from app.api.dependencies import get_current_user, get_db
from app.auth.session_service import (
    authenticate_credentials,
    change_password,
    create_login_session,
    revoke_session,
)
from app.core.errors import AppError

router = APIRouter(prefix="/api")


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class ChangePasswordInput(BaseModel):
    current_password: str = Field(alias="currentPassword")
    new_password: str = Field(alias="newPassword", min_length=12)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/auth/login")
def login(payload: LoginInput, request: Request, response: Response, db=Depends(get_db)):
    now = request.app.state.now().astimezone(UTC)
    key = _client_key(request)
    attempts = request.app.state.login_attempts
    recent = [
        attempt
        for attempt in attempts.get(key, [])
        if now - attempt < timedelta(minutes=15)
    ]
    if len(recent) >= 6:
        attempts[key] = recent
        raise AppError(429, "LOGIN_RATE_LIMITED", "Too many sign-in attempts. Try again later.")
    try:
        user = authenticate_credentials(db, str(payload.email), payload.password)
    except AppError:
        recent.append(now)
        attempts[key] = recent
        raise
    attempts.pop(key, None)
    token, _expires_at = create_login_session(
        db,
        user["id"],
        request.app.state.settings.session_secret,
        request.app.state.settings.session_ttl_hours,
        now,
    )
    response.set_cookie(
        "session",
        token,
        max_age=request.app.state.settings.session_ttl_hours * 3600,
        path="/api",
        httponly=True,
        secure=request.app.state.settings.secure_cookies,
        samesite="lax",
    )
    return {"user": user}


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db=Depends(get_db)):
    revoke_session(
        db,
        request.cookies.get("session"),
        request.app.state.settings.session_secret,
    )
    response = Response(status_code=204)
    response.delete_cookie(
        "session",
        path="/api",
        httponly=True,
        secure=request.app.state.settings.secure_cookies,
        samesite="lax",
    )
    return response


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user


@router.post("/auth/change-password", status_code=204)
def change_password_route(
    payload: ChangePasswordInput,
    request: Request,
    user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    token = request.cookies.get("session")
    if not token:
        raise AppError(401, "UNAUTHENTICATED", "Sign-in is required.")
    change_password(
        db,
        user["id"],
        token,
        payload.current_password,
        payload.new_password,
        request.app.state.settings.session_secret,
    )
    return Response(status_code=204)
