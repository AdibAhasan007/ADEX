"""CLI-only fixed public trials. Never admits source, commands or execution grants."""

import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import uuid

from .policy import WorkerPolicy
from .transport import WorkerTransportError


PROBES = (
    "filesystem",
    "host_secrets",
    "network",
    "pids",
    "cpu",
    "oom",
    "timeout",
    "cleanup_write",
    "cleanup_read",
)
FIELDS = {
    "filesystem": {
        "uid": int,
        "root_readonly": bool,
        "work_writable": bool,
        "work_tmpfs_full": bool,
        "forbidden_paths_absent": bool,
    },
    "host_secrets": {"host_canary_absent": bool, "socket_absent": bool},
    "network": {"only_loopback": bool, "unreachable_errno": int},
    "pids": {"limit": int, "blocked": bool, "spawned": int},
    "cpu": {"quota": int, "period": int, "throttled_delta": int},
    "cleanup_write": {"marker_written": bool},
    "cleanup_read": {"marker_absent": bool},
}


class QualificationError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Public worker qualification unavailable ({code}).")


def _expect(condition, code="worker_container_invalid"):
    if not condition:
        raise QualificationError(code)


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            _expect(key not in result, "worker_response_invalid")
            result[key] = value
        return result

    try:
        _expect(isinstance(raw, bytes) and len(raw) <= 65536, "worker_response_invalid")
        value = json.loads(raw, object_pairs_hook=unique)
        _expect(isinstance(value, dict), "worker_response_invalid")
        return value
    except (ValueError, TypeError, RecursionError):
        raise QualificationError("worker_response_invalid") from None


def validate_image(data, pin):
    config = data.get("Config") if isinstance(data, dict) else None
    _expect(
        isinstance(config, dict)
        and data.get("Id") == pin.image_id
        and data.get("Os") == "linux"
        and data.get("Architecture") == "amd64",
        "worker_image_invalid",
    )
    _expect(
        config.get("User") == "65532:65532"
        and config.get("WorkingDir") == "/work"
        and config.get("Entrypoint") == ["/usr/local/bin/adex-worker"]
        and config.get("Cmd") in (None, [])
        and not config.get("Volumes")
        and not config.get("Healthcheck")
        and not config.get("OnBuild")
        and config.get("Labels", {}).get("org.adix.worker.protocol") == pin.protocol,
        "worker_image_invalid",
    )
    environment = config.get("Env")
    _expect(
        isinstance(environment, list)
        and len(environment) <= 20
        and all(isinstance(item, str) and len(item) <= 1024 for item in environment),
        "worker_image_invalid",
    )
    names = [item.split("=", 1)[0] for item in environment]
    _expect(
        len(names) == len(set(names))
        and set(names)
        <= {
            "PATH",
            "LANG",
            "GPG_KEY",
            "PYTHON_VERSION",
            "PYTHON_SHA256",
            "HOME",
            "PYTHONDONTWRITEBYTECODE",
            "PYTHONUNBUFFERED",
            "ADIX_PUBLIC_PROBE_IMAGE",
        }
        and "ADIX_PUBLIC_PROBE_IMAGE=1" in environment
        and "HOME=/tmp" in environment,
        "worker_image_invalid",
    )
    return True


def _identity(data, pin, run_id):
    _expect(
        isinstance(data, dict)
        and isinstance(data.get("Id"), str)
        and re.fullmatch(r"[a-f0-9]{64}", data["Id"])
    )
    config = data.get("Config")
    _expect(
        isinstance(config, dict)
        and data.get("Name") == "/adex-build-" + run_id
        and data.get("Image") == pin.image_id
    )
    labels = config.get("Labels")
    _expect(
        isinstance(labels, dict)
        and labels.get("org.adix.run") == run_id
        and labels.get("org.adix.qualification") == pin.protocol
        and labels.get("org.adix.worker.protocol") == pin.protocol
    )
    return data["Id"]


