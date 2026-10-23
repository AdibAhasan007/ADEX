import asyncio
import copy
import json
import os
import uuid
from pathlib import Path

from ..ai.checks import now
from ..processes import stop_owned_process
from .config import MODEL_LABEL, REVISION, PHRASES, inspect_speech
from .profiles import selected_profile, worker_runtime

WORKER_TIMEOUT_SECONDS = 180


class SpeechChecks:
    def __init__(self, root: Path):
        self.root = root
        self.report_path = root / "checks.json"
        self.task = None
        self.process = None
        self.spawn = asyncio.create_subprocess_exec
        self.inspect = inspect_speech
        self.availability = {"state": "unchecked", "message": "Speech assets not checked."}
        self.check = {"state": "not_run", "stage": "No speech check has run.", "results": []}
        try:
            value = json.loads(self.report_path.read_text(encoding="utf-8"))
            if isinstance(value, dict) and isinstance(value.get("results"), list):
                value["results"] = [
                    row
                    for row in value["results"]
                    if isinstance(row, dict) and row.get("id") in PHRASES
                ]
                self.check = value
                if self.check.get("state") == "running":
                    self.check.update(
                        state="interrupted",
                        stage="Previous speech check was interrupted; no automatic replay.",
                    )
        except (OSError, ValueError):
            pass

    def snapshot(self):
        return copy.deepcopy({"availability": self.availability, "check": self.check})

    async def refresh(self):
        self.availability = await asyncio.to_thread(self.inspect)
        return self.snapshot()

    def persist(self):
        try:
            self.check.pop("storage_error", None)
            self.root.mkdir(parents=True, exist_ok=True)
            temporary = self.report_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(self.check, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            temporary.replace(self.report_path)
        except OSError:
            self.check["storage_error"] = (
                "Speech report could not be saved. Check disk space and file access."
            )

    def start(self, voice_gender="male"):
        selected_profile(voice_gender)
        if self.task is not None and not self.task.done():
            raise ValueError("Speech check is already running.")
        self.remove_previous_audio()
        self.check = {
            "id": str(uuid.uuid4()),
            "state": "running",
            "started_at": now(),
            "voice_gender": voice_gender,
            "recognition_model": MODEL_LABEL,
            "recognition_revision": REVISION,
            "stage": "Synthesizing selected voices and transcribing two fixed public phrases locally.",
            "results": [],
        }
        self.persist()
        self.task = asyncio.create_task(self.run())
        return self.snapshot()

    def run_directory(self, run_id):
        if not isinstance(run_id, str) or str(uuid.UUID(run_id)) != run_id:
            raise ValueError("Invalid run.")
        directory = self.root / "previews" / run_id
        if not directory.resolve().is_relative_to((self.root / "previews").resolve()):
            raise ValueError("Invalid audio location.")
        return directory

    def remove_previous_audio(self):
        try:
            directory = self.run_directory(self.check.get("id"))
            # Also reap the known retired Hindi preview on the next normal run cleanup.
            for language in (*PHRASES, "hi"):
                target = directory / f"{language}.wav"
                if target.is_file() and target.resolve().is_relative_to(directory.resolve()):
                    target.unlink()
            if directory.is_dir():
                directory.rmdir()  # Never recursively delete unrecognized content.
        except (ValueError, OSError):
            pass

    def audio_path(self, run_id, language):
        if (
            language not in PHRASES
            or self.check.get("id") != run_id
            or self.check.get("state") != "completed"
        ):
            raise ValueError("No completed preview for that run.")
        target = self.run_directory(run_id) / f"{language}.wav"
        if (
            not target.resolve().is_relative_to(self.run_directory(run_id).resolve())
            or not target.is_file()
        ):
            raise ValueError("Preview unavailable.")
        return target

    async def stop_process(self, process):
        await stop_owned_process(process)

    async def run(self):
        spawning = None
        process = None
        try:
            await self.refresh()
            if self.availability["state"] != "ready":
                raise ValueError(
                    "Offline speech assets unavailable; run scripts/setup-speech.py and scripts/setup-selected-voices.py."
                )
            directory = self.run_directory(self.check["id"])
            executable, environment = worker_runtime()
            spawning = asyncio.create_task(
                self.spawn(
                    executable,
                    "-S",
                    "-m",
                    "adix.speech.worker",
                    str(directory),
                    self.check["voice_gender"],
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=environment,
                    **({"creationflags": 0x08000000} if os.name == "nt" else {}),
                )
            )
            # Shield spawn so a Stop during process creation still gets a handle for cleanup.
            process = self.process = await asyncio.shield(spawning)
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=WORKER_TIMEOUT_SECONDS
            )
            if process.returncode != 0:
                raise ValueError(
                    "Offline speech worker failed. Verify speech setup and available memory."
                )
            if len(stdout) > 100_000:
                raise ValueError("Speech worker returned an oversized report.")
            report = json.loads(stdout)
            if [row["id"] for row in report["results"]] != list(PHRASES):
                raise ValueError("Incomplete speech diagnostic report.")
            self.check.update(
                state="completed",
                stage="Synthetic checks finished. Review recognition and voice quality.",
                completed_at=now(),
                **report,
            )
        except asyncio.CancelledError:
            self.check.update(
                state="cancelled", stage="Speech diagnostic stopped.", completed_at=now()
            )
            raise
        except TimeoutError:
            self.check.update(
                state="failed",
                stage="Speech check timed out after 180 seconds.",
                completed_at=now(),
            )
        except Exception as exc:
            self.check.update(
                state="failed",
                stage=str(exc)
                if isinstance(exc, ValueError)
                else "Speech diagnostic failed. Retry after checking setup.",
                completed_at=now(),
            )
        finally:
            try:
                if process is None and spawning is not None:
                    try:
                        process = await spawning
                    except Exception:
                        pass
                if process is not None and process.returncode is None:
                    await self.stop_process(process)
            finally:
                self.process = None
                self.persist()

    async def cancel(self):
        if self.task is None or self.task.done():
            return False
        if not self.task.cancelling():
            self.task.cancel()
        try:
            # Repeated Stop or a disconnected HTTP caller must not cancel cleanup again.
            await asyncio.shield(self.task)
        except asyncio.CancelledError:
            if not self.task.done():
                raise
            # Task cancelled before its coroutine first executed.
            if self.check["state"] == "running":
                self.check.update(
                    state="cancelled", stage="Speech diagnostic stopped.", completed_at=now()
                )
                self.persist()
        return True

    async def close(self):
        await self.cancel()
