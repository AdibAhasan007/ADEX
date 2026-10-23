import hashlib
import importlib.metadata
import json
from pathlib import Path

from ..ai.config import data_root
from .neural import valid_voice_assets
from .bengali import validate_assets
from .profiles import runtime_ready

_recognition = json.loads(
    Path(__file__).with_name("recognition-assets.json").read_text(encoding="utf-8")
)
REPOSITORY = _recognition["repository"]
REVISION = _recognition["revision"]
FILES = _recognition["files"]
MODEL_DIRECTORY = "faster-whisper-large-v3-turbo-" + REVISION[:12]
MODEL_LABEL = "Whisper large-v3 turbo · CPU int8"
PHRASES = {
    "bn": ("বাংলা", "আমি আপনার ব্যক্তিগত সহকারী। সব কাজ এই কম্পিউটারে হবে।"),
    "en": ("English", "Hello. I am your personal assistant. Your files stay on this computer."),
}
_validated = {}


def model_path():
    return data_root() / "speech" / MODEL_DIRECTORY


def validate_weights(path: Path):
    """Cache validation only while every file's size and modification stamp stay unchanged."""
    try:
        signature = tuple(
            (name, (path / name).stat().st_size, (path / name).stat().st_mtime_ns) for name in FILES
        )
        if _validated.get(str(path.resolve())) == signature:
            return True
        for name, (size, digest) in FILES.items():
            target = path / name
            if target.stat().st_size != size:
                return False
            with target.open("rb") as reader:
                if hashlib.file_digest(reader, "sha256").hexdigest() != digest:
                    return False
        _validated[str(path.resolve())] = signature
        return True
    except OSError:
        return False


def inspect_speech():
    packages = {}
    for name in ("faster-whisper", "espeakng-loader", "kokoro-onnx"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    ready = (
        all(packages.values())
        and validate_weights(model_path())
        and valid_voice_assets()
        and validate_assets()
        and runtime_ready()
    )
    return {
        "state": "ready" if ready else "setup_needed",
        "packages": packages,
        "model": MODEL_LABEL,
        "tts": "English: Puck / Heart; বাংলা: Tapan / Rashmi",
        "local_only": True,
        "message": "Selected voice assets verified; required packages present. Run speech checks to test this runtime. Bengali uses GPU; Whisper uses CPU. Real microphone quality is untested."
        if ready
        else "Restore speech assets and run scripts/setup-selected-voices.py for the isolated selected-voice runtime.",
    }
