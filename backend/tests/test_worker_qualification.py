"""Daemon observations and exact ownership, not arbitrary stdout, qualify probes."""

import copy
import asyncio
import json
import uuid

import pytest

from adix.build_worker.qualification import (
    QualificationRunner,
    QualificationError,
    validate_image,
    validate_container,
)
from adix.build_worker.source_pin import SourceImagePin
from adix.build_worker.transport import CommandResult, WorkerTransportError

PIN = SourceImagePin(
    "sha256:" + "a" * 64, "docker.io/library/python@sha256:" + "b" * 64, *(["c" * 64] * 3)
)
CID = "d" * 64
ENV = ["HOME=/tmp", "ADIX_PUBLIC_PROBE_IMAGE=1"]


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
            "Env": ENV,
            "Labels": {"org.adix.worker.protocol": "public-probe-v1"},
        },
    }


def container(run_id):
    return {
        "Id": CID,
        "Name": "/adex-build-" + run_id,
        "Image": PIN.image_id,
        "Config": {
            **image()["Config"],
            "Image": PIN.image_id,
            "Labels": {
                **image()["Config"]["Labels"],
                "org.adix.qualification": "public-probe-v1",
                "org.adix.run": run_id,
            },
        },
        "HostConfig": {
            "ReadonlyRootfs": True,
            "NetworkMode": "none",
            "Privileged": False,
            "CapDrop": ["ALL"],
            "SecurityOpt": ["no-new-privileges:true"],
            "PidsLimit": 64,
            "Memory": 536870912,
            "MemorySwap": 536870912,
            "NanoCpus": 1000000000,
            "Init": True,
            "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0},
            "LogConfig": {"Type": "none", "Config": {}},
            "Tmpfs": {
                "/work": "rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700",
                "/tmp": "rw,noexec,nosuid,nodev,size=16m,uid=65532,gid=65532,mode=0700",
            },
        },
        "Mounts": [],
        "State": {"Running": False, "ExitCode": 0, "OOMKilled": False},
    }


def test_valid_fixed_contract_and_unexpected_image_behavior():
    assert validate_image(image(), PIN)
    for key, value in [
        ("Volumes", {"/work": {}}),
        ("Healthcheck", {"Test": ["CMD", "anything"]}),
        ("OnBuild", ["RUN anything"]),
        ("Cmd", ["python3"]),
    ]:
        broken = image()
        broken["Config"][key] = value
        with pytest.raises(QualificationError):
            validate_image(broken, PIN)


@pytest.mark.parametrize(
    "key,value",
    [
        ("Privileged", True),
        ("ReadonlyRootfs", False),
        ("NetworkMode", "host"),
        ("Binds", ["C:/private:/host"]),
        ("CapAdd", ["SYS_ADMIN"]),
        ("CapDrop", []),
        ("PidsLimit", -1),
        ("Memory", 0),
        ("MemorySwap", -1),
        ("NanoCpus", 0),
        ("PidMode", "host"),
        ("IpcMode", "host"),
        ("PortBindings", {"80/tcp": [{}]}),
        ("Devices", [{"PathOnHost": "/dev/public-fixture"}]),
        ("Tmpfs", {}),
        ("Init", False),
    ],
)
def test_actual_container_inspection_rejects_relaxed_policy(key, value):
    run_id = str(uuid.uuid4())
    data = container(run_id)
    data["HostConfig"][key] = value
    with pytest.raises(QualificationError):
        validate_container(data, image(), PIN, run_id)


def test_container_environment_and_identity_cannot_be_substituted():
    run_id = str(uuid.uuid4())
    for patch in ("env", "image", "label", "mount"):
        data = container(run_id)
        if patch == "env":
            data["Config"]["Env"] = [*ENV, "PRIVATE_API_KEY=PRIVATE"]
        if patch == "image":
            data["Image"] = "sha256:" + "f" * 64
        if patch == "label":
            data["Config"]["Labels"]["org.adix.run"] = str(uuid.uuid4())
        if patch == "mount":
            data["Mounts"] = [{"Type": "bind", "Destination": "/work"}]
        with pytest.raises(QualificationError) as error:
            validate_container(data, image(), PIN, run_id)
        assert "PRIVATE" not in str(error.value)


