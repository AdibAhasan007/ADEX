"""Private pinned offline Whisper worker. Input is raw WAV bytes on stdin."""

from __future__ import annotations

import json
from contextlib import redirect_stdout
import os
from pathlib import Path
import sys


def transcribe_audio(data: bytes, language: str, assets_path: Path):
    from adix.speech.engines import LocalTranscriber
    from adix.speech.config import REVISION
    from adix.speech.recognition_service import validate_audio, _validate_result
    digest = validate_audio(data, language)
    import inspect

    transcriber = LocalTranscriber(assets_path)
    sig = inspect.signature(transcriber.transcribe)
    if "initial_prompt" in sig.parameters:
        # Ordinary conversation must not be biased toward persona and wake-word
        # names. That prompt caused repeated "ADEX"/"MIMI"-like text for clear
        # speech, especially when the recording contained background noise.
        result = transcriber.transcribe(data, language, initial_prompt=None)
    else:
        result = transcriber.transcribe(data, language)
    payload = {
        "text": result["text"], "language": result["language"],
        "audio_sha256": digest, "model_revision": REVISION,
        "elapsed_seconds": result["elapsed_seconds"],
    }
    _validate_result(payload, digest, language)
    return payload


def main() -> int:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from adix.owned_process_job import join_owned_windows_job
        _owned_job = join_owned_windows_job()
        os.environ.update({
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
        })
        from adix.speech.recognition_service import MAX_AUDIO_BYTES
        assets_path, language = sys.argv[1:]
        data = sys.stdin.buffer.read(MAX_AUDIO_BYTES + 1)
        with redirect_stdout(sys.stderr):
            payload = transcribe_audio(data, language, Path(assets_path))
        print(json.dumps(payload, ensure_ascii=True, allow_nan=False), flush=True)
        return 0
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
