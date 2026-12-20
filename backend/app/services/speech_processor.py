from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable
from threading import Lock

import httpx

from app.core.config import Settings
from app.core.errors import AppError


class DisabledSpeechProcessor:
    gateway_bound = False

    def process(self, _audio: bytes, **_metadata) -> dict:
        raise AppError(
            503,
            "SPEECH_PROCESSOR_UNAVAILABLE",
            "Voice processing is not enabled for this clinic.",
        )


class LiteLLMSpeechProcessor:
    gateway_bound = True
    metadata_cache_ttl_seconds = 300

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.Client | None = None,
        clock: Callable[[], float] | None = None,
    ):
        self.base_url = settings.litellm_base_url.rstrip("/")
        self.api_key = settings.litellm_api_key
        self.model = settings.litellm_model
        self._client = client
        self._clock = clock or time.monotonic
        self._metadata_lock = Lock()
        self._metadata_cache: tuple[float, frozenset[str]] | None = None

    def _url(self, path: str) -> str:
        versioned_base = self.base_url if self.base_url.endswith("/v1") else f"{self.base_url}/v1"
        return f"{versioned_base}/{path.lstrip('/')}"

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self.api_key}"
        client = self._client or httpx.Client(timeout=httpx.Timeout(45.0, connect=5.0))
        try:
            return client.request(method, self._url(path), headers=headers, **kwargs)
        finally:
            if self._client is None:
                client.close()

    def process(self, audio: bytes | bytearray, **metadata) -> dict[str, str]:
        mime_type = metadata.get("mimeType", "").split(";", 1)[0].strip().lower()
        if mime_type == "audio/x-wav":
            mime_type = "audio/wav"
        elif mime_type == "audio/mp3":
            mime_type = "audio/mpeg"
        if mime_type not in {
            "audio/webm",
            "audio/wav",
            "audio/mpeg",
            "audio/mp4",
            "audio/ogg",
            "audio/pcm",
        }:
            raise AppError(400, "INVALID_AUDIO_TYPE", "Upload a supported audio recording.")

        language_hint = metadata.get("languageHint")
        language_name = {"ur": "Urdu", "hi": "Hindi", "en": "English"}.get(language_hint)
        language_instruction = (
            f"The patient selected {language_name}; use it as a hint, but report the language actually spoken."
            if language_name
            else "Detect whether the patient speaks Urdu, Hindi, or English."
        )
        audio_data = base64.b64encode(audio).decode("ascii")
        payload = {
            "model": self.model,
            "store": False,
            "max_output_tokens": 2048,
            "instructions": (
                "Transcribe the patient's spoken physiotherapy-session feedback and translate it into English. "
                "Return only a JSON object with exactly these string fields: sourceLanguage (ur, hi, or en), "
                "sourceText (faithful transcription in the original language), and englishText (faithful English "
                "translation). Do not add advice, diagnosis, or facts that were not spoken. If speech is unclear, "
                "do not guess."
            ),
            "input": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_audio",
                            "audio_url": f"data:{mime_type};base64,{audio_data}",
                        },
                        {
                            "type": "input_text",
                            "text": language_instruction,
                        },
                    ],
                }
            ],
        }
        try:
            response = self._request("POST", "responses", json=payload)
        except (httpx.TimeoutException, httpx.RequestError) as error:
            raise self._unavailable_error() from error
        if response.status_code >= 400:
            raise self._unavailable_error()
        try:
            response_data = response.json()
        except ValueError as error:
            raise self._invalid_result_error() from error
        if not isinstance(response_data, dict):
            raise self._invalid_result_error()
        output_text = self._extract_output_text(response_data)
        if not output_text:
            raise self._invalid_result_error()
        try:
            result = json.loads(output_text)
        except (json.JSONDecodeError, TypeError) as error:
            raise self._invalid_result_error() from error
        if not isinstance(result, dict):
            raise self._invalid_result_error()
        return validate_speech_draft(result)

    def get_metadata(self) -> dict[str, object]:
        now = self._clock()
        with self._metadata_lock:
            cached = self._metadata_cache
            if cached is None or cached[0] <= now:
                try:
                    response = self._request("GET", "models")
                except (httpx.TimeoutException, httpx.RequestError) as error:
                    raise self._unavailable_error() from error
                if response.status_code >= 400:
                    raise self._unavailable_error()
                try:
                    response_data = response.json()
                    data = response_data.get("data") if isinstance(response_data, dict) else None
                    if not isinstance(data, list):
                        raise ValueError("Malformed model metadata.")
                    models = frozenset(
                        item["id"]
                        for item in data
                        if isinstance(item, dict) and isinstance(item.get("id"), str)
                    )
                except (AttributeError, TypeError, ValueError) as error:
                    raise self._unavailable_error() from error
                self._metadata_cache = (now + self.metadata_cache_ttl_seconds, models)
            else:
                models = cached[1]
        return {
            "enabled": True,
            "provider": "OpenAI via LiteLLM",
            "model": self.model,
            "modelAvailable": self.model in models,
        }

    @staticmethod
    def _extract_output_text(response_data: dict) -> str:
        direct_text = response_data.get("output_text")
        if isinstance(direct_text, str):
            return direct_text.strip()
        output = response_data.get("output")
        if not isinstance(output, list):
            return ""
        text_parts = []
        for item in output:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            content = item.get("content")
            if not isinstance(content, list):
                continue
            text_parts.extend(
                part["text"]
                for part in content
                if isinstance(part, dict)
                and part.get("type") == "output_text"
                and isinstance(part.get("text"), str)
            )
        return "\n".join(text_parts).strip()

    @staticmethod
    def _unavailable_error() -> AppError:
        return AppError(
            503,
            "SPEECH_PROCESSOR_UNAVAILABLE",
            "Voice processing is temporarily unavailable. Please retry.",
        )

    @staticmethod
    def _invalid_result_error() -> AppError:
        return AppError(
            422,
            "SPEECH_RESULT_INVALID",
            "Speech could not be recognized or translated. Please retry.",
        )


def validate_speech_draft(result: dict) -> dict[str, str]:
    language = result.get("sourceLanguage")
    source_text = result.get("sourceText", "").strip() if isinstance(result.get("sourceText"), str) else ""
    english_text = result.get("englishText", "").strip() if isinstance(result.get("englishText"), str) else ""
    if (
        language not in {"ur", "hi", "en"}
        or not source_text
        or not english_text
        or len(source_text) > 5000
        or len(english_text) > 5000
    ):
        raise AppError(
            422,
            "SPEECH_RESULT_INVALID",
            "Speech could not be recognized or translated. Please retry.",
        )
    return {"sourceLanguage": language, "sourceText": source_text, "englishText": english_text}
