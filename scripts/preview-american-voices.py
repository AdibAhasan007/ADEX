"""Six fixed local US-English voice auditions, with a limited transcription check."""

import json
import time

import _adix_source  # noqa: F401
from adix.ai.config import data_root
from adix.speech.audio import decode_pcm
from adix.speech.config import model_path
from adix.speech.engines import LocalTranscriber
from adix.speech.neural import synthesize_english
from adix.speech.quality import assess_sample

PROFILES = (
    ("Michael", "am_michael", "male"),
    ("Fenrir", "am_fenrir", "male"),
    ("Puck", "am_puck", "male"),
    ("Heart", "af_heart", "female"),
    ("Bella", "af_bella", "female"),
    ("Nova", "af_nova", "female"),
)
TEXT = "Hey, I'm here to help. Let's bring your next idea to life. What would you like to work on today?"


def main():
    root = data_root() / "speech" / "american-voice-comparison"
    root.mkdir(parents=True, exist_ok=True)
    transcriber = LocalTranscriber(model_path())
    results = []
    for label, voice, gender in PROFILES:
        started = time.perf_counter()
        data = synthesize_english(TEXT, voice=voice, speed=1.0)
        generation = round(time.perf_counter() - started, 3)
        path = root / f"{voice}.wav"
        path.write_bytes(data)
        transcript = transcriber.transcribe(data, "en")
        results.append(
            {
                "name": label,
                "voice": voice,
                "gender": gender,
                "language": "en-us",
                "speed": 1.0,
                "generation_seconds": generation,
                "duration_seconds": round(len(decode_pcm(data)) / 16000, 3),
                "transcript": transcript,
                "quality": assess_sample("en", TEXT, transcript["text"]),
                "path": str(path.resolve()),
            }
        )
        print(f"{label}: generated and transcribed locally", flush=True)
    report = {
        "text": TEXT,
        "model": "Kokoro v1.0 int8",
        "device": "cpu",
        "results": results,
        "review": "Stock US-English voices for listening comparison. Similarity to Gemini Glow/Orbit is a user preference, not a measured match.",
    }
    (root / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
