"""Browser profile inspection and lifecycle use fixture daemon replies only."""

import asyncio
import copy
import json
from pathlib import Path
import uuid

import pytest

from adix.build_worker.browser_pin import BASE_IMAGE, BrowserPin, CONTEXT
from adix.build_worker.browser_policy import SECCOMP_SHA256
from adix.build_worker.browser_qualification import (
    BrowserQualificationRunner,
    validate_browser_container,
    validate_browser_evidence,
    validate_browser_image,
)
from adix.build_worker.qualification import QualificationError
from adix.build_worker.transport import CommandResult, WorkerTransportError


SECCOMP = (
    Path(__file__).resolve().parents[1] / "adix/build_worker/browser_image/seccomp.json"
).read_text()
PIN = BrowserPin(
    "sha256:" + "a" * 64,
    BASE_IMAGE,
    tuple((name, SECCOMP_SHA256 if name == "seccomp.json" else "b" * 64) for name in CONTEXT),
)
CID = "c" * 64
ENV = [
    "PATH=/usr/local/bin:/usr/bin:/bin",
    "LANG=en_US.UTF-8",
    "LC_ALL=en_US.UTF-8",
    "PLAYWRIGHT_BROWSERS_PATH=/ms-playwright",
    "HOME=/tmp",
    "PYTHONDONTWRITEBYTECODE=1",
    "PYTHONUNBUFFERED=1",
    "ADIX_PUBLIC_PROBE_IMAGE=1",
]


def image():
    return {
        "Id": PIN.image_id,
        "Os": "linux",
        "Architecture": "amd64",
        "Config": {
            "User": "65532:65532",
            "WorkingDir": "/work",
            "Entrypoint": ["/usr/local/bin/adex-worker"],
            "Cmd": [],
            "Env": list(ENV),
            "Labels": {"org.adix.worker.protocol": PIN.protocol},
        },
    }


def container(run):
    return {
        "Id": CID,
        "Name": "/adex-build-" + run,
        "Image": PIN.image_id,
        "Config": {
            **image()["Config"],
            "Image": PIN.image_id,
            "Labels": {
                "org.adix.worker.protocol": PIN.protocol,
                "org.adix.qualification": PIN.protocol,
                "org.adix.run": run,
            },
        },
        "HostConfig": {
            "ReadonlyRootfs": True,
            "NetworkMode": "none",
            "Privileged": False,
            "CapDrop": ["ALL"],
            "SecurityOpt": ["no-new-privileges:true", "seccomp=" + SECCOMP],
            "PidsLimit": 256,
            "Memory": 1073741824,
            "MemorySwap": 1073741824,
            "NanoCpus": 1000000000,
            "Init": True,
            "IpcMode": "private",
            "ShmSize": 67108864,
            "CgroupnsMode": "private",
            "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0},
            "LogConfig": {"Type": "none", "Config": {}},
            "Tmpfs": {
                path: "rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700"
                for path in ("/work", "/tmp")
            },
        },
        "Mounts": [],
        "State": {"Running": False, "ExitCode": 0, "OOMKilled": False},
    }


def request(probe):
    return {"schema_version": 1, "run_id": str(uuid.uuid4()), "probe": probe}


def response(req, evidence):
    return json.dumps({**req, "evidence": evidence}).encode()


def test_exact_browser_image_and_container_are_separate_from_public_policy():
    run = str(uuid.uuid4())
    assert validate_browser_image(image(), PIN)
    assert validate_browser_container(container(run), image(), PIN, run)


@pytest.mark.parametrize(
    "key,value",
    [
        ("User", "0:0"),
        ("WorkingDir", "/"),
        ("Entrypoint", ["/bin/sh"]),
        ("Cmd", ["anything"]),
        ("Volumes", {"/work": {}}),
        ("Healthcheck", {"Test": ["CMD", "anything"]}),
        ("OnBuild", ["RUN anything"]),
        ("ExposedPorts", {"80/tcp": {}}),
        ("Labels", {}),
        ("Labels", []),
    ],
)
def test_browser_image_rejects_added_execution_or_host_features(key, value):
    broken = image()
    broken["Config"][key] = value
    with pytest.raises(QualificationError):
        validate_browser_image(broken, PIN)


