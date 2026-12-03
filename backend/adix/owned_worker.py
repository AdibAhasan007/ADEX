"""Bounded byte-protocol worker with retained process-family cleanup ownership."""

import asyncio
import os
import signal

from .processes import stop_owned_process


class OwnedWorkerError(RuntimeError):
    pass


async def _read(stream, limit):
    output = bytearray()
    while True:
        chunk = await stream.read(min(65536, limit + 1 - len(output)))
        if not chunk:
            return bytes(output)
        output.extend(chunk)
        if len(output) > limit:
            raise OwnedWorkerError("Worker exceeded its output limit.")


async def _write(process, payload):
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


async def _exit(process):
    # Pipe EOF can be held by a child. Observe parent exit before draining EOF.
    while process.returncode is None:
        await asyncio.sleep(0.01)
    _kill_group(process)
    return await process.wait()


async def run_owned_worker(argv, payload: bytes, *, timeout_s: float, output_limit: int, environment: dict) -> bytes:
    process, streams = None, []
    spawning = asyncio.create_task(asyncio.create_subprocess_exec(
        *argv, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE, env=environment,
        **({"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}),
    ))

    async def cleanup():
        nonlocal process
        for stream in streams:
            if not stream.done():
                stream.cancel()
        if streams:
            await asyncio.gather(*streams, return_exceptions=True)
        if process is None:
            try:
                process = await spawning
            except (Exception, asyncio.CancelledError):
                return
        _kill_group(process)
        if process.returncode is None:
            await stop_owned_process(process)

    try:
        async with asyncio.timeout(timeout_s):
            process = await asyncio.shield(spawning)
            streams = [
                asyncio.create_task(_read(process.stdout, output_limit)),
                asyncio.create_task(_read(process.stderr, 8192)),
                asyncio.create_task(_write(process, payload)),
                asyncio.create_task(_exit(process)),
            ]
            stdout, stderr, _, code = await asyncio.gather(*streams)
        if code:
            raise OwnedWorkerError("Worker failed: " + stderr.decode("utf-8", errors="replace").strip()[:500])
        return stdout
    except TimeoutError as exc:
        raise OwnedWorkerError("Worker exceeded its deadline.") from exc
    except (OSError, BrokenPipeError, ConnectionResetError) as exc:
        raise OwnedWorkerError("Worker could not start or read its input.") from exc
    finally:
        pending = asyncio.create_task(cleanup())
        cancelled = False
        while not pending.done():
            try:
                await asyncio.shield(pending)
            except asyncio.CancelledError:
                cancelled = True
        pending.result()
        if cancelled:
            raise asyncio.CancelledError
