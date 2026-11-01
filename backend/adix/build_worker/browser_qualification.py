"""Separate browser-profile validation; old static/public policy stays unchanged."""

import hashlib
import json
from pathlib import Path
import re
import uuid

from .browser_pin import BrowserPin, _read_fixed
from .browser_policy import BrowserPolicy, SECCOMP_SHA256
from .qualification import FIELDS, QualificationRunner, _expect, _identity, _json


def validate_browser_image(data, pin):
    config = data.get("Config") if isinstance(data, dict) else None
    _expect(
        isinstance(config, dict)
        and pin.protocol == "browser-template-v1"
        and data.get("Id") == pin.image_id
        and data.get("Os") == "linux"
        and data.get("Architecture") == "amd64",
        "worker_image_invalid",
    )
    labels = config.get("Labels")
    _expect(
        config.get("User") == "65532:65532"
        and config.get("WorkingDir") == "/work"
        and config.get("Entrypoint") == ["/usr/local/bin/adex-worker"]
        and config.get("Cmd") in (None, [])
        and not config.get("Volumes")
        and not config.get("Healthcheck")
        and not config.get("OnBuild")
        and not config.get("ExposedPorts")
        and isinstance(labels, dict)
        and labels.get("org.adix.worker.protocol") == pin.protocol,
        "worker_image_invalid",
    )
    environment = config.get("Env")
    _expect(
        isinstance(environment, list)
        and len(environment) <= 20
        and all(
            isinstance(item, str) and "=" in item and len(item) <= 1024 for item in environment
        ),
        "worker_image_invalid",
    )
    names = [item.split("=", 1)[0] for item in environment]
    allowed = {
        "PATH",
        "LANG",
        "LC_ALL",
        "PLAYWRIGHT_BROWSERS_PATH",
        "HOME",
        "PYTHONDONTWRITEBYTECODE",
        "PYTHONUNBUFFERED",
        "ADIX_PUBLIC_PROBE_IMAGE",
        "ADIX_BROWSER_TEMPLATE_IMAGE",
    }
    required = {
        "HOME=/tmp",
        "PLAYWRIGHT_BROWSERS_PATH=/ms-playwright",
        "PYTHONDONTWRITEBYTECODE=1",
        "PYTHONUNBUFFERED=1",
        "ADIX_PUBLIC_PROBE_IMAGE=1",
    }
    _expect(
        len(names) == len(set(names))
        and set(names) <= allowed
        and required <= set(environment)
        and (
            "ADIX_BROWSER_TEMPLATE_IMAGE" not in names
            or "ADIX_BROWSER_TEMPLATE_IMAGE=1" in environment
        ),
        "worker_image_invalid",
    )
    return True


