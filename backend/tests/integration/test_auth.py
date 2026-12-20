def test_login_sets_http_only_cookie_and_logout_revokes_it(system):
    response = system.client.post(
        "/api/auth/login",
        json={"email": "DOCTOR@example.com", "password": "a-strong-test-password"},
    )
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert "httponly" in cookie.lower()
    assert response.json()["user"]["role"] == "doctor"
    assert "password_hash" not in response.text

    assert system.client.get("/api/me").json() == {
        "id": system.doctor_id,
        "role": "doctor",
        "displayName": "Dr Test",
    }
    logout_response = system.client.post("/api/auth/logout")
    assert logout_response.status_code == 204
    assert logout_response.content == b""
    assert system.client.get("/api/me").status_code == 401


def test_invalid_credentials_do_not_disclose_sensitive_fields(system):
    response = system.client.post(
        "/api/auth/login",
        json={"email": "doctor@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert "password_hash" not in response.text
    assert "test-session-secret" not in response.text


def test_repeated_login_failures_are_rate_limited(system):
    for _ in range(6):
        response = system.client.post(
            "/api/auth/login",
            json={"email": "doctor@example.com", "password": "wrong-password"},
        )
        assert response.status_code == 401
    response = system.client.post(
        "/api/auth/login",
        json={"email": "doctor@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 429
