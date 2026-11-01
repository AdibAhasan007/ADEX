"""Owned mobile-build subprocess boundary used by the async task runner."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import signal
import sys

from adix.processes import stop_owned_process


async def run_mobile_worker(
    workspace_root: Path,
    project_id: str,
    target: str,
    phase: str,
    title: str = "",
    *,
    timeout_s: float | None = None,
):
    """Keep ownership until spawn, completion and bounded cancellation cleanup."""
    if target not in {"android", "ios"} or phase not in {"scaffold", "verify"}:
        raise ValueError("Unsupported mobile worker operation.")
    deadline = timeout_s if timeout_s is not None else (15.0 if phase == "scaffold" else 135.0)
    options = {"start_new_session": True} if os.name != "nt" else {}
    process = None
    spawning = asyncio.create_task(asyncio.create_subprocess_exec(
        sys.executable, "-I", str(Path(__file__).with_name("mobile_worker.py")),
        str(workspace_root), project_id, target, phase, title,
        env={
            **os.environ,
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
            "FLUTTER_SUPPRESS_ANALYTICS": "true", "FLUTTER_NO_VERSION_CHECK": "true",
            # A shared pre-existing Gradle daemon would be outside our owned
            # process family. Use this project's cache and disable daemon reuse.
            "GRADLE_USER_HOME": str(workspace_root / project_id / ".adix-gradle"),
            "GRADLE_OPTS": f"{os.environ.get('GRADLE_OPTS', '')} -Dorg.gradle.daemon=false".strip(),
        },
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        **options,
    ))
    try:
        process = await asyncio.shield(spawning)
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), deadline)
        except TimeoutError as exc:
            raise RuntimeError(f"Mobile {phase} exceeded its {deadline:g}-second limit.") from exc
        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace").strip()[:500]
            raise RuntimeError(f"Mobile {phase} worker failed: {message or 'no result returned'}")
        if len(stdout) > 262_144:
            raise RuntimeError("Mobile worker returned an oversized result.")
        try:
            result = json.loads(stdout)["result"]
        except (ValueError, KeyError, TypeError) as exc:
            raise RuntimeError("Mobile worker returned an invalid result.") from exc
        if phase == "scaffold":
            valid = isinstance(result, list) and all(isinstance(item, str) for item in result)
        else:
            valid = isinstance(result, list) and len(result) == 2 and type(result[0]) is bool and isinstance(result[1], str)
        if not valid:
            raise RuntimeError("Mobile worker returned an invalid result shape.")
        return result
    finally:
        # Shielding spawn prevents cancellation from abandoning a process which
        # becomes visible only after Stop. Cleanup is awaited before queue resume.
        if process is None:
            process = await spawning
        if os.name != "nt":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if process.returncode is None:
            await stop_owned_process(process)
