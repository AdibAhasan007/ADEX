"""Consented, measured voice trials. No command grants or liveness acceptance.

Speaker labels are participant assertions. A fitted threshold is descriptive only.
Raw audio, transcripts, vectors and account identifiers are never saved here.
"""

import asyncio
import hashlib
import json
import math
from pathlib import Path
import re
import secrets
import stat
import time
import unicodedata
import uuid

import numpy as np

from . import crypto, native
from .model_assets import inspect_model, provenance
from .model_service import canonical_provenance, validate_evidence
from .verifier import AudioQualityGate, score_against_profile
from ..owned_worker import OwnedWorkerError
from ..speech.audio import decode_pcm
from ..speech.recognition_context import comparison_revision, validate_transcription
from ..speech.wakeword import WakeWordDetector

ENTROPY = b"ADIX-OWNER-VALIDATION-V1"
MAX_REPORT = 128_000
KINDS = ("owner", "non_owner", "replay")
LANGUAGES = ("bn", "en")
WORDS = {
    "en": ("river", "garden", "yellow", "window", "morning", "paper", "seven", "music", "silver", "coffee", "little", "summer"),
    "bn": ("নদী", "বাগান", "হলুদ", "জানালা", "সকাল", "কাগজ", "সাত", "গান", "রূপা", "কফি", "ছোট", "গ্রীষ্ম"),
}


def _id(value):
    if not isinstance(value, str):
        raise ValueError("A canonical challenge UUID is required.")
    try:
        if str(uuid.UUID(value)) != value:
            raise ValueError
    except ValueError as exc:
        raise ValueError("A canonical challenge UUID is required.") from exc
    return value


def _words(text):
    # Preserve Bengali vowel marks; punctuation does not affect this text metric.
    tokens = "".join(c if unicodedata.category(c)[0] in "LMN" else " "
                     for c in unicodedata.normalize("NFC", text).casefold()).split()
    return tokens


def _wer(expected, actual):
    reference, recognized = _words(expected), _words(actual)
    previous = list(range(len(recognized) + 1))
    for i, word in enumerate(reference, 1):
        row = [i]
        for j, found in enumerate(recognized, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (word != found)))
        previous = row
    return previous[-1] / max(1, len(reference))


async def _join(task):
    """Finish owned cleanup even when its caller receives another cancellation."""
    interrupted = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            interrupted |= not task.done()
    if interrupted:
        raise asyncio.CancelledError


