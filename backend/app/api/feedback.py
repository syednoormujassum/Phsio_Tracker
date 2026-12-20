from __future__ import annotations

import asyncio
import inspect
import logging

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import get_current_user, get_db, require_role
from app.core.errors import AppError
from app.services.feedback_service import create_feedback, list_session_feedback
from app.services.speech_processor import validate_speech_draft
from app.services.voice_rate_limiter import register_gateway_dispatch

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)


class FeedbackInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source_language: str = Field(alias="sourceLanguage")
    english_text: str = Field(alias="englishText", min_length=1, max_length=5000)


@router.post("/sessions/{sessionId}/feedback/transcriptions")
async def transcribe_feedback(
    sessionId: str,
    request: Request,
    audio: UploadFile = File(...),
    consent_for_processing: str = Form(..., alias="consentForProcessing"),
    recording_duration_ms: str = Form(..., alias="recordingDurationMs"),
    language_hint: str | None = Form(default=None, alias="languageHint"),
    user: dict = Depends(require_role("patient")),
    db=Depends(get_db),
):
    buffer = bytearray()
    try:
        if consent_for_processing != "true":
            raise AppError(400, "CONSENT_REQUIRED", "Consent is required before audio can be processed.")
        if not audio.filename:
            raise AppError(400, "AUDIO_REQUIRED", "Choose a recording before submitting.")
        if not audio.content_type or not audio.content_type.lower().startswith("audio/"):
            raise AppError(400, "INVALID_AUDIO_TYPE", "Upload an audio recording.")
        try:
            duration = int(recording_duration_ms)
        except ValueError as error:
            raise AppError(400, "INVALID_AUDIO_DURATION", "Recording must be no longer than 2 minutes.") from error
        if duration <= 0 or duration > 120_000:
            raise AppError(400, "INVALID_AUDIO_DURATION", "Recording must be no longer than 2 minutes.")
        if language_hint and language_hint not in {"ur", "hi", "en"}:
            raise AppError(400, "INVALID_LANGUAGE", "Choose Urdu, Hindi, or English.")
        attended = db.execute(
            """
            SELECT 1 FROM enrollments e
            JOIN attendance_records a ON a.enrollment_id = e.id
            WHERE e.session_id = ? AND e.patient_id = ? AND a.status = 'present'
            """,
            (sessionId, user["id"]),
        ).fetchone()
        if not attended:
            raise AppError(403, "ATTENDANCE_REQUIRED", "Feedback is available only after attending this session.")
        max_audio_bytes = request.app.state.settings.max_audio_bytes
        buffer.extend(await audio.read(max_audio_bytes + 1))
        if not buffer:
            raise AppError(400, "AUDIO_REQUIRED", "Choose a recording before submitting.")
        if len(buffer) > max_audio_bytes:
            raise AppError(413, "AUDIO_TOO_LARGE", "Recording exceeds the upload limit.")
        processor = request.app.state.speech_processor
        if getattr(processor, "gateway_bound", True):
            retry_after = register_gateway_dispatch(
                db,
                patient_id=user["id"],
                now=request.app.state.now(),
            )
            if retry_after is not None:
                raise AppError(
                    429,
                    "SPEECH_RATE_LIMITED",
                    "Voice processing limit reached. Please retry later.",
                    headers={"Retry-After": str(retry_after)},
                )
        metadata = {
            "mimeType": audio.content_type,
            "languageHint": language_hint,
            "durationMs": duration,
            "patientId": user["id"],
            "sessionId": sessionId,
            "consentConfirmed": True,
        }
        process = processor.process
        try:
            if inspect.iscoroutinefunction(process):
                result = await process(buffer, **metadata)
            else:
                result = await asyncio.to_thread(process, buffer, **metadata)
        except AppError:
            raise
        except Exception as error:
            logger.warning("Speech processing failed with %s.", type(error).__name__)
            raise AppError(
                503,
                "SPEECH_PROCESSOR_UNAVAILABLE",
                "Voice processing is temporarily unavailable. Please retry.",
            ) from error
        return validate_speech_draft(result)
    finally:
        for index in range(len(buffer)):
            buffer[index] = 0
        await audio.close()


@router.get("/speech/provider-metadata")
def get_speech_provider_metadata(
    request: Request,
    _user: dict = Depends(require_role("doctor")),
):
    processor = request.app.state.speech_processor
    get_metadata = getattr(processor, "get_metadata", None)
    if not callable(get_metadata):
        return {"enabled": False, "provider": "disabled"}
    return get_metadata()


@router.post("/sessions/{sessionId}/feedback", status_code=201)
def post_feedback(
    sessionId: str,
    payload: FeedbackInput,
    user: dict = Depends(require_role("patient")),
    db=Depends(get_db),
):
    return create_feedback(
        db,
        patient_id=user["id"],
        session_id=sessionId,
        source_language=payload.source_language,
        english_text=payload.english_text,
    )


@router.get("/sessions/{sessionId}/feedback")
def get_feedback(
    sessionId: str,
    user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    return {"feedback": list_session_feedback(db, session_id=sessionId, user=user)}
