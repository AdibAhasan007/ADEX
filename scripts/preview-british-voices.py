"""Generate two fixed local stock-voice previews; never enrolls or clones a speaker."""

import json
import time

import _adix_source  # noqa: F401
from adix.ai.config import data_root
from adix.speech.audio import decode_pcm
from adix.speech.neural import synthesize_english


def main():
    root = data_root() / "speech" / "voice-comparison"
    root.mkdir(parents=True, exist_ok=True)
    text = "Good evening, Adib. I am ADIX, your personal assistant. At your service, sir."
    results = []
    for voice in ("bm_george", "bm_lewis"):
        started = time.perf_counter()
        data = synthesize_english(text, voice=voice, speed=0.94)
        path = root / f"{voice}.wav"
        path.write_bytes(data)
        results.append(
            {
                "voice": voice,
                "language": "en-gb",
                "speed": 0.94,
                "generation_seconds": round(time.perf_counter() - started, 3),
                "duration_seconds": round(len(decode_pcm(data)) / 16000, 3),
                "path": str(path.resolve()),
            }
        )
    report = {
        "model": "Kokoro v1.0 int8",
        "text": text,
        "device": "cpu",
        "style": "Jarvis-inspired British male delivery; stock voices, not a character clone",
        "results": results,
    }
    (root / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
