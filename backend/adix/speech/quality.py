"""Limited signals for fixed public samples, never a speech-accuracy guarantee."""

import re
import unicodedata


def assess_sample(language: str, source: str, transcript: str):
    def normalize(text):
        return "".join(
            c.lower()
            for c in unicodedata.normalize("NFC", text)
            if unicodedata.category(c)[0] in ("L", "M", "N")
        )

    ranges = {"bn": "[\u0980-\u09ff]", "en": "[A-Za-z]"}
    script = bool(re.search(ranges[language], transcript))
    words = transcript.casefold().split()
    repetitive = len(words) >= 6 and len(set(words)) <= len(words) / 4
    matched = bool(transcript.strip()) and normalize(source) == normalize(transcript)
    return {
        "state": "source_matched" if matched and script and not repetitive else "needs_review",
        "expected_script_present": script,
        "repetitive": repetitive,
        "normalized_source_match": matched,
    }
