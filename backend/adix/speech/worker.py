"""One bounded local round trip; process exit frees CPU and GPU models."""

import json
import sys
import time
from pathlib import Path
from contextlib import redirect_stdout

from .audio import decode_pcm
from .config import MODEL_LABEL, REVISION, PHRASES, model_path, validate_weights
from .engines import LocalTranscriber
from .quality import assess_sample
from .profiles import selected_profile
from .selected import synthesize_selected


def main():
    output = Path(sys.argv[1])
    gender = sys.argv[2] if len(sys.argv) > 2 else "male"
    selected_profile(gender)
    # Third-party initialization messages must not corrupt the stdout JSON protocol.
    with redirect_stdout(sys.stderr):
        report = run_checks(output, gender)
    print(json.dumps(report, ensure_ascii=True), flush=True)


def run_checks(output, gender):
    if not validate_weights(model_path()):
        raise ValueError("Speech weights are missing or changed; run setup.")
    output.mkdir(parents=True, exist_ok=True)
    transcriber = None
    loaded = 0
    results = []
    for language, (label, text) in PHRASES.items():
        started = time.perf_counter()
        data, voice_profile = synthesize_selected(text, language, gender)
        duration = len(decode_pcm(data)) / 16000
        synthesis = round(time.perf_counter() - started, 3)
        (output / f"{language}.wav").write_bytes(data)
        if transcriber is None:
            # Initialize CUDA synthesis before importing CTranslate2's native libraries.
            started = time.perf_counter()
            transcriber = LocalTranscriber(model_path())
            loaded = round(time.perf_counter() - started, 3)
        try:
            transcript = transcriber.transcribe(data, language)
            result = {
                "recognized_text": transcript["text"],
                "stt_seconds": transcript["elapsed_seconds"],
                "recognition_state": "completed",
            }
        except ValueError as exc:
            result = {
                "recognized_text": "",
                "stt_seconds": None,
                "recognition_state": "failed",
                "error": str(exc),
            }
        quality = assess_sample(language, text, result["recognized_text"])
        results.append(
            {
                "id": language,
                "language": label,
                "source_text": text,
                "duration_seconds": round(duration, 3),
                "tts_seconds": synthesis,
                "voice_profile": voice_profile,
                "review": "Synthetic audio only. Listen and compare; real microphone quality is untested.",
                "quality": quality,
                **result,
            }
        )
    return {
        "load_seconds": loaded,
        "results": results,
        "recognition_model": MODEL_LABEL,
        "recognition_revision": REVISION,
    }


if __name__ == "__main__":
    main()
