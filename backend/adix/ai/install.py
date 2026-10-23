"""Explicit setup helpers. Never invoked by command requests or page loads."""

import hashlib
import json
import stat
import tempfile
import zipfile
from pathlib import Path, PureWindowsPath

from .config import (
    ARCHIVE_SHA256,
    ARCHIVE_URL,
    OLLAMA_VERSION,
    data_root,
    runtime_binary,
)


def safe_extract_zip(archive: Path, target: Path):
    root = target.resolve()
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            normalized = entry.filename.replace("\\", "/")
            destination = (root / normalized).resolve()
            if (
                PureWindowsPath(normalized).drive
                or normalized.startswith("/")
                or not destination.is_relative_to(root)
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise ValueError("Unsafe path in runtime archive; no files extracted.")
        source.extractall(root)


def install_runtime(archive: Path):
    with archive.open("rb") as content:
        actual = hashlib.file_digest(content, "sha256").hexdigest()
    if actual != ARCHIVE_SHA256:
        raise ValueError("Runtime SHA-256 mismatch; refusing installation.")
    binary = runtime_binary()
    if binary.is_file():
        return binary
    parent = data_root() / "runtime"
    parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="ollama-install-", dir=parent))
    safe_extract_zip(archive, stage)
    if not (stage / "ollama.exe").is_file():
        raise ValueError("Official archive does not contain ollama.exe.")
    (stage / "adix-release.json").write_text(
        json.dumps(
            {"version": OLLAMA_VERSION, "source": ARCHIVE_URL, "sha256": actual},
            indent=2,
        )
    )
    stage.rename(binary.parent)
    return binary
