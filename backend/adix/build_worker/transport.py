"""Bounded local Docker CLI ownership, separate from daemon-container ownership.

Killing this CLI never establishes that a container stopped. The qualification
controller must inspect/remove only its own labelled container and verify absence.
"""

import asyncio
from dataclasses import dataclass
import math
import os
from pathlib import Path
import subprocess
import tempfile

from .readiness import _default_runtime


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: bytes
    stderr: bytes


class WorkerTransportError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Owned worker CLI unavailable ({code}).")


def _validate(arguments, input_data, timeout, input_limit=4096):
    if (not isinstance(arguments, tuple) or not 1 <= len(arguments) <= 128
            or any(not isinstance(value, str) or not value or len(value) > 8192
                   or any(ord(char) < 32 or ord(char) == 127 for char in value)
                   for value in arguments)
            or sum(len(value) for value in arguments) > 32768):
        raise WorkerTransportError("worker_cli_invalid")
    first = arguments[0]
    if (first not in {"info", "image", "create", "inspect", "start", "rm", "container"}
            or first == "image" and (len(arguments) < 2 or arguments[1] != "inspect")
            or first == "container" and (len(arguments) < 2 or arguments[1] != "ls")
            or any(value in {"--host", "--config", "--context", "-H", "--tls", "--tlsverify"}
                   or value.startswith(("--host=", "--config=", "--context=", "-H", "--tlscert", "--tlskey", "--tlscacert"))
                   for value in arguments)):
        raise WorkerTransportError("worker_cli_invalid")
    if (type(timeout) not in {int, float} or not math.isfinite(timeout) or not 0 < timeout <= 30
            or input_data is not None and (not isinstance(input_data, bytes) or len(input_data) > input_limit)):
        raise WorkerTransportError("worker_cli_invalid")


