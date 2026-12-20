from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pwdlib import PasswordHash

from app.core.errors import AppError
from app.db.connection import DatabaseConnection
from app.db.migrations import transaction

PASSWORD_HASHER = PasswordHash.recommended()


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password, encoded)
    except (ValueError, TypeError):
        return False


def token_digest(token: str, secret: str) -> str:
    return hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest()


def create_login_session(
    db: DatabaseConnection,
    user_id: str,
    secret: str,
    ttl_hours: int,
    now: datetime,
) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    expires_at = (now + timedelta(hours=ttl_hours)).astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with transaction(db):
        db.execute(
            "INSERT INTO login_sessions (id, user_id, token_hash, expires_at) VALUES (?, ?, ?, ?)",
            (str(uuid4()), user_id, token_digest(token, secret), expires_at),
        )
    return token, expires_at


def find_session_user(
    db: DatabaseConnection,
    token: str | None,
    secret: str,
    now: datetime,
) -> dict | None:
    if not token:
        return None
    expires_after = now.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    row = db.execute(
        """
        SELECT u.id, u.role, u.display_name, u.active
        FROM login_sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token_hash = ? AND s.expires_at > ?
        """,
        (token_digest(token, secret), expires_after),
    ).fetchone()
    if not row or not row["active"]:
        return None
    return {"id": row["id"], "role": row["role"], "displayName": row["display_name"]}


def revoke_session(db: DatabaseConnection, token: str | None, secret: str) -> None:
    if token:
        with transaction(db):
            db.execute("DELETE FROM login_sessions WHERE token_hash = ?", (token_digest(token, secret),))


def authenticate_credentials(db: DatabaseConnection, email: str, password: str) -> dict:
    user = db.execute(
        """
        SELECT id, role, display_name, password_hash, active
        FROM users WHERE email_normalized = ?
        """,
        (normalize_email(email),),
    ).fetchone()
    if not user or not user["active"] or not verify_password(password, user["password_hash"]):
        raise AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    return {"id": user["id"], "role": user["role"], "displayName": user["display_name"]}


def ensure_doctor_account(
    db: DatabaseConnection,
    *,
    email: str,
    password: str,
    display_name: str,
    clinic_name: str,
    time_zone: str,
    doctor_email: str,
) -> dict[str, str | bool]:
    existing = db.execute("SELECT id FROM users WHERE role = 'doctor'").fetchone()
    if existing:
        return {"id": existing["id"], "created": False}
    if not email.strip() or not password.strip():
        raise ValueError("Doctor bootstrap email and password are required.")
    if len(password) < 12:
        raise ValueError("Doctor bootstrap password must be at least 12 characters.")
    password_hash = hash_password(password)
    doctor_id = str(uuid4())
    timestamp = datetime.now(UTC)
    created_at = timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with transaction(db):
        clinic_id = db.execute("SELECT id FROM clinic WHERE id = 'default'").fetchone()
        clinic_values = (
            clinic_name or "Physiotherapy Clinic",
            time_zone,
            doctor_email or normalize_email(email),
            created_at,
        )
        if clinic_id:
            db.execute(
                """
                UPDATE clinic SET name = ?, time_zone = ?, doctor_email = ?, updated_at = ?
                WHERE id = 'default'
                """,
                clinic_values,
            )
        else:
            db.execute(
                """
                INSERT INTO clinic
                  (id, name, time_zone, doctor_email, created_at, updated_at)
                VALUES ('default', ?, ?, ?, ?, ?)
                """,
                (*clinic_values[:3], created_at, created_at),
            )
        db.execute(
            """
            INSERT INTO users
              (id, role, email_normalized, display_name, password_hash, active, created_at, updated_at)
            VALUES (?, 'doctor', ?, ?, ?, 1, ?, ?)
            """,
            (doctor_id, normalize_email(email), display_name, password_hash, created_at, created_at),
        )
    return {"id": doctor_id, "created": True}


def change_password(
    db: DatabaseConnection,
    user_id: str,
    current_token: str,
    current_password: str,
    new_password: str,
    secret: str,
) -> None:
    if len(new_password) < 12:
        raise AppError(400, "INVALID_INPUT", "A new password of at least 12 characters is required.")
    user = db.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user or not verify_password(current_password, user["password_hash"]):
        raise AppError(401, "INVALID_CREDENTIALS", "Current password is incorrect.")
    updated_at = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with transaction(db):
        db.execute(
            """
            UPDATE users SET password_hash = ?,
              updated_at = ?
            WHERE id = ?
            """,
            (hash_password(new_password), updated_at, user_id),
        )
        db.execute(
            "DELETE FROM login_sessions WHERE user_id = ? AND token_hash != ?",
            (user_id, token_digest(current_token, secret)),
        )
