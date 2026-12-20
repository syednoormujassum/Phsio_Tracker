import sys

from app.cli import main


def test_bootstrap_command_is_idempotent_after_bootstrap_secrets_are_removed(
    system,
    monkeypatch,
    capsys,
):
    monkeypatch.setenv("DATABASE_PATH", str(system.db_path))
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret-with-more-than-32-characters")
    monkeypatch.setenv("CLINIC_TIME_ZONE", "Asia/Karachi")
    monkeypatch.delenv("DOCTOR_BOOTSTRAP_EMAIL", raising=False)
    monkeypatch.delenv("DOCTOR_BOOTSTRAP_PASSWORD", raising=False)
    monkeypatch.setattr(sys, "argv", ["app.cli", "bootstrap"])

    main()

    assert capsys.readouterr().out.strip() == "Doctor account already exists."
