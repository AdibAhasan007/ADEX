"""The owner's fixed, selected stock voice pairs and isolated worker runtime."""

import os
from pathlib import Path
import sys

PROFILES = {
    "male": {"en": ("am_puck", "Puck"), "bn": ("Tapan", "Tapan")},
    "female": {"en": ("af_heart", "Heart"), "bn": ("Rashmi", "Rashmi")},
}


def selected_profile(gender):
    if not isinstance(gender, str) or gender not in PROFILES:
        raise ValueError("Choose the male or female voice profile.")
    return PROFILES[gender]


def voice_root():
    return Path(__file__).resolve().parents[3] / "Voice"


def runtime_packages_path():
    return (
        voice_root()
        / ".venv"
        / (
            "Lib/site-packages"
            if os.name == "nt"
            else f"lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages"
        )
    )


def worker_runtime():
    # Bypass Windows' venv redirector: Stop must own the actual inference PID.
    packages = runtime_packages_path()
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join((str(Path(__file__).resolve().parents[2]), str(packages))),
        "PYTHONNOUSERSITE": "1",
        "PYTHONUTF8": "1",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "OMP_NUM_THREADS": "4",
    }
    environment.pop("PYTHONHOME", None)
    return str(Path(sys._base_executable).resolve()), environment


def runtime_ready():
    # Cheap package-presence check, not a CUDA/import compatibility probe.
    packages = runtime_packages_path()
    return all(
        (packages / name / "__init__.py").is_file()
        for name in (
            "torch",
            "transformers",
            "faster_whisper",
            "kokoro_onnx",
            "espeakng_loader",
            "parler_tts",
        )
    )
