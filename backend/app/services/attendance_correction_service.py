from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.core.errors import AppError
from app.db.connection import DatabaseConnection
from app.db.migrations import transaction


def correct_attendance(
    db: DatabaseConnection,
    *,
    attendance_id: str,
    doctor_id: str,
    status: str,
    reason: str,
) -> dict:
    if status not in {"present", "absent"} or not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 500:
        raise AppError(
            400,
            "INVALID_CORRECTION",
            "A valid status and correction reason of at most 500 characters are required.",
        )
    with transaction(db):
        attendance = db.execute(
            "SELECT id, status FROM attendance_records WHERE id = ?",
            (attendance_id,),
        ).fetchone()
        if not attendance:
            raise AppError(404, "ATTENDANCE_NOT_FOUND", "Attendance record was not found.")
        if attendance["status"] == status:
            raise AppError(400, "UNCHANGED_STATUS", "The new status must differ from the current status.")
        updated_at = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        db.execute(
            """
            UPDATE attendance_records SET status = ?,
              updated_at = ?
            WHERE id = ?
            """,
            (status, updated_at, attendance_id),
        )
        db.execute(
            """
            INSERT INTO attendance_changes
              (id, attendance_id, changed_by, previous_status, new_status, reason)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (str(uuid4()), attendance_id, doctor_id, attendance["status"], status, reason.strip()),
        )
    return {"id": attendance_id, "status": status}
