"""Passive prerequisites and explicit local metadata inspection, never a build runner."""

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile

from .policy import REQUIRED_CHECKS, WorkerPolicy


class WorkerReadinessError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Worker prerequisite check unavailable ({code}).")


class _InspectionFailure(Exception):
    pass


def _windows_local_app_data():
    """Read the current user's Windows folder mapping, without env expansion/create."""
    try:
        import ctypes
        from ctypes import wintypes

        get_folder = ctypes.WinDLL("shell32", use_last_error=True).SHGetFolderPathW
        get_folder.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR]
        get_folder.restype = ctypes.c_long
        buffer = ctypes.create_unicode_buffer(260)
        # CSIDL_LOCAL_APPDATA, current user, SHGFP_TYPE_CURRENT; no CREATE flag.
        if get_folder(None, 0x001C, None, 0, buffer) != 0:
            return None
        value = buffer.value
        folder = Path(value)
        if not value or not folder.is_absolute() or value.startswith(("\\\\", "//")):
            return None
        return folder
    except (AttributeError, OSError, ValueError):
        return None


def _default_runtime(*, platform=None):
    if (os.name if platform is None else platform) != "nt":
        return None
    # Only the two official install locations; never PATH or user-supplied env.
    fallback = Path("C:/Program Files/Docker/Docker/resources/bin/docker.exe")
    try:
        local = _windows_local_app_data()
        if local is not None:
            per_user = local / "Programs" / "DockerDesktop" / "resources" / "bin" / "docker.exe"
            if per_user.is_file():
                return per_user
    except (OSError, ValueError):
        pass
    return fallback


