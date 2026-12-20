from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from app.core.errors import AppError
from app.db.connection import DatabaseConnection
from app.db.migrations import transaction
from app.lib.time import parse_instant, utc_iso


def validate_schedule(input_data: dict) -> tuple[datetime, datetime, datetime, datetime, str]:
    title = input_data.get("title")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 160:
        raise AppError(400, "INVALID_SESSION", "Provide a title and valid start/end date-times.")
    try:
        starts_at = parse_instant(input_data["startsAt"])
        ends_at = parse_instant(input_data["endsAt"])
        check_in_opens_at = parse_instant(
            input_data.get("checkInOpensAt") or starts_at - timedelta(minutes=30)
        )
        check_in_closes_at = parse_instant(input_data.get("checkInClosesAt") or ends_at)
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise AppError(400, "INVALID_SESSION", "Provide a title and valid start/end date-times.") from error
    if starts_at >= ends_at or check_in_opens_at > check_in_closes_at:
        raise AppError(400, "INVALID_SESSION", "Check-in window must have valid ordered date-times.")
    return starts_at, ends_at, check_in_opens_at, check_in_closes_at, title.strip()


def validate_patients(db: DatabaseConnection, patient_ids: list[str]) -> None:
    if len(set(patient_ids)) != len(patient_ids):
        raise AppError(400, "INVALID_ROSTER", "Patient IDs must be a unique list.")
    if patient_ids:
        placeholders = ",".join("?" for _ in patient_ids)
        count = db.execute(
            f"""
            SELECT count(*) FROM users
            WHERE role = 'patient' AND active = 1 AND id IN ({placeholders})
            """,
            patient_ids,
        ).fetchone()[0]
        if count != len(patient_ids):
            raise AppError(400, "INVALID_ROSTER", "All roster patients must be active patient accounts.")