def validate_container(data, image, pin, run_id):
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
        and not config.get("ExposedPorts")
    )
    _expect(
        host.get("Privileged") is False
        and host.get("ReadonlyRootfs") is True
        and host.get("NetworkMode") == "none"
        and host.get("CapDrop") == ["ALL"]
        and host.get("SecurityOpt") == ["no-new-privileges:true"]
        and host.get("Init") is True
        and not host.get("AutoRemove")
        and not host.get("PublishAllPorts")
    )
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
    _expect(
        host.get("IpcMode", "private") == "private"
        and host.get("CgroupnsMode", "private") == "private"
    )
    for name, value in (
        ("PidsLimit", 64),
        ("Memory", 536870912),
        ("MemorySwap", 536870912),
        ("NanoCpus", 1000000000),
    ):
        _expect(type(host.get(name)) is int and host[name] == value)
    _expect(
        host.get("RestartPolicy") == {"Name": "no", "MaximumRetryCount": 0}
        and host.get("LogConfig") == {"Type": "none", "Config": {}}
    )
    expected_tmpfs = {
        path: {
            "rw",
            "noexec",
            "nosuid",
            "nodev",
            "size=" + size,
            "uid=65532",
            "gid=65532",
            "mode=0700",
        }
        for path, size in (("/work", "64m"), ("/tmp", "16m"))
    }
    actual = host.get("Tmpfs")
    _expect(
        isinstance(actual, dict)
        and actual.keys() == expected_tmpfs.keys()
        and all(
            isinstance(actual[key], str) and set(actual[key].split(",")) == values
            for key, values in expected_tmpfs.items()
        )
    )
    mounts = data.get("Mounts", [])
    _expect(
        isinstance(mounts, list)
        and all(
            isinstance(row, dict)
            and row.get("Type") == "tmpfs"
            and row.get("Destination") in expected_tmpfs
            for row in mounts
        )
    )
    return True


def _evidence(raw, request):
    value = _json(raw)
    _expect(
        len(raw) <= 16384
        and value.keys() == {"schema_version", "run_id", "probe", "evidence"}
        and type(value.get("schema_version")) is int
        and all(value.get(key) == request[key] for key in request),
        "worker_probe_invalid",
    )
    evidence, fields = value.get("evidence"), FIELDS[request["probe"]]
    _expect(
        isinstance(evidence, dict)
        and evidence.keys() == fields.keys()
        and all(type(evidence[key]) is kind for key, kind in fields.items()),
        "worker_probe_invalid",
    )
    probe = request["probe"]
    if probe == "filesystem":
        passed = evidence["uid"] == 65532 and all(
            value is True for key, value in evidence.items() if key != "uid"
        )
    elif probe == "host_secrets":
        passed = all(evidence.values())
    elif probe == "network":
        passed = evidence["only_loopback"] and evidence["unreachable_errno"] == 101
    elif probe == "pids":
        passed = evidence["limit"] == 64 and evidence["blocked"] and 1 <= evidence["spawned"] <= 63
    elif probe == "cpu":
        passed = (
            evidence["quota"] == evidence["period"] == 100000
            and 0 < evidence["throttled_delta"] < 1000
        )
    else:
        passed = all(evidence.values())
    _expect(passed, "worker_probe_failed")
    return evidence


