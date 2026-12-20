from __future__ import annotations

import io
import wave

import pytest

from streamlit_app.audio import wav_duration_ms


def test_wav_duration_is_measured_from_audio_frames():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16_000)
        wav_file.writeframes(b"\0\0" * 24_000)

    assert wav_duration_ms(buffer.getvalue()) == 1500


def test_invalid_audio_container_is_rejected():
    with pytest.raises(ValueError, match="recording format"):
        wav_duration_ms(b"not-a-wave-file")