class DockerTransport:
    """Only fixed local lifecycle command families, with no host config inheritance."""

    _host = "npipe:////./pipe/dockerDesktopLinuxEngine"
    _output_limit = 65_536
    _cleanup_wait_seconds = 3

    def __init__(self, runtime_path: Path | None = None, *, input_limit=4096):
        if type(input_limit) is not int or input_limit not in {4096, 262144}:
            raise WorkerTransportError("worker_cli_invalid")
        self._input_limit = input_limit
        self._runtime = Path(runtime_path) if runtime_path is not None else _default_runtime()
        self._operation = None
        self._cleanup_tasks = set()
        self._retained = {}
        self._cleanup_failed = False
        self._closed = False

    async def command(self, arguments: tuple[str, ...], *, input_data: bytes | None = None,
                      timeout: float = 8) -> CommandResult:
        _validate(arguments, input_data, timeout, self._input_limit)
        if self._closed:
            raise WorkerTransportError("worker_cli_unavailable")
        if self._cleanup_failed or self._cleanup_tasks or self._retained:
            raise WorkerTransportError("worker_cli_cleanup_pending")
        if self._operation is not None:
            raise WorkerTransportError("worker_cli_busy")
        try:
            available = self._runtime is not None and self._runtime.is_file()
        except OSError:
            available = False
        if not available:
            raise WorkerTransportError("worker_cli_unavailable")
        operation = asyncio.create_task(self._perform(arguments, input_data, timeout))
        self._operation = operation
        try:
            return await asyncio.shield(operation)
        except asyncio.CancelledError:
            if not operation.done() and not operation.cancelling():
                operation.cancel()
            await asyncio.wait({operation}, timeout=self._cleanup_wait_seconds)
            raise
        except WorkerTransportError:
            raise
        except Exception:
            raise WorkerTransportError("worker_cli_unavailable") from None
        finally:
            if operation.done():
                self._operation_done(operation)
            else:
                operation.add_done_callback(self._operation_done)

    def _operation_done(self, operation):
        if self._operation is operation:
            self._operation = None
        if not operation.cancelled():
            operation.exception()

    def _cleanup_done(self, task):
        self._cleanup_tasks.discard(task)
        if task.cancelled() or task.exception() is not None:
            self._cleanup_failed = True

    async def _read(self, stream):
        output = bytearray()
        while chunk := await stream.read(4096):
            output.extend(chunk)
            if len(output) > self._output_limit:
                raise WorkerTransportError("worker_cli_output_limit")
        return bytes(output)

    async def _write(self, stream, data):
        try:
            stream.write(data)
            await stream.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            stream.close()
            try:
                await stream.wait_closed()
            except (BrokenPipeError, ConnectionResetError):
                pass

    async def _exchange(self, process, input_data, tasks):
        tasks.extend([asyncio.create_task(self._read(process.stdout)),
                      asyncio.create_task(self._read(process.stderr))])
        if input_data is not None:
            tasks.append(asyncio.create_task(self._write(process.stdin, input_data)))
        waiting = asyncio.create_task(process.wait())
        tasks.append(waiting)
        results = await asyncio.gather(*tasks)
        return CommandResult(results[-1], results[0], results[1])

    def _cli_arguments(self, arguments, _config):
        return arguments

    async def _perform(self, arguments, input_data, timeout):
        config = tempfile.TemporaryDirectory(prefix="adex-owned-cli-")
        try:
            cli_arguments = self._cli_arguments(arguments, config.name)
            _validate(cli_arguments, input_data, timeout, self._input_limit)
        except BaseException:
            config.cleanup()
            raise
        environment = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        options = {"cwd": config.name, "env": environment, "shell": False,
                   "stdin": asyncio.subprocess.DEVNULL if input_data is None else asyncio.subprocess.PIPE,
                   "stdout": asyncio.subprocess.PIPE, "stderr": asyncio.subprocess.PIPE}
        if os.name == "nt":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        spawning = asyncio.create_task(asyncio.create_subprocess_exec(
            str(self._runtime), "--host", self._host, "--config", config.name, *cli_arguments, **options))
        process = None
        tasks = []
        try:
            async with asyncio.timeout(timeout) as deadline:
                process = await asyncio.shield(spawning)
                result = await self._exchange(process, input_data, tasks)
                if deadline.expired():
                    raise WorkerTransportError("worker_cli_timeout")
                return result
        except TimeoutError:
            raise WorkerTransportError("worker_cli_timeout") from None
        except (OSError, TypeError, ValueError) as error:
            if isinstance(error, WorkerTransportError):
                raise
            raise WorkerTransportError("worker_cli_unavailable") from None
        finally:
            cleanup = asyncio.create_task(self._release(spawning, process, tasks, config))
            self._cleanup_tasks.add(cleanup)
            cleanup.add_done_callback(self._cleanup_done)
            await asyncio.wait({cleanup}, timeout=self._cleanup_wait_seconds)
            if not cleanup.done() or self._cleanup_failed:
                raise WorkerTransportError("worker_cli_cleanup_pending")

    async def _release(self, spawning, process, tasks, config):
        try:
            if process is None:
                try:
                    process = await asyncio.shield(spawning)
                except Exception:
                    # No returned process exists after a failed native spawn.
                    return
            self._retained[id(process)] = (process, tasks, config)
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            async def discard(stream):
                while await stream.read(4096):
                    pass
            await asyncio.wait_for(asyncio.gather(discard(process.stdout), discard(process.stderr), process.wait()), 2)
            if process.returncode is None:
                raise WorkerTransportError("worker_cli_cleanup_pending")
            self._retained.pop(id(process), None)
        finally:
            if process is None or id(process) not in self._retained:
                config.cleanup()

    async def close(self):
        self._closed = True
        operation = self._operation
        if operation is not None:
            if not operation.done() and not operation.cancelling():
                operation.cancel()
            await asyncio.wait({operation}, timeout=self._cleanup_wait_seconds)
            if operation.done():
                self._operation_done(operation)
            else:
                operation.add_done_callback(self._operation_done)
        if self._cleanup_tasks:
            await asyncio.wait(self._cleanup_tasks, timeout=self._cleanup_wait_seconds)
        retried = bool(self._retained) and not self._cleanup_tasks and self._operation is None
        if retried:
            for process, tasks, config in tuple(self._retained.values()):
                cleanup = asyncio.create_task(self._release(None, process, tasks, config))
                self._cleanup_tasks.add(cleanup)
                cleanup.add_done_callback(self._cleanup_done)
            await asyncio.wait(self._cleanup_tasks, timeout=self._cleanup_wait_seconds)
            if not self._cleanup_tasks and not self._retained:
                self._cleanup_failed = False
        if self._operation is not None or self._cleanup_tasks or self._cleanup_failed or self._retained:
            raise WorkerTransportError("worker_cli_cleanup_pending")
