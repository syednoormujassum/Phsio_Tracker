from __future__ import annotations

import httpx
import pytest

from streamlit_app.api_client import APIClient, APIClientError


def test_api_clients_keep_authentication_cookies_isolated():
    observed_cookies = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/login":
            return httpx.Response(
                200,
                headers={"set-cookie": "session=patient-token; Path=/api; HttpOnly"},
                json={"user": {"id": "patient-1", "role": "patient"}},
            )
        observed_cookies.append(request.headers.get("cookie", ""))
        if "session=patient-token" in request.headers.get("cookie", ""):
            return httpx.Response(200, json={"id": "patient-1", "role": "patient"})
        return httpx.Response(
            401,
            json={"error": {"code": "UNAUTHENTICATED", "message": "Sign-in is required."}},
        )

    transport = httpx.MockTransport(handle)
    patient_client = APIClient("http://clinic.test/api", transport=transport)
    anonymous_client = APIClient("http://clinic.test/api", transport=transport)
    try:
        patient_client.login("patient@example.com", "patient-password")

        assert patient_client.get("me")["id"] == "patient-1"
        with pytest.raises(APIClientError) as error:
            anonymous_client.get("me")

        assert error.value.status_code == 401
        assert observed_cookies == ["session=patient-token", ""]
    finally:
        patient_client.close()
        anonymous_client.close()


def test_api_client_returns_none_for_no_content_responses():
    client = APIClient(
        "http://clinic.test/api",
        transport=httpx.MockTransport(lambda _request: httpx.Response(204)),
    )
    try:
        assert client.post("auth/logout") is None
    finally:
        client.close()


@pytest.mark.parametrize(
    "base_url",
    ["ftp://clinic.test/api", "https://user:password@clinic.test/api", "https://clinic.test/api?token=x"],
)
def test_api_client_rejects_unsafe_base_urls(base_url):
    with pytest.raises(ValueError, match="STREAMLIT_API_BASE_URL"):
        APIClient(base_url)
