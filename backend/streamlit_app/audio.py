from __future__ import annotations

import io
import wave


def wav_duration_ms(audio: bytes) -> int:
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav_file:
            rate = wav_file.getframerate()
            if rate <= 0:
                raise ValueError("The recording sample rate is invalid.")
            return round(wav_file.getnframes() * 1000 / rate)
    except (wave.Error, EOFError) as error:
        raise ValueError("The recording format is not supported.") from error
