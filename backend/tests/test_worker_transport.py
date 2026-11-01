"""Owned CLI transport fixtures never start Docker or a native subprocess."""

import asyncio
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from adix.build_worker.transport import CommandResult, DockerTransport, WorkerTransportError


@pytest.fixture
def runtime(tmp_path):
    path = tmp_path / "docker.exe"
    path.write_bytes(b"synthetic executable fixture, never executed")
    return path


class Input:
    def __init__(self):
        self.data = b""
        self.closed = False

    def write(self, value):
        self.data += value

    async def drain(self):
        return None

    def close(self):
        self.closed = True

    async def wait_closed(self):
        return None


@pytest.mark.anyio
async def test_source_input_requires_explicit_larger_bounded_channel(runtime, monkeypatch):
    process = Process()
    spawn = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    small = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError):
        await small.command(("start", "public-fixture"), input_data=b"x" * 4097)
    spawn.assert_not_awaited()
    large = DockerTransport(runtime_path=runtime, input_limit=262144)
    await large.command(("start", "public-fixture"), input_data=b"x" * 8192)
    assert process.stdin.data == b"x" * 8192
    with pytest.raises(WorkerTransportError):
        await large.command(("start", "public-fixture"), input_data=b"x" * 262145)
    await small.close()
    await large.close()


@pytest.mark.parametrize("value", [True, 0, -1, 4097, 262145, "262144", None])
def test_source_channel_cannot_remove_or_improvise_input_bounds(value):
    with pytest.raises(WorkerTransportError):
        DockerTransport(input_limit=value)


class Process:
    def __init__(self, stdout=b"public output", stderr=b"", *, code=0, hangs=False):
        self.stdout, self.stderr = asyncio.StreamReader(), asyncio.StreamReader()
        self.stdout.feed_data(stdout)
        self.stderr.feed_data(stderr)
        self.stdin = Input()
        self.returncode = None if hangs else code
        self.done = asyncio.Event()
        self.killed = False
        if not hangs:
            self.stdout.feed_eof()
            self.stderr.feed_eof()
            self.done.set()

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
async def test_nonzero_exit_is_bounded_result_not_an_exception(runtime, monkeypatch):
    process = Process(stdout=b"public diagnostic", stderr=b"public failure", code=7)
    spawn = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    result = await transport.command(("inspect", "public-fixture"))
    assert result == CommandResult(7, b"public diagnostic", b"public failure")
    with pytest.raises(FrozenInstanceError):
        result.returncode = 0
    await transport.close()


@pytest.mark.anyio
async def test_fixed_local_pipe_empty_config_hidden_child_and_minimal_environment(runtime, monkeypatch):
    monkeypatch.setenv("DOCKER_HOST", "tcp://untrusted.invalid:2375")
    monkeypatch.setenv("DOCKER_CONTEXT", "private-context")
    monkeypatch.setenv("PRIVATE_API_KEY", "PRIVATE")
    calls = []
    async def spawn(*args, **options):
        calls.append((args, options))
        folder = Path(args[args.index("--config") + 1])
        assert folder.is_dir() and not list(folder.iterdir())
        assert options["cwd"] == str(folder)
        assert set(options["env"]) <= {"SYSTEMROOT", "WINDIR"}
        assert options["shell"] is False
        assert options["stdin"] == asyncio.subprocess.DEVNULL
        return Process()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    await transport.command(("info", "--format", "{{json .OSType}}"))
    args, options = calls[0]
    assert args[0] == str(runtime)
    assert args[args.index("--host") + 1] == "npipe:////./pipe/dockerDesktopLinuxEngine"
    assert not Path(args[args.index("--config") + 1]).exists()
    assert "PRIVATE" not in str(options)
    await transport.close()


@pytest.mark.anyio
async def test_profile_arguments_use_owned_configuration_until_cli_cleanup(runtime, monkeypatch):
    seen = []

    class ProfileTransport(DockerTransport):
        def _cli_arguments(self, arguments, config):
            path = Path(config) / "public-profile.json"
            path.write_text("{}")
            seen.append(path)
            return (*arguments, "--format", "{{json .OSType}}")

    async def spawn(*args, **_options):
        assert seen and seen[0].is_file()
        assert args[-2:] == ("--format", "{{json .OSType}}")
        return Process()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = ProfileTransport(runtime_path=runtime)
    await transport.command(("info",))
    assert not seen[0].exists()
    await transport.close()


@pytest.mark.anyio
async def test_stdin_is_explicit_bounded_and_closed_to_deliver_protocol_eof(runtime, monkeypatch):
    process = Process()
    spawn = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    await transport.command(("start", "--attach", "--interactive", "public-fixture"), input_data=b'{"public":true}')
    assert spawn.call_args.kwargs["stdin"] == asyncio.subprocess.PIPE
    assert process.stdin.data == b'{"public":true}' and process.stdin.closed
    await transport.close()


