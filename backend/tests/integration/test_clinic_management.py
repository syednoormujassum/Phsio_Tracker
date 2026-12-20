from tests.conftest import database, login_client, seed_patient, seed_session


def test_doctor_can_manage_patient_accounts_and_sessions(system):
    created = system.client.post(
        "/api/patients",
        json={
            "displayName": "A Patient",
            "email": "New.Patient@Example.com",
            "temporaryPassword": "patient-temporary-password",
        },
    )
    assert created.status_code == 201
    patient = created.json()
    assert patient == {
        "id": patient["id"],
        "role": "patient",
        "email": "new.patient@example.com",
        "displayName": "A Patient",
        "active": True,
    }
    assert "password" not in created.text

    duplicate = system.client.post(
        "/api/patients",
        json={
            "displayName": "Duplicate",
            "email": "NEW.PATIENT@example.com",
            "temporaryPassword": "patient-temporary-password",
        },
    )
    assert duplicate.status_code == 409
    assert system.client.get("/api/patients").json()["patients"][0]["email"] == patient["email"]

    session = system.client.post(
        "/api/sessions",
        json={
            "title": "Mobility",
            "startsAt": "2030-01-02T08:00:00Z",
            "endsAt": "2030-01-02T09:00:00Z",
            "patientIds": [patient["id"]],
        },
    )
    assert session.status_code == 201
    saved = session.json()
    assert saved["enrolledCount"] == 1
    assert saved["patients"] == [{"id": patient["id"], "displayName": "A Patient"}]
    assert saved["checkInOpensAt"] == "2030-01-02T07:30:00.000Z"

    update = system.client.patch(
        f"/api/sessions/{saved['id']}",
        json={
            "title": "Mobility - rescheduled",
            "startsAt": "2030-01-02T10:00:00Z",
            "endsAt": "2030-01-02T11:00:00Z",
        },
    )
    assert update.status_code == 200
    assert update.json()["title"] == "Mobility - rescheduled"

    deactivated = system.client.patch(f"/api/patients/{patient['id']}", json={"active": False})
    assert deactivated.status_code == 200
    assert deactivated.json()["active"] is False
    refused_login = system.client.post(
        "/api/auth/login",
        json={"email": patient["email"], "password": "patient-temporary-password"},
    )
    assert refused_login.status_code == 401


def test_doctor_can_correct_attendance_and_audit_reason(system):
    patient = seed_patient(system.db_path)
    session_id = seed_session(
        system.db_path,
        system.doctor_id,
        patient_ids=[patient["id"]],
        starts_at="2026-12-16T08:00:00.000Z",
        ends_at="2026-12-16T09:00:00.000Z",
    )
    with database(system.db_path) as db:
        enrollment_id = db.execute(
            "SELECT id FROM enrollments WHERE session_id = ? AND patient_id = ?",
            (session_id, patient["id"]),
        ).fetchone()["id"]
        db.execute(
            """INSERT INTO attendance_records (id, enrollment_id, status)
               VALUES ('absent-correct', ?, 'absent')""",
            (enrollment_id,),
        )

    response = system.client.patch(
        "/api/attendance/absent-correct",
        json={"status": "present", "reason": "Patient verified at clinic"},
    )
    assert response.status_code == 200
    assert response.json() == {"id": "absent-correct", "status": "present"}
    with database(system.db_path) as db:
        audit = db.execute(
            "SELECT previous_status, new_status, reason, changed_by FROM attendance_changes"
        ).fetchone()
    assert tuple(audit) == ("absent", "present", "Patient verified at clinic", system.doctor_id)

    unchanged = system.client.patch(
        "/api/attendance/absent-correct",
        json={"status": "present", "reason": "No change"},
    )
    assert unchanged.status_code == 400


def test_patient_cannot_access_doctor_administration(system):
    patient = seed_patient(system.db_path)
    client = login_client(system.app, patient["email"], patient["password"])
    try:
        assert client.get("/api/patients").status_code == 403
        assert client.post("/api/sessions", json={}).status_code == 403
    finally:
        client.close()