def session_roster(db: DatabaseConnection, session_id: str) -> list[dict]:
    rows = db.execute(
        """
        SELECT u.id, u.display_name AS displayName
        FROM enrollments e JOIN users u ON u.id = e.patient_id
        WHERE e.session_id = ? AND e.removed_at IS NULL
        ORDER BY u.display_name COLLATE NOCASE
        """,
        (session_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def list_sessions(db: DatabaseConnection, from_date: str | None = None, to_date: str | None = None) -> list[dict]:
    clauses = ["1 = 1"]
    values: list[str] = []
    if from_date:
        clauses.append("substr(s.starts_at, 1, 10) >= ?")
        values.append(from_date)
    if to_date:
        clauses.append("substr(s.starts_at, 1, 10) <= ?")
        values.append(to_date)
    rows = db.execute(
        f"""
        SELECT s.id, s.title, s.starts_at AS startsAt, s.ends_at AS endsAt,
          s.time_zone AS timeZone, s.check_in_opens_at AS checkInOpensAt,
          s.check_in_closes_at AS checkInClosesAt, s.status,
          (SELECT count(*) FROM enrollments e WHERE e.session_id = s.id AND e.removed_at IS NULL) AS enrolledCount
        FROM physio_sessions s
        WHERE {' AND '.join(clauses)}
        ORDER BY s.starts_at DESC
        """,
        values,
    ).fetchall()
    return [{**dict(row), "patients": session_roster(db, row["id"])} for row in rows]


def create_session(
    db: DatabaseConnection,
    doctor_id: str,
    input_data: dict,
    now: datetime,
) -> dict:
    starts_at, ends_at, opens_at, closes_at, title = validate_schedule(input_data)
    patient_ids = input_data.get("patientIds", [])
    if not isinstance(patient_ids, list) or not all(isinstance(item, str) for item in patient_ids):
        raise AppError(400, "INVALID_ROSTER", "Patient IDs must be a unique list.")
    validate_patients(db, patient_ids)
    clinic = db.execute("SELECT time_zone FROM clinic WHERE id = 'default'").fetchone()
    if not clinic:
        raise AppError(500, "CLINIC_NOT_CONFIGURED", "Clinic configuration is missing.")
    session_id = str(uuid4())
    enrolled_at = utc_iso(now)
    with transaction(db):
        db.execute(
            """
            INSERT INTO physio_sessions
              (id, title, starts_at, ends_at, time_zone, check_in_opens_at, check_in_closes_at, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                title,
                utc_iso(starts_at),
                utc_iso(ends_at),
                clinic["time_zone"],
                utc_iso(opens_at),
                utc_iso(closes_at),
                doctor_id,
            ),
        )
        db.executemany(
            """
            INSERT INTO enrollments (id, session_id, patient_id, enrolled_at)
            VALUES (?, ?, ?, ?)
            """,
            [(str(uuid4()), session_id, patient_id, enrolled_at) for patient_id in patient_ids],
        )
    return next(session for session in list_sessions(db) if session["id"] == session_id)


def update_session(db: DatabaseConnection, session_id: str, input_data: dict, now: datetime) -> dict:
    existing = db.execute("SELECT * FROM physio_sessions WHERE id = ?", (session_id,)).fetchone()
    if not existing:
        raise AppError(404, "SESSION_NOT_FOUND", "Session was not found.")
    next_schedule = {
        "title": input_data.get("title", existing["title"]),
        "startsAt": input_data.get("startsAt", existing["starts_at"]),
        "endsAt": input_data.get("endsAt", existing["ends_at"]),
        "checkInOpensAt": input_data.get("checkInOpensAt", existing["check_in_opens_at"]),
        "checkInClosesAt": input_data.get("checkInClosesAt", existing["check_in_closes_at"]),
    }
    starts_at, ends_at, opens_at, closes_at, title = validate_schedule(next_schedule)
    status = input_data.get("status", existing["status"])
    if status not in {"scheduled", "cancelled"}:
        raise AppError(400, "INVALID_SESSION", "Session status must be scheduled or cancelled.")
    patient_ids = input_data.get("patientIds")
    if patient_ids is not None:
        if not isinstance(patient_ids, list) or not all(isinstance(item, str) for item in patient_ids):
            raise AppError(400, "INVALID_ROSTER", "Patient IDs must be a unique list.")
        validate_patients(db, patient_ids)
    with transaction(db):
        db.execute(
            """
            UPDATE physio_sessions SET title = ?, starts_at = ?, ends_at = ?,
              check_in_opens_at = ?, check_in_closes_at = ?, status = ?,
              updated_at = ?
            WHERE id = ?
            """,
            (
                title,
                utc_iso(starts_at),
                utc_iso(ends_at),
                utc_iso(opens_at),
                utc_iso(closes_at),
                status,
                utc_iso(now),
                session_id,
            ),
        )
        if patient_ids is not None:
            current = {
                row["patient_id"]
                for row in db.execute(
                    "SELECT patient_id FROM enrollments WHERE session_id = ? AND removed_at IS NULL",
                    (session_id,),
                )
            }
            desired = set(patient_ids)
            for patient_id in current - desired:
                db.execute(
                    "UPDATE enrollments SET removed_at = ? WHERE session_id = ? AND patient_id = ?",
                    (utc_iso(now), session_id, patient_id),
                )
            for patient_id in desired - current:
                if getattr(db, "dialect", "sqlite") == "mysql":
                    query = """
                        INSERT INTO enrollments (id, session_id, patient_id, enrolled_at)
                        VALUES (?, ?, ?, ?)
                        ON DUPLICATE KEY UPDATE removed_at = NULL
                    """
                else:
                    query = """
                        INSERT INTO enrollments (id, session_id, patient_id, enrolled_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(session_id, patient_id) DO UPDATE SET removed_at = NULL
                    """
                db.execute(query, (str(uuid4()), session_id, patient_id, utc_iso(now)))
    return next(session for session in list_sessions(db) if session["id"] == session_id)