class QualificationRunner:
    _validate_image = staticmethod(validate_image)
    _validate_container = staticmethod(validate_container)
    _validate_evidence = staticmethod(_evidence)
    _memory_limit = 536870912

    def __init__(self, transport, pin, journal_dir):
        self.transport, self.pin, self.directory = transport, pin, Path(journal_dir)
        self.policy = WorkerPolicy(pin.image_id)
        self._busy, self._uncertain = False, False
        self.image, self.engine = None, None
        self.directory.mkdir(parents=True, exist_ok=True)
        entries = list(self.directory.glob("*.json"))
        _expect(len(entries) <= 1000, "worker_cleanup_required")
        for path in entries:
            try:
                _expect(path.stat().st_size <= 8192, "worker_cleanup_required")
                _expect(
                    json.loads(path.read_bytes()).get("stage") == "cleaned",
                    "worker_cleanup_required",
                )
            except (OSError, ValueError, TypeError, AttributeError):
                raise QualificationError("worker_cleanup_required") from None

    async def prepare(self):
        if self.image is not None:
            return
        result = await self.transport.command(
            (
                "info",
                "--format",
                '{"OSType":{{json .OSType}},"OperatingSystem":{{json .OperatingSystem}},"ServerVersion":{{json .ServerVersion}},"CgroupVersion":{{json .CgroupVersion}}}',
            )
        )
        _expect(result.returncode == 0, "worker_runtime_unavailable")
        engine = _json(result.stdout)
        _expect(
            engine.get("OSType") == "linux"
            and engine.get("OperatingSystem") == "Docker Desktop"
            and engine.get("CgroupVersion") == "2"
            and isinstance(engine.get("ServerVersion"), str)
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[a-zA-Z0-9.-]*)", engine["ServerVersion"]),
            "worker_runtime_invalid",
        )
        result = await self.transport.command(
            ("image", "inspect", "--format", "{{json .}}", self.pin.image_id)
        )
        _expect(result.returncode == 0, "worker_image_missing")
        image = _json(result.stdout)
        self._validate_image(image, self.pin)
        self.image, self.engine = image, engine

    def _save(self, record):
        # Fixed random public journal IDs only, written before any daemon creation.
        path = self.directory / (record["run_id"] + ".json")
        path.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")

    async def _cleanup_command(self, arguments):
        # A cancelled attach waiter can leave its owned CLI retiring briefly.
        # The enclosing cleanup deadline bounds this wait; never discard the
        # daemon container merely because its client has not released ownership.
        while True:
            try:
                return await self.transport.command(arguments)
            except WorkerTransportError as error:
                if error.code not in {"worker_cli_busy", "worker_cli_cleanup_pending"}:
                    raise
                await asyncio.sleep(0.05)

    async def _inspect(self, target, *, cleanup=False):
        command = self._cleanup_command if cleanup else self.transport.command
        result = await command(("inspect", "--format", "{{json .}}", target))
        return _json(result.stdout) if result.returncode == 0 else None

    async def _absent(self, name):
        result = await self._cleanup_command(
            (
                "container",
                "ls",
                "--all",
                "--no-trunc",
                "--filter",
                "name=^/" + name + "$",
                "--format",
                "{{.ID}}",
            )
        )
        return result.returncode == 0 and result.stdout.strip() == b""

    async def _cleanup(self, record, attempted, known):
        if not attempted:
            return True
        try:
            async with asyncio.timeout(24):
                data = await self._inspect(
                    record.get("container_id") or record["name"], cleanup=True
                )
                if data is None:
                    # Failed create without an observed object is ambiguous, even
                    # when a single listing is empty. Keep the journal for review.
                    return known and await self._absent(record["name"])
                cid = _identity(data, self.pin, record["run_id"])
                record["container_id"] = cid
                self._save(record)
                result = await self._cleanup_command(("rm", "--force", cid))
                return result.returncode == 0 and await self._absent(record["name"])
        except (WorkerTransportError, QualificationError, OSError, TimeoutError):
            return False

    async def run_probe(self, probe):
        _expect(probe in PROBES, "worker_probe_invalid")
        _expect(not self._busy and not self._uncertain, "worker_cleanup_required")
        self._busy = True
        started = time.monotonic()
        run_id = str(uuid.uuid4())
        record = {
            "schema_version": 1,
            "run_id": run_id,
            "name": "adex-build-" + run_id,
            "image_id": self.pin.image_id,
            "protocol": self.pin.protocol,
            "stage": "prepared",
        }
        request = {"schema_version": 1, "run_id": run_id, "probe": probe}
        result = {
            "run_id": run_id,
            "probe": probe,
            "passed": False,
            "cleanup_verified": False,
            "evidence": {},
            "error_code": None,
        }
        attempted = known = cancelled = False
        try:
            await self.prepare()
            self._save(record)
            arguments = self.policy.create_args(run_id)
            arguments = (
                *arguments[:-1],
                "--label",
                "org.adix.qualification=" + self.pin.protocol,
                "--label",
                "org.adix.run=" + run_id,
                arguments[-1],
            )
            attempted = True
            record["stage"] = "creating"
            self._save(record)
            created = await self.transport.command(arguments)
            _expect(created.returncode == 0, "worker_create_failed")
            cid = created.stdout.decode("ascii").strip()
            _expect(re.fullmatch(r"[a-f0-9]{64}", cid), "worker_create_failed")
            record["container_id"], record["stage"], known = cid, "created", True
            self._save(record)
            data = await self._inspect(cid)
            self._validate_container(data, self.image, self.pin, run_id)
            _expect(data.get("State", {}).get("Running") is False, "worker_container_invalid")
            record["stage"] = "starting"
            self._save(record)
            timed_out = False
            try:
                output = await self.transport.command(
                    ("start", "--attach", "--interactive", cid),
                    input_data=json.dumps(request).encode("utf-8"),
                    timeout=1.5 if probe == "timeout" else 15,
                )
            except WorkerTransportError as error:
                if probe != "timeout" or error.code != "worker_cli_timeout":
                    raise
                timed_out = True
                output = None
            after = await self._inspect(cid)
            _identity(after, self.pin, run_id)
            state = after.get("State", {})
            if probe == "oom":
                _expect(
                    state.get("OOMKilled") is True
                    and state.get("ExitCode") == 137
                    and state.get("Running") is False,
                    "worker_oom_unproven",
                )
                result["evidence"] = {
                    "oom_killed": True,
                    "exit_code": 137,
                    "memory_limit": self._memory_limit,
                }
            elif probe == "timeout":
                _expect(timed_out and state.get("Running") is True, "worker_timeout_unproven")
                result["evidence"] = {"deadline_enforced": True, "running_at_deadline": True}
            else:
                _expect(
                    output.returncode == 0
                    and state.get("ExitCode") == 0
                    and state.get("Running") is False
                    and not state.get("OOMKilled"),
                    "worker_probe_failed",
                )
                result["evidence"] = self._validate_evidence(output.stdout, request)
            result["passed"] = True
        except asyncio.CancelledError:
            cancelled = True
            result["error_code"] = "worker_cancelled"
        except (WorkerTransportError, QualificationError) as error:
            result["error_code"] = error.code
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            result["error_code"] = "worker_probe_failed"
        finally:
            cleanup = asyncio.create_task(self._cleanup(record, attempted, known))
            # Repeated Stop cannot discard ownership of a daemon-side container.
            while not cleanup.done():
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    cancelled = True
            clean = cleanup.result()
            result["cleanup_verified"] = clean
            result["passed"] = result["passed"] and clean and not cancelled
            if not clean:
                result["error_code"] = "worker_cleanup_required"
            self._uncertain = not clean
            record["stage"] = "cleaned" if clean else "cleanup_pending"
            self._save(record)
            self._busy = False
            result["duration_ms"] = round((time.monotonic() - started) * 1000)
        if cancelled:
            raise asyncio.CancelledError()
        return result

    def report(self, results):
        by_probe = {row["probe"]: row for row in results}
        groups = {
            "filesystem": ["filesystem"],
            "host_secrets": ["host_secrets"],
            "network": ["network"],
            "resources": ["pids", "cpu", "oom"],
            "timeout": ["timeout"],
            "cleanup": ["cleanup_write", "cleanup_read"],
        }
        checks = {
            name: all(by_probe.get(probe, {}).get("passed") is True for probe in probes)
            for name, probes in groups.items()
        }
        template = self.policy.create_args("00000000-0000-0000-0000-000000000000")
        return {
            "schema_version": 1,
            "protocol": self.pin.protocol,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "scope": "fixed_public_probe_configuration_only",
            "production_execution_allowed": False,
            "image_pin": self.pin.as_dict(),
            "engine": self.engine,
            "policy_sha256": hashlib.sha256(json.dumps(template).encode()).hexdigest(),
            "checks": checks,
            "passed": all(checks.values()) and len(results) == len(PROBES),
            "trials": results,
        }