class WorkerReadiness:
    """No HTTP-configurable executable/image and no acceptance or execution methods."""

    _deadline_seconds = 8
    _output_limit = 65_536
    _host = "npipe:////./pipe/dockerDesktopLinuxEngine"

    def __init__(self, *, runtime_path=None, image_id=None):
        # Do not search PATH, inherit a remote Docker context or start a service.
        self._runtime = Path(runtime_path) if runtime_path is not None else _default_runtime()
        self._policy = WorkerPolicy(image_id) if image_id is not None else None
        self._state = "inspection_required"
        self._inspection = "not_run"
        self._checked_at = None
        self._operation = None
        self._epoch = 0
        self._cleanup_tasks = set()
        self._cleanup_failed = False
        self._closed = False

    def _detected(self):
        try:
            return self._runtime is not None and self._runtime.is_file()
        except OSError:
            return False

    def status(self):
        detected = self._detected()
        state = self._state if detected else "runtime_missing"
        if self._cleanup_failed or self._cleanup_tasks or self._closed:
            state = "check_failed"
        return {"schema_version": 1, "backend": "docker_desktop_linux", "state": state,
                "runtime_detected": detected, "image_pinned": self._policy is not None,
                "inspection": self._inspection, "execution_allowed": False,
                "acceptance": "not_run", "checked_at": self._checked_at,
                "reason_code": state, "required_checks": list(REQUIRED_CHECKS)}

    async def check(self):
        if self._closed or self._cleanup_failed:
            raise WorkerReadinessError("worker_unavailable")
        if self._operation is not None or self._cleanup_tasks:
            raise WorkerReadinessError("worker_busy")
        if not self._detected():
            return self.status()
        epoch = self._epoch
        operation = asyncio.create_task(self._inspect())
        self._operation = operation
        try:
            state, inspection = await asyncio.shield(operation)
            if epoch != self._epoch:
                raise WorkerReadinessError("worker_cancelled")
            self._state, self._inspection = state, inspection
            self._checked_at = datetime.now(timezone.utc).isoformat()
            return self.status()
        except asyncio.CancelledError:
            self._epoch += 1
            if not operation.done() and not operation.cancelling():
                operation.cancel()
            await asyncio.wait({operation}, timeout=3)
            self._state, self._inspection = "check_failed", "failed"
            if asyncio.current_task().cancelling():
                raise
            raise WorkerReadinessError("worker_cancelled") from None
        finally:
            if operation.done() and self._operation is operation:
                self._operation = None
            elif not operation.done():
                operation.add_done_callback(self._abandoned_operation_done)

    def _abandoned_operation_done(self, operation):
        # Only a request that has already left installs this callback. Never
        # release a newer operation or discard ownership while cleanup is pending.
        if self._operation is operation:
            self._operation = None
        if not operation.cancelled():
            operation.exception()

    async def _inspect(self):
        phase = "runtime_unavailable"
        try:
            async with asyncio.timeout(self._deadline_seconds) as deadline:
                raw = await self._command(("info", "--format", '{"OSType":{{json .OSType}},"OperatingSystem":{{json .OperatingSystem}}}'))
                if deadline.expired():
                    raise _InspectionFailure()
                data = json.loads(raw)
                if not isinstance(data, dict) or data.get("OSType") != "linux" or data.get("OperatingSystem") != "Docker Desktop":
                    return "runtime_invalid", "failed"
                if self._policy is None:
                    return "image_not_configured", "passed"
                phase = "image_missing"
                raw = await self._command(("image", "inspect", "--format", '{"Id":{{json .Id}},"Os":{{json .Os}}}', self._policy.image_id))
                if deadline.expired():
                    raise _InspectionFailure()
                data = json.loads(raw)
                if not isinstance(data, dict) or data.get("Id") != self._policy.image_id or data.get("Os") != "linux":
                    return "image_invalid", "failed"
                return "isolation_unaccepted", "passed"
        except (TimeoutError, _InspectionFailure):
            return "check_failed", "failed"
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            return ("runtime_invalid" if phase == "runtime_unavailable" else "image_invalid"), "failed"
        except (OSError, ValueError):
            return phase, "failed"

    async def _read(self, stream):
        output = bytearray()
        while chunk := await stream.read(4096):
            output.extend(chunk)
            if len(output) > self._output_limit:
                raise _InspectionFailure()
        return bytes(output)

    def _cleanup_done(self, task):
        self._cleanup_tasks.discard(task)
        if task.cancelled() or task.exception() is not None:
            self._cleanup_failed = True

    async def _release(self, spawning, process, readers, config):
        try:
            if process is None:
                process = await asyncio.shield(spawning)
            if process.returncode is None:
                process.kill()
            for task in readers:
                task.cancel()
            await asyncio.gather(*readers, return_exceptions=True)
            async def discard(stream):
                while await stream.read(4096):
                    pass
            await asyncio.wait_for(asyncio.gather(discard(process.stdout), discard(process.stderr), process.wait()), 2)
        except (OSError, ProcessLookupError):
            # A failed spawn owns no process; a failed kill must not allow overlap.
            if process is not None and process.returncode is None:
                raise _InspectionFailure() from None
        finally:
            config.cleanup()

    async def _command(self, arguments):
        config = tempfile.TemporaryDirectory(prefix="adex-worker-metadata-")
        # Metadata calls have no credentials, host user config, plugins or stdin.
        environment = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        options = {"cwd": config.name, "env": environment, "stdin": asyncio.subprocess.DEVNULL,
                   "stdout": asyncio.subprocess.PIPE, "stderr": asyncio.subprocess.PIPE}
        if os.name == "nt":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        spawning = asyncio.create_task(asyncio.create_subprocess_exec(
            str(self._runtime), "--host", self._host, "--config", config.name, *arguments, **options))
        process = None
        readers = []
        try:
            process = await asyncio.shield(spawning)
            readers = [asyncio.create_task(self._read(process.stdout)), asyncio.create_task(self._read(process.stderr))]
            stdout, _stderr, code = await asyncio.gather(*readers, process.wait())
            if code != 0:
                raise OSError("Metadata inspection failed.")
            return stdout
        finally:
            # Retain ownership even if spawn is delayed beyond a request/Stop.
            cleanup = asyncio.create_task(self._release(spawning, process, readers, config))
            self._cleanup_tasks.add(cleanup)
            cleanup.add_done_callback(self._cleanup_done)
            await asyncio.wait({cleanup}, timeout=3)
            if not cleanup.done() or self._cleanup_failed:
                raise _InspectionFailure()

    async def cancel(self):
        self._epoch += 1
        operation = self._operation
        if operation is None:
            if self._cleanup_tasks or self._cleanup_failed:
                raise WorkerReadinessError("worker_cleanup_pending")
            return False
        self._state, self._inspection = "check_failed", "failed"
        if not operation.done() and not operation.cancelling():
            operation.cancel()
        await asyncio.wait({operation}, timeout=3)
        if operation.done():
            # Consume the private task outcome without printing raw process errors.
            if not operation.cancelled():
                operation.exception()
            if self._operation is operation:
                self._operation = None
        if not operation.done() or self._cleanup_tasks or self._cleanup_failed:
            raise WorkerReadinessError("worker_cleanup_pending")
        return True

    async def close(self):
        self._closed = True
        await self.cancel()
