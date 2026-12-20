from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    database_engine: str = "sqlite"
    database_path: str = str(PROJECT_ROOT / "data" / "attendance.sqlite")
    sql_host: str = "127.0.0.1"
    sql_port: int = 3306
    sql_db: str = ""
    sql_username: str = ""
    sql_password: str = ""
    session_secret: str = ""
    session_ttl_hours: int = 12
    clinic_name: str = "Physiotherapy Clinic"
    clinic_time_zone: str = "UTC"
    doctor_email: str = ""
    doctor_bootstrap_email: str = ""
    doctor_bootstrap_password: str = ""
    doctor_display_name: str = "Doctor"
    frontend_origin: str = "http://localhost:5173"
    app_base_url: str = "http://localhost:5173"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_secure: bool = False
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    speech_provider: str = "disabled"
    litellm_base_url: str = ""
    litellm_api_key: str = ""
    litellm_model: str = "gpt-6.3-astra"
    max_audio_bytes: int = 20_000_000
    secure_cookies: bool = False
    port: int = 3000
    environment: str = "development"

    @classmethod
    def from_env(cls) -> Settings:
        database_path = Path(os.getenv("DATABASE_PATH", "./data/attendance.sqlite"))
        if not database_path.is_absolute():
            database_path = PROJECT_ROOT / database_path
        environment = os.getenv("NODE_ENV", os.getenv("APP_ENV", "development"))
        return cls(
            database_engine=os.getenv("DATABASE_ENGINE", "sqlite").strip().lower(),
            database_path=str(database_path.resolve()),
            sql_host=os.getenv("SQL_HOST", "127.0.0.1").strip(),
            sql_port=int(os.getenv("SQL_PORT", "3306")),
            sql_db=os.getenv("SQL_DB", "").strip(),
            sql_username=os.getenv("SQL_USERNAME", "").strip(),
            sql_password=os.getenv("SQL_PASSWORD", ""),
            session_secret=os.getenv("SESSION_SECRET", ""),
            session_ttl_hours=int(os.getenv("SESSION_TTL_HOURS", "12")),
            clinic_name=os.getenv("CLINIC_NAME", "Physiotherapy Clinic"),
            clinic_time_zone=os.getenv("CLINIC_TIME_ZONE", "UTC"),
            doctor_email=os.getenv("DOCTOR_EMAIL", ""),
            doctor_bootstrap_email=os.getenv("DOCTOR_BOOTSTRAP_EMAIL", ""),
            doctor_bootstrap_password=os.getenv("DOCTOR_BOOTSTRAP_PASSWORD", ""),
            doctor_display_name=os.getenv("DOCTOR_DISPLAY_NAME", "Doctor"),
            frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173"),
            app_base_url=os.getenv("APP_BASE_URL", "http://localhost:5173"),
            smtp_host=os.getenv("SMTP_HOST", ""),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_secure=os.getenv("SMTP_SECURE", "false").lower() == "true",
            smtp_user=os.getenv("SMTP_USER", ""),
            smtp_password=os.getenv("SMTP_PASSWORD", ""),
            smtp_from=os.getenv("SMTP_FROM", ""),
            speech_provider=os.getenv("SPEECH_PROVIDER", "disabled").strip().lower() or "disabled",
            litellm_base_url=os.getenv("LITELLM_BASE_URL", "").strip().rstrip("/"),
            litellm_api_key=os.getenv("LITELLM_API_KEY", ""),
            litellm_model=os.getenv("LITELLM_MODEL", "gpt-6.3-astra").strip(),
            max_audio_bytes=int(os.getenv("MAX_AUDIO_BYTES", "20000000")),
            secure_cookies=environment == "production",
            port=int(os.getenv("PORT", "3000")),
            environment=environment,
        )


def validate_settings(settings: Settings) -> Settings:
    validate_database_settings(settings)
    if len(settings.session_secret) < 32:
        raise ValueError("SESSION_SECRET must contain at least 32 characters.")
    if not 1 <= settings.session_ttl_hours <= 168:
        raise ValueError("SESSION_TTL_HOURS must be an integer from 1 to 168.")
    if not 1 <= settings.port <= 65535:
        raise ValueError("PORT must be a valid TCP port.")
    if not 1 <= settings.smtp_port <= 65535:
        raise ValueError("SMTP_PORT must be a valid TCP port.")
    if settings.max_audio_bytes < 1:
        raise ValueError("MAX_AUDIO_BYTES must be a positive integer.")
    try:
        ZoneInfo(settings.clinic_time_zone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError("CLINIC_TIME_ZONE must be a valid IANA time-zone name.") from error
    return settings


def validate_database_settings(settings: Settings) -> Settings:
    if settings.database_engine not in {"sqlite", "mysql"}:
        raise ValueError("DATABASE_ENGINE must be 'sqlite' or 'mysql'.")
    if not 1 <= settings.sql_port <= 65535:
        raise ValueError("SQL_PORT must be a valid TCP port.")
    if settings.database_engine == "mysql":
        if not settings.sql_host or not settings.sql_db or not settings.sql_username:
            raise ValueError("SQL_HOST, SQL_DB, and SQL_USERNAME are required for MySQL.")
        if settings.environment == "production" and not settings.sql_password:
            raise ValueError("SQL_PASSWORD is required for MySQL in production.")
    return settings


def validate_speech_settings(settings: Settings) -> Settings:
    if settings.speech_provider == "enabled":
        return settings
    if settings.speech_provider not in {"disabled", "litellm"}:
        raise ValueError("SPEECH_PROVIDER must be 'disabled' or 'litellm'.")
    if settings.speech_provider == "litellm":
        if not settings.litellm_base_url or not settings.litellm_api_key or not settings.litellm_model:
            raise ValueError(
                "LITELLM_BASE_URL, LITELLM_API_KEY, and LITELLM_MODEL are required when "
                "SPEECH_PROVIDER=litellm."
            )
        try:
            gateway_url = urlsplit(settings.litellm_base_url)
            _ = gateway_url.port
            valid_gateway_url = (
                gateway_url.scheme in {"http", "https"}
                and bool(gateway_url.hostname)
                and gateway_url.username is None
                and gateway_url.password is None
                and not gateway_url.query
                and not gateway_url.fragment
            )
        except ValueError:
            valid_gateway_url = False
            gateway_url = None
        if not valid_gateway_url:
            raise ValueError("LITELLM_BASE_URL must be an HTTP(S) URL without embedded credentials.")
        if settings.environment == "production" and gateway_url.scheme != "https":
            raise ValueError("LITELLM_BASE_URL must use HTTPS in production.")
        if len(settings.litellm_model) > 128:
            raise ValueError("LITELLM_MODEL must be no longer than 128 characters.")
    return settings
