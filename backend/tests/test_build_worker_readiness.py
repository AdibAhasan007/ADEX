"""Metadata is not live isolation acceptance and never authorizes client execution."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from adix.build_worker.readiness import WorkerReadiness, WorkerReadinessError


PIN = "sha256:" + "a" * 64


@pytest.fixture
def runtime(tmp_path):
    path = tmp_path / "docker.exe"
    path.write_bytes(b"public fixture, never executed")
    return path


def info():
    return json.dumps({"OSType": "linux", "OperatingSystem": "Docker Desktop"}).encode()


@pytest.mark.anyio
async def test_passive_status_and_missing_runtime_start_no_process(tmp_path, monkeypatch):
    spawn = AsyncMock(side_effect=AssertionError("Passive status cannot spawn"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    worker = WorkerReadiness(runtime_path=tmp_path / "missing.exe")
    assert worker.status()["state"] == "runtime_missing"
    assert not worker.status()["execution_allowed"]
    assert (await worker.check())["inspection"] == "not_run"
    await worker.close()
    spawn.assert_not_awaited()


@pytest.mark.anyio
async def test_matching_metadata_cannot_grant_isolation_or_execute(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime, image_id=PIN)
    command = AsyncMock(side_effect=[info(), json.dumps({"Id": PIN, "Os": "linux"}).encode()])
    monkeypatch.setattr(worker, "_command", command)
    assert worker.status()["state"] == "inspection_required"
    result = await worker.check()
    assert result["state"] == "isolation_unaccepted" and result["inspection"] == "passed"
    assert result["execution_allowed"] is False and result["acceptance"] == "not_run"
    assert result["required_checks"] == ["filesystem", "host_secrets", "network", "resources", "timeout", "cleanup"]
    assert command.await_count == 2
    assert "PRIVATE" not in json.dumps(result) and str(runtime) not in json.dumps(result)
    assert not any(hasattr(worker, name) for name in ("execute", "run", "accept"))


@pytest.mark.parametrize("metadata,state", [
    ({"OSType": "windows", "OperatingSystem": "Docker Desktop"}, "runtime_invalid"),
    ({"OSType": "linux", "OperatingSystem": "Remote Linux"}, "runtime_invalid"),
    ([], "runtime_invalid"),
    ({"OSType": "linux"}, "runtime_invalid"),
])
@pytest.mark.anyio
async def test_unproven_runtime_types_fail_closed(runtime, monkeypatch, metadata, state):
    worker = WorkerReadiness(runtime_path=runtime, image_id=PIN)
    monkeypatch.setattr(worker, "_command", AsyncMock(return_value=json.dumps(metadata).encode()))
    result = await worker.check()
    assert result["state"] == state and result["inspection"] == "failed"
    assert result["execution_allowed"] is False


@pytest.mark.anyio
async def test_no_implicit_image_choice_or_pull(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime)
    command = AsyncMock(return_value=info())
    monkeypatch.setattr(worker, "_command", command)
    result = await worker.check()
    assert result["state"] == "image_not_configured" and not result["image_pinned"]
    assert command.await_count == 1


@pytest.mark.parametrize("image", [{"Id": "sha256:" + "b" * 64, "Os": "linux"}, {"Id": PIN, "Os": "windows"}, []])
@pytest.mark.anyio
async def test_image_identity_must_match_exact_linux_pin(runtime, monkeypatch, image):
    worker = WorkerReadiness(runtime_path=runtime, image_id=PIN)
    monkeypatch.setattr(worker, "_command", AsyncMock(side_effect=[info(), json.dumps(image).encode()]))
    result = await worker.check()
    assert result["state"] == "image_invalid" and not result["execution_allowed"]


@pytest.mark.anyio
async def test_safe_failure_never_echoes_process_output(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime)
    monkeypatch.setattr(worker, "_command", AsyncMock(side_effect=OSError("PRIVATE secret configuration")))
    result = await worker.check()
    assert result["state"] == "runtime_unavailable" and "PRIVATE" not in json.dumps(result)


@pytest.mark.anyio
async def test_stop_invalidates_inflight_metadata_and_prevents_overlap(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime, image_id=PIN)
    entered = asyncio.Event()
    async def paused(*_args):
        entered.set()
        await asyncio.Event().wait()
    monkeypatch.setattr(worker, "_command", paused)
    request = asyncio.create_task(worker.check())
    await entered.wait()
    with pytest.raises(WorkerReadinessError) as error:
        await worker.check()
    assert error.value.code == "worker_busy"
    assert await worker.cancel()
    with pytest.raises(WorkerReadinessError):
        await request
    assert worker.status()["state"] == "check_failed"
    assert worker.status()["execution_allowed"] is False


class Process:
    def __init__(self, out=b"", err=b"", *, hangs=False):
        self.stdout, self.stderr = asyncio.StreamReader(), asyncio.StreamReader()
        self.stdout.feed_data(out)
        self.stderr.feed_data(err)
        self.returncode = None if hangs else 0
        self.done = asyncio.Event()
        if not hangs:
            self.stdout.feed_eof()
            self.stderr.feed_eof()
            self.done.set()
        self.killed = False

    async def wait(self):
        await self.done.wait()
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9
        self.stdout.feed_eof()
        self.stderr.feed_eof()
        self.done.set()


@pytest.mark.anyio
async def test_cli_is_local_metadata_only_with_empty_config_and_minimal_environment(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime, image_id=PIN)
    calls = []
    monkeypatch.setenv("PRIVATE_API_KEY", "PRIVATE")
    monkeypatch.setenv("DOCKER_HOST", "tcp://untrusted.invalid:2375")
    monkeypatch.setenv("DOCKER_CONTEXT", "private-remote")
    async def spawn(*args, **kwargs):
        calls.append((args, kwargs))
        config = Path(args[args.index("--config") + 1])
        assert config.is_dir() and not list(config.iterdir())
        assert "PRIVATE_API_KEY" not in kwargs["env"] and "DOCKER_HOST" not in kwargs["env"]
        assert "DOCKER_CONTEXT" not in kwargs["env"] and "HOME" not in kwargs["env"]
        assert kwargs.get("shell") is not True and kwargs["stdin"] == asyncio.subprocess.DEVNULL
        return Process(info() if "info" in args else json.dumps({"Id": PIN, "Os": "linux"}).encode())
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    result = await worker.check()
    assert result["state"] == "isolation_unaccepted"
    assert len(calls) == 2
    assert all("npipe:////./pipe/dockerDesktopLinuxEngine" in args for args, _ in calls)
    assert all(not ({"run", "create", "start", "pull", "build", "exec"} & set(args)) for args, _ in calls)
    assert all(not Path(args[args.index("--config") + 1]).exists() for args, _ in calls)


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
@pytest.mark.anyio
async def test_output_overflow_stops_owned_cli_without_publishing_raw_data(runtime, monkeypatch, stream):
    process = Process(**({"out": b"PRIVATE" * 12000} if stream == "stdout" else {"err": b"PRIVATE" * 12000}), hangs=True)
    worker = WorkerReadiness(runtime_path=runtime)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=process))
    result = await worker.check()
    assert process.killed and not result["execution_allowed"]
    assert result["state"] == "check_failed" and "PRIVATE" not in json.dumps(result)


@pytest.mark.anyio
async def test_deadline_stops_owned_cli(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime)
    monkeypatch.setattr(worker, "_deadline_seconds", .02)
    process = Process(hangs=True)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=process))
    result = await worker.check()
    assert process.killed and result["state"] == "check_failed"


@pytest.mark.anyio
async def test_swallowed_deadline_cannot_publish_passed_metadata(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime)
    monkeypatch.setattr(worker, "_deadline_seconds", .02)
    async def swallowing(_args):
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            return info()
    monkeypatch.setattr(worker, "_command", swallowing)
    result = await worker.check()
    assert result["state"] == "check_failed" and result["inspection"] == "failed"


@pytest.mark.anyio
async def test_cancelled_request_recovers_after_delayed_cleanup_without_a_second_stop(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime)
    entered, release = asyncio.Event(), asyncio.Event()
    async def delayed(_args):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            await release.wait()
            raise
    monkeypatch.setattr(worker, "_command", delayed)
    request = asyncio.create_task(worker.check())
    await entered.wait()
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request
    owned = worker._operation
    assert owned is not None and not owned.done()
    with pytest.raises(WorkerReadinessError):
        await worker.check()
    release.set()
    await asyncio.gather(owned, return_exceptions=True)
    monkeypatch.setattr(worker, "_command", AsyncMock(return_value=info()))
    result = await worker.check()
    assert result["state"] == "image_not_configured"


@pytest.mark.anyio
async def test_delayed_spawn_retains_ownership_and_cleans_up_before_retry(runtime, monkeypatch):
    worker = WorkerReadiness(runtime_path=runtime)
    monkeypatch.setattr(worker, "_deadline_seconds", .02)
    release = asyncio.Event()
    process = Process(hangs=True)
    async def delayed(*_args, **_kwargs):
        await release.wait()
        return process
    monkeypatch.setattr(asyncio, "create_subprocess_exec", delayed)
    result = await worker.check()
    assert result["state"] == "check_failed" and not process.killed
    with pytest.raises(WorkerReadinessError):
        await worker.check()
    release.set()
    await asyncio.gather(*worker._cleanup_tasks)
    assert process.killed and not worker._cleanup_tasks
    monkeypatch.setattr(worker, "_command", AsyncMock(return_value=info()))
    result = await worker.check()
    assert result["state"] == "image_not_configured"
