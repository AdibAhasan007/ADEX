"""Local English neural presets; no recordings, remote inference or voice cloning."""

import hashlib
import io
import math
import threading
import wave
from pathlib import Path

from ..ai.config import data_root

RELEASE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
FILES = {
    "kokoro-v1.0.int8.onnx": (
        92361271,
        "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    ),
    "voices-v1.0.bin": (
        28214398,
        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    ),
}
DEFAULT_VOICE = "bm_george"
DEFAULT_SPEED = 0.94
VOICE_LANGUAGES = {
    "bm_george": "en-gb",
    "bm_lewis": "en-gb",
    "am_michael": "en-us",
    "am_fenrir": "en-us",
    "am_puck": "en-us",
    "af_heart": "en-us",
    "af_bella": "en-us",
    "af_nova": "en-us",
}
_validated = {}
_engine = None
_engine_key = None
_lock = threading.RLock()


def voice_path():
    return data_root() / "speech" / "kokoro-v1.0"


def valid_voice_assets(root: Path | None = None):
    root = voice_path() if root is None else root
    try:
        signature = tuple(
            (name, (root / name).stat().st_size, (root / name).stat().st_mtime_ns) for name in FILES
        )
        key = str(root.resolve())
        if _validated.get(key) == signature:
            return True
        for name, (size, digest) in FILES.items():
            if (root / name).stat().st_size != size:
                return False
            with (root / name).open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                    return False
        _validated[key] = signature
        return True
    except OSError:
        return False


def load_voice(root: Path | None = None):
    root = voice_path() if root is None else root
    if not valid_voice_assets(root):
        raise ValueError("Neural English voice missing or changed; run scripts/setup-speech.py.")
    global _engine, _engine_key
    key = (str(root.resolve()), _validated[str(root.resolve())])
    with _lock:
        if _engine is not None and _engine_key == key:
            return _engine
        import espeakng_loader
        import onnxruntime as rt
        from kokoro_onnx import Kokoro, EspeakConfig

        options = rt.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.execution_mode = rt.ExecutionMode.ORT_SEQUENTIAL
        options.log_severity_level = 3
        session = rt.InferenceSession(
            str(root / "kokoro-v1.0.int8.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        _engine = Kokoro.from_session(
            session,
            str(root / "voices-v1.0.bin"),
            espeak_config=EspeakConfig(
                lib_path=espeakng_loader.get_library_path(),
                data_path=espeakng_loader.get_data_path(),
            ),
        )
        _engine_key = key
        return _engine


def synthesize_english(text: str, *, voice: str = DEFAULT_VOICE, speed: float = DEFAULT_SPEED):
    if (
        voice not in VOICE_LANGUAGES
        or not isinstance(speed, (int, float))
        or not math.isfinite(speed)
        or not 0.85 <= speed <= 1.05
        or not isinstance(text, str)
        or not 1 <= len(text.strip()) <= 300
    ):
        raise ValueError("Choose a supported English voice and a short preview.")
    import numpy as np
    from .audio import decode_pcm

    with _lock:
        samples, rate = load_voice().create(
            text, voice=voice, speed=speed, lang=VOICE_LANGUAGES[voice]
        )
    samples = np.asarray(samples, dtype=np.float32)
    if len(samples) < rate:
        samples = np.pad(samples, (0, rate - len(samples)), mode="constant")
    elif len(samples) > rate * 20:
        samples = samples[: rate * 20]
    if (
        rate != 24000
        or samples.ndim != 1
        or not rate <= len(samples) <= rate * 20
        or not np.all(np.isfinite(samples))
    ):
        raise ValueError("Neural voice returned invalid or oversized audio.")
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(pcm)
    data = output.getvalue()
    decode_pcm(data)
    return data
