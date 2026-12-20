from __future__ import annotations

from uuid import uuid4

from app.core.errors import AppError
from app.db.connection import DatabaseConnection
from app.db.migrations import transaction

ALLOWED_LANGUAGES = {"ur", "hi", "en"}


def create_feedback(
    db: DatabaseConnection,
    *,
    patient_id: str,
    session_id: str,
    source_language: str,
    english_text: str,
) -> dict:
    text = english_text.strip() if isinstance(english_text, str) else ""
    if source_language not in ALLOWED_LANGUAGES or not text or len(text) > 5000:
        raise AppError(
            400,
            "INVALID_FEEDBACK",
            "Provide a supported source language and English feedback of 1 to 5000 characters.",
        )
    session = db.execute("SELECT id FROM physio_sessions WHERE id = ?", (session_id,)).fetchone()
    if not session:
        raise AppError(404, "SESSION_NOT_FOUND", "Session was not found.")
    attended = db.execute(
        """
        SELECT 1
        FROM enrollments e
        JOIN attendance_records a ON a.enrollment_id = e.id
        WHERE e.session_id = ? AND e.patient_id = ? AND a.status = 'present'
        """,
        (session_id, patient_id),
    ).fetchone()
    if not attended:
        raise AppError(403, "ATTENDANCE_REQUIRED", "Feedback is available only after attending this session.")
    feedback_id = str(uuid4())
    with transaction(db):
        db.execute(
            """
            INSERT INTO session_feedback (id, patient_id, session_id, source_language, english_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (feedback_id, patient_id, session_id, source_language, text),
        )
    return {
        "id": feedback_id,
        "patientId": patient_id,
        "sessionId": session_id,
        "sourceLanguage": source_language,
        "englishText": text,
    }


def list_session_feedback(db: DatabaseConnection, *, session_id: str, user: dict) -> list[dict]:
    if not db.execute("SELECT id FROM physio_sessions WHERE id = ?", (session_id,)).fetchone():
        raise AppError(404, "SESSION_NOT_FOUND", "Session was not found.")
    query = """
        SELECT id, patient_id AS patientId, session_id AS sessionId,
          source_language AS sourceLanguage, english_text AS englishText,
          created_at AS createdAt
        FROM session_feedback WHERE session_id = ?
    """
    values: list[str] = [session_id]
    if user["role"] == "patient":
        query += " AND patient_id = ?"
        values.append(user["id"])
    query += " ORDER BY created_at DESC"
    return [dict(row) for row in db.execute(query, values).fetchall()]