@pytest.mark.parametrize("arguments", [
    (), ("run", "image"), ("exec", "container", "command"), ("pull", "image"),
    ("build", "."), ("prune",), ("context", "ls"), ("login",),
    ("image", "pull", "image"), ("image", "rm", "image"), ("container", "prune"),
    ("container", "run", "image"), ("info", "--host=tcp://untrusted.invalid"),
    ("info", "-H", "tcp://untrusted.invalid"), ("inspect", "--config", "PRIVATE"),
    ("info", "--context=private"), ("info", "bad\x00data"), ["info"],
])
@pytest.mark.anyio
async def test_unsupported_commands_and_runtime_overrides_never_spawn(runtime, monkeypatch, arguments):
    spawn = AsyncMock(side_effect=AssertionError("Invalid transport input cannot spawn"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(arguments)
    assert error.value.code == "worker_cli_invalid" and "PRIVATE" not in str(error.value)
    spawn.assert_not_awaited()
    await transport.close()


@pytest.mark.parametrize("timeout", [0, -1, 31, True, float("inf"), float("nan"), "8"])
@pytest.mark.anyio
async def test_invalid_timeout_never_spawns(runtime, monkeypatch, timeout):
    spawn = AsyncMock()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("info",), timeout=timeout)
    assert error.value.code == "worker_cli_invalid"
    spawn.assert_not_awaited()
    await transport.close()


@pytest.mark.parametrize("data", [b"x" * 4097, "PRIVATE", bytearray(b"public")])
@pytest.mark.anyio
async def test_invalid_stdin_never_spawns(runtime, monkeypatch, data):
    spawn = AsyncMock()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("start", "public-fixture"), input_data=data)
    assert error.value.code == "worker_cli_invalid" and "PRIVATE" not in str(error.value)
    spawn.assert_not_awaited()
    await transport.close()


@pytest.mark.anyio
async def test_missing_runtime_and_spawn_failures_use_safe_codes(tmp_path, runtime, monkeypatch):
    spawn = AsyncMock(side_effect=OSError("PRIVATE host path"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    missing = DockerTransport(runtime_path=tmp_path / "missing.exe")
    with pytest.raises(WorkerTransportError) as error:
        await missing.command(("info",))
    assert error.value.code == "worker_cli_unavailable"
    spawn.assert_not_awaited()
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("info",))
    assert error.value.code == "worker_cli_unavailable" and "PRIVATE" not in str(error.value)
    await transport.close()
    await missing.close()


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
@pytest.mark.anyio
async def test_output_overflow_reaps_cli_and_never_exposes_output(runtime, monkeypatch, stream):
    process = Process(**{stream: b"PRIVATE" * 12000}, hangs=True)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=process))
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("start", "public-fixture"))
    assert error.value.code == "worker_cli_output_limit" and "PRIVATE" not in str(error.value)
    assert process.killed
    await transport.close()


@pytest.mark.anyio
async def test_deadline_kills_cli_then_allows_exact_container_cleanup_command(runtime, monkeypatch):
    process = Process(hangs=True)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=process))
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("start", "public-fixture"), timeout=.02)
    assert error.value.code == "worker_cli_timeout" and process.killed
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=Process()))
    result = await transport.command(("rm", "--force", "public-fixture"))
    assert result.returncode == 0
    await transport.close()


@pytest.mark.anyio
async def test_swallowed_deadline_cannot_return_a_late_result(runtime, monkeypatch):
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=Process(hangs=True)))
    transport = DockerTransport(runtime_path=runtime)
    async def swallowing(*_args):
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            return CommandResult(0, b"late public result", b"")
    monkeypatch.setattr(transport, "_exchange", swallowing)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("info",), timeout=.02)
    assert error.value.code == "worker_cli_timeout"
    await transport.close()


@pytest.mark.anyio
async def test_cancelled_waiter_retains_delayed_spawn_ownership_and_recovers(runtime, monkeypatch):
    entered, release = asyncio.Event(), asyncio.Event()
    process = Process(hangs=True)
    async def delayed(*_args, **_options):
        entered.set()
        await release.wait()
        return process
    monkeypatch.setattr(asyncio, "create_subprocess_exec", delayed)
    transport = DockerTransport(runtime_path=runtime)
    monkeypatch.setattr(transport, "_cleanup_wait_seconds", .02)
    request = asyncio.create_task(transport.command(("create", "public-fixture")))
    await entered.wait()
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("info",))
    assert error.value.code == "worker_cli_busy"
    request.cancel()
    await asyncio.sleep(0)
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request
    with pytest.raises(WorkerTransportError):
        await transport.command(("info",))
    release.set()
    # The cleanup task owns the delayed spawn after the waiter leaves.
    for _ in range(30):
        if process.killed and transport._operation is None and not transport._cleanup_tasks:
            break
        await asyncio.sleep(.01)
    assert process.killed
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=Process()))
    assert (await transport.command(("inspect", "public-fixture"))).returncode == 0
    await transport.close()


@pytest.mark.anyio
async def test_close_cancels_owned_cli_and_never_allows_new_work(runtime, monkeypatch):
    process = Process(hangs=True)
    spawn = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    request = asyncio.create_task(transport.command(("start", "public-fixture")))
    while not spawn.await_count:
        await asyncio.sleep(0)
    await transport.close()
    with pytest.raises(asyncio.CancelledError):
        await request
    assert process.killed
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("info",))
    assert error.value.code == "worker_cli_unavailable"


@pytest.mark.anyio
async def test_failed_native_kill_retains_process_and_config_until_close_retries(runtime, monkeypatch):
    process = Process(hangs=True)
    original_kill = process.kill
    failures = [True]
    def flaky_kill():
        if failures:
            failures.pop()
            raise OSError("PRIVATE kill failure")
        original_kill()
    process.kill = flaky_kill
    spawn = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    transport = DockerTransport(runtime_path=runtime)
    with pytest.raises(WorkerTransportError) as error:
        await transport.command(("start", "public-fixture"), timeout=.02)
    assert error.value.code == "worker_cli_cleanup_pending" and "PRIVATE" not in str(error.value)
    assert transport._retained and not process.killed
    folder = Path(spawn.call_args.args[spawn.call_args.args.index("--config") + 1])
    assert folder.is_dir()
    with pytest.raises(WorkerTransportError):
        await transport.command(("info",))
    await transport.close()
    assert process.killed and not folder.exists() and not transport._retained