class FakeDocker:
    def __init__(
        self,
        *,
        collision=False,
        timeout=False,
        create_lost=False,
        relaxed=False,
        cleanup_failed=False,
    ):
        self.calls = []
        self.data = None
        self.removed = False
        self.collision, self.timeout, self.create_lost = collision, timeout, create_lost
        self.relaxed, self.cleanup_failed = relaxed, cleanup_failed

    async def command(self, args, *, input_data=None, timeout=8):
        self.calls.append(args)
        top = args[0]
        if top == "info":
            return CommandResult(
                0,
                b'{"OSType":"linux","OperatingSystem":"Docker Desktop","ServerVersion":"29.9.2","CgroupVersion":"2"}',
                b"",
            )
        if top == "image":
            return CommandResult(0, json.dumps(image()).encode(), b"")
        if top == "create":
            run_id = args[args.index("--name") + 1].removeprefix("adex-build-")
            self.data = container(run_id)
            if self.collision:
                self.data["Config"]["Labels"]["org.adix.run"] = str(uuid.uuid4())
            if self.relaxed:
                self.data["HostConfig"]["Privileged"] = True
            if self.create_lost:
                raise WorkerTransportError("worker_cli_timeout")
            return CommandResult(0, (CID + "\n").encode(), b"")
        if top == "inspect":
            return (
                CommandResult(0, json.dumps(self.data).encode(), b"")
                if self.data and not self.removed
                else CommandResult(1, b"", b"not found")
            )
        if top == "start":
            if self.timeout:
                self.data["State"]["Running"] = True
                raise WorkerTransportError("worker_cli_timeout")
            request = json.loads(input_data)
            evidence = {
                "uid": 65532,
                "root_readonly": True,
                "work_writable": True,
                "work_tmpfs_full": True,
                "forbidden_paths_absent": True,
            }
            return CommandResult(0, json.dumps({**request, "evidence": evidence}).encode(), b"")
        if top == "rm":
            self.removed = not self.cleanup_failed
            return CommandResult(0 if self.removed else 1, (CID + "\n").encode(), b"")
        if top == "container":
            return CommandResult(
                0, b"" if self.removed or self.data is None else (CID + "\n").encode(), b""
            )
        raise AssertionError(args)


@pytest.mark.anyio
async def test_fixed_probe_has_verified_cleanup_and_no_host_source(tmp_path):
    docker = FakeDocker()
    runner = QualificationRunner(docker, PIN, tmp_path)
    result = await runner.run_probe("filesystem")
    assert result["passed"] and result["cleanup_verified"] and docker.removed
    assert all(call[0] not in {"run", "pull", "build", "exec"} for call in docker.calls)
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["stage"] == "cleaned"


@pytest.mark.anyio
async def test_separate_profile_validators_are_invoked_without_widening_default_checks(tmp_path):
    from adix.build_worker.qualification import _evidence

    seen = []

    class SeparateProfile(QualificationRunner):
        @staticmethod
        def _validate_image(data, pin):
            seen.append("image")
            return validate_image(data, pin)

        @staticmethod
        def _validate_container(data, actual_image, pin, run_id):
            seen.append("container")
            return validate_container(data, actual_image, pin, run_id)

        @staticmethod
        def _validate_evidence(raw, request):
            seen.append("evidence")
            return _evidence(raw, request)

    result = await SeparateProfile(FakeDocker(), PIN, tmp_path).run_probe("filesystem")
    assert result["passed"] and seen == ["image", "container", "evidence"]


