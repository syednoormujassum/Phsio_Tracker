from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request

from app.auth.session_service import find_session_user
from app.core.errors import AppError
from app.db.connection import DatabaseConnection, connect_db


def get_db(request: Request) -> Iterator[DatabaseConnection]:
    db = connect_db(request.app.state.settings)
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    request: Request,
    db: DatabaseConnection = Depends(get_db),
) -> dict:
    user = find_session_user(
        db,
        request.cookies.get("session"),
        request.app.state.settings.session_secret,
        request.app.state.now(),
    )
    if not user:
        raise AppError(401, "UNAUTHENTICATED", "Sign-in is required.")
    return user


def require_role(role: str):
    def role_dependency(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] != role:
            raise AppError(403, "FORBIDDEN", "This account does not have access.")
        return user

    return role_dependency
