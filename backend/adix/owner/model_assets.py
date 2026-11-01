"""Immutable speaker-model provenance; availability never grants owner authority."""

import hashlib
from importlib import metadata
import json
from pathlib import Path

from ..ai.config import data_root

_manifest = json.loads(Path(__file__).with_name("speaker-assets.json").read_text(encoding="utf-8"))
MODEL_ID = f"wespeaker-resnet34-voxceleb@{_manifest['revision']}"
MODEL_SHA256 = _manifest["sha256"]
MODEL_BYTES = _manifest["bytes"]
EMBEDDING_DIM = _manifest["embedding_dim"]
SAMPLE_RATE = _manifest["sample_rate"]
PREPROCESSING_ID = _manifest["preprocessing_id"]
RUNTIME_VERSION = _manifest["runtime_version"]
MODEL_URL = f"https://huggingface.co/{_manifest['repository']}/resolve/{_manifest['revision']}/{_manifest['filename']}"


def model_path() -> Path:
    return data_root() / "owner-model" / _manifest["revision"] / _manifest["filename"]


def validate_model(path: Path) -> bool:
    """Hash every validation, including unchanged timestamps and same-size edits."""
    try:
        with Path(path).open("rb") as reader:
            if Path(path).stat().st_size != MODEL_BYTES:
                return False
            return hashlib.file_digest(reader, "sha256").hexdigest() == MODEL_SHA256
    except OSError:
        return False


def provenance() -> dict:
    return {
        "model_id": MODEL_ID, "model_sha256": MODEL_SHA256,
        "preprocessing_id": PREPROCESSING_ID, "runtime_version": RUNTIME_VERSION,
        "sample_rate": SAMPLE_RATE, "embedding_dim": EMBEDDING_DIM,
    }


def runtime_versions() -> dict:
    packages = {}
    for name in ("sherpa-onnx", "sherpa-onnx-core"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    return packages


def inspect_model() -> dict:
    versions = runtime_versions()
    valid = validate_model(model_path())
    runtime = all(value == RUNTIME_VERSION for value in versions.values())
    return {
        "state": "assets_available_unaccepted" if valid and runtime else "setup_needed",
        "model_valid": valid, "runtime_pinned": runtime, "packages": versions,
        "provenance": provenance(), "authorization_ready": False,
        "reason": _manifest["acceptance"],
    }
