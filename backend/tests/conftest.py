from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.session_service import ensure_doctor_account, hash_password
from app.core.config import Settings
from app.db.connection import connect_db
from app.main import create_app


@dataclass
class TestSystem:
    db_path: Path
    app: object
    client: TestClient
    doctor_id: str
    now: Callable[[], datetime]

    def close(self) -> None:
        self.client.close()


def create_test_system(
    tmp_path: Path,
    *,
    now=None,
    email_notifier=None,
    speech_processor=None,
    max_audio_bytes: int = 20_000_000,
) -> TestSystem:
    db_path = tmp_path / "attendance-test.sqlite"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    clock = now or (lambda: datetime(2026, 12, 21, 6, 0, tzinfo=UTC))
    settings = Settings(
        database_path=str(db_path),
        session_secret="test-session-secret-with-more-than-32-characters",
        session_ttl_hours=12,
        clinic_name="Test Clinic",
        clinic_time_zone="Asia/Karachi",
        doctor_email="doctor@example.com",
        frontend_origin="http://testserver",
        app_base_url="http://testserver",
        max_audio_bytes=max_audio_bytes,
        secure_cookies=False,
    )
    app = create_app(
        settings=settings,
        now=clock,
        email_notifier=email_notifier,
        speech_processor=speech_processor,
        enable_scheduler=False,
    )
    with database(db_path) as db:
        doctor = ensure_doctor_account(
            db,
            email="doctor@example.com",
            password="a-strong-test-password",
            display_name="Dr Test",
            clinic_name="Test Clinic",
            time_zone="Asia/Karachi",
            doctor_email="doctor@example.com",
        )
    client = TestClient(app)
    login_response = client.post(
        "/api/auth/login",
        json={"email": "doctor@example.com", "password": "a-strong-test-password"},
    )
    assert login_response.status_code == 200, login_response.text
    return TestSystem(db_path, app, client, doctor["id"], clock)


@contextmanager
def database(db_path: Path) -> Iterator:
    db = connect_db(str(db_path))
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@pytest.fixture
def system(tmp_path: Path):
    created = create_test_system(tmp_path)
    yield created
    created.close()


def seed_patient(
    db_path: Path,
    *,
    email: str | None = None,
    display_name: str = "Patient One",
    password: str = "patient-test-password",
    active: bool = True,
) -> dict[str, str]:
    patient_id = str(uuid4())
    normalized_email = (email or f"patient-{patient_id}@example.com").lower()
    with database(db_path) as db:
        db.execute(
            """
            INSERT INTO users (id, role, email_normalized, display_name, password_hash, active)
            VALUES (?, 'patient', ?, ?, ?, ?)
            """,
            (patient_id, normalized_email, display_name, hash_password(password), int(active)),
        )
    return {"id": patient_id, "email": normalized_email, "password": password, "display_name": display_name}


def seed_session(
    db_path: Path,
    doctor_id: str,
    *,
    patient_ids: list[str] | None = None,
    starts_at: str = "2026-12-20T08:00:00.000Z",
    ends_at: str = "2026-12-20T09:00:00.000Z",
    check_in_opens_at: str | None = None,
    check_in_closes_at: str | None = None,
    status: str = "scheduled",
    session_id: str | None = None,
) -> str:
    session_id = session_id or str(uuid4())
    opens = check_in_opens_at or (datetime.fromisoformat(starts_at.replace("Z", "+00:00")).timestamp() - 1800)
    if isinstance(opens, float):
        opens = datetime.fromtimestamp(opens, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    closes = check_in_closes_at or ends_at
    with database(db_path) as db:
        db.execute(
            """
            INSERT INTO physio_sessions
              (id, title, starts_at, ends_at, time_zone, check_in_opens_at, check_in_closes_at, status, created_by)
            VALUES (?, 'Physiotherapy', ?, ?, 'Asia/Karachi', ?, ?, ?, ?)
            """,
            (session_id, starts_at, ends_at, opens, closes, status, doctor_id),
        )
        for patient_id in patient_ids or []:
            db.execute(
                "INSERT INTO enrollments (id, session_id, patient_id, enrolled_at) VALUES (?, ?, ?, ?)",
                (str(uuid4()), session_id, patient_id, "2026-12-01T00:00:00.000Z"),
            )
    return session_id


def login_client(app, email: str, password: str) -> TestClient:
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    response.raise_for_status()
    return client
