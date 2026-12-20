from tests.conftest import database, seed_patient, seed_session
from app.services.report_service import generate_weekly_report, get_week_bounds, get_weekly_report


class EmailCollector:
    def __init__(self):
        self.sent = []

    def send_report_ready(self, recipient: str, report_url: str):
        self.sent.append((recipient, report_url))


def test_report_counts_eligible_patients_and_excludes_cancelled_sessions(system):
    present = seed_patient(system.db_path, display_name="Present Patient")
    absent = seed_patient(system.db_path, display_name="Absent Patient")
    cancelled = seed_patient(system.db_path, display_name="Cancelled Patient")
    session_id = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[present["id"], absent["id"]],
        starts_at="2026-12-16T08:00:00.000Z",
        ends_at="2026-12-16T09:00:00.000Z",
    )
    cancelled_id = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[cancelled["id"]],
        session_id="cancelled-report-session",
        starts_at="2026-12-17T08:00:00.000Z",
        ends_at="2026-12-17T09:00:00.000Z",
        status="cancelled",
    )
    with database(system.db_path) as db:
        enrollment = db.execute(
            "SELECT id FROM enrollments WHERE session_id = ? AND patient_id = ?",
            (session_id, present["id"]),
        ).fetchone()["id"]
        cancelled_enrollment = db.execute(
            "SELECT id FROM enrollments WHERE session_id = ?",
            (cancelled_id,),
        ).fetchone()["id"]
        db.execute(
            """INSERT INTO attendance_records (id, enrollment_id, status, check_in_at, recorded_by)
               VALUES ('present-record', ?, 'present', '2026-12-16T08:15:00.000Z', ?)""",
            (enrollment, present["id"]),
        )
        db.execute(
            """INSERT INTO attendance_records (id, enrollment_id, status, check_in_at, recorded_by)
               VALUES ('cancelled-present', ?, 'present', '2026-12-17T08:15:00.000Z', ?)""",
            (cancelled_enrollment, cancelled["id"]),
        )

    notifier = EmailCollector()
    with database(system.db_path) as db:
        report = generate_weekly_report(
            db,
            week_start_local="2026-12-14",
            now=system.now(),
            time_zone="Asia/Karachi",
            doctor_email="doctor@example.com",
            app_base_url="http://clinic.test",
            email_notifier=notifier,
        )
    assert report["status"] == "ready"
    assert report["totals"]["present"] == 1
    assert report["totals"]["absent"] == 1
    assert len(report["sessions"]) == 1
    assert sorted(person["status"] for person in report["sessions"][0]["patients"]) == ["absent", "present"]
    assert notifier.sent[0][0] == "doctor@example.com"
    assert "reportWeek=2026-12-14" in notifier.sent[0][1]
    assert "Present Patient" not in notifier.sent[0][1]


def test_email_failure_keeps_report_accessible(system):
    patient = seed_patient(system.db_path)
    seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[patient["id"]],
        starts_at="2026-12-16T08:00:00.000Z",
        ends_at="2026-12-16T09:00:00.000Z",
    )

    class FailedNotifier:
        def send_report_ready(self, _recipient, _url):
            raise RuntimeError("smtp down")

    with database(system.db_path) as db:
        report = generate_weekly_report(
            db,
            week_start_local="2026-12-14",
            now=system.now(),
            email_notifier=FailedNotifier(),
        )
    assert report["status"] == "ready"
    assert report["emailStatus"] == "failed"
    with database(system.db_path) as db:
        assert get_weekly_report(db, "2026-12-14")["status"] == "ready"


def test_week_boundaries_use_local_timezone_and_daylight_saving():
    assert get_week_bounds("2026-12-14", "Asia/Karachi")["endLocal"] == "2026-12-20"
    bounds = get_week_bounds("2026-03-02", "America/New_York")
    assert bounds["startUtc"] == "2026-03-02T05:00:00.000Z"
    assert bounds["endExclusiveUtc"] == "2026-03-09T04:00:00.000Z"


def test_report_eligibility_uses_enrollment_state_at_session_end(system):
    retained = seed_patient(system.db_path, display_name="Removed Later")
    removed = seed_patient(system.db_path, display_name="Removed Earlier")
    session_id = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[retained["id"], removed["id"]],
        starts_at="2026-12-16T08:00:00.000Z",
        ends_at="2026-12-16T09:00:00.000Z",
    )
    with database(system.db_path) as db:
        db.execute(
            "UPDATE enrollments SET removed_at = ? WHERE session_id = ? AND patient_id = ?",
            ("2026-12-16T10:00:00.000Z", session_id, retained["id"]),
        )
        db.execute(
            "UPDATE enrollments SET removed_at = ? WHERE session_id = ? AND patient_id = ?",
            ("2026-12-16T08:30:00.000Z", session_id, removed["id"]),
        )
        db.commit()
        report = generate_weekly_report(
            db,
            week_start_local="2026-12-14",
            now=system.now(),
            email_notifier=None,
        )
    assert [person["displayName"] for person in report["sessions"][0]["patients"]] == ["Removed Later"]