@pytest.mark.parametrize(
    "change",
    [
        "unknown",
        "duplicate",
        "marker",
        "home",
        "browser_path",
        "bytecode",
        "unbuffered",
        "not_list",
    ],
)
def test_browser_image_environment_is_bounded_and_does_not_admit_host_state(change):
    broken = image()
    if change == "unknown":
        broken["Config"]["Env"].append("PRIVATE_API_KEY=PRIVATE")
    elif change == "duplicate":
        broken["Config"]["Env"].append("HOME=/tmp")
    elif change == "marker":
        broken["Config"]["Env"].remove("ADIX_PUBLIC_PROBE_IMAGE=1")
    elif change == "home":
        broken["Config"]["Env"].remove("HOME=/tmp")
    elif change == "browser_path":
        broken["Config"]["Env"].remove("PLAYWRIGHT_BROWSERS_PATH=/ms-playwright")
    elif change == "bytecode":
        broken["Config"]["Env"].remove("PYTHONDONTWRITEBYTECODE=1")
    elif change == "unbuffered":
        broken["Config"]["Env"].remove("PYTHONUNBUFFERED=1")
    else:
        broken["Config"]["Env"] = {}
    with pytest.raises(QualificationError) as error:
        validate_browser_image(broken, PIN)
    assert "PRIVATE" not in str(error.value)


@pytest.mark.parametrize(
    "key,value",
    [
        ("Privileged", True),
        ("ReadonlyRootfs", False),
        ("NetworkMode", "host"),
        ("CapDrop", []),
        ("CapAdd", ["SYS_ADMIN"]),
        ("Binds", ["C:/private:/host"]),
        ("VolumesFrom", ["other"]),
        ("Devices", [{"PathOnHost": "/dev/any"}]),
        ("DeviceRequests", [{"Count": -1}]),
        ("DeviceCgroupRules", ["a *:* rwm"]),
        ("GroupAdd", ["root"]),
        ("PortBindings", {"80/tcp": [{}]}),
        ("Links", ["other"]),
        ("PidMode", "host"),
        ("UTSMode", "host"),
        ("UsernsMode", "host"),
        ("IpcMode", "host"),
        ("CgroupnsMode", "host"),
        ("ShmSize", 0),
        ("PidsLimit", 64),
        ("Memory", 536870912),
        ("MemorySwap", -1),
        ("NanoCpus", 0),
        ("Init", False),
        ("AutoRemove", True),
        ("PublishAllPorts", True),
        ("RestartPolicy", {"Name": "always", "MaximumRetryCount": 0}),
        ("LogConfig", {"Type": "json-file", "Config": {}}),
        ("Tmpfs", {}),
    ],
)
def test_actual_browser_container_requires_exact_new_limits_and_exclusions(key, value):
    run = str(uuid.uuid4())
    broken = container(run)
    broken["HostConfig"][key] = value
    with pytest.raises(QualificationError):
        validate_browser_container(broken, image(), PIN, run)


def test_seccomp_driver_formatting_can_change_without_relaxing_profile():
    run = str(uuid.uuid4())
    actual = container(run)
    actual["HostConfig"]["SecurityOpt"] = [
        "seccomp=" + json.dumps(json.loads(SECCOMP), indent=1),
        "no-new-privileges:true",
    ]
    assert validate_browser_container(actual, image(), PIN, run)


@pytest.mark.parametrize(
    "opts",
    [
        [],
        ["no-new-privileges:true"],
        ["seccomp=unconfined", "no-new-privileges:true"],
        ['seccomp={"defaultAction":"SCMP_ACT_ALLOW"}', "no-new-privileges:true"],
        ["seccomp=/host/profile.json", "no-new-privileges:true"],
        ['seccomp={"defaultAction":1,"defaultAction":1}', "no-new-privileges:true"],
    ],
)
def test_missing_or_relaxed_seccomp_never_passes(opts):
    run = str(uuid.uuid4())
    actual = container(run)
    actual["HostConfig"]["SecurityOpt"] = opts
    with pytest.raises(QualificationError):
        validate_browser_container(actual, image(), PIN, run)


@pytest.mark.parametrize("change", ["env", "image", "label", "mount", "tmp_exec", "memory_bool"])
def test_browser_identity_environment_and_filesystem_are_not_replaceable(change):
    run = str(uuid.uuid4())
    actual = container(run)
    if change == "env":
        actual["Config"]["Env"] += ["PRIVATE=PRIVATE"]
    elif change == "image":
        actual["Image"] = "sha256:" + "f" * 64
    elif change == "label":
        actual["Config"]["Labels"]["org.adix.run"] = str(uuid.uuid4())
    elif change == "mount":
        actual["Mounts"] = [{"Type": "bind", "Destination": "/work"}]
    elif change == "tmp_exec":
        actual["HostConfig"]["Tmpfs"]["/tmp"] = "rw,exec,size=64m"
    else:
        actual["HostConfig"]["Memory"] = True
    with pytest.raises(QualificationError):
        validate_browser_container(actual, image(), PIN, run)


