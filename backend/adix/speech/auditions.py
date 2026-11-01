"""User-started fixed public voice checks; never speaker or command authority."""

import asyncio
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
import uuid

from ..ai.persistence import atomic_write
from .router import SpeechEvidence, SpeechRouterError, VoiceSelection
from .google_tts import GEMINI_TTS_MODELS, VOICE_MAP
from .profiles import selected_profile


CASES = (
    ("adex_en", "adex", "en", "male", "Hello. I am ADEX. This public phrase checks clear English speech, numbers one, two, three, and a calm speaking pace."),
    ("adex_bn", "adex", "bn", "male", "নমস্কার। আমি এডেক্স। এটি বাংলা কণ্ঠ পরীক্ষার সাধারণ বাক্য। এক, দুই, তিন। আজ আকাশ পরিষ্কার, আমরা ধীরে ও স্পষ্টভাবে কথা বলছি।"),
    ("mimi_en", "mimi", "en", "female", "Hello. I am MIMI. This public phrase checks clear English speech, numbers one, two, three, and a warm speaking pace."),
    ("mimi_bn", "mimi", "bn", "female", "নমস্কার। আমি মিমি। এটি বাংলা কণ্ঠ পরীক্ষার সাধারণ বাক্য। এক, দুই, তিন। আজ আকাশ পরিষ্কার, আমরা ধীরে ও স্পষ্টভাবে কথা বলছি।"),
)
CASE_IDS = frozenset(row[0] for row in CASES)
MAX_RUNS, MAX_METADATA_BYTES, MAX_CANCELLED = 12, 65_536, 64
_RUN_STATES = {"running", "completed", "failed", "cancelled", "interrupted"}
_CASE_STATES = {"pending", "running", "generated", "failed", "cancelled", "not_run"}
_CLARITY = {"not_reviewed", "clear", "unclear"}
_VOICE_MATCH = {"not_reviewed", "matches", "does_not_match"}
_SPEECH_CODES = {
    "speech_route_required", "cloud_consent_required", "unsupported_speech_provider",
    "speech_provider_disabled", "speech_policy_changed", "speech_busy_or_closed",
    "speech_deadline_exceeded", "speech_budget_exhausted", "speech_evidence_mismatch",
    "invalid_audio_evidence", "speech_provider_failed", "unsupported_voice", "invalid_mode",
    "credentials_required", "provider_authentication_failed", "provider_rate_limited",
    "provider_unavailable", "provider_rejected_request", "invalid_audio_response",
    "missing_credential", "credential_unavailable", "authentication_failed", "quota_exceeded",
    "transport_error", "deadline_exceeded", "invalid_audio", "invalid_response", "response_too_large",
}
_ERROR_CODES = _SPEECH_CODES | {
    "audition_service_restarted", "audition_cancelled", "audition_plan_changed",
    "audition_deadline_exceeded", "audition_synthesis_failed", "audition_storage_failed",
}


class VoiceAuditionError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Voice audition unavailable ({code}).")


