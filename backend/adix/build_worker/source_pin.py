"""Bind a fixed public probe image to its reviewed, bounded source context."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re


_LOCK_FIELDS = frozenset({"schema_version", "protocol", "image_id", "base_image",
                          "dockerfile_sha256", "worker_sha256", "dockerignore_sha256"})
_SOURCE_FIELDS = (("Dockerfile", "dockerfile_sha256"), ("probe_worker.py", "worker_sha256"),
                  (".dockerignore", "dockerignore_sha256"))


class SourcePinError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Worker source pin unavailable ({code}).")


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


@dataclass(frozen=True, slots=True)
class SourceImagePin:
    image_id: str
    base_image: str
    dockerfile_sha256: str
    worker_sha256: str
    dockerignore_sha256: str
    protocol: str = "public-probe-v1"

    def __post_init__(self):
        if (self.protocol != "public-probe-v1"
                or not _matches(r"sha256:[a-f0-9]{64}", self.image_id)
                or not _matches(r"docker\.io/library/python@sha256:[a-f0-9]{64}", self.base_image)
                or not all(_matches(r"[a-f0-9]{64}", getattr(self, field)) for _, field in _SOURCE_FIELDS)):
            raise SourcePinError("worker_pin_invalid")

    def as_dict(self):
        return {"schema_version": 1, "protocol": self.protocol, "image_id": self.image_id,
                "base_image": self.base_image, "dockerfile_sha256": self.dockerfile_sha256,
                "worker_sha256": self.worker_sha256, "dockerignore_sha256": self.dockerignore_sha256}


def _indirect(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _read_bounded(path, maximum):
    if _indirect(path):
        raise SourcePinError("worker_pin_invalid")
    with path.open("rb") as source:
        data = source.read(maximum + 1)
    if len(data) > maximum:
        raise SourcePinError("worker_pin_invalid")
    return data


def _unique_fields(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise SourcePinError("worker_pin_invalid")
        value[key] = item
    return value


def load_source_pin(directory: Path | None = None) -> SourceImagePin | None:
    """Read only fixed context names; missing lock stays unconfigured, never accepted."""
    try:
        root = Path(directory) if directory is not None else Path(__file__).parent
        try:
            raw = _read_bounded(root / "image.lock.json", 8192)
        except FileNotFoundError:
            return None
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
        if (not isinstance(value, dict) or frozenset(value) != _LOCK_FIELDS
                or type(value["schema_version"]) is not int or value["schema_version"] != 1):
            raise SourcePinError("worker_pin_invalid")
        pin = SourceImagePin(**{key: item for key, item in value.items() if key != "schema_version"})
        source_dir = root / "image"
        if _indirect(source_dir):
            raise SourcePinError("worker_pin_invalid")
        for name, field in _SOURCE_FIELDS:
            actual = hashlib.sha256(_read_bounded(source_dir / name, 65536)).hexdigest()
            if actual != getattr(pin, field):
                raise SourcePinError("worker_pin_source_mismatch")
        return pin
    except SourcePinError:
        raise
    except (OSError, ValueError, TypeError, RecursionError):
        raise SourcePinError("worker_pin_invalid") from None
