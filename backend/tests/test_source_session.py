"""Static sessions use fixture transport and never a real Docker engine."""

import asyncio
import json
import uuid

import pytest

from adix.build_worker.audit_pin import AuditImagePin
from adix.build_worker.source_contracts import audit_snapshot, create_snapshot, make_request
from adix.build_worker.source_session import SourceAuditSession
from adix.build_worker.transport import CommandResult
from test_worker_qualification import FakeDocker, image, container, CID


PIN = AuditImagePin(
    "sha256:" + "a" * 64,
    "docker.io/library/python@sha256:" + "b" * 64,
    tuple(
        (name, "c" * 64)
        for name in (
            "Dockerfile",
            "audit_worker.py",
            ".dockerignore",
            "source_contracts.py",
            "public_probes.py",
        )
    ),
)


def request():
    binding = {
        "task_id": "public_task",
        "project_id": "public_project",
        "attempt_id": str(uuid.uuid4()),
        "source_request_id": str(uuid.uuid4()),
        "scope_id": str(uuid.uuid4()),
        "goal_sha256": "a" * 64,
        "spec_sha256": "b" * 64,
        "cancel_generation": 0,
        "task_generation": 0,
    }
    source = create_snapshot(
        {
            "index.html": b"<!doctype html><html><head><title>Public</title></head><body></body></html>"
        }
    )
    return make_request(str(uuid.uuid4()), binding, "web", source)


class Docker(FakeDocker):
    def __init__(self, *, invalid=False):
        super().__init__()
        self.invalid = invalid

    async def command(self, args, *, input_data=None, timeout=8):
        if args[0] == "image":
            value = image()
            value["Config"]["Labels"]["org.adix.worker.protocol"] = PIN.protocol
            return CommandResult(0, json.dumps(value).encode(), b"")
        if args[0] == "create":
            run_id = args[args.index("--name") + 1].removeprefix("adex-build-")
            self.data = container(run_id)
            self.data["Config"]["Labels"] = {
                "org.adix.worker.protocol": PIN.protocol,
                "org.adix.qualification": PIN.protocol,
                "org.adix.run": run_id,
            }
            self.calls.append(args)
            return CommandResult(0, CID.encode(), b"")
        if args[0] == "start":
            self.calls.append(args)
            value = json.loads(input_data)
            checks = audit_snapshot(request().snapshot, "web")
            result = {
                "schema_version": 1,
                "kind": "source_audit_result",
                "run_id": value["run_id"],
                "target": value["target"],
                "binding": value["binding"],
                "snapshot_sha256": value["snapshot"]["sha256"],
                "artifact_digests": {
                    item["path"]: item["sha256"] for item in value["snapshot"]["files"]
                },
                "checks": checks,
                "verified": True,
                "verification_level": "structural",
                "runtime_exercised": False,
            }
            if self.invalid:
                result["run_id"] = str(uuid.uuid4())
            return CommandResult(0, json.dumps(result).encode(), b"")
        return await super().command(args, input_data=input_data, timeout=timeout)

    async def close(self):
        return None


@pytest.mark.anyio
async def test_exact_snapshot_response_and_daemon_cleanup_are_required(tmp_path):
    docker = Docker()
    result = await SourceAuditSession(docker, PIN, tmp_path).audit(
        request(), validate_context=lambda: None
    )
    assert result["verified"] and result["runtime_exercised"] is False and docker.removed


@pytest.mark.anyio
async def test_derived_session_uses_separate_protocol_and_container_validators(tmp_path):
    from adix.build_worker.qualification import validate_container
    from adix.build_worker.source_contracts import parse_request, validate_result

    seen = []

    class SeparateSession(SourceAuditSession):
        @staticmethod
        def _parse_request(raw):
            seen.append("request")
            return parse_request(raw)

        @staticmethod
        def _validate_result(raw, value):
            seen.append("result")
            return validate_result(raw, value)

        @staticmethod
        def _validate_container(*args):
            seen.append("container")
            return validate_container(*args)

    value = await SeparateSession(Docker(), PIN, tmp_path).audit(request(), validate_context=lambda: None)
    assert value["verified"] and seen == ["request", "container", "result"]


@pytest.mark.anyio
async def test_mismatched_response_never_survives_even_after_correct_cleanup(tmp_path):
    docker = Docker(invalid=True)
    with pytest.raises(ValueError):
        await SourceAuditSession(docker, PIN, tmp_path).audit(
            request(), validate_context=lambda: None
        )
    assert docker.removed


@pytest.mark.anyio
async def test_context_revoked_after_prepare_never_creates_or_transfers_source(tmp_path):
    docker = Docker()
    calls = 0

    def validate():
        nonlocal calls
        calls += 1
        if calls > 1:
            raise PermissionError("Synthetic scope revoked")

    with pytest.raises(PermissionError):
        await SourceAuditSession(docker, PIN, tmp_path).audit(request(), validate_context=validate)
    assert not any(call[0] in {"create", "start"} for call in docker.calls)


@pytest.mark.anyio
async def test_cancellation_waits_for_the_owned_container_before_returning(tmp_path):
    docker = Docker()
    original = docker.command
    started = asyncio.Event()

    async def paused(args, **kwargs):
        if args[0] == "start":
            started.set()
            await asyncio.Event().wait()
        return await original(args, **kwargs)

    docker.command = paused
    session = SourceAuditSession(docker, PIN, tmp_path)
    task = asyncio.create_task(session.audit(request(), validate_context=lambda: None))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert docker.removed and not session._uncertain


@pytest.mark.anyio
async def test_failed_cleanup_is_reported_even_when_the_request_was_cancelled(tmp_path):
    docker = Docker()
    original = docker.command
    started = asyncio.Event()

    async def paused(args, **kwargs):
        if args[0] == "start":
            started.set()
            await asyncio.Event().wait()
        return await original(args, **kwargs)

    async def failed_cleanup(*_args):
        return False

    docker.command = paused
    session = SourceAuditSession(docker, PIN, tmp_path)
    session._cleanup = failed_cleanup
    value = request()
    task = asyncio.create_task(session.audit(value, validate_context=lambda: None))
    await asyncio.wait_for(started.wait(), 1)
    task.cancel()
    with pytest.raises(ValueError) as error:
        await task
    assert error.value.code == "source_cleanup_required"
    assert session._uncertain
    record = json.loads((tmp_path / (value.run_id + ".json")).read_text())
    assert record["stage"] == "cleanup_pending"
