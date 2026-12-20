from __future__ import annotations

import sqlite3
import smtplib
from datetime import UTC, datetime
from uuid import uuid4

from app.core.errors import AppError
from app.db.connection import DATABASE_ERRORS, DatabaseConnection
from app.db.migrations import transaction
from app.lib.time import get_week_bounds as _get_week_bounds
from app.lib.time import utc_iso
from app.services.attendance_service import get_patient_attendance_report as _get_patient_attendance_report


def get_week_bounds(week_start_local: str, time_zone: str) -> dict[str, str]:
    return _get_week_bounds(week_start_local, time_zone)


def _clinic_configuration(db: DatabaseConnection, requested_time_zone: str | None = None):
    clinic = db.execute("SELECT * FROM clinic WHERE id = 'default'").fetchone()
    time_zone = requested_time_zone or (clinic["time_zone"] if clinic else None)
    if not time_zone:
        raise AppError(500, "CLINIC_NOT_CONFIGURED", "Clinic time zone is not configured.")
    return clinic, time_zone


def _week_report_data(
    db: DatabaseConnection,
    week_start_local: str,
    bounds: dict[str, str],
    run: sqlite3.Row | dict,
) -> dict:
    sessions = db.execute(
        """
        SELECT s.id, s.title, s.starts_at AS startsAt, s.ends_at AS endsAt,
          s.time_zone AS timeZone
        FROM physio_sessions s
        WHERE s.status = 'scheduled'
          AND s.starts_at >= ? AND s.starts_at < ?
        ORDER BY s.starts_at
        """,
        (bounds["startUtc"], bounds["endExclusiveUtc"]),
    ).fetchall()
    session_rows = []
    for session in sessions:
        patients = db.execute(
            """
            SELECT u.id AS patientId, u.display_name AS displayName,
              a.id AS attendanceId, a.status, a.check_in_at AS checkInAt
            FROM enrollments e
            JOIN users u ON u.id = e.patient_id
            LEFT JOIN attendance_records a ON a.enrollment_id = e.id
            WHERE e.session_id = ?
              AND e.enrolled_at <= ?
              AND (e.removed_at IS NULL OR e.removed_at > ?)
            ORDER BY u.display_name COLLATE NOCASE
            """,
            (session["id"], session["endsAt"], session["endsAt"]),
        ).fetchall()
        session_rows.append(
            {
                **dict(session),
                "patients": [
                    {**dict(patient), "status": patient["status"] or "absent"}
                    for patient in patients
                ],
            }
        )
    people = [person for session in session_rows for person in session["patients"]]
    present = sum(person["status"] == "present" for person in people)
    absent = sum(person["status"] == "absent" for person in people)
    return {
        "id": run["id"],
        "weekStart": week_start_local,
        "weekEnd": bounds["endLocal"],
        "status": run["status"],
        "generatedAt": run["generated_at"],
        "emailStatus": run["email_status"],
        "emailSentAt": run["email_sent_at"],
        "lastErrorCode": run["last_error_code"],
        "sessions": session_rows,
        "totals": {
            "sessions": len(session_rows),
            "patients": len(people),
            "present": present,
            "absent": absent,
            "rate": round((present / len(people)) * 100, 2) if people else 0,
        },
    }


def get_weekly_report(db: DatabaseConnection, week_start_local: str) -> dict:
    _, time_zone = _clinic_configuration(db)
    try:
        bounds = get_week_bounds(week_start_local, time_zone)
    except (TypeError, ValueError) as error:
        raise AppError(400, "INVALID_REPORT_WEEK", "A weekly report must start on a valid Monday date.") from error
    run = db.execute(
        "SELECT * FROM weekly_report_runs WHERE week_start_local = ?",
        (week_start_local,),
    ).fetchone()
    if not run:
        raise AppError(404, "REPORT_NOT_FOUND", "The weekly report has not been prepared.")
    if run["status"] == "failed":
        raise AppError(503, run["last_error_code"] or "REPORT_FAILED", "The weekly report could not be prepared.")
    return _week_report_data(db, week_start_local, bounds, run)


