from datetime import UTC, datetime, timedelta

from app.db.connection import connect_db
from tests.conftest import create_test_system, login_client, seed_patient, seed_session


class SpeechProvider:
    def __init__(self):
        self.payload = None
        self.calls = 0

    async def process(self, audio, **metadata):
        self.calls += 1
        self.payload = (bytes(audio), metadata)
        return {
            "sourceLanguage": "ur",
            "sourceText": "اصل رائے",
            "englishText": "The exercise helped my mobility.",
        }


def attended_patient(tmp_path, *, speech_processor=None, now=None):
    system = create_test_system(
        tmp_path,
        now=now or (lambda: datetime(2026, 12, 20, 8, 30, tzinfo=UTC)),
        speech_processor=speech_processor,
    )
    patient = seed_patient(system.db_path)
    session_id = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[patient["id"]],
        check_in_opens_at="2026-12-20T08:00:00.000Z",
        check_in_closes_at="2026-12-20T09:00:00.000Z",
    )
    client = login_client(system.app, patient["email"], patient["password"])
    assert client.post(f"/api/sessions/{session_id}/check-ins").status_code == 201
    return system, patient, session_id, client


def test_transcription_requires_consent_and_attendance_and_zeroes_audio(tmp_path):
    provider = SpeechProvider()
    system, patient, session_id, client = attended_patient(tmp_path, speech_processor=provider)
    audio = b"private-audio"
    try:
        response = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", audio, "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "2000", "languageHint": "ur"},
        )
        assert response.status_code == 200
        assert response.json() == {
            "sourceLanguage": "ur",
            "sourceText": "اصل رائے",
            "englishText": "The exercise helped my mobility.",
        }
        assert provider.payload[0] == audio
        assert provider.payload[1]["consentConfirmed"] is True
        assert provider.payload[1]["patientId"]
        assert "private-audio" not in response.text
        db = connect_db(str(system.db_path))
        try:
            assert db.execute("SELECT COUNT(*) FROM session_feedback").fetchone()[0] == 0
            attempt_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(voice_processing_attempts)")
            }
            assert attempt_columns == {"patient_id", "dispatched_at"}
            attempt = db.execute(
                "SELECT patient_id, dispatched_at FROM voice_processing_attempts"
            ).fetchone()
            assert attempt["patient_id"] == patient["id"]
            assert attempt["dispatched_at"]
        finally:
            db.close()

        no_consent = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", audio, "audio/webm")},
            data={"consentForProcessing": "false", "recordingDurationMs": "2000"},
        )
        assert no_consent.status_code == 400
    finally:
        client.close()
        system.close()


def test_default_transcription_provider_is_disabled_and_feedback_requires_confirmation(tmp_path):
    system, patient, session_id, client = attended_patient(tmp_path)
    try:
        disabled = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"private-audio", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert disabled.status_code == 503
        assert "private-audio" not in disabled.text

        submitted = client.post(
            f"/api/sessions/{session_id}/feedback",
            json={"sourceLanguage": "ur", "englishText": "  The exercise helped.  "},
        )
        assert submitted.status_code == 201
        assert submitted.json()["englishText"] == "The exercise helped."
        assert submitted.json()["patientId"] == patient["id"]
        assert "audio" not in submitted.text.lower()

        own_feedback = client.get(f"/api/sessions/{session_id}/feedback").json()["feedback"]
        doctor_feedback = system.client.get(f"/api/sessions/{session_id}/feedback").json()["feedback"]
        assert len(own_feedback) == len(doctor_feedback) == 1
        assert doctor_feedback[0]["englishText"] == "The exercise helped."
    finally:
        client.close()
        system.close()


def test_transcription_rejects_bad_duration_language_and_mime_type(tmp_path):
    provider = SpeechProvider()
    system, _patient, session_id, client = attended_patient(tmp_path, speech_processor=provider)
    try:
        bad_duration = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"audio", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "120001"},
        )
        assert bad_duration.status_code == 400
        invalid_language = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"audio", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000", "languageHint": "fr"},
        )
        assert invalid_language.status_code == 400
        invalid_mime = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"not-audio", "text/plain")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert invalid_mime.status_code == 400
    finally:
        client.close()
        system.close()


def test_transcription_rejects_unattended_patient_and_oversized_audio(tmp_path):
    class FailedProvider:
        async def process(self, _audio, **_metadata):
            raise RuntimeError("private provider error")

    system = create_test_system(
        tmp_path,
        now=lambda: datetime(2026, 12, 20, 8, 30, tzinfo=UTC),
        speech_processor=FailedProvider(),
        max_audio_bytes=4,
    )
    patient = seed_patient(system.db_path)
    session_id = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[patient["id"]],
        check_in_opens_at="2026-12-20T08:00:00.000Z",
        check_in_closes_at="2026-12-20T09:00:00.000Z",
    )
    client = login_client(system.app, patient["email"], patient["password"])
    try:
        unattended = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"audio", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert unattended.status_code == 403
        assert unattended.json()["error"]["code"] == "ATTENDANCE_REQUIRED"

        assert client.post(f"/api/sessions/{session_id}/check-ins").status_code == 201
        oversized = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"audio-too-large", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert oversized.status_code == 413
        provider_error = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"four", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert provider_error.status_code == 503
        assert "private provider error" not in provider_error.text
    finally:
        client.close()
        system.close()


