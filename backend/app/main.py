from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime, time, timedelta
from typing import Callable
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.attendance import router as attendance_router
from app.api.auth import router as auth_router
from app.api.clinic import router as clinic_router
from app.api.feedback import router as feedback_router
from app.api.patients import router as patients_router
from app.api.reports import router as reports_router
from app.api.sessions import router as sessions_router
from app.core.config import Settings, validate_settings, validate_speech_settings
from app.core.errors import AppError
from app.db.connection import connect_db, initialize_database
from app.services.email_notifier import EmailNotifier
from app.services.report_service import generate_weekly_report
from app.services.speech_processor import DisabledSpeechProcessor, LiteLLMSpeechProcessor
from app.lib.time import previous_week_start

logger = logging.getLogger(__name__)


def _generate_scheduled_report(app: FastAPI) -> None:
    settings = app.state.settings
    now = app.state.now()
    clinic_now = now.astimezone(ZoneInfo(settings.clinic_time_zone))
    if clinic_now.weekday() == 0 and clinic_now.time() < time(8):
        return
    week_start = previous_week_start(now, settings.clinic_time_zone)
    with closing(connect_db(settings)) as db:
        if not db.execute("SELECT 1 FROM clinic WHERE id = 'default'").fetchone():
            return
        report = generate_weekly_report(
            db,
            week_start_local=week_start,
            now=now,
            time_zone=settings.clinic_time_zone,
            doctor_email=settings.doctor_email or None,
            app_base_url=settings.app_base_url,
            email_notifier=app.state.email_notifier,
        )
    if report["status"] == "failed":
        logger.error("Weekly report generation failed: %s", report.get("lastErrorCode"))
    elif report["emailStatus"] == "failed":
        logger.warning("Weekly report notification failed: %s", report.get("lastErrorCode"))


def _purge_expired_voice_attempts(app: FastAPI) -> None:
    cutoff = (app.state.now().astimezone(UTC) - timedelta(hours=24)).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    with closing(connect_db(app.state.settings)) as db:
        db.execute(
            "DELETE FROM voice_processing_attempts WHERE dispatched_at <= ?",
            (cutoff,),
        )
        db.commit()


async def _scheduler(app: FastAPI) -> None:
    while True:
        for task, description in (
            (_generate_scheduled_report, "Scheduled weekly report task failed."),
            (_purge_expired_voice_attempts, "Voice rate-limit cleanup failed."),
        ):
            try:
                await asyncio.to_thread(task, app)
            except Exception:
                logger.exception(description)
        await asyncio.sleep(15 * 60)


def create_app(
    settings: Settings | None = None,
    *,
    now: Callable[[], datetime] | None = None,
    email_notifier=None,
    speech_processor=None,
    enable_scheduler: bool = True,
) -> FastAPI:
    config = validate_settings(settings or Settings.from_env())
    validate_speech_settings(config)
    initialize_database(config)
    if config.speech_provider == "enabled":
        logger.warning(
            "SPEECH_PROVIDER=enabled is a legacy value; voice processing remains disabled. "
            "Use 'litellm' with complete gateway settings to enable it."
        )
    clock = now or (lambda: datetime.now(UTC))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(_scheduler(app)) if enable_scheduler else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        title="Physio Session Attendance API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = config
    app.state.now = clock
    app.state.email_notifier = email_notifier or EmailNotifier(config)
    if speech_processor is not None:
        app.state.speech_processor = speech_processor
    elif config.speech_provider == "litellm":
        app.state.speech_processor = LiteLLMSpeechProcessor(config)
    else:
        app.state.speech_processor = DisabledSpeechProcessor()
    app.state.login_attempts = {}

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, error: AppError):
        return JSONResponse(
            status_code=error.status_code,
            content={"error": {"code": error.code, "message": error.message}},
            headers=error.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, _error: RequestValidationError):
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "INVALID_INPUT",
                    "message": "The request contains invalid or incomplete input.",
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_request: Request, error: StarletteHTTPException):
        code = "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR"
        message = "The requested resource was not found." if error.status_code == 404 else "The request could not be completed."
        return JSONResponse(
            status_code=error.status_code,
            content={"error": {"code": code, "message": message}},
            headers=error.headers,
        )

    @app.middleware("http")
    async def safe_origin(request: Request, call_next):
        allowed_origin = config.frontend_origin
        origin = request.headers.get("origin")
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and origin
            and allowed_origin
            and origin != allowed_origin
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "INVALID_ORIGIN",
                        "message": "The request origin is not allowed.",
                    }
                },
            )
        return await call_next(request)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    for router in (
        auth_router,
        clinic_router,
        patients_router,
        sessions_router,
        attendance_router,
        reports_router,
        feedback_router,
    ):
        app.include_router(router)
    return app


def main() -> None:
    import uvicorn

    uvicorn.run("app.main:create_app", factory=True, host="0.0.0.0", port=Settings.from_env().port)


if __name__ == "__main__":
    main()