def generate_weekly_report(
    db: DatabaseConnection,
    *,
    week_start_local: str,
    now: datetime | None = None,
    time_zone: str | None = None,
    doctor_email: str | None = None,
    app_base_url: str = "",
    email_notifier=None,
) -> dict:
    generated_at = (now or datetime.now(UTC)).astimezone(UTC)
    clinic, clinic_time_zone = _clinic_configuration(db, time_zone)
    bounds = get_week_bounds(week_start_local, clinic_time_zone)
    run = db.execute(
        "SELECT * FROM weekly_report_runs WHERE week_start_local = ?",
        (week_start_local,),
    ).fetchone()
    if not run or run["status"] != "ready":
        report_id = run["id"] if run else str(uuid4())
        try:
            with transaction(db):
                ended_sessions = db.execute(
                    """
                    SELECT s.id, s.ends_at
                    FROM physio_sessions s
                    WHERE s.status = 'scheduled'
                      AND s.starts_at >= ? AND s.starts_at < ?
                      AND s.ends_at <= ?
                    """,
                    (
                        bounds["startUtc"],
                        bounds["endExclusiveUtc"],
                        utc_iso(generated_at),
                    ),
                ).fetchall()
                for session in ended_sessions:
                    eligible = db.execute(
                        """
                        SELECT id FROM enrollments
                        WHERE session_id = ? AND enrolled_at <= ?
                          AND (removed_at IS NULL OR removed_at > ?)
                        """,
                        (session["id"], session["ends_at"], session["ends_at"]),
                    ).fetchall()
                    for enrollment in eligible:
                        if getattr(db, "dialect", "sqlite") == "mysql":
                            insert_absence = """
                                INSERT INTO attendance_records (id, enrollment_id, status)
                                VALUES (?, ?, 'absent')
                                ON DUPLICATE KEY UPDATE id = id
                            """
                        else:
                            insert_absence = """
                                INSERT INTO attendance_records (id, enrollment_id, status)
                                VALUES (?, ?, 'absent')
                                ON CONFLICT(enrollment_id) DO NOTHING
                            """
                        db.execute(insert_absence, (str(uuid4()), enrollment["id"]))
                if getattr(db, "dialect", "sqlite") == "mysql":
                    upsert_report = """
                        INSERT INTO weekly_report_runs
                          (id, week_start_local, week_end_local, status, generated_at, last_error_code, email_status)
                        VALUES (?, ?, ?, 'ready', ?, NULL, 'pending')
                        ON DUPLICATE KEY UPDATE
                          week_end_local = VALUES(week_end_local),
                          status = 'ready',
                          generated_at = VALUES(generated_at),
                          last_error_code = NULL,
                          email_status = CASE
                            WHEN email_status = 'sent' THEN 'sent'
                            ELSE 'pending'
                          END
                    """
                else:
                    upsert_report = """
                        INSERT INTO weekly_report_runs
                          (id, week_start_local, week_end_local, status, generated_at, last_error_code, email_status)
                        VALUES (?, ?, ?, 'ready', ?, NULL, 'pending')
                        ON CONFLICT(week_start_local) DO UPDATE SET
                          week_end_local = excluded.week_end_local,
                          status = 'ready',
                          generated_at = excluded.generated_at,
                          last_error_code = NULL,
                          email_status = CASE
                            WHEN weekly_report_runs.email_status = 'sent' THEN 'sent'
                            ELSE 'pending'
                          END
                    """
                db.execute(
                    upsert_report,
                    (report_id, week_start_local, bounds["endLocal"], utc_iso(generated_at)),
                )
        except DATABASE_ERRORS:
            with transaction(db):
                if getattr(db, "dialect", "sqlite") == "mysql":
                    fail_report = """
                        INSERT INTO weekly_report_runs
                          (id, week_start_local, week_end_local, status, last_error_code, email_status)
                        VALUES (?, ?, ?, 'failed', 'REPORT_STORAGE_FAILED', 'pending')
                        ON DUPLICATE KEY UPDATE
                          status = 'failed', last_error_code = VALUES(last_error_code)
                    """
                else:
                    fail_report = """
                        INSERT INTO weekly_report_runs
                          (id, week_start_local, week_end_local, status, last_error_code, email_status)
                        VALUES (?, ?, ?, 'failed', 'REPORT_STORAGE_FAILED', 'pending')
                        ON CONFLICT(week_start_local) DO UPDATE SET
                          status = 'failed', last_error_code = excluded.last_error_code
                    """
                db.execute(fail_report, (report_id, week_start_local, bounds["endLocal"]))
            return {
                "id": report_id,
                "weekStart": week_start_local,
                "weekEnd": bounds["endLocal"],
                "status": "failed",
                "lastErrorCode": "REPORT_STORAGE_FAILED",
            }
        run = db.execute(
            "SELECT * FROM weekly_report_runs WHERE week_start_local = ?",
            (week_start_local,),
        ).fetchone()

    if run["email_status"] != "sent":
        recipient = doctor_email or (clinic["doctor_email"] if clinic else None)
        if not recipient or email_notifier is None:
            email_error_code = "EMAIL_NOT_CONFIGURED"
        else:
            try:
                report_url = f"{app_base_url.rstrip('/')}/?reportWeek={week_start_local}"
                email_notifier.send_report_ready(recipient, report_url)
                email_error_code = None
            except RuntimeError as error:
                email_error_code = (
                    "EMAIL_NOT_CONFIGURED"
                    if str(error) == "EMAIL_NOT_CONFIGURED"
                    else "EMAIL_DELIVERY_FAILED"
                )
            except (OSError, smtplib.SMTPException):
                email_error_code = "EMAIL_DELIVERY_FAILED"
        with transaction(db):
            db.execute(
                """
                UPDATE weekly_report_runs SET
                  email_status = ?, email_sent_at = ?, last_error_code = ?
                WHERE week_start_local = ?
                """,
                (
                    "sent" if email_error_code is None else "failed",
                    utc_iso(generated_at) if email_error_code is None else None,
                    email_error_code,
                    week_start_local,
                ),
            )
        run = db.execute(
            "SELECT * FROM weekly_report_runs WHERE week_start_local = ?",
            (week_start_local,),
        ).fetchone()
    return _week_report_data(db, week_start_local, bounds, run)


def get_patient_attendance_report(db: DatabaseConnection, patient_id: str, *, from_date=None, to_date=None) -> dict:
    return _get_patient_attendance_report(
        db, patient_id, from_date=from_date, to_date=to_date
    )