def test_patient_voice_limit_returns_retry_after_and_survives_app_restart(tmp_path):
    provider = SpeechProvider()
    clock = lambda: datetime(2026, 12, 20, 8, 30, tzinfo=UTC)
    system, patient, session_id, client = attended_patient(
        tmp_path, speech_processor=provider, now=clock
    )
    upload = {
        "files": {"audio": ("feedback.webm", b"private-audio", "audio/webm")},
        "data": {"consentForProcessing": "true", "recordingDurationMs": "1000"},
    }
    try:
        for _ in range(3):
            assert client.post(
                f"/api/sessions/{session_id}/feedback/transcriptions", **upload
            ).status_code == 200
    finally:
        client.close()
        system.close()

    restarted = create_test_system(tmp_path, now=clock, speech_processor=provider)
    second_device = login_client(restarted.app, patient["email"], patient["password"])
    try:
        limited = second_device.post(
            f"/api/sessions/{session_id}/feedback/transcriptions", **upload
        )
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "SPEECH_RATE_LIMITED"
        assert limited.headers["Retry-After"] == "300"
        assert provider.calls == 3
        db = connect_db(str(restarted.db_path))
        try:
            rows = db.execute(
                "SELECT patient_id, dispatched_at FROM voice_processing_attempts"
            ).fetchall()
        finally:
            db.close()
        assert len(rows) == 3
        assert all(row["patient_id"] == patient["id"] for row in rows)
    finally:
        second_device.close()
        restarted.close()


def test_patient_daily_limit_counts_failed_gateway_dispatches(tmp_path):
    class FailedProvider:
        async def process(self, _audio, **_metadata):
            raise RuntimeError("private gateway error")

    start = datetime(2026, 12, 20, 8, 30, tzinfo=UTC)
    current_time = [start]
    system, _patient, session_id, client = attended_patient(
        tmp_path,
        speech_processor=FailedProvider(),
        now=lambda: current_time[0],
    )
    try:
        for attempt in range(10):
            response = client.post(
                f"/api/sessions/{session_id}/feedback/transcriptions",
                files={"audio": ("feedback.webm", b"private-audio", "audio/webm")},
                data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
            )
            assert response.status_code == 503
            if attempt < 9:
                current_time[0] += timedelta(minutes=6)

        limited = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"private-audio", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert limited.status_code == 429
        assert limited.headers["Retry-After"] == str(24 * 60 * 60 - 9 * 6 * 60)
    finally:
        client.close()
        system.close()


def test_speech_provider_metadata_is_doctor_only(tmp_path):
    system, patient, _session_id, client = attended_patient(tmp_path)
    patient_client = login_client(system.app, patient["email"], patient["password"])
    try:
        doctor_response = system.client.get("/api/speech/provider-metadata")
        patient_response = patient_client.get("/api/speech/provider-metadata")

        assert doctor_response.status_code == 200
        assert doctor_response.json() == {"enabled": False, "provider": "disabled"}
        assert patient_response.status_code == 403
    finally:
        patient_client.close()
        client.close()
        system.close()


def test_expired_voice_limit_records_are_purged_before_dispatch(tmp_path):
    provider = SpeechProvider()
    now = datetime(2026, 12, 20, 8, 30, tzinfo=UTC)
    system, patient, session_id, client = attended_patient(
        tmp_path, speech_processor=provider, now=lambda: now
    )
    db = connect_db(str(system.db_path))
    try:
        db.execute(
            "INSERT INTO voice_processing_attempts (patient_id, dispatched_at) VALUES (?, ?)",
            (patient["id"], "2026-12-19T07:29:59.999Z"),
        )
        db.commit()
    finally:
        db.close()

    try:
        response = client.post(
            f"/api/sessions/{session_id}/feedback/transcriptions",
            files={"audio": ("feedback.webm", b"private-audio", "audio/webm")},
            data={"consentForProcessing": "true", "recordingDurationMs": "1000"},
        )
        assert response.status_code == 200
        db = connect_db(str(system.db_path))
        try:
            rows = db.execute(
                "SELECT patient_id, dispatched_at FROM voice_processing_attempts"
            ).fetchall()
        finally:
            db.close()
        assert len(rows) == 1
        assert rows[0]["patient_id"] == patient["id"]
        assert rows[0]["dispatched_at"] == "2026-12-20T08:30:00.000Z"
    finally:
        client.close()
        system.close()