def _security_options(value):
    _expect(
        isinstance(value, list)
        and len(value) == 2
        and all(isinstance(item, str) for item in value)
        and value.count("no-new-privileges:true") == 1,
    )
    seccomp = [item.removeprefix("seccomp=") for item in value if item.startswith("seccomp=")]
    _expect(len(seccomp) == 1)
    try:
        parsed = _json(seccomp[0].encode("utf-8"))
        # The daemon can reformat/reorder object keys; hash the same canonical
        # JSON used by the reviewed profile, without altering any rule or field.
        canonical = json.dumps(
            parsed, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
        _expect(hashlib.sha256(canonical).hexdigest() == SECCOMP_SHA256)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _expect(False)


def validate_browser_container(data, image, pin, run_id):
    _identity(data, pin, run_id)
    config, host = data["Config"], data.get("HostConfig")
    _expect(
        isinstance(host, dict)
        and config.get("Image") == pin.image_id
        and config.get("User") == "65532:65532"
        and config.get("WorkingDir") == "/work"
        and config.get("Entrypoint") == ["/usr/local/bin/adex-worker"]
        and config.get("Cmd") in (None, [])
        and config.get("Env") == image["Config"]["Env"]
        and not config.get("Healthcheck")
        and not config.get("ExposedPorts"),
    )
    _expect(
        host.get("Privileged") is False
        and host.get("ReadonlyRootfs") is True
        and host.get("NetworkMode") == "none"
        and host.get("CapDrop") == ["ALL"]
        and host.get("Init") is True
        and not host.get("AutoRemove")
        and not host.get("PublishAllPorts"),
    )
    _security_options(host.get("SecurityOpt"))
    for name in (
        "Binds",
        "VolumesFrom",
        "Mounts",
        "Devices",
        "DeviceRequests",
        "DeviceCgroupRules",
        "CapAdd",
        "GroupAdd",
        "PortBindings",
        "Links",
    ):
        _expect(not host.get(name))
    for name in ("PidMode", "UTSMode", "UsernsMode"):
        _expect(host.get(name, "") == "")
    _expect(host.get("IpcMode") == "private" and host.get("CgroupnsMode") == "private")
    for name, expected in (
        ("PidsLimit", 256),
        ("Memory", 1073741824),
        ("MemorySwap", 1073741824),
        ("NanoCpus", 1000000000),
        ("ShmSize", 67108864),
    ):
        _expect(type(host.get(name)) is int and host[name] == expected)
    _expect(
        host.get("RestartPolicy") == {"Name": "no", "MaximumRetryCount": 0}
        and host.get("LogConfig") == {"Type": "none", "Config": {}},
    )
    expected_tmpfs = {
        path: {"rw", "noexec", "nosuid", "nodev", "size=64m", "uid=65532", "gid=65532", "mode=0700"}
        for path in ("/work", "/tmp")
    }
    actual = host.get("Tmpfs")
    _expect(
        isinstance(actual, dict)
        and actual.keys() == expected_tmpfs.keys()
        and all(
            isinstance(actual[key], str) and set(actual[key].split(",")) == expected
            for key, expected in expected_tmpfs.items()
        ),
    )
    mounts = data.get("Mounts", [])
    _expect(
        isinstance(mounts, list)
        and len(mounts) <= len(expected_tmpfs)
        and all(
            isinstance(row, dict)
            and row.get("Type") == "tmpfs"
            and row.get("Destination") in expected_tmpfs
            for row in mounts
        ),
    )
    _expect(len({row["Destination"] for row in mounts}) == len(mounts))
    return True


def validate_browser_evidence(raw, request):
    _expect(
        isinstance(request, dict)
        and request.keys() == {"schema_version", "run_id", "probe"}
        and type(request["schema_version"]) is int
        and request["schema_version"] == 1
        and isinstance(request["probe"], str)
        and request["probe"] in FIELDS
        and isinstance(request["run_id"], str)
        and re.fullmatch(r"[a-f0-9-]{36}", request["run_id"]),
        "worker_probe_invalid",
    )
    try:
        _expect(str(uuid.UUID(request["run_id"])) == request["run_id"], "worker_probe_invalid")
    except ValueError:
        _expect(False, "worker_probe_invalid")
    value = _json(raw)
    _expect(
        len(raw) <= 16384
        and value.keys() == {"schema_version", "run_id", "probe", "evidence"}
        and type(value.get("schema_version")) is int
        and all(value.get(key) == expected for key, expected in request.items()),
        "worker_probe_invalid",
    )
    evidence, fields = value.get("evidence"), FIELDS[request["probe"]]
    _expect(
        isinstance(evidence, dict)
        and evidence.keys() == fields.keys()
        and all(type(evidence[key]) is expected for key, expected in fields.items()),
        "worker_probe_invalid",
    )
    probe = request["probe"]
    if probe == "filesystem":
        passed = evidence["uid"] == 65532 and all(
            item is True for key, item in evidence.items() if key != "uid"
        )
    elif probe == "host_secrets":
        passed = all(evidence.values())
    elif probe == "network":
        passed = evidence["only_loopback"] and evidence["unreachable_errno"] == 101
    elif probe == "pids":
        passed = (
            evidence["limit"] == 256 and evidence["blocked"] and 1 <= evidence["spawned"] <= 255
        )
    elif probe == "cpu":
        passed = (
            evidence["quota"] == evidence["period"] == 100000
            and 0 < evidence["throttled_delta"] < 1000
        )
    else:
        passed = all(evidence.values())
    _expect(passed, "worker_probe_failed")
    return evidence


class BrowserQualificationRunner(QualificationRunner):
    _validate_image = staticmethod(validate_browser_image)
    _validate_container = staticmethod(validate_browser_container)
    _validate_evidence = staticmethod(validate_browser_evidence)
    _memory_limit = 1073741824

    def __init__(self, transport, pin, journal_dir):
        _expect(isinstance(pin, BrowserPin), "worker_image_invalid")
        seccomp = _read_fixed(Path(__file__).parent, "browser_image/seccomp.json", 8184).decode(
            "ascii"
        )
        policy = BrowserPolicy(pin.image_id, seccomp)
        super().__init__(transport, pin, journal_dir)
        self.policy = policy
