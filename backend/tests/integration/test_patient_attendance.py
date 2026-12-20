from datetime import UTC, datetime

from tests.conftest import create_test_system, login_client, seed_patient, seed_session


def test_patient_check_in_is_unique_and_history_is_private(tmp_path):
    system = create_test_system(
        tmp_path,
        now=lambda: datetime(2026, 12, 20, 8, 30, tzinfo=UTC),
    )
    patient = seed_patient(system.db_path)
    other = seed_patient(system.db_path, display_name="Patient Two")
    session_id = seed_session(system.db_path, system.doctor_id, patient_ids=[patient["id"]])
    client = login_client(system.app, patient["email"], patient["password"])
    try:
        assert client.post(f"/api/sessions/{session_id}/check-ins").status_code == 201
        duplicate = client.post(f"/api/sessions/{session_id}/check-ins")
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["code"] == "ALREADY_CHECKED_IN"
        history = client.get("/api/patient/attendance")
        assert history.status_code == 200
        assert len(history.json()["records"]) == 1
        assert history.json()["records"][0]["status"] == "present"
        assert other["email"] not in history.text
    finally:
        client.close()
        system.close()


def test_check_in_rejects_early_cancelled_and_wrong_role_attempts(tmp_path):
    system = create_test_system(
        tmp_path,
        now=lambda: datetime(2026, 12, 20, 7, 0, tzinfo=UTC),
    )
    patient = seed_patient(system.db_path)
    regular = seed_session(system.db_path, system.doctor_id, patient_ids=[patient["id"]])
    cancelled = seed_session(
        system.db_path, system.doctor_id, patient_ids=[patient["id"]], session_id="cancelled-session", status="cancelled"
    )
    client = login_client(system.app, patient["email"], patient["password"])
    try:
        early = client.post(f"/api/sessions/{regular}/check-ins")
        assert early.status_code == 409
        assert early.json()["error"]["code"] == "CHECK_IN_CLOSED"
        assert client.post(f"/api/sessions/{cancelled}/check-ins").status_code == 409
        assert system.client.post(f"/api/sessions/{regular}/check-ins").status_code == 403
    finally:
        client.close()
        system.close()


def test_check_in_accepts_exact_opening_and_closing_instants(tmp_path):
    current_time = [datetime(2026, 12, 20, 8, 15, tzinfo=UTC)]
    system = create_test_system(tmp_path, now=lambda: current_time[0])
    patient = seed_patient(system.db_path)
    opens = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[patient["id"]],
        check_in_opens_at="2026-12-20T08:15:00.000Z",
        check_in_closes_at="2026-12-20T09:00:00.000Z",
    )
    client = login_client(system.app, patient["email"], patient["password"])
    try:
        assert client.post(f"/api/sessions/{opens}/check-ins").status_code == 201
        current_time[0] = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
        closing_patient = seed_patient(system.db_path)
        closes = seed_session(
            system.db_path,
            system.doctor_id,
            patient_ids=[closing_patient["id"]],
            check_in_opens_at="2026-12-20T08:00:00.000Z",
            check_in_closes_at="2026-12-20T09:00:00.000Z",
        )
        closing_client = login_client(system.app, closing_patient["email"], closing_patient["password"])
        try:
            assert closing_client.post(f"/api/sessions/{closes}/check-ins").status_code == 201
        finally:
            closing_client.close()
    finally:
        client.close()
        system.close()
