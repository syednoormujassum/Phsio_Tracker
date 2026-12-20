from __future__ import annotations

import os
from contextlib import closing
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.session_service import ensure_doctor_account
from app.core.config import Settings, validate_settings
from app.db.connection import connect_db, initialize_database
from app.lib.time import current_week_start, utc_iso
from app.main import create_app
from app.services.report_service import generate_weekly_report


@pytest.mark.skipif(
    not os.getenv("TEST_MYSQL_DATABASE"),
    reason="Set TEST_MYSQL_DATABASE to a fresh, disposable MySQL schema to run MySQL integration tests.",
)
def test_mysql_patient_checkin_and_weekly_report_workflow():
    settings = validate_settings(
        Settings(
            database_engine="mysql",
            sql_host=os.getenv("TEST_MYSQL_HOST", "127.0.0.1"),
            sql_port=int(os.getenv("TEST_MYSQL_PORT", "3306")),
            sql_db=os.environ["TEST_MYSQL_DATABASE"],
            sql_username=os.getenv("TEST_MYSQL_USERNAME", ""),
            sql_password=os.getenv("TEST_MYSQL_PASSWORD", ""),
            session_secret="test-session-secret-with-more-than-32-characters",
            clinic_name="MySQL Integration Clinic",
            clinic_time_zone="Asia/Karachi",
            doctor_email="doctor@example.com",
        )
    )
    initialize_database(settings)
    with closing(connect_db(settings)) as db:
        if db.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]:
            pytest.fail("TEST_MYSQL_DATABASE must be empty of user records before this test.")
        if db.execute("SELECT COUNT(*) AS total FROM clinic").fetchone()["total"]:
            pytest.fail("TEST_MYSQL_DATABASE must not contain a clinic record before this test.")

    now = datetime.now(UTC)
    with closing(connect_db(settings)) as db:
        doctor_account = ensure_doctor_account(
            db,
            email="doctor@example.com",
            password="a-strong-integration-password",
            display_name="Dr MySQL",
            clinic_name=settings.clinic_name,
            time_zone=settings.clinic_time_zone,
            doctor_email=settings.doctor_email,
        )
    doctor_id = str(doctor_account["id"])
    patient_id = None
    session_id = None
    week_start = current_week_start(now, settings.clinic_time_zone)
    app = create_app(settings, now=lambda: now, enable_scheduler=False)
    doctor_client = TestClient(app)
    patient_client = TestClient(app)
    try:
        login = doctor_client.post(
            "/api/auth/login",
            json={"email": "doctor@example.com", "password": "a-strong-integration-password"},
        )
        assert login.status_code == 200
        patient = doctor_client.post(
            "/api/patients",
            json={
                "displayName": "MySQL Test Patient",
                "email": f"mysql-{uuid4()}@example.com",
                "temporaryPassword": "a-strong-patient-password",
            },
        )
        assert patient.status_code == 201, patient.text
        patient_id = patient.json()["id"]

        starts_at = now - timedelta(minutes=10)
        ends_at = now + timedelta(minutes=10)
        session = doctor_client.post(
            "/api/sessions",
            json={
                "title": "MySQL Integration Session",
                "startsAt": utc_iso(starts_at),
                "endsAt": utc_iso(ends_at),
                "checkInOpensAt": utc_iso(now - timedelta(minutes=20)),
                "checkInClosesAt": utc_iso(now + timedelta(minutes=5)),
                "patientIds": [patient_id],
            },
        )
        assert session.status_code == 201, session.text
        session_id = session.json()["id"]

        patient_login = patient_client.post(
            "/api/auth/login",
            json={
                "email": patient.json()["email"],
                "password": "a-strong-patient-password",
            },
        )
        assert patient_login.status_code == 200
        check_in = patient_client.post(f"/api/sessions/{session_id}/check-ins")
        assert check_in.status_code == 201, check_in.text
        assert patient_client.post(f"/api/sessions/{session_id}/check-ins").status_code == 409

        with closing(connect_db(settings)) as db:
            report = generate_weekly_report(
                db,
                week_start_local=week_start,
                now=now + timedelta(minutes=30),
                time_zone=settings.clinic_time_zone,
                doctor_email=settings.doctor_email,
            )
        assert report["totals"]["present"] == 1
        assert report["totals"]["absent"] == 0
    finally:
        patient_client.close()
        doctor_client.close()
        with closing(connect_db(settings)) as db:
            if session_id:
                db.execute(
                    """
                    DELETE FROM attendance_changes
                    WHERE attendance_id IN (
                      SELECT id FROM attendance_records
                      WHERE enrollment_id IN (SELECT id FROM enrollments WHERE session_id = ?)
                    )
                    """,
                    (session_id,),
                )
                db.execute("DELETE FROM session_feedback WHERE session_id = ?", (session_id,))
                db.execute(
                    """
                    DELETE FROM attendance_records
                    WHERE enrollment_id IN (SELECT id FROM enrollments WHERE session_id = ?)
                    """,
                    (session_id,),
                )
                db.execute("DELETE FROM enrollments WHERE session_id = ?", (session_id,))
                db.execute("DELETE FROM physio_sessions WHERE id = ?", (session_id,))
            if patient_id:
                db.execute("DELETE FROM login_sessions WHERE user_id = ?", (patient_id,))
                db.execute("DELETE FROM voice_processing_attempts WHERE patient_id = ?", (patient_id,))
                db.execute("DELETE FROM users WHERE id = ?", (patient_id,))
            db.execute("DELETE FROM login_sessions WHERE user_id = ?", (doctor_id,))
            db.execute("DELETE FROM users WHERE id = ?", (doctor_id,))
            db.execute("DELETE FROM clinic WHERE id = 'default'")
            db.execute("DELETE FROM weekly_report_runs WHERE week_start_local = ?", (week_start,))
            db.commit()
