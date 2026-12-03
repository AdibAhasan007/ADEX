"""Current browser source/image qualification is configuration, never owner approval."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid

from .browser_policy import BrowserPolicy, BrowserPolicyError, SECCOMP_SHA256
from .policy import REQUIRED_CHECKS


BASE_IMAGE = "mcr.microsoft.com/playwright/python@sha256:07c5362a4512ffca347cc5d1a888ff5e6375ff6b9314e97813effcc0fc7d5593"
CONTEXT = {
    "Dockerfile": "browser_image/Dockerfile",
    "browser_worker.py": "browser_image/browser_worker.py",
    "browser_probes.py": "browser_image/browser_probes.py",
    ".dockerignore": "browser_image/.dockerignore",
    "browser_contracts.py": "browser_contracts.py",
    "source_contracts.py": "source_contracts.py",
    "templates.json": "browser_image/templates.json",
    "seccomp.json": "browser_image/seccomp.json",
    "requirements.txt": "browser_image/requirements.txt",
    "runtime.lock.json": "browser_image/runtime.lock.json",
}
_FIELDS = {"schema_version", "protocol", "image_id", "base_image", "context_sha256"}
_PROBES = {
    "filesystem",
    "host_secrets",
    "network",
    "pids",
    "cpu",
    "oom",
    "timeout",
    "cleanup_write",
    "cleanup_read",
}


class BrowserPinError(ValueError):
    def __init__(self, code="worker_browser_pin_invalid"):
        self.code = code
        super().__init__(f"Browser worker configuration unavailable ({code}).")


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


@dataclass(frozen=True, slots=True)
class BrowserPin:
    image_id: str
    base_image: str
    context_sha256: tuple[tuple[str, str], ...]
    protocol: str = "browser-template-v1"

    def __post_init__(self):
        if (
            self.protocol != "browser-template-v1"
            or not isinstance(self.image_id, str)
            or re.fullmatch(r"sha256:[a-f0-9]{64}", self.image_id) is None
            or self.base_image != BASE_IMAGE
            or type(self.context_sha256) is not tuple
            or len(self.context_sha256) != len(CONTEXT)
            or not all(
                type(pair) is tuple
                and len(pair) == 2
                and isinstance(pair[0], str)
                and pair[0] in CONTEXT
                and _sha(pair[1])
                for pair in self.context_sha256
            )
            or {pair[0] for pair in self.context_sha256} != CONTEXT.keys()
            or dict(self.context_sha256)["seccomp.json"] != SECCOMP_SHA256
        ):
            raise BrowserPinError()
        object.__setattr__(self, "context_sha256", tuple(sorted(self.context_sha256)))

    def as_dict(self):
        return {
            "schema_version": 1,
            "protocol": self.protocol,
            "image_id": self.image_id,
            "base_image": self.base_image,
            "context_sha256": dict(self.context_sha256),
        }


def _indirect(path, value):
    return (
        path.is_symlink()
        or getattr(path, "is_junction", lambda: False)()
        or bool(
            getattr(value, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)
        )
    )


def _identity(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)


def _read_fixed(root, relative, maximum):
    if _indirect(root, root.lstat()):
        raise BrowserPinError()
    path = root
    for part in Path(relative).parts:
        path = path / part
        if _indirect(path, path.lstat()):
            raise BrowserPinError()
    before = path.lstat()
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or not 1 <= before.st_size <= maximum
    ):
        raise BrowserPinError()
    with path.open("rb") as source:
        if _identity(os.fstat(source.fileno())) != _identity(before):
            raise BrowserPinError()
        raw = source.read(maximum + 1)
        opened = os.fstat(source.fileno())
    after = path.lstat()
    if (
        len(raw) != before.st_size
        or _indirect(path, after)
        or _identity(before) != _identity(opened)
        or _identity(before) != _identity(after)
    ):
        raise BrowserPinError()
    return raw


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise BrowserPinError()
        value[key] = item
    return value


def _nonfinite(_value):
    raise BrowserPinError()


def _json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_nonfinite)


def _pin(value):
    if (
        not isinstance(value, dict)
        or value.keys() != _FIELDS
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or not isinstance(value["context_sha256"], dict)
        or value["context_sha256"].keys() != CONTEXT.keys()
    ):
        raise BrowserPinError()
    return BrowserPin(
        value["image_id"],
        value["base_image"],
        tuple(value["context_sha256"].items()),
        value["protocol"],
    )


def load_browser_pin(directory: Path | None = None) -> BrowserPin | None:
    """Read only fixed bounded sources; never contact a daemon or issue authority."""
    try:
        root = Path(directory) if directory is not None else Path(__file__).parent
        try:
            raw = _read_fixed(root, "browser-image.lock.json", 8192)
        except FileNotFoundError:
            return None
        pin = _pin(_json(raw))
        for name, expected in pin.context_sha256:
            maximum = 262144 if name == "templates.json" else 65536
            actual = hashlib.sha256(_read_fixed(root, CONTEXT[name], maximum)).hexdigest()
            if actual != expected:
                raise BrowserPinError("worker_browser_pin_source_mismatch")
        return pin
    except BrowserPinError:
        raise
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        raise BrowserPinError() from None


def _uuid(value):
    try:
        return isinstance(value, str) and len(value) == 36 and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def qualification_ready(pin, directory: Path | None = None) -> bool:
    """True means exact current public configuration trials, not owner acceptance."""
    try:
        if not isinstance(pin, BrowserPin):
            return False
        root = Path(directory) if directory is not None else Path(__file__).parent
        if load_browser_pin(root) != pin:
            return False
        value = _json(_read_fixed(root, "browser-qualification.json", 65536))
        required = {
            "schema_version",
            "protocol",
            "scope",
            "image_pin",
            "production_execution_allowed",
            "passed",
            "policy_sha256",
            "owned_containers_remaining",
            "checks",
            "trials",
        }
        if (
            not isinstance(value, dict)
            or not required <= value.keys()
            or type(value["schema_version"]) is not int
            or value["schema_version"] != 1
            or value["protocol"] != pin.protocol
            or value["scope"] != "fixed_public_probe_configuration_only"
            or value["passed"] is not True
            or value["production_execution_allowed"] is not False
            or type(value["owned_containers_remaining"]) is not int
            or value["owned_containers_remaining"] != 0
            or _pin(value["image_pin"]) != pin
        ):
            return False
        seccomp = _read_fixed(root, CONTEXT["seccomp.json"], 65536).decode("ascii")
        policy = BrowserPolicy(pin.image_id, seccomp).create_args(
            "00000000-0000-0000-0000-000000000000"
        )
        if value["policy_sha256"] != hashlib.sha256(json.dumps(policy).encode("utf-8")).hexdigest():
            return False
        checks = value["checks"]
        if (
            not isinstance(checks, dict)
            or checks.keys() != set(REQUIRED_CHECKS)
            or not all(item is True for item in checks.values())
        ):
            return False
        trials = value["trials"]
        if not isinstance(trials, list) or len(trials) != len(_PROBES):
            return False
        probes, runs = set(), set()
        for trial in trials:
            if (
                not isinstance(trial, dict)
                or not {"probe", "run_id", "passed", "cleanup_verified", "error_code"}
                <= trial.keys()
                or not isinstance(trial["probe"], str)
                or trial["probe"] not in _PROBES
                or trial["probe"] in probes
                or not _uuid(trial["run_id"])
                or trial["run_id"] in runs
                or trial["passed"] is not True
                or trial["cleanup_verified"] is not True
                or trial["error_code"] is not None
            ):
                return False
            probes.add(trial["probe"])
            runs.add(trial["run_id"])
        return probes == _PROBES
    except (
        BrowserPinError,
        BrowserPolicyError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RecursionError,
    ):
        return False