def test_browser_probe_evidence_requires_new_pid_bound_and_exact_types():
    req = request("pids")
    good = {"limit": 256, "blocked": True, "spawned": 254}
    assert validate_browser_evidence(response(req, good), req) == good
    for patch in ({"limit": 64}, {"blocked": 1}, {"spawned": 256}, {"spawned": 0}):
        with pytest.raises(QualificationError):
            validate_browser_evidence(response(req, {**good, **patch}), req)


@pytest.mark.parametrize(
    "case", ["run", "probe", "schema", "extra", "duplicate", "oversized", "nonfinite"]
)
def test_evidence_exact_provenance_and_bounded_json(case):
    req = request("cleanup_read")
    value = {**req, "evidence": {"marker_absent": True}}
    if case == "run":
        value["run_id"] = str(uuid.uuid4())
    elif case == "probe":
        value["probe"] = "cleanup_write"
    elif case == "schema":
        value["schema_version"] = True
    elif case == "extra":
        value["authority"] = "PRIVATE"
    raw = json.dumps(value).encode()
    if case == "duplicate":
        raw = b'{"schema_version":1,"schema_version":1}'
    elif case == "oversized":
        raw = b" " * 16385
    elif case == "nonfinite":
        raw = raw.replace(b"true", b"NaN")
    with pytest.raises(QualificationError):
        validate_browser_evidence(raw, req)


class FakeBrowserDocker:
    def __init__(self, *, cleanup_failed=False):
        self.calls, self.data, self.removed = [], None, False
        self.cleanup_failed = cleanup_failed

    async def command(self, args, *, input_data=None, timeout=8):
        self.calls.append(args)
        if args[0] == "info":
            return CommandResult(
                0,
                b'{"OSType":"linux","OperatingSystem":"Docker Desktop","ServerVersion":"29.9.2","CgroupVersion":"2"}',
                b"",
            )
        if args[0] == "image":
            return CommandResult(0, json.dumps(image()).encode(), b"")
        if args[0] == "create":
            run = args[args.index("--name") + 1].removeprefix("adex-build-")
            self.data = container(run)
            return CommandResult(0, CID.encode(), b"")
        if args[0] == "inspect":
            return (
                CommandResult(0, json.dumps(self.data).encode(), b"")
                if self.data and not self.removed
                else CommandResult(1, b"", b"")
            )
        if args[0] == "start":
            req = json.loads(input_data)
            if req["probe"] == "timeout":
                self.data["State"]["Running"] = True
                raise WorkerTransportError("worker_cli_timeout")
            if req["probe"] == "oom":
                self.data["State"] = {"Running": False, "ExitCode": 137, "OOMKilled": True}
                return CommandResult(137, b"", b"")
            return CommandResult(
                0, response(req, {"limit": 256, "blocked": True, "spawned": 254}), b""
            )
        if args[0] == "rm":
            self.removed = not self.cleanup_failed
            return CommandResult(0 if self.removed else 1, b"", b"")
        if args[0] == "container":
            return CommandResult(0, b"" if self.removed or self.data is None else CID.encode(), b"")
        raise AssertionError(args)


@pytest.mark.anyio
@pytest.mark.parametrize("probe", ["pids", "oom", "timeout"])
async def test_browser_subclass_reuses_owned_lifecycle_with_new_policy(tmp_path, probe):
    docker = FakeBrowserDocker()
    runner = BrowserQualificationRunner(docker, PIN, tmp_path)
    value = await runner.run_probe(probe)
    assert value["passed"] and value["cleanup_verified"] and docker.removed
    if probe == "oom":
        assert value["evidence"]["memory_limit"] == 1073741824
    create = next(args for args in docker.calls if args[0] == "create")
    assert create[create.index("--pids-limit") + 1] == "256"
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["stage"] == "cleaned"


@pytest.mark.anyio
async def test_browser_failed_cleanup_prevents_another_trial(tmp_path):
    docker = FakeBrowserDocker(cleanup_failed=True)
    runner = BrowserQualificationRunner(docker, PIN, tmp_path)
    first = await runner.run_probe("pids")
    assert first["cleanup_verified"] is False and first["passed"] is False
    calls = copy.deepcopy(docker.calls)
    with pytest.raises(QualificationError):
        await runner.run_probe("pids")
    assert calls == docker.calls


@pytest.mark.anyio
async def test_browser_cancel_retains_ownership_until_daemon_removal(tmp_path):
    docker = FakeBrowserDocker()
    original = docker.command
    started = asyncio.Event()

    async def paused(args, **kwargs):
        if args[0] == "start":
            started.set()
            await asyncio.Event().wait()
        return await original(args, **kwargs)

    docker.command = paused
    runner = BrowserQualificationRunner(docker, PIN, tmp_path)
    task = asyncio.create_task(runner.run_probe("timeout"))
    await asyncio.wait_for(started.wait(), 1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 1)
    assert docker.removed and not runner._uncertain
