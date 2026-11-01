"""Owned asynchronous boundary for direct project scaffold/build API operations."""

from __future__ import annotations

import asyncio
import json
import math
import os
from pathlib import Path
import re
import signal
import sys

from adix.processes import stop_owned_process

MAX_REQUEST_BYTES = 65_536
MAX_RESULT_BYTES = 262_144


class BuilderOperationError(RuntimeError):
    """Builder unavailable, interrupted or unable to produce valid evidence."""


def validate_request(root: Path, request: dict) -> Path:
    if not isinstance(request, dict) or set(request) != {"operation", "target", "project_id", "title", "prompt", "game_type"}:
        raise ValueError("Invalid builder operation request.")
    operation, target, project_id = request["operation"], request["target"], request["project_id"]
    if operation not in {"scaffold", "build"} or target not in {"web", "game", "android", "ios", "fullstack"}:
        raise ValueError("Unsupported builder operation or target.")
    if operation == "build" and target not in {"android", "ios"}:
        raise ValueError("Native build is supported only for Android/iOS targets.")
    if not isinstance(project_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", project_id):
        raise ValueError("Invalid bounded project identifier.")
    for key, limit in (("title", 500), ("prompt", 12000)):
        if not isinstance(request[key], str) or len(request[key]) > limit or "\x00" in request[key]:
            raise ValueError(f"Builder {key} must be bounded text.")
    if request["game_type"] not in {None, "snake", "space_shooter", "breakout"}:
        raise ValueError("Unsupported game type.")
    root = root.resolve()
    project = (root / project_id).resolve()
    if project.parent != root:
        raise ValueError("Resolved project escapes its workspace root.")
    return project


async def _read_bounded(stream, limit: int) -> bytes:
    output = bytearray()
    while True:
        chunk = await stream.read(min(4096, limit + 1 - len(output)))
        if not chunk:
            return bytes(output)
        output.extend(chunk)
        if len(output) > limit:
            raise BuilderOperationError("Builder worker exceeded its output limit.")


async def _write_request(process, payload: bytes):
    try:
        process.stdin.write(payload)
        await process.stdin.drain()
    finally:
        process.stdin.close()


def _kill_group(process):
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


async def _wait_worker(process):
    # Waiting for pipe EOF first can deadlock if a detached helper inherited it.
    while process.returncode is None:
        await asyncio.sleep(0.01)
    _kill_group(process)
    return await process.wait()


async def _cleanup_worker(process, spawning, streams):
    for stream in streams:
        if not stream.done():
            stream.cancel()
    if streams:
        await asyncio.gather(*streams, return_exceptions=True)
    if process is None and spawning is not None:
        try:
            process = await spawning
        except (Exception, asyncio.CancelledError):
            return
    if process is not None:
        _kill_group(process)
        if process.returncode is None:
            await stop_owned_process(process)


async def _finish_cleanup(process, spawning, streams):
    cleanup = asyncio.create_task(_cleanup_worker(process, spawning, streams))
    cancelled = False
    while not cleanup.done():
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            cancelled = True
    cleanup.result()
    if cancelled:
        raise asyncio.CancelledError


class BuilderOperations:
    """One direct operation at a time, retained until its worker family is reaped."""

    def __init__(self, workspace, *, timeout_s: float | None = None):
        if timeout_s is not None and (
            type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or not 0 < timeout_s <= 180
        ):
            raise ValueError("Builder timeout must be positive and at most 180 seconds.")
        self.root = Path(workspace.base_dir).resolve()
        self.timeout_s = timeout_s
        self._active: asyncio.Task | None = None

    async def scaffold(self, target: str, project_id: str, title: str, prompt: str, game_type: str | None = None) -> list[str]:
        return await self._run("scaffold", target, project_id, title, prompt, game_type)

    async def build(self, target: str, project_id: str) -> dict:
        return await self._run("build", target, project_id, "", "", None)

    async def _run(self, operation, target, project_id, title, prompt, game_type):
        request = dict(operation=operation, target=target, project_id=project_id, title=title, prompt=prompt, game_type=game_type)
        project = validate_request(self.root, request)
        payload = json.dumps(request, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(payload) > MAX_REQUEST_BYTES:
            raise ValueError("Builder request exceeds its size limit.")
        if self._active is not None and not self._active.done():
            raise BuilderOperationError("A direct builder operation is already running.")
        active = self._active = asyncio.current_task()
        spawning, process, streams = None, None, []
        deadline = self.timeout_s or (15 if operation == "scaffold" else 135)
        try:
            spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                sys.executable, "-I", str(Path(__file__).with_name("operations_worker.py")), str(self.root),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env={
                    **os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                    "FLUTTER_SUPPRESS_ANALYTICS": "true", "FLUTTER_NO_VERSION_CHECK": "true",
                    "GRADLE_USER_HOME": str(project / ".adix-gradle"),
                    "GRADLE_OPTS": f"{os.environ.get('GRADLE_OPTS', '')} -Dorg.gradle.daemon=false".strip(),
                },
                **({"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}),
            ))
            async with asyncio.timeout(deadline):
                process = await asyncio.shield(spawning)
                streams = [
                    asyncio.create_task(_read_bounded(process.stdout, MAX_RESULT_BYTES)),
                    asyncio.create_task(_read_bounded(process.stderr, 16384)),
                    asyncio.create_task(_write_request(process, payload)),
                    asyncio.create_task(_wait_worker(process)),
                ]
                stdout, stderr, _, code = await asyncio.gather(*streams)
            if code != 0:
                message = stderr.decode("utf-8", errors="replace").strip()[:500]
                raise BuilderOperationError(f"Builder worker failed: {message or 'no result returned'}")
            try:
                result = json.loads(stdout)["result"]
            except (ValueError, TypeError, KeyError) as exc:
                raise BuilderOperationError("Builder worker returned invalid evidence.") from exc
            if operation == "scaffold":
                if not isinstance(result, list) or not 1 <= len(result) <= 64:
                    raise BuilderOperationError("Builder worker returned invalid scaffold evidence.")
                for name in result:
                    if not isinstance(name, str) or len(name) > 240:
                        raise BuilderOperationError("Builder worker returned invalid file evidence.")
                    file = (project / name).resolve()
                    if not file.is_relative_to(project) or not file.is_file():
                        raise BuilderOperationError("Builder worker did not produce the reported project files.")
            elif (
                not isinstance(result, dict) or result.get("target") != target or result.get("project_id") != project_id
                or not isinstance(result.get("status"), str) or not isinstance(result.get("runtime_verification"), str)
            ):
                raise BuilderOperationError("Builder worker returned invalid build evidence.")
            return result
        except TimeoutError as exc:
            raise BuilderOperationError(f"Builder {operation} exceeded its {deadline:g}-second limit.") from exc
        except (OSError, BrokenPipeError, ConnectionResetError) as exc:
            raise BuilderOperationError("Builder worker could not run; check local source/runtime setup.") from exc
        finally:
            try:
                await _finish_cleanup(process, spawning, streams)
            finally:
                if self._active is active:
                    self._active = None

    async def cancel(self) -> bool:
        active = self._active
        if active is None or active.done():
            return False
        if active is asyncio.current_task():
            raise RuntimeError("Builder operation cannot cancel its own caller.")
        if not active.cancelling():
            active.cancel()
        try:
            await asyncio.shield(active)
        except asyncio.CancelledError:
            if not active.done():
                raise
        return True

    async def close(self):
        await self.cancel()
