from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

import streamlit_app.api_client as api_module
from streamlit.testing.v1 import AppTest
from streamlit_app.api_client import APIClientError

APP_FILE = Path(__file__).resolve().parents[2] / "streamlit_app" / "app.py"


class FakeAPIClient:
    role = "patient"
    instances = []
    expire_on_get = False

    def __init__(self, *_args, **_kwargs):
        self.calls = []
        self.closed = False
        self.__class__.instances.append(self)

    def login(self, _email, _password):
        return {
            "id": f"{self.role}-1",
            "role": self.role,
            "displayName": f"Test {self.role.title()}",
        }

    def get(self, path, **_kwargs):
        self.calls.append(("GET", path))
        if self.expire_on_get:
            raise APIClientError("Expired", status_code=401, code="UNAUTHENTICATED")
        if path == "patient/sessions":
            return {
                "sessions": [
                    {
                        "id": "session-1",
                        "title": "Physiotherapy",
                        "startsAt": "2026-12-20T08:00:00.000Z",
                        "timeZone": "Asia/Karachi",
                        "status": "scheduled",
                        "attendanceStatus": None,
                    }
                ]
            }
        if path == "patient/attendance":
            return {
                "records": [],
                "totals": {"sessions": 0, "present": 0, "absent": 0, "rate": 0},
            }
        if path == "clinic":
            return {"name": "Test Clinic", "timeZone": "Asia/Karachi"}
        if path.startswith("reports/weekly/"):
            raise APIClientError("Not ready", status_code=404, code="REPORT_NOT_FOUND")
        if path == "patients":
            return {"patients": []}
        if path == "sessions":
            return {"sessions": []}
        raise AssertionError(f"Unexpected GET route: {path}")

    def post(self, path, **_kwargs):
        self.calls.append(("POST", path))
        return {"sessionId": "session-1", "status": "present"}

    def logout(self):
        self.calls.append(("POST", "auth/logout"))

    def close(self):
        self.closed = True


def _sign_in(app: AppTest, email: str) -> None:
    app.text_input[0].set_value(email)
    app.text_input[1].set_value("test-password")
    next(button for button in app.button if button.label == "Sign in").click()
    app.run()
    assert not app.exception


def test_patient_can_sign_in_check_in_and_sign_out(monkeypatch):
    FakeAPIClient.instances = []
    FakeAPIClient.role = "patient"
    FakeAPIClient.expire_on_get = False
    monkeypatch.setattr(api_module, "APIClient", FakeAPIClient)
    app = AppTest.from_file(str(APP_FILE)).run()

    _sign_in(app, "patient@example.com")
    assert app.session_state["user"]["role"] == "patient"
    assert any(item.value == "Physiotherapy" for item in app.subheader)

    next(button for button in app.button if button.label == "Check in").click()
    app.run()
    assert not app.exception
    assert (
        "POST",
        "sessions/session-1/check-ins",
    ) in FakeAPIClient.instances[0].calls

    next(button for button in app.button if button.label == "Sign out").click()
    app.run(timeout=10)
    assert not app.exception
    assert "user" not in app.session_state
    assert FakeAPIClient.instances[0].closed


def test_doctor_can_open_weekly_report_and_patient_tools(monkeypatch):
    FakeAPIClient.instances = []
    FakeAPIClient.role = "doctor"
    FakeAPIClient.expire_on_get = False
    monkeypatch.setattr(api_module, "APIClient", FakeAPIClient)
    app = AppTest.from_file(str(APP_FILE)).run()

    _sign_in(app, "doctor@example.com")
    assert app.session_state["user"]["role"] == "doctor"
    assert any(item.value == "Weekly attendance" for item in app.title)

    app.radio[0].set_value("Patients")
    app.run(timeout=10)
    assert not app.exception
    assert any(item.value == "Patient accounts" for item in app.title)
    assert ("GET", "patients") in FakeAPIClient.instances[0].calls


def test_expired_api_session_clears_streamlit_authentication(monkeypatch):
    FakeAPIClient.instances = []
    FakeAPIClient.role = "patient"
    FakeAPIClient.expire_on_get = False
    monkeypatch.setattr(api_module, "APIClient", FakeAPIClient)
    app = AppTest.from_file(str(APP_FILE)).run()

    _sign_in(app, "patient@example.com")
    FakeAPIClient.expire_on_get = True
    app.run()

    assert not app.exception
    assert "user" not in app.session_state
    assert "api_client" not in app.session_state
    assert any("sign-in has expired" in item.value for item in app.info)
