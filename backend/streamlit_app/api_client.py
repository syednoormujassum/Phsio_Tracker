"""Authenticated, per-user HTTP client for the FastAPI service."""

from __future__ import annotations

from urllib.parse import urlsplit

import httpx


class APIClientError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class APIClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
        require_https: bool = False,
    ) -> None:
        parsed = urlsplit(base_url.strip())
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or not parsed.path.rstrip("/").endswith("/api")
            or (require_https and parsed.scheme != "https")
        ):
            raise ValueError("STREAMLIT_API_BASE_URL must be a valid API HTTP(S) URL.")
        self._client = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/",
            timeout=httpx.Timeout(timeout, connect=min(timeout, 5.0)),
            transport=transport,
            follow_redirects=False,
        )

    def request(self, method: str, path: str, **kwargs):
        parsed_path = urlsplit(path)
        if parsed_path.scheme or parsed_path.netloc or path.startswith("//"):
            raise ValueError("API paths must be relative to STREAMLIT_API_BASE_URL.")
        try:
            response = self._client.request(method, path.lstrip("/"), **kwargs)
        except httpx.RequestError as error:
            raise APIClientError(
                "The clinic service is temporarily unavailable. Please try again."
            ) from error
        if response.status_code == 204:
            return None
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not response.is_success:
            error = payload.get("error") if isinstance(payload, dict) else None
            message = (
                error.get("message")
                if response.status_code < 500 and isinstance(error, dict)
                else "The clinic service could not complete the request."
            )
            code = error.get("code") if isinstance(error, dict) else None
            raise APIClientError(
                message if isinstance(message, str) else "The request could not be completed.",
                status_code=response.status_code,
                code=code if isinstance(code, str) else None,
            )
        return payload

    def get(self, path: str, *, params: dict | None = None):
        return self.request("GET", path, params=params)

    def post(self, path: str, *, json=None, data=None, files=None):
        return self.request("POST", path, json=json, data=data, files=files)

    def patch(self, path: str, *, json=None):
        return self.request("PATCH", path, json=json)

    def login(self, email: str, password: str) -> dict:
        result = self.post("auth/login", json={"email": email, "password": password})
        return result["user"]

    def logout(self) -> None:
        self.post("auth/logout")

    def close(self) -> None:
        self._client.close()