def _uuid(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise VoiceAuditionError("audition_request_invalid") from None
    return value


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _selection_key(plan):
    return _digest({"mode": plan["mode"], "cases": plan["cases"]})


class VoiceAuditions:
    """A small durable setup lab. The shared router retains inference ownership."""

    def __init__(self, speech_router, output_dir):
        self.speech = speech_router
        self.output_dir = Path(output_dir)
        self.task = None
        self._run = self._run_plan = None
        self._generation, self._closed = 0, False
        self._epoch, self._cancelled = str(uuid.uuid4()), []
        self._storage_error = None
        try:
            if self.output_dir.is_symlink():
                raise ValueError
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.output_dir = self.output_dir.resolve()
            pointer = self.output_dir / "latest.json"
            if pointer.exists():
                meta = self._read(pointer)
                if (set(meta) != {"schema_version", "latest", "consent_epoch", "cancelled"}
                        or meta["schema_version"] != 1 or not isinstance(meta["cancelled"], list)
                        or len(meta["cancelled"]) > MAX_CANCELLED):
                    raise ValueError
                _uuid(meta["consent_epoch"])
                self._cancelled = [_uuid(item) for item in meta["cancelled"]]
                if len(set(self._cancelled)) != len(self._cancelled):
                    raise ValueError
                if meta["latest"] is not None:
                    self._load_run(_uuid(meta["latest"]))
                    if self._run["state"] == "running":
                        self._retire("interrupted", "audition_service_restarted")
                        self._persist()
            # A browser plan obtained before restart cannot initiate a new call.
            self._save_pointer()
            self._run_count()
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            self._storage_error = "audition_storage_invalid"
            self._run = self._run_plan = None

    @property
    def running(self):
        return self.task is not None and not self.task.done()

    def _path(self, run_id):
        target = self.output_dir / _uuid(run_id)
        if target.resolve() != target or target.is_symlink():
            raise VoiceAuditionError("audition_storage_invalid")
        return target

    @staticmethod
    def _read(path):
        if path.is_symlink() or path.stat().st_nlink != 1:
            raise VoiceAuditionError("audition_storage_invalid")
        with path.open("rb") as reader:
            data = reader.read(MAX_METADATA_BYTES + 1)
        if len(data) > MAX_METADATA_BYTES:
            raise VoiceAuditionError("audition_storage_invalid")
        return json.loads(data)

    def _run_count(self):
        count, seen = 0, 0
        with os.scandir(self.output_dir) as entries:
            for entry in entries:
                seen += 1
                if seen > MAX_RUNS + 8:
                    raise VoiceAuditionError("audition_storage_invalid")
                if entry.name == "latest.json":
                    continue
                _uuid(entry.name)
                if not entry.is_dir(follow_symlinks=False) or entry.is_symlink():
                    raise VoiceAuditionError("audition_storage_invalid")
                count += 1
        return count

    def _save_pointer(self):
        atomic_write(self.output_dir / "latest.json", json.dumps({
            "schema_version": 1, "latest": self._run["run_id"] if self._run else None,
            "consent_epoch": self._epoch, "cancelled": self._cancelled,
        }).encode())

    def _persist(self):
        payload = {"schema_version": 1, "plan": self._run_plan, "run": self._run}
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        if len(data) > MAX_METADATA_BYTES:
            raise VoiceAuditionError("audition_storage_invalid")
        atomic_write(self._path(self._run["run_id"]) / "report.json", data)

    def _load_run(self, run_id):
        value = self._read(self._path(run_id) / "report.json")
        if set(value) != {"schema_version", "plan", "run"} or value["schema_version"] != 1:
            raise ValueError
        plan, run = value["plan"], value["run"]
        if (set(plan) != {"digest", "ready", "mode", "error_code", "cases", "consent_epoch"}
                or plan["ready"] is not True or plan["error_code"] is not None
                or plan["mode"] not in {"local_only", "cloud_only", "hybrid"}
                or len(plan["cases"]) != len(CASES)):
            raise ValueError
        _uuid(plan["consent_epoch"])
        if plan["digest"] != _digest({"selection": _selection_key(plan), "consent_epoch": plan["consent_epoch"]}):
            raise ValueError
        for case, fixed in zip(plan["cases"], CASES, strict=True):
            if (set(case) != {"id", "persona", "language", "text", "selection"}
                    or [case[key] for key in ("id", "persona", "language", "text")] != [fixed[0], fixed[1], fixed[2], fixed[4]]):
                raise ValueError
            selected = VoiceSelection(**case["selection"])
            if (selected.language != fixed[2] or selected.gender != fixed[3]
                    or not all(isinstance(item, str) for item in asdict(selected).values())
                    or not re.fullmatch(r"[a-f0-9]{64}", selected.policy_sha256)
                    or selected.provider_id not in {"local", "gemini"}):
                raise ValueError
            if selected.provider_id == "gemini" and (selected.model_id not in GEMINI_TTS_MODELS or selected.voice_id != VOICE_MAP[fixed[3]]):
                raise ValueError
            if selected.provider_id == "local" and (selected.voice_id != selected_profile(fixed[3])[fixed[2]][0]
                    or selected.model_id != ("kokoro-v1.0-int8" if fixed[2] == "en" else "vits-mimic3-bn-multi_low")):
                raise ValueError
        if (set(run) != {"run_id", "plan_digest", "state", "started_at", "finished_at", "error_code", "cases"}
                or run["run_id"] != run_id or run["plan_digest"] != plan["digest"]
                or run["state"] not in _RUN_STATES or len(run["cases"]) != len(CASES)):
            raise ValueError
        if run["error_code"] is not None and run["error_code"] not in _ERROR_CODES:
            raise ValueError
        for key in ("started_at", "finished_at"):
            value = run[key]
            if key == "finished_at" and value is None:
                continue
            if not isinstance(value, str) or not 1 <= len(value) <= 40 or datetime.fromisoformat(value).tzinfo is None:
                raise ValueError
        for case, planned in zip(run["cases"], plan["cases"], strict=True):
            if (not isinstance(case, dict)
                    or set(case) - {"id", "state", "selection", "review", "elapsed_ms", "error_code", "evidence"}
                    or not {"id", "state", "selection", "review"} <= case.keys()
                    or case["id"] != planned["id"] or case["selection"] != planned["selection"]
                    or case["state"] not in _CASE_STATES
                    or set(case["review"]) != {"clarity", "voice_match"}
                    or case["review"]["clarity"] not in _CLARITY or case["review"]["voice_match"] not in _VOICE_MATCH):
                raise ValueError
            if "error_code" in case and case["error_code"] not in _ERROR_CODES:
                raise ValueError
            if "elapsed_ms" in case and (type(case["elapsed_ms"]) is not int or not 0 <= case["elapsed_ms"] <= 125_000):
                raise ValueError
            if "evidence" in case:
                if (set(case["evidence"]) != {"request_sha256", "audio_sha256"}
                        or any(not isinstance(item, str) or not re.fullmatch(r"[a-f0-9]{64}", item) for item in case["evidence"].values())):
                    raise ValueError
            if case["state"] == "generated" and "evidence" not in case:
                raise ValueError
        if run["state"] == "completed" and any(case["state"] != "generated" for case in run["cases"]):
            raise ValueError
        self._run, self._run_plan = run, plan

    def _plan(self):
        mode = getattr(self.speech.settings.mode, "value", self.speech.settings.mode)
        cases, error = [], None
        for case_id, persona, language, gender, text in CASES:
            selection = None
            try:
                selection = asdict(self.speech.select(language, gender))
            except SpeechRouterError as exc:
                error = exc.code if exc.code in _SPEECH_CODES else "speech_provider_failed"
            cases.append({"id": case_id, "persona": persona, "language": language, "text": text, "selection": selection})
        result = {"mode": mode, "cases": cases, "consent_epoch": self._epoch}
        result["digest"] = _digest({"selection": _selection_key(result), "consent_epoch": self._epoch})
        if self._storage_error:
            error = self._storage_error
        elif self._closed:
            error = "audition_closed"
        else:
            try:
                if self._run_count() >= MAX_RUNS:
                    error = "audition_storage_full"
            except (OSError, ValueError):
                error = "audition_storage_invalid"
        result.update(ready=error is None, error_code=error)
        return result

    def snapshot(self):
        plan = self._plan()
        plan.pop("consent_epoch")
        run = deepcopy(self._run)
        if run:
            run["stale"] = _selection_key(plan) != _selection_key(self._run_plan)
            for case in run["cases"]:
                case.pop("evidence", None)
                if case["state"] == "generated" and self._run["state"] == "completed" and not run["stale"]:
                    try:
                        self.audio_path(run["run_id"], case["id"])
                        case["audio_url"] = f"/api/speech/auditions/audio/{run['run_id']}/{case['id']}"
                    except VoiceAuditionError:
                        case["error_code"] = "audition_evidence_invalid"
        return {"plan": plan, "run": run}

    def start(self, request_id, plan_digest, consent):
        request_id = _uuid(request_id)
        if consent is not True:
            raise VoiceAuditionError("audition_consent_required")
        if request_id in self._cancelled:
            raise VoiceAuditionError("audition_cancelled")
        plan = self._plan()
        if self._storage_error:
            raise VoiceAuditionError(self._storage_error)
        path = self._path(request_id)
        if path.exists():
            if self.running and (not self._run or self._run["run_id"] != request_id):
                raise VoiceAuditionError("audition_busy")
            if self.running:
                if plan_digest != self._run["plan_digest"]:
                    raise VoiceAuditionError("audition_request_reused")
                # Keep the exact objects currently owned by the executing loop.
                return self.snapshot()
            try:
                self._load_run(request_id)
                if (plan_digest not in {self._run["plan_digest"], plan["digest"]}
                        or _selection_key(plan) != _selection_key(self._run_plan)):
                    raise VoiceAuditionError("audition_request_reused")
                if self._run["state"] == "running":
                    self._retire("interrupted", "audition_service_restarted")
                    self._persist()
                return self.snapshot()
            except (OSError, ValueError, TypeError, KeyError):
                raise VoiceAuditionError("audition_request_reused") from None
        if self._closed or self.running:
            raise VoiceAuditionError("audition_busy")
        if not plan["ready"]:
            raise VoiceAuditionError(plan["error_code"])
        if plan_digest != plan["digest"]:
            raise VoiceAuditionError("audition_plan_changed")
        self._generation += 1
        self._run_plan = plan
        self._run = {"run_id": request_id, "plan_digest": plan_digest, "state": "running", "started_at": _now(),
                     "finished_at": None, "error_code": None,
                     "cases": [{"id": case["id"], "selection": case["selection"], "state": "pending",
                                "review": {"clarity": "not_reviewed", "voice_match": "not_reviewed"}} for case in plan["cases"]]}
        try:
            path.mkdir(exist_ok=False)
            self._persist()
            self._save_pointer()
        except (OSError, ValueError):
            self._storage_error = "audition_storage_failed"
            self._retire("failed", self._storage_error)
            raise VoiceAuditionError(self._storage_error) from None
        self.task = asyncio.create_task(self._execute(self._generation))
        self.task.add_done_callback(lambda done: done.exception() if not done.cancelled() else None)
        return self.snapshot()

    def _check(self, generation):
        if self._closed or generation != self._generation:
            raise asyncio.CancelledError
        if _selection_key(self._plan()) != _selection_key(self._run_plan):
            raise VoiceAuditionError("audition_plan_changed")

    def _retire(self, state, code):
        self._run.update(state=state, error_code=code, finished_at=_now())
        for case in self._run["cases"]:
            if case["state"] in {"pending", "running"}:
                case["state"] = "cancelled" if state == "cancelled" else "not_run"

    async def _execute(self, generation):
        pending = None
        deadline = time.monotonic() + 125
        try:
            async with asyncio.timeout(125) as session_timer:
                for case, planned in zip(self._run["cases"], self._run_plan["cases"], strict=True):
                    self._check(generation)
                    selection = VoiceSelection(**planned["selection"])
                    case["state"] = "running"
                    self._persist()
                    pending = self._path(self._run["run_id"]) / f".{case['id']}.{uuid.uuid4().hex}.pending"
                    started = time.monotonic()
                    evidence = await self.speech.synthesize(planned["text"], selection, pending,
                                                            deadline=min(deadline, started + 30))
                    self.speech.validate_evidence(evidence, planned["text"], selection, pending)
                    self._check(generation)
                    if session_timer.expired() or time.monotonic() >= deadline:
                        raise TimeoutError
                    target = self._path(self._run["run_id"]) / f"{case['id']}.wav"
                    pending.replace(target)
                    pending = None
                    case.update(state="generated", elapsed_ms=round((time.monotonic() - started) * 1000),
                                evidence={"request_sha256": evidence.request_sha256, "audio_sha256": evidence.audio_sha256})
                    self._persist()
                self._run.update(state="completed", finished_at=_now())
        except asyncio.CancelledError:
            self._retire("cancelled", "audition_cancelled")
        except Exception as exc:
            code = (exc.code if isinstance(exc, SpeechRouterError) and exc.code in _SPEECH_CODES else
                    exc.code if isinstance(exc, VoiceAuditionError) else
                    "audition_deadline_exceeded" if isinstance(exc, TimeoutError) else "audition_synthesis_failed")
            active = next((case for case in self._run["cases"] if case["state"] == "running"), None)
            if active:
                active.update(state="failed", error_code=code)
            self._retire("failed", code)
        finally:
            if pending:
                pending.unlink(missing_ok=True)
            try:
                self._persist()
            except (OSError, ValueError):
                self._storage_error = "audition_storage_failed"
                self._retire("failed", self._storage_error)

    def audio_path(self, run_id, case_id):
        _uuid(run_id)
        if (case_id not in CASE_IDS or not self._run or self._run["run_id"] != run_id
                or self._run["state"] != "completed" or self._storage_error
                or _selection_key(self._plan()) != _selection_key(self._run_plan)):
            raise VoiceAuditionError("audition_evidence_unavailable")
        case = next(row for row in self._run["cases"] if row["id"] == case_id)
        planned = next(row for row in self._run_plan["cases"] if row["id"] == case_id)
        path = self._path(run_id) / f"{case_id}.wav"
        try:
            if case["state"] != "generated" or path.is_symlink() or path.stat().st_nlink != 1:
                raise ValueError
            evidence = SpeechEvidence(path, VoiceSelection(**planned["selection"]), **case["evidence"])
            self.speech.validate_evidence(evidence, planned["text"], evidence.selection, path)
        except (OSError, ValueError, KeyError, TypeError, SpeechRouterError):
            raise VoiceAuditionError("audition_evidence_invalid") from None
        return path

    def review(self, run_id, case_id, clarity, voice_match):
        if clarity not in _CLARITY or voice_match not in _VOICE_MATCH:
            raise VoiceAuditionError("audition_review_invalid")
        self.audio_path(run_id, case_id)
        case = next(row for row in self._run["cases"] if row["id"] == case_id)
        case["review"] = {"clarity": clarity, "voice_match": voice_match}
        try:
            self._persist()
        except (OSError, ValueError):
            self._storage_error = "audition_storage_failed"
            raise VoiceAuditionError(self._storage_error) from None
        return self.snapshot()

    async def cancel(self, request_id=None):
        if request_id is not None:
            request_id = _uuid(request_id)
            if request_id not in self._cancelled:
                if len(self._cancelled) >= MAX_CANCELLED:
                    raise VoiceAuditionError("audition_cancel_capacity")
                self._cancelled.append(request_id)
        else:
            self._epoch, self._cancelled = str(uuid.uuid4()), []
        try:
            self._save_pointer()
        except (OSError, ValueError):
            self._storage_error = "audition_storage_failed"
        if request_id is not None and (not self._run or self._run["run_id"] != request_id):
            return False
        self._generation += 1
        task = self.task
        if task is None or task.done():
            return False
        # A task cancelled before its first coroutine instruction has no finally.
        self._retire("cancelled", "audition_cancelled")
        try:
            self._persist()
        except (OSError, ValueError):
            self._storage_error = "audition_storage_failed"
        # Do not invoke shared router.cancel(): another persona/reply may own it.
        if not task.cancelling():
            task.cancel()
        deadline = time.monotonic() + 3
        while not task.done() and time.monotonic() < deadline:
            try:
                await asyncio.wait_for(asyncio.shield(task), max(0, deadline - time.monotonic()))
            except asyncio.CancelledError:
                pass
            except Exception:
                break
        if not task.done() and self._run and self._run["state"] == "running":
            self._retire("cancelled", "audition_cancelled")
        return True

    async def close(self):
        self._closed = True
        await self.cancel()
