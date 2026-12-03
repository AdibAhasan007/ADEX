"""Separate static-audit image configuration; qualification never grants authority."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import uuid

from .policy import REQUIRED_CHECKS, WorkerPolicy


_CONTEXT = {
    "Dockerfile": "audit_image/Dockerfile",
    "audit_worker.py": "audit_image/audit_worker.py",
    ".dockerignore": "audit_image/.dockerignore",
    "source_contracts.py": "source_contracts.py",
    "public_probes.py": "image/probe_worker.py",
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


class AuditPinError(ValueError):
    def __init__(self, code="worker_audit_pin_invalid"):
        self.code = code
        super().__init__(f"Static audit image configuration unavailable ({code}).")


def _match(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


@dataclass(frozen=True, slots=True)
class AuditImagePin:
    image_id: str
    base_image: str
    context_sha256: tuple[tuple[str, str], ...]
    protocol: str = "source-audit-v1"

    def __post_init__(self):
        if (
            self.protocol != "source-audit-v1"
            or not _match(r"sha256:[a-f0-9]{64}", self.image_id)
            or not _match(r"docker\.io/library/python@sha256:[a-f0-9]{64}", self.base_image)
            or type(self.context_sha256) is not tuple
            or len(self.context_sha256) != len(_CONTEXT)
            or not all(
                type(pair) is tuple
                and len(pair) == 2
                and isinstance(pair[0], str)
                and pair[0] in _CONTEXT
                and _match(r"[a-f0-9]{64}", pair[1])
                for pair in self.context_sha256
            )
            or {pair[0] for pair in self.context_sha256} != _CONTEXT.keys()
        ):
            raise AuditPinError()
        object.__setattr__(self, "context_sha256", tuple(sorted(self.context_sha256)))

    def as_dict(self):
        return {
            "schema_version": 1,
            "protocol": self.protocol,
            "image_id": self.image_id,
            "base_image": self.base_image,
            "context_sha256": dict(self.context_sha256),
        }


def _read_fixed(root, relative, maximum):
    if root.is_symlink() or getattr(root, "is_junction", lambda: False)():
        raise AuditPinError()
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise AuditPinError()
    with path.open("rb") as source:
        raw = source.read(maximum + 1)
    if len(raw) > maximum:
        raise AuditPinError()
    return raw


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise AuditPinError()
        value[key] = item
    return value


def _nonfinite(_value):
    raise AuditPinError()


def _json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_nonfinite)


def _pin(value):
    if (
        not isinstance(value, dict)
        or value.keys() != _FIELDS
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or not isinstance(value["context_sha256"], dict)
        or value["context_sha256"].keys() != _CONTEXT.keys()
    ):
        raise AuditPinError()
    return AuditImagePin(
        value["image_id"],
        value["base_image"],
        tuple(value["context_sha256"].items()),
        value["protocol"],
    )


def load_audit_pin(directory: Path | None = None) -> AuditImagePin | None:
    """Validate a fixed lock against exact current source bytes, without runtime I/O."""
    try:
        root = Path(directory) if directory is not None else Path(__file__).parent
        try:
            raw = _read_fixed(root, "audit-image.lock.json", 8192)
        except FileNotFoundError:
            return None
        pin = _pin(_json(raw))
        for name, expected in pin.context_sha256:
            actual = hashlib.sha256(_read_fixed(root, _CONTEXT[name], 65536)).hexdigest()
            if actual != expected:
                raise AuditPinError("worker_audit_pin_source_mismatch")
        return pin
    except AuditPinError:
        raise
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        raise AuditPinError() from None


def _uuid(value):
    try:
        return isinstance(value, str) and len(value) == 36 and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def qualification_ready(pin, directory: Path | None = None) -> bool:
    """Read bounded fixed configuration evidence only; this is not owner approval."""
    try:
        if not isinstance(pin, AuditImagePin):
            return False
        root = Path(directory) if directory is not None else Path(__file__).parent
        current = load_audit_pin(root)
        if current is None or current != pin:
            return False
        value = _json(_read_fixed(root, "audit-qualification.json", 65536))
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
        policy = WorkerPolicy(pin.image_id).create_args("00000000-0000-0000-0000-000000000000")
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
    except (AuditPinError, OSError, ValueError, TypeError, KeyError, RecursionError):
        return False
