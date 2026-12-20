import base64
import json

import httpx
import pytest

from app.core.config import Settings, validate_speech_settings
from app.core.errors import AppError
from app.services.speech_processor import DisabledSpeechProcessor, LiteLLMSpeechProcessor
from app.main import create_app


def processor_for(handler, *, clock=None):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    processor = LiteLLMSpeechProcessor(
        Settings(
            session_secret="test-session-secret-with-more-than-32-characters",
            speech_provider="litellm",
            litellm_base_url="http://gateway.test",
            litellm_api_key="test-gateway-key",
            litellm_model="gpt-6.3-astra",
        ),
        client=client,
        clock=clock,
    )
    return processor, client


def test_audio_uses_one_privacy_safe_responses_request():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(
                                    {
                                        "sourceLanguage": "ur",
                                        "sourceText": "آج ورزش آسان تھی",
                                        "englishText": "The exercise felt easier today.",
                                    }
                                ),
                            }
                        ],
                    }
                ]
            },
        )

    processor, client = processor_for(handler)
    try:
        result = processor.process(
            b"synthetic-webm-audio",
            mimeType="audio/webm;codecs=opus",
            languageHint="ur",
            patientId="patient-secret",
            sessionId="session-secret",
        )
    finally:
        client.close()

    assert result == {
        "sourceLanguage": "ur",
        "sourceText": "آج ورزش آسان تھی",
        "englishText": "The exercise felt easier today.",
    }
    assert len(requests) == 1
    assert requests[0].method == "POST"
    assert requests[0].url.path == "/v1/responses"
    assert requests[0].headers["authorization"] == "Bearer test-gateway-key"
    payload = json.loads(requests[0].content)
    assert payload["model"] == "gpt-6.3-astra"
    assert payload["store"] is False
    audio_item = payload["input"][0]["content"][0]
    assert audio_item["type"] == "input_audio"
    assert audio_item["audio_url"] == (
        "data:audio/webm;base64," + base64.b64encode(b"synthetic-webm-audio").decode("ascii")
    )
    assert "patient-secret" not in requests[0].content.decode()
    assert "session-secret" not in requests[0].content.decode()


def test_provider_errors_are_redacted():
    processor, client = processor_for(
        lambda _request: httpx.Response(502, text="gateway-key and patient audio details")
    )
    try:
        with pytest.raises(AppError) as error:
            processor.process(b"synthetic-audio", mimeType="audio/wav")
    finally:
        client.close()

    assert error.value.status_code == 503
    assert error.value.code == "SPEECH_PROCESSOR_UNAVAILABLE"
    assert "gateway-key" not in error.value.message
    assert "patient audio" not in error.value.message


def test_malformed_provider_output_fails_closed():
    processor, client = processor_for(
        lambda _request: httpx.Response(200, json={"output_text": "not a JSON draft"})
    )
    try:
        with pytest.raises(AppError) as error:
            processor.process(b"synthetic-audio", mimeType="audio/webm")
    finally:
        client.close()

    assert error.value.status_code == 422
    assert error.value.code == "SPEECH_RESULT_INVALID"


def test_provider_metadata_cache_expires_after_five_minutes():
    now = [0.0]
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"data": [{"id": "gpt-6.3-astra"}]})

    processor, client = processor_for(handler, clock=lambda: now[0])
    try:
        expected = {
            "enabled": True,
            "provider": "OpenAI via LiteLLM",
            "model": "gpt-6.3-astra",
            "modelAvailable": True,
        }
        assert processor.get_metadata() == expected
        assert processor.get_metadata() == expected
        assert len(requests) == 1
        now[0] = 301.0
        assert processor.get_metadata() == expected
        assert len(requests) == 2
    finally:
        client.close()


def test_litellm_provider_requires_complete_gateway_configuration():
    settings = Settings(
        session_secret="test-session-secret-with-more-than-32-characters",
        speech_provider="litellm",
    )

    with pytest.raises(ValueError, match="LITELLM"):
        validate_speech_settings(settings)


def test_empty_provider_configuration_keeps_voice_processing_disabled(monkeypatch):
    from app.core.config import Settings as EnvironmentSettings

    monkeypatch.setenv("SPEECH_PROVIDER", "")

    assert EnvironmentSettings.from_env().speech_provider == "disabled"


def test_legacy_enabled_setting_does_not_enable_voice_without_gateway_settings(tmp_path, caplog):
    app = create_app(
        Settings(
            database_path=str(tmp_path / "attendance.sqlite"),
            session_secret="test-session-secret-with-more-than-32-characters",
            speech_provider="enabled",
        ),
        enable_scheduler=False,
    )

    assert isinstance(app.state.speech_processor, DisabledSpeechProcessor)
    assert "voice processing remains disabled" in caplog.text
