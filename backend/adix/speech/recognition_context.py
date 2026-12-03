"""Bind transcripts and comparison rounds to the actual selected recognizer."""

from dataclasses import asdict
import hashlib
import json

from .config import REVISION
from .recognition_service import RecognitionError, RecognitionResult, _validate_result
from .recognition_router import RecognitionRouter


def validate_transcription(recognizer, evidence, data, language):
    try:
        if isinstance(recognizer, RecognitionRouter):
            recognizer.validate_evidence(evidence, data, language)
            return
        # The raw local worker remains usable in explicitly injected diagnostics.
        # A local revision never validates cloud output or grants speaker identity.
        if not isinstance(evidence, RecognitionResult):
            raise ValueError("Unrecognized backend transcription evidence.")
        _validate_result(asdict(evidence), hashlib.sha256(data).hexdigest(), language)
    except RecognitionError as exc:
        raise ValueError(f"Backend transcript evidence is invalid ({exc.code}).") from None


def comparison_revision(recognizer):
    if isinstance(recognizer, RecognitionRouter):
        try:
            context = recognizer.policy_snapshot("auto")
        except RecognitionError as exc:
            raise ValueError(f"Configure transcription before voice checks ({exc.code}).") from None
    else:
        context = {"provider": "local", "model": "pinned-whisper-v1", "model_revision": REVISION}
    # A round contains both languages; provider/adapter/policy and literal scoring
    # version must agree across the round, not the requested language of each turn.
    context = {key: value for key, value in context.items() if key != "language"}
    context["metric_revision"] = "literal-transcript-words-v2"
    encoded = json.dumps(context, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "adix-recognition-context-v2:" + hashlib.sha256(encoded).hexdigest()