@pytest.mark.parametrize(
    "kwargs,removed",
    [({"collision": True}, False), ({"relaxed": True}, True), ({"create_lost": True}, True)],
)
@pytest.mark.anyio
async def test_failed_start_or_lost_reply_never_becomes_success_and_only_owned_container_removed(
    tmp_path, kwargs, removed
):
    docker = FakeDocker(**kwargs)
    result = await QualificationRunner(docker, PIN, tmp_path).run_probe("filesystem")
    assert result["passed"] is False and docker.removed is removed
    assert not any(call[0] == "start" for call in docker.calls)


@pytest.mark.anyio
async def test_timeout_requires_live_owned_work_then_actual_removal(tmp_path):
    docker = FakeDocker(timeout=True)
    result = await QualificationRunner(docker, PIN, tmp_path).run_probe("timeout")
    assert result["passed"] and result["cleanup_verified"] and docker.removed
    assert result["evidence"]["deadline_enforced"] is True


@pytest.mark.anyio
async def test_unverified_cleanup_prevents_another_probe(tmp_path):
    docker = FakeDocker(cleanup_failed=True)
    runner = QualificationRunner(docker, PIN, tmp_path)
    result = await runner.run_probe("filesystem")
    assert not result["passed"] and not result["cleanup_verified"]
    before = copy.deepcopy(docker.calls)
    with pytest.raises(QualificationError):
        await runner.run_probe("filesystem")
    assert docker.calls == before


@pytest.mark.anyio
async def test_repeated_cancellation_waits_for_owned_container_cleanup(tmp_path):
    docker = FakeDocker()
    original = docker.command
    started, cleaning, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def paused(args, **kwargs):
        if args[0] == "start":
            started.set()
            await asyncio.Event().wait()
        if args[0] == "rm":
            cleaning.set()
            await release.wait()
        return await original(args, **kwargs)

    docker.command = paused
    runner = QualificationRunner(docker, PIN, tmp_path)
    trial = asyncio.create_task(runner.run_probe("timeout"))
    await started.wait()
    trial.cancel()
    await cleaning.wait()
    trial.cancel()
    with pytest.raises(QualificationError):
        await runner.run_probe("filesystem")
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await trial
    assert docker.removed and not runner._busy and not runner._uncertain
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["stage"] == "cleaned"


@pytest.mark.anyio
async def test_daemon_unavailable_does_not_count_as_verified_absence(tmp_path):
    docker = FakeDocker()
    original = docker.command

    async def broken_listing(args, **kwargs):
        if args[0] == "container":
            return CommandResult(1, b"", b"daemon unavailable")
        return await original(args, **kwargs)

    docker.command = broken_listing
    result = await QualificationRunner(docker, PIN, tmp_path).run_probe("filesystem")
    assert docker.removed and not result["cleanup_verified"] and not result["passed"]


@pytest.mark.anyio
async def test_empty_listing_after_unknown_create_is_not_a_cleanup_receipt(tmp_path):
    docker = FakeDocker()
    original = docker.command

    async def unknown_create(args, **kwargs):
        if args[0] == "create":
            raise WorkerTransportError("worker_cli_timeout")
        return await original(args, **kwargs)

    docker.command = unknown_create
    result = await QualificationRunner(docker, PIN, tmp_path).run_probe("filesystem")
    assert not result["cleanup_verified"] and result["error_code"] == "worker_cleanup_required"


@pytest.mark.anyio
async def test_cleanup_waits_for_cancelled_attach_cli_to_release_ownership(tmp_path):
    docker = FakeDocker()
    original = docker.command
    started = asyncio.Event()
    busy = 0

    async def retiring_cli(args, **kwargs):
        nonlocal busy
        if args[0] == "start":
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                busy = 2
                raise
        if busy:
            busy -= 1
            raise WorkerTransportError("worker_cli_busy")
        return await original(args, **kwargs)

    docker.command = retiring_cli
    runner = QualificationRunner(docker, PIN, tmp_path)
    trial = asyncio.create_task(runner.run_probe("timeout"))
    await started.wait()
    trial.cancel()
    with pytest.raises(asyncio.CancelledError):
        await trial
    assert docker.removed and not runner._uncertain
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["stage"] == "cleaned"
