from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from app.core.errors import AppError
from app.db.connection import DatabaseConnection
from app.db.migrations import transaction
from app.lib.time import date_filter_bounds, utc_iso


def _time_zone(db: DatabaseConnection) -> str:
    clinic = db.execute("SELECT time_zone FROM clinic WHERE id = 'default'").fetchone()
    return clinic["time_zone"] if clinic else "UTC"


def check_in_patient(
    db: DatabaseConnection,
    *,
    patient_id: str,
    session_id: str,
    now: datetime,
) -> dict:
    timestamp = utc_iso(now)
    session = db.execute(
        """
        SELECT s.*, e.id AS enrollment_id, e.removed_at
        FROM physio_sessions s
        JOIN enrollments e ON e.session_id = s.id AND e.patient_id = ?
        WHERE s.id = ?
        """,
        (patient_id, session_id),
    ).fetchone()
    if not session:
        raise AppError(404, "SESSION_NOT_FOUND", "This session is not available to your account.")
    if session["status"] == "cancelled":
        raise AppError(409, "SESSION_CANCELLED", "This session was cancelled.")
    if session["removed_at"]:
        raise AppError(403, "NOT_ENROLLED", "You are not enrolled in this session.")
    if timestamp < session["check_in_opens_at"] or timestamp > session["check_in_closes_at"]:
        raise AppError(409, "CHECK_IN_CLOSED", "Check-in is not available at this time.")
    with transaction(db):
        if getattr(db, "dialect", "sqlite") == "mysql":
            insert_attendance = """
                INSERT INTO attendance_records (id, enrollment_id, status, check_in_at, recorded_by)
                VALUES (?, ?, 'present', ?, ?)
                ON DUPLICATE KEY UPDATE id = id
            """
        else:
            insert_attendance = """
                INSERT INTO attendance_records (id, enrollment_id, status, check_in_at, recorded_by)
                VALUES (?, ?, 'present', ?, ?)
                ON CONFLICT(enrollment_id) DO NOTHING
            """
        cursor = db.execute(
            insert_attendance,
            (str(uuid4()), session["enrollment_id"], timestamp, patient_id),
        )
        if cursor.rowcount == 0:
            raise AppError(409, "ALREADY_CHECKED_IN", "Your attendance is already recorded.")
    return {"sessionId": session_id, "status": "present", "checkInAt": timestamp}


def list_patient_sessions(
    db: DatabaseConnection,
    *,
    patient_id: str,
    from_date: str | None = None,
    to_date: str | None = None,
) -> list[dict]:
    clauses = [
        "e.patient_id = ?",
        "e.enrolled_at <= s.ends_at",
        "(e.removed_at IS NULL OR e.removed_at > s.ends_at)",
    ]
    values: list[str] = [patient_id]
    for clause, value in date_filter_bounds(from_date, to_date, _time_zone(db)):
        clauses.append(clause)
        values.append(value)
    rows = db.execute(
        f"""
        SELECT s.id, s.title, s.starts_at AS startsAt, s.ends_at AS endsAt,
          s.time_zone AS timeZone, s.status,
          s.check_in_opens_at AS checkInOpensAt, s.check_in_closes_at AS checkInClosesAt,
          a.id AS attendanceId, a.status AS attendanceStatus, a.check_in_at AS checkInAt
        FROM enrollments e
        JOIN physio_sessions s ON s.id = e.session_id
        LEFT JOIN attendance_records a ON a.enrollment_id = e.id
        WHERE {' AND '.join(clauses)}
        ORDER BY s.starts_at DESC
        """,
        values,
    ).fetchall()
    return [dict(row) for row in rows]


def list_patient_attendance(
    db: DatabaseConnection,
    *,
    patient_id: str,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    clauses = ["e.patient_id = ?"]
    values: list[str] = [patient_id]
    for clause, value in date_filter_bounds(from_date, to_date, _time_zone(db)):
        clauses.append(clause)
        values.append(value)
    rows = db.execute(
        f"""
        SELECT a.id, s.id AS sessionId, s.title, s.starts_at AS startsAt,
          s.time_zone AS timeZone, s.ends_at AS endsAt, a.status, a.check_in_at AS checkInAt
        FROM attendance_records a
        JOIN enrollments e ON e.id = a.enrollment_id
        JOIN physio_sessions s ON s.id = e.session_id
        WHERE {' AND '.join(clauses)}
        ORDER BY s.starts_at DESC
        """,
        values,
    ).fetchall()
    records = [dict(row) for row in rows]
    present = sum(record["status"] == "present" for record in records)
    absent = sum(record["status"] == "absent" for record in records)
    count = len(records)
    return {
        "records": records,
        "totals": {
            "sessions": count,
            "present": present,
            "absent": absent,
            "rate": round((present / count) * 100, 2) if count else 0,
        },
    }


def get_patient_attendance_report(
    db: DatabaseConnection,
    patient_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    patient = db.execute(
        "SELECT id, display_name AS displayName FROM users WHERE id = ? AND role = 'patient'",
        (patient_id,),
    ).fetchone()
    if not patient:
        raise AppError(404, "PATIENT_NOT_FOUND", "Patient was not found.")
    return {
        "patient": dict(patient),
        **list_patient_attendance(
            db, patient_id=patient_id, from_date=from_date, to_date=to_date
        ),
    }
