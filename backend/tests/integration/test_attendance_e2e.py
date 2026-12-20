from contextlib import closing
from datetime import UTC, datetime

from app.db.connection import connect_db
from app.services.report_service import generate_weekly_report
from tests.conftest import create_test_system, database, login_client


class E2ESpeechProcessor:
    async def process(self, _audio, **_metadata):
        return {
            "sourceLanguage": "hi",
            "sourceText": "यह व्यायाम मददगार था।",
            "englishText": "The exercise was helpful.",
        }


def test_doctor_patient_attendance_feedback_and_weekly_report_workflow(tmp_path):
    current_time = [datetime(2030, 1, 8, 8, 30, tzinfo=UTC)]
    system = create_test_system(
        tmp_path,
        now=lambda: current_time[0],
        speech_processor=E2ESpeechProcessor(),
    )
    try:
        first_patient = system.client.post(
            "/api/patients",
            json={
                "displayName": "Regular Patient",
                "email": "regular@example.com",
                "temporaryPassword": "regular-patient-password",
            },
        ).json()
        second_patient = system.client.post(
            "/api/patients",
            json={
                "displayName": "Absent Patient",
                "email": "absent@example.com",
                "temporaryPassword": "absent-patient-password",
            },
        ).json()
        session = system.client.post(
            "/api/sessions",
            json={
                "title": "Weekly therapy",
                "startsAt": "2030-01-08T08:00:00Z",
                "endsAt": "2030-01-08T09:00:00Z",
                "patientIds": [first_patient["id"], second_patient["id"]],
            },
        ).json()

        patient_client = login_client(system.app, first_patient["email"], "regular-patient-password")
        try:
            checked_in = patient_client.post(f"/api/sessions/{session['id']}/check-ins")
            assert checked_in.status_code == 201
            assert checked_in.json()["status"] == "present"
            draft = patient_client.post(
                f"/api/sessions/{session['id']}/feedback/transcriptions",
                files={"audio": ("feedback.webm", b"synthetic audio", "audio/webm")},
                data={
                    "consentForProcessing": "true",
                    "recordingDurationMs": "2000",
                    "languageHint": "hi",
                },
            )
            assert draft.status_code == 200
            assert draft.json()["englishText"] == "The exercise was helpful."
            feedback = patient_client.post(
                f"/api/sessions/{session['id']}/feedback",
                json={
                    "sourceLanguage": draft.json()["sourceLanguage"],
                    "englishText": draft.json()["englishText"],
                },
            )
            assert feedback.status_code == 201
            assert patient_client.get("/api/patient/attendance").json()["totals"]["present"] == 1
        finally:
            patient_client.close()

        current_time[0] = datetime(2030, 1, 14, 8, 0, tzinfo=UTC)
        with database(system.db_path) as db:
            report = generate_weekly_report(
                db,
                week_start_local="2030-01-07",
                now=current_time[0],
                time_zone="Asia/Karachi",
                doctor_email="doctor@example.com",
            )
        assert report["totals"]["present"] == 1
        assert report["totals"]["absent"] == 1

        doctor_client = login_client(system.app, "doctor@example.com", "a-strong-test-password")
        try:
            doctor_report = doctor_client.get("/api/reports/weekly/2030-01-07")
        finally:
            doctor_client.close()
        assert doctor_report.status_code == 200
        assert doctor_report.json()["totals"]["patients"] == 2
        doctor_client = login_client(system.app, "doctor@example.com", "a-strong-test-password")
        try:
            feedback_rows = doctor_client.get(f"/api/sessions/{session['id']}/feedback").json()["feedback"]
        finally:
            doctor_client.close()
        assert feedback_rows[0]["englishText"] == "The exercise was helpful."
    finally:
        system.close()
