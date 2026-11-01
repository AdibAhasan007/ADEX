"""A temporary Windows setup diagnostic; never a voice/enrollment authorization grant."""

import asyncio
import copy
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..processes import stop_owned_process
from . import native


MESSAGES = {
    "not_checked": "Windows identity has not been checked. Protected workstation actions remain locked.",
    "checking": "Complete or cancel the native Windows identity dialog. Cancel remains available.",
    "verified": "Current Windows account confirmed temporarily for protected workstation actions.",
    "expired": "The temporary identity check expired or the Windows session changed. Check again when needed.",
    "cancelled": "Windows identity check cancelled. Protected workstation actions remain locked.",
    "failed": "Windows identity could not be confirmed. Use the current account password; unsupported providers fail closed.",
    "unavailable": "Native Windows password checking is unavailable in this environment.",
}
RESULTS = {"verified", "cancelled", "failed", "unavailable"}


class OwnerIdentityChecks:
    def __init__(self, *, availability=None, session_check=None, clock=None, ttl_seconds: int = 1800):
        self.available = (availability or native.available)()
        self.session_check = session_check or native.session_ready
        self.clock = clock or time.monotonic
        self.ttl_seconds = ttl_seconds
        self.spawn = asyncio.create_subprocess_exec
        # A native prompt that is not visible must not leave Settings in a
        # permanent "checking" state.
        self.timeout_seconds = 45
        self.task = None
        self.process = None
        self.attempt = 0
        self.next_attempt = 0
        self.expires = None
        self._state("not_checked" if self.available else "unavailable")

    def _state(self, state, *, message=None):
        self.value = {"available": self.available, "state": state,
                      "message": message or MESSAGES[state]}
        self.expires = None

    def snapshot(self):
        if self.value["state"] == "verified":
            if self.clock() >= self.expires or not self.session_check():
                self._state("expired")
        return copy.deepcopy(self.value)

    def start(self):
        if self.task is not None and not self.task.done():
            raise ValueError("Windows identity check is already running.")
        if not self.available:
            raise ValueError(MESSAGES["unavailable"])
        if not self.session_check():
            self._state("unavailable", message="Use the unlocked local Windows console session to check identity.")
            raise ValueError(self.value["message"])
        if self.clock() < self.next_attempt:
            raise ValueError("Wait 30 seconds between Windows identity check attempts.")
        self.next_attempt = self.clock() + 30
        self.attempt += 1
        self._state("checking")
        self.task = asyncio.create_task(self.run(self.attempt))
        return self.snapshot()

    async def run(self, attempt):
        spawning = None
        process = None
        try:
            environment = {**os.environ,
                           "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
                           "PYTHONNOUSERSITE": "1", "PYTHONUTF8": "1"}
            environment.pop("PYTHONHOME", None)
            spawning = asyncio.create_task(self.spawn(
                str(Path(sys._base_executable).resolve()), "-S", "-m", "adix.owner.worker",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env=environment,
            ))
            process = self.process = await asyncio.shield(spawning)
            stdout, _ = await asyncio.wait_for(process.communicate(), self.timeout_seconds)
            if process.returncode != 0 or len(stdout) > 4096:
                raise ValueError("Invalid identity worker response.")
            result = json.loads(stdout)
            if not isinstance(result, dict) or set(result) != {"state"}:
                raise ValueError("Invalid identity worker response.")
            state = result["state"]
            if not isinstance(state, str) or state not in RESULTS:
                raise ValueError("Invalid identity worker response.")
            if attempt != self.attempt:
                return
            if state == "verified" and not self.session_check():
                state = "failed"
            self._state(state)
            if state == "verified":
                checked = datetime.now(timezone.utc)
                self.expires = self.clock() + self.ttl_seconds
                self.value.update(checked_at=checked.isoformat(),
                                  expires_at=(checked + timedelta(seconds=self.ttl_seconds)).isoformat())
        except asyncio.CancelledError:
            if attempt == self.attempt:
                self._state("cancelled")
            raise
        except TimeoutError:
            if attempt == self.attempt:
                self._state("failed", message="Windows identity check timed out. No voice access was enabled.")
        except Exception:
            # Never expose worker stderr, native errors, credentials or malformed payloads.
            if attempt == self.attempt:
                self._state("failed")
        finally:
            try:
                if process is None and spawning is not None:
                    try:
                        process = await spawning
                    except Exception:
                        pass
                if process is not None and process.returncode is None:
                    await stop_owned_process(process)
            finally:
                self.process = None

    async def cancel(self):
        if self.task is None or self.task.done():
            if self.value["state"] == "verified":
                self.attempt += 1
                self._state("cancelled")
                return True
            return False
        if not self.task.cancelling():
            self.attempt += 1
            self._state("cancelled")
            self.task.cancel()
        try:
            await asyncio.shield(self.task)
        except asyncio.CancelledError:
            if not self.task.done():
                raise
        return True

    async def close(self):
        await self.cancel()
