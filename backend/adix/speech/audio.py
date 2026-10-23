import io
import wave

import numpy as np


def decode_pcm(data: bytes) -> np.ndarray:
    """Accept at most 20 seconds of mono PCM16; normalize to 16 kHz."""
    if not 44 <= len(data) <= 2_000_000:
        raise ValueError("Audio must be a bounded PCM WAV.")
    try:
        with wave.open(io.BytesIO(data), "rb") as reader:
            rate, frames = reader.getframerate(), reader.getnframes()
            if (
                reader.getnchannels() != 1
                or reader.getsampwidth() != 2
                or reader.getcomptype() != "NONE"
                or not 8000 <= rate <= 48000
                or not rate <= frames <= rate * 20
            ):
                raise ValueError("Use 1–20 seconds of mono PCM16 at 8–48 kHz.")
            raw = reader.readframes(frames)
            if len(raw) != frames * 2:
                raise ValueError("Incomplete WAV data.")
    except (wave.Error, EOFError) as exc:
        raise ValueError("Invalid PCM WAV.") from exc
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if float(np.sqrt(np.mean(samples**2))) < 0.003:
        raise ValueError("Audio is silent or too quiet.")
    if rate != 16000:
        samples = np.interp(
            np.arange(round(len(samples) * 16000 / rate)) * rate / 16000,
            np.arange(len(samples)),
            samples,
        ).astype(np.float32)
    return samples
