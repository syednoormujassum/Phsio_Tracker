from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.auth.session_service import hash_password, normalize_email
from app.core.errors import AppError
from app.db.connection import (
    DATABASE_INTEGRITY_ERRORS,
    DatabaseConnection,
    DatabaseIntegrityError,
)
from app.db.migrations import transaction


def create_patient(db: DatabaseConnection, input_data: dict) -> dict:
    display_name = str(input_data.get("displayName", "")).strip()
    email = normalize_email(input_data.get("email", ""))
    password = input_data.get("temporaryPassword")
    if not display_name or len(display_name) > 160 or not email or not isinstance(password, str) or len(password) < 12:
        raise AppError(
            400,
            "INVALID_INPUT",
            "Name, valid email, and a temporary password of at least 12 characters are required.",
        )
    patient_id = str(uuid4())
    try:
        with transaction(db):
            db.execute(
                """
                INSERT INTO users (id, role, email_normalized, display_name, password_hash, active)
                VALUES (?, 'patient', ?, ?, ?, 1)
                """,
                (patient_id, email, display_name, hash_password(password)),
            )
    except DATABASE_INTEGRITY_ERRORS as error:
        if (
            "UNIQUE" in str(error).upper()
            or "DUPLICATE" in str(error).upper()
            or (isinstance(error, DatabaseIntegrityError) and error.code == 1062)
        ):
            raise AppError(409, "EMAIL_IN_USE", "An account already uses this email address.") from error
        raise
    return {
        "id": patient_id,
        "role": "patient",
        "email": email,
        "displayName": display_name,
        "active": True,
    }


def update_patient(db: DatabaseConnection, patient_id: str, input_data: dict) -> dict:
    patient = db.execute(
        "SELECT id FROM users WHERE id = ? AND role = 'patient'",
        (patient_id,),
    ).fetchone()
    if not patient:
        raise AppError(404, "PATIENT_NOT_FOUND", "Patient was not found.")
    display_name = input_data.get("displayName")
    active = input_data.get("active")
    if display_name is not None:
        display_name = str(display_name).strip()
        if not display_name or len(display_name) > 160:
            raise AppError(400, "INVALID_INPUT", "Display name must contain 1 to 160 characters.")
    if active is not None and not isinstance(active, bool):
        raise AppError(400, "INVALID_INPUT", "Active must be a boolean.")
    if display_name is None and active is None:
        raise AppError(400, "INVALID_INPUT", "Provide a display name or active status.")
    updated_at = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with transaction(db):
        db.execute(
            """
            UPDATE users SET
              display_name = COALESCE(?, display_name),
              active = COALESCE(?, active),
              updated_at = ?
            WHERE id = ?
            """,
            (display_name, None if active is None else int(active), updated_at, patient_id),
        )
        if active is False:
            db.execute("DELETE FROM login_sessions WHERE user_id = ?", (patient_id,))
    updated = db.execute(
        """
        SELECT id, role, email_normalized AS email, display_name AS displayName, active
        FROM users WHERE id = ?
        """,
        (patient_id,),
    ).fetchone()
    return {**dict(updated), "active": bool(updated["active"])}


def list_patients(db: DatabaseConnection) -> list[dict]:
    patients = db.execute(
        """
        SELECT id, email_normalized AS email, display_name AS displayName,
          active, created_at AS createdAt
        FROM users WHERE role = 'patient' ORDER BY display_name COLLATE NOCASE
        """
    ).fetchall()
    return [{**dict(patient), "active": bool(patient["active"])} for patient in patients]
