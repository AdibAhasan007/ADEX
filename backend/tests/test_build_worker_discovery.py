"""Official install discovery uses the Windows known folder, never shell search."""

import asyncio
import ctypes
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from adix.build_worker import readiness


ALL_USERS = Path("C:/Program Files/Docker/Docker/resources/bin/docker.exe")


def installed(root):
    executable = root / "Programs" / "DockerDesktop" / "resources" / "bin" / "docker.exe"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"public executable fixture, never executed")
    return executable


def test_default_constructor_detects_actual_official_per_user_install(tmp_path, monkeypatch):
    local = tmp_path / "known-local-app-data"
    executable = installed(local)
    monkeypatch.setattr(readiness, "_windows_local_app_data", lambda: local, raising=False)
    worker = readiness.WorkerReadiness()
    assert worker._runtime == executable
    assert worker.status()["runtime_detected"] is True
    assert worker.status()["state"] == "inspection_required"
    assert worker.status()["execution_allowed"] is False


def test_windows_resolver_prefers_present_per_user_install(tmp_path, monkeypatch):
    local = tmp_path / "known-local"
    executable = installed(local)
    monkeypatch.setattr(readiness, "_windows_local_app_data", lambda: local)
    assert readiness._default_runtime(platform="nt") == executable


def test_windows_resolver_retains_fixed_all_user_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(readiness, "_windows_local_app_data", lambda: tmp_path / "empty")
    assert readiness._default_runtime(platform="nt") == ALL_USERS


@pytest.mark.parametrize("failure", [None, OSError("lookup failed"), ValueError("invalid folder")])
def test_windows_lookup_failure_cannot_select_environment_executable(monkeypatch, failure):
    def lookup():
        if isinstance(failure, Exception):
            raise failure
        return failure
    monkeypatch.setattr(readiness, "_windows_local_app_data", lookup)
    monkeypatch.setenv("LOCALAPPDATA", "E:/untrusted-local")
    monkeypatch.setenv("USERPROFILE", "E:/untrusted-profile")
    monkeypatch.setenv("PATH", "E:/untrusted-path")
    assert readiness._default_runtime(platform="nt") == ALL_USERS


def test_hostile_environment_does_not_change_the_known_folder_result(tmp_path, monkeypatch):
    trusted = tmp_path / "trusted-local"
    correct = installed(trusted)
    hostile = tmp_path / "hostile-local"
    installed(hostile)
    monkeypatch.setenv("LOCALAPPDATA", str(hostile))
    monkeypatch.setenv("USERPROFILE", str(hostile))
    monkeypatch.setenv("PATH", str(hostile))
    monkeypatch.setenv("DOCKER_HOST", "tcp://untrusted.invalid:2375")
    monkeypatch.setenv("DOCKER_CONTEXT", "remote-private-context")
    monkeypatch.setattr(readiness, "_windows_local_app_data", lambda: trusted)
    assert readiness._default_runtime(platform="nt") == correct


def test_non_windows_discovery_does_not_call_windows_api(monkeypatch):
    def forbidden():
        raise AssertionError("No Windows API lookup on other platforms")
    monkeypatch.setattr(readiness, "_windows_local_app_data", forbidden)
    assert readiness._default_runtime(platform="posix") is None


def test_explicit_fixture_path_does_not_use_default_discovery(tmp_path, monkeypatch):
    def forbidden(**_kwargs):
        raise AssertionError("An injected path must not trigger discovery")
    monkeypatch.setattr(readiness, "_default_runtime", forbidden)
    injected = tmp_path / "fixture.exe"
    assert readiness.WorkerReadiness(runtime_path=injected)._runtime == injected


class FolderCall:
    def __init__(self, result, value):
        self.result, self.value = result, value
        self.calls = []

    def __call__(self, hwnd, csidl, token, flags, buffer):
        self.calls.append((hwnd, csidl, token, flags))
        buffer.value = self.value
        return self.result


def test_known_folder_api_uses_current_user_local_data_without_creating_files(tmp_path, monkeypatch):
    value = str(tmp_path / "api-reported-local")
    call = FolderCall(0, value)
    shell = type("Shell", (), {"SHGetFolderPathW": call})()
    loader = lambda name, **kwargs: shell  # noqa: E731
    monkeypatch.setattr(ctypes, "WinDLL", loader, raising=False)
    assert readiness._windows_local_app_data() == Path(value)
    assert call.calls == [(None, 0x001C, None, 0)]
    assert not Path(value).exists()


@pytest.mark.parametrize("result,value", [(1, ""), (-1, ""), (0, ""), (0, "relative-folder"), (0, r"\\remote\share\Local")])
def test_invalid_known_folder_result_is_safely_unavailable(monkeypatch, result, value):
    call = FolderCall(result, value)
    shell = type("Shell", (), {"SHGetFolderPathW": call})()
    monkeypatch.setattr(ctypes, "WinDLL", lambda *_args, **_kwargs: shell, raising=False)
    assert readiness._windows_local_app_data() is None


def test_failed_known_folder_dll_lookup_is_safely_unavailable(monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise OSError("public synthetic missing DLL")
    monkeypatch.setattr(ctypes, "WinDLL", unavailable, raising=False)
    assert readiness._windows_local_app_data() is None


@pytest.mark.anyio
async def test_passive_discovery_and_status_never_spawn_runtime(tmp_path, monkeypatch):
    executable = installed(tmp_path / "known-local")
    monkeypatch.setattr(readiness, "_default_runtime", lambda **_kwargs: executable)
    spawn = AsyncMock(side_effect=AssertionError("Discovery/status cannot launch Docker"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    worker = readiness.WorkerReadiness()
    assert worker.status()["runtime_detected"] is True
    assert worker.status()["inspection"] == "not_run"
    assert worker.status()["checked_at"] is None
    await worker.close()
    spawn.assert_not_awaited()
