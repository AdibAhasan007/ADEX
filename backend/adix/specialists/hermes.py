"""Hermes Continuous Memory & Background Fact Evaluator.

Analyzes conversations between Adib and ADIX to automatically discover,
extract, and curate durable personal facts, preferences, and instructions
into SQLite Core Memory.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List


class HermesMemoryEvaluator:
    """Extracts durable knowledge about the owner from natural interactions."""

    LOCATION_PATTERNS = [
        re.compile(r"(?:i live in|i am based in|i am from|my hometown is)\s+([A-Za-z\s]+)", re.IGNORECASE),
        re.compile(r"(?:আমি থাকি|আমার বাসা|আমার বাড়ি|আমি বাস করি)\s+([\u0980-\u09FF\s]+)"),
    ]

    OCCUPATION_PATTERNS = [
        re.compile(r"(?:i work as a|i am a software|i am a developer|i am a)\s+([A-Za-z\s]+)", re.IGNORECASE),
        re.compile(r"(?:আমি একজন|আমি কাজ করি)\s+([\u0980-\u09FF\s]+)"),
    ]

    PREFERENCE_PATTERNS = [
        re.compile(r"(?:my favorite\s+([A-Za-z\s]+)\s+is\s+([A-Za-z0-9\s]+))", re.IGNORECASE),
        re.compile(r"(?:i really (?:like|love|prefer))\s+([A-Za-z0-9\s]+)", re.IGNORECASE),
        re.compile(r"(?:আমার প্রিয়|পছন্দের)\s+([\u0980-\u09FF\s]+)\s+(?:হলো|হচ্ছে|হল)\s+([\u0980-\u09FF0-9\s]+)"),
    ]

    EXPLICIT_NOTE_PATTERNS = [
        re.compile(r"(?:remember that|note that|please remember)\s+(.+)", re.IGNORECASE),
        re.compile(r"(?:মনে রেখো|মনে রাখবা|মনে রাখবেন|নোট রাখো)\s+(.+)"),
    ]

    @classmethod
    def evaluate_utterance(cls, text: str) -> List[Dict[str, Any]]:
        """Scans user text and returns list of candidate memory facts."""
        cleaned = text.strip()
        if not cleaned:
            return []

        results = []

        # 1. Location
        for pat in cls.LOCATION_PATTERNS:
            match = pat.search(cleaned)
            if match:
                loc = match.group(1).strip()
                if len(loc) >= 3:
                    results.append({
                        "key": "adib_location",
                        "fact": f"Adib's location / residence is {loc}.",
                        "category": "personal",
                        "source": "hermes",
                    })
                    break

        # 2. Occupation
        for pat in cls.OCCUPATION_PATTERNS:
            match = pat.search(cleaned)
            if match:
                occ = match.group(1).strip()
                if len(occ) >= 3:
                    results.append({
                        "key": "adib_role",
                        "fact": f"Adib's professional role / interest: {occ}.",
                        "category": "personal",
                        "source": "hermes",
                    })
                    break

        # 3. Preferences
        for pat in cls.PREFERENCE_PATTERNS:
            match = pat.search(cleaned)
            if match:
                if len(match.groups()) == 2:
                    attr = match.group(1).strip().lower().replace(" ", "_")
                    val = match.group(2).strip()
                    results.append({
                        "key": f"pref_{attr[:20]}",
                        "fact": f"Adib's preferred {attr} is {val}.",
                        "category": "personal",
                        "source": "hermes",
                    })
                elif len(match.groups()) == 1:
                    val = match.group(1).strip()
                    results.append({
                        "key": f"pref_{val[:15].lower().replace(' ', '_')}",
                        "fact": f"Adib prefers / likes: {val}.",
                        "category": "personal",
                        "source": "hermes",
                    })
                break

        # 4. Explicit Notes
        for pat in cls.EXPLICIT_NOTE_PATTERNS:
            match = pat.search(cleaned)
            if match:
                note = match.group(1).strip()
                if len(note) >= 4:
                    ts_key = f"note_{int(time.time())}"
                    results.append({
                        "key": ts_key,
                        "fact": f"Adib instructed ADIX to remember: {note}",
                        "category": "personal",
                        "source": "hermes",
                    })
                break

        return results