class OwnerValidationService:
    def __init__(self, profile, speaker, recognizer, identity, report_path: Path, *, account_sid=None, readiness=None):
        self.profile, self.speaker, self.recognizer, self.identity = profile, speaker, recognizer, identity
        self.report_path = Path(report_path)
        self.account_sid = account_sid or native.current_user_sid
        self.readiness = readiness or inspect_model
        self.timeout_s = 150
        self._active = None
        self._active_id = None
        self._challenge = None
        self._closed = False

    @property
    def running(self):
        return self._active is not None and not self._active.done()

    def _raw_report(self):
        try:
            with self.report_path.open("rb") as reader:
                return reader.read(MAX_REPORT + 1)
        except FileNotFoundError:
            return None

    def _load(self, snapshot):
        raw = self._raw_report()
        if raw is None:
            return [], None, False
        revision = hashlib.sha256(raw).hexdigest()
        try:
            if len(raw) > MAX_REPORT:
                raise ValueError
            report = json.loads(crypto.unprotect(raw, entropy=ENTROPY))
            if (not isinstance(report, dict) or set(report) != {"schema", "profile_revision", "provenance", "asr_revision", "trials"}
                    or report["schema"] != 1 or snapshot is None
                    or report["profile_revision"] != snapshot.revision
                    or report["provenance"] != provenance() or report["asr_revision"] != comparison_revision(self.recognizer)
                    or not isinstance(report["trials"], list) or not 1 <= len(report["trials"]) <= 40):
                raise ValueError
            seen, pcm_seen = set(), set()
            for item in report["trials"]:
                if (not isinstance(item, dict) or set(item) != {"kind", "language", "score", "audio_sha256", "pcm_sha256"}
                        or item["kind"] not in KINDS or item["language"] not in LANGUAGES
                        or type(item["score"]) not in (int, float) or not math.isfinite(item["score"])
                        or not -1 <= item["score"] <= 1):
                    raise ValueError
                for field in ("audio_sha256", "pcm_sha256"):
                    if not isinstance(item[field], str) or re.fullmatch(r"[0-9a-f]{64}", item[field]) is None:
                        raise ValueError
                if item["audio_sha256"] in seen or item["pcm_sha256"] in pcm_seen:
                    raise ValueError
                seen.add(item["audio_sha256"])
                pcm_seen.add(item["pcm_sha256"])
            return report["trials"], revision, False
        except Exception:
            return [], revision, True

    def status(self):
        trials, _, stale = self._load(self.profile.snapshot())
        counts = {kind: {language: 0 for language in LANGUAGES} for kind in KINDS}
        scores = {kind: [] for kind in KINDS}
        for trial in trials:
            counts[trial["kind"]][trial["language"]] += 1
            scores[trial["kind"]].append(trial["score"])
        owner_min = min(scores["owner"], default=None)
        other_max = max(scores["non_owner"], default=None)
        enough = all(counts[kind][language] >= 2 for kind in ("owner", "non_owner") for language in LANGUAGES)
        candidate = (owner_min + other_max) / 2 if enough and owner_min > other_max else None
        state = "stale" if stale else "not_run" if not trials else "comparison_available" if candidate is not None else "inconclusive" if enough else "collecting"
        message = {
            "stale": "Previous comparisons no longer match this profile/model or are unreadable. Archive them to start a fresh round; enrollment is unchanged.",
            "not_run": "Record new consented owner and non-owner samples in Bengali and English. Enrollment is preserved.",
            "collecting": "Collect at least two distinct owner and two non-owner trials in each language for a descriptive comparison.",
            "comparison_available": "Measured scores separate in this small sample. The candidate fits these trials; independent validation, liveness and command dispatch are still required.",
            "inconclusive": "Owner and non-owner scores overlap. No separating threshold is available from these trials.",
        }[state]
        return {"state": state, "running": self.running, "counts": counts,
                "candidate_threshold": candidate, "owner_min": owner_min, "non_owner_max": other_max,
                "replay_max": max(scores["replay"], default=None), "authorization_ready": False,
                "liveness": "not_validated", "message": message}

    def _identity_stamp(self):
        status = self.identity.snapshot()
        stamp = (status.get("checked_at"), status.get("expires_at"))
        if status.get("state") != "verified" or any(not isinstance(v, str) or not v for v in stamp):
            raise ValueError("Verify Windows identity before voice checks. The temporary check may have expired.")
        return stamp

    def _current(self, challenge):
        snapshot = self.profile.snapshot()
        if (self._identity_stamp() != challenge["stamp"] or self.account_sid() != challenge["sid"]
                or challenge["asr_revision"] != comparison_revision(self.recognizer)
                or snapshot is None or snapshot.revision != challenge["profile_revision"]):
            raise ValueError("Identity or enrollment changed. Verify Windows and start a new voice check.")
        trials, revision, stale = self._load(snapshot)
        if stale or revision != challenge["report_revision"]:
            raise ValueError("Voice-check results changed during this attempt. Start a new check.")
        return snapshot, trials

    def challenge(self, kind, language, consent):
        if self._closed or self.running:
            raise ValueError("Voice checks are closed or already running.")
        if kind not in KINDS or language not in LANGUAGES or consent is not True:
            raise ValueError("Choose a supported trial and language, and obtain the speaker's explicit consent.")
        stamp, sid = self._identity_stamp(), self.account_sid()
        if not isinstance(sid, str) or not sid:
            raise ValueError("Current Windows account identity is unavailable.")
        snapshot = self.profile.snapshot()
        if snapshot is None:
            raise ValueError("Enroll a pinned owner voice profile first.")
        ready = self.readiness()
        if not ready.get("model_valid") or not ready.get("runtime_pinned"):
            raise ValueError("Pinned speaker model/runtime setup is required.")
        trials, revision, stale = self._load(snapshot)
        if stale or len(trials) >= 40:
            raise ValueError("Archive previous voice-check results before starting a new round. Enrollment is preserved.")
        if kind == "replay":
            prompt = "Play a recording of your own voice from another device near the microphone. Do not speak." if language == "en" else "অন্য একটি যন্ত্রে আপনার নিজের কণ্ঠের রেকর্ডিং চালিয়ে মাইক্রোফোনে শোনান। নিজে কথা বলবেন না।"
        else:
            prefix = "Hey ADIX, " if language == "en" else "হে এডিক্স, "
            prompt = prefix + " ".join(secrets.SystemRandom().sample(WORDS[language], 3))
        public = {"challenge_id": str(uuid.uuid4()), "kind": kind, "language": language, "prompt": prompt,
                  "expires_in_seconds": 120, "authorization_ready": False}
        self._challenge = {**public, "expires": time.monotonic() + 120, "stamp": stamp, "sid": sid,
                           "profile_revision": snapshot.revision, "report_revision": revision,
                           "asr_revision": comparison_revision(self.recognizer)}
        return public

    async def submit(self, challenge_id, data):
        challenge_id = _id(challenge_id)
        challenge = self._challenge
        if self._closed or self.running or challenge is None or challenge["challenge_id"] != challenge_id:
            raise ValueError("Challenge is unavailable, already used or cancelled. Start a new check.")
        self._challenge = None  # One attempt, including failed/expired attempts.
        if time.monotonic() >= challenge["expires"]:
            raise ValueError("Voice-check challenge expired. Start a new check.")
        snapshot, trials = self._current(challenge)
        if type(data) is not bytes or not 44 <= len(data) <= 2_000_000:
            raise ValueError("Use a bounded PCM WAV recording.")
        pcm = decode_pcm(data)
        valid, _ = AudioQualityGate.validate(pcm)
        if not valid:
            raise ValueError("Recording failed the audio quality gate. Record again.")
        digest = hashlib.sha256(data).hexdigest()
        pcm_digest = hashlib.sha256(pcm.astype("<f4").tobytes()).hexdigest()
        if digest in snapshot.enrollment_audio_sha256:
            raise ValueError("Use new speech; enrollment audio is not held-out evidence.")
        if any(digest == t["audio_sha256"] or pcm_digest == t["pcm_sha256"] for t in trials):
            raise ValueError("Each voice check needs a distinct recording; duplicate audio was already measured.")
        active = self._active = asyncio.create_task(self._evaluate(challenge, data, digest, pcm_digest))
        self._active_id = challenge_id
        try:
            return await asyncio.shield(active)
        except asyncio.CancelledError:
            if active.done() and not active.cancelled():
                return active.result()
            await self.cancel(challenge_id)
            raise
        finally:
            if self._active is active and active.done():
                self._active = self._active_id = None

    async def _evaluate(self, challenge, data, digest, pcm_digest):
        try:
            async with asyncio.timeout(self.timeout_s):
                tasks = [asyncio.create_task(self.speaker.extract(data)),
                         asyncio.create_task(self.recognizer.transcribe(data, challenge["language"]))]
                try:
                    speaker, recognized = await asyncio.gather(*tasks)
                finally:
                    for task in tasks:
                        if not task.done() and not task.cancelling():
                            task.cancel()
                    cleanup = asyncio.ensure_future(asyncio.gather(*tasks, return_exceptions=True))
                    await _join(cleanup)
                snapshot, trials = self._current(challenge)
                if speaker.provenance_json != canonical_provenance():
                    raise ValueError("Speaker model provenance does not match this check.")
                try:
                    validate_evidence({"embedding": list(speaker.embedding), "audio_sha256": speaker.audio_sha256,
                                       "provenance": provenance()}, digest)
                except OwnedWorkerError as exc:
                    raise ValueError("Speaker evidence does not match this recording.") from exc
                validate_transcription(self.recognizer, recognized, data, challenge["language"])
                if (recognized.audio_sha256 != digest
                        or recognized.language != challenge["language"] or not isinstance(recognized.text, str)
                        or not 1 <= len(recognized.text.strip()) <= 4000
                        or any(c in recognized.text for c in ("\x00", "\ufffd"))):
                    raise ValueError("Selected recognizer evidence does not match this recording.")
                score = score_against_profile(np.asarray(speaker.embedding, dtype=np.float64), list(snapshot.embeddings))
                if not math.isfinite(score) or not -1.000001 <= score <= 1.000001:
                    raise ValueError("Invalid speaker similarity result.")
                score = min(1.0, max(-1.0, score))
                replay = challenge["kind"] == "replay"
                error_rate = None if replay else _wer(challenge["prompt"], recognized.text)
                trial = {"kind": challenge["kind"], "language": challenge["language"], "score": score,
                         "transcript": recognized.text, "prompt": challenge["prompt"], "word_error_rate": error_rate,
                         "phrase_match": None if replay else error_rate == 0,
                         "wake_phrase_match": WakeWordDetector().detect_phrase(recognized.text)["detected"]}
                saved = {key: trial[key] for key in ("kind", "language", "score")}
                saved.update(audio_sha256=digest, pcm_sha256=pcm_digest)
                report = {"schema": 1, "profile_revision": snapshot.revision, "provenance": provenance(),
                          "asr_revision": challenge["asr_revision"], "trials": [*trials, saved]}
                ciphertext = crypto.protect(json.dumps(report, allow_nan=False).encode("utf-8"), entropy=ENTROPY)
                if len(ciphertext) > MAX_REPORT:
                    raise ValueError("Voice-check report exceeds its storage bound.")
                self._current(challenge)
                # No await between the final stable-context check and publication.
                self.report_path.parent.mkdir(parents=True, exist_ok=True)
                temporary = self.report_path.with_name(f".{self.report_path.name}.{uuid.uuid4().hex}.pending")
                try:
                    temporary.write_bytes(ciphertext)
                    temporary.replace(self.report_path)
                finally:
                    temporary.unlink(missing_ok=True)
                summary = self.status()
                summary["running"] = False
                return {"trial": trial, "summary": summary}
        except TimeoutError as exc:
            raise ValueError("Voice check exceeded its deadline; no result was saved.") from exc

    async def cancel(self, challenge_id=None):
        if challenge_id is not None:
            _id(challenge_id)
        cleared = False
        if self._challenge is not None and (challenge_id is None or self._challenge["challenge_id"] == challenge_id):
            self._challenge = None
            cleared = True
        active = self._active
        if active is None or active.done() or (challenge_id is not None and challenge_id != self._active_id):
            return cleared
        if not active.cancelling():
            active.cancel()
        await _join(active)
        return True

    async def reset(self):
        """Start a fresh comparison set without deleting prior measurements."""
        stamp, sid = self._identity_stamp(), self.account_sid()
        if not isinstance(sid, str) or not sid:
            raise ValueError("Current Windows account identity is unavailable.")
        await self.cancel()
        if self._identity_stamp() != stamp or self.account_sid() != sid:
            raise ValueError("Windows identity changed before resetting voice-check results.")
        try:
            report_stat = self.report_path.lstat()
        except FileNotFoundError:
            report_stat = None
        if report_stat is not None:
            if not stat.S_ISREG(report_stat.st_mode):
                raise ValueError("Voice-check storage must be a regular local file.")
            archive = self.report_path.with_name(
                f"{self.report_path.stem}.archived-{uuid.uuid4().hex}{self.report_path.suffix}"
            )
            if archive.exists():
                raise FileExistsError("Voice-check archive already exists.")
            self.report_path.rename(archive)
        return self.status()

    async def close(self):
        self._closed = True
        await self.cancel()
