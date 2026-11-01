"""ADIX Bilingual Speech Transcript Review Benchmark & Reporting.

Implements acceptance gate for Section 15 of Documatiation.md:
"বাংলা ও English-এ অন্তত 10টি representative utterance করে manual transcript review;
short ও mixed-language cases আলাদা report।"

Evaluates 10 Bengali + 10 English canonical utterances covering:
- Short queries & greetings
- Multi-step task instructions
- Mixed-language code-switching (Python, Docker, Git, Next.js, Pytest)
- High-priority physical control commands
- System telemetry queries
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BENCHMARK_UTTERANCES: list[dict[str, Any]] = [
    # --- 10 BENGALI REPRESENTATIVE UTTERANCES ---
    {
        "id": "bn_01",
        "language": "bn",
        "category": "short_query",
        "reference_text": "হ্যালো এডিক্স",
        "english_translation": "Hello ADIX",
        "phonetic_hint": "hyālō ēḍiksa",
        "notes": "Short initiation greeting with English proper noun in Bengali script.",
    },
    {
        "id": "bn_02",
        "language": "bn",
        "category": "short_query",
        "reference_text": "এখন কয়টা বাজে?",
        "english_translation": "What time is it now?",
        "phonetic_hint": "ēkhana kaẏaṭā bājē?",
        "notes": "High-frequency native Bengali temporal query.",
    },
    {
        "id": "bn_03",
        "language": "bn",
        "category": "task_instruction",
        "reference_text": "আমার জন্য একটি আধুনিক পোর্টফোলিও ওয়েবসাইট তৈরি করো।",
        "english_translation": "Create a modern portfolio website for me.",
        "phonetic_hint": "āmāra jan'ya ēkaṭi ādhunika pōrṭaphōli'ō ōẏēbasā'iṭa tairi karō.",
        "notes": "Multi-step autonomous builder instruction.",
    },
    {
        "id": "bn_04",
        "language": "bn",
        "category": "task_instruction",
        "reference_text": "সিভি দেখে আমার যোগ্যতার সঙ্গে মিল থাকা চাকরিগুলো খুঁজে বের করো।",
        "english_translation": "Check my CV and find matching jobs.",
        "phonetic_hint": "sibhī dēkhē āmāra yōgyatāra saṅgē mila thākā cākarigulō khum̐jē bēra karō.",
        "notes": "Career research instruction with loan acronym CV.",
    },
    {
        "id": "bn_05",
        "language": "bn",
        "category": "mixed_language",
        "reference_text": "পাইথন স্ক্রিপ্টটি টেস্ট চালিয়ে যাচাই করো।",
        "english_translation": "Verify the Python script by running tests.",
        "phonetic_hint": "pā'ithana skripṭaṭi ṭēsṭa cāliyē yācā'i karō.",
        "notes": "Mixed technical terms: Python, script, test in Bengali grammar.",
    },
    {
        "id": "bn_06",
        "language": "bn",
        "category": "mixed_language",
        "reference_text": "ডকার কনটেইনারের বর্তমান স্ট্যাটাস চেক করো।",
        "english_translation": "Check the current status of the Docker container.",
        "phonetic_hint": "ḍakāra kanaṭē'inārēra bartamāna sṭyāṭāsa cēka karō.",
        "notes": "Mixed technical terms: Docker, container, status, check.",
    },
    {
        "id": "bn_07",
        "language": "bn",
        "category": "mixed_language",
        "reference_text": "গিট স্ট্যাটাস দেখে আনকমিটেড ফাইলগুলোর তালিকা দাও।",
        "english_translation": "Check git status and list uncommitted files.",
        "phonetic_hint": "giṭa sṭyāṭāsa dēkhē ānakamiṭēḍa phā'ilagulōra tālikā dā'ō.",
        "notes": "Mixed technical terms: Git, status, uncommitted files.",
    },
    {
        "id": "bn_08",
        "language": "bn",
        "category": "control_command",
        "reference_text": "এখনই সব কাজ থামাও।",
        "english_translation": "Stop all work immediately.",
        "phonetic_hint": "ēkhana'i saba kāja thāmā'ō.",
        "notes": "Emergency stop command; requires immediate bounded cancellation.",
    },
    {
        "id": "bn_09",
        "language": "bn",
        "category": "control_command",
        "reference_text": "মাইক্রোফোন মিউট করো।",
        "english_translation": "Mute the microphone.",
        "phonetic_hint": "mā'ikrōphōna mi'uṭa karō.",
        "notes": "Audio capture control command; loanwords microphone and mute.",
    },
    {
        "id": "bn_10",
        "language": "bn",
        "category": "system_query",
        "reference_text": "সিস্টেমের মেমোরি ও জিপিইউ ব্যবহার কেমন আছে?",
        "english_translation": "How are the system memory and GPU usage?",
        "phonetic_hint": "sisṭēmēra mēmōri ō jipi'i'u byabahāra kēmana āchē?",
        "notes": "Hardware telemetry query: system, memory, GPU acronym.",
    },

    # --- 10 ENGLISH REPRESENTATIVE UTTERANCES ---
    {
        "id": "en_01",
        "language": "en",
        "category": "short_query",
        "reference_text": "Hello ADIX, are you ready?",
        "english_translation": "Hello ADIX, are you ready?",
        "phonetic_hint": "hɛˈloʊ ˈeɪdɪks, ɑr ju ˈrɛdi?",
        "notes": "Standard English initiation greeting with assistant identity name.",
    },
    {
        "id": "en_02",
        "language": "en",
        "category": "short_query",
        "reference_text": "What is my current battery level?",
        "english_translation": "What is my current battery level?",
        "phonetic_hint": "wʌt ɪz maɪ ˈkɜrənt ˈbætəri ˈlɛvəl?",
        "notes": "Direct hardware query.",
    },
    {
        "id": "en_03",
        "language": "en",
        "category": "task_instruction",
        "reference_text": "Scaffold a responsive web application with dark mode.",
        "english_translation": "Scaffold a responsive web application with dark mode.",
        "phonetic_hint": "ˈskæfoʊld ə rɪˈspɑnsɪv wɛb ˌæpləˈkeɪʃən wɪð dɑrk moʊd.",
        "notes": "Autonomous WebBuilder project goal.",
    },
    {
        "id": "en_04",
        "language": "en",
        "category": "task_instruction",
        "reference_text": "Summarize this quarterly engineering architecture document.",
        "english_translation": "Summarize this quarterly engineering architecture document.",
        "phonetic_hint": "ˈsʌməˌraɪz ðɪs ˈkwɔrtərli ˌɛnʤəˈnɪrɪŋ ˈɑrkəˌtɛkʧər ˈdɑkjəmənt.",
        "notes": "Document specialist executive summary trigger.",
    },
    {
        "id": "en_05",
        "language": "en",
        "category": "task_instruction",
        "reference_text": "Draft a formal email to the hiring manager regarding the interview.",
        "english_translation": "Draft a formal email to the hiring manager regarding the interview.",
        "phonetic_hint": "dræft ə ˈfɔrməl ˈimeɪl tu ðə ˈhaɪərɪŋ ˈmænəʤər rəˈgɑrdɪŋ ði ˈɪntərˌvju.",
        "notes": "Document specialist contextual email drafting trigger.",
    },
    {
        "id": "en_06",
        "language": "en",
        "category": "mixed_language",
        "reference_text": "Run pytest on the backend and check TypeScript compilation.",
        "english_translation": "Run pytest on the backend and check TypeScript compilation.",
        "phonetic_hint": "rʌn ˈpaɪtɛst ɑn ðə ˈbækˌɛnd ænd ʧɛk ˈtaɪpˌskrɪpt ˌkɑmpəˈleɪʃən.",
        "notes": "Technical tooling names: pytest, backend, TypeScript.",
    },
    {
        "id": "en_07",
        "language": "en",
        "category": "mixed_language",
        "reference_text": "Deploy the Next.js frontend to localhost port 3000.",
        "english_translation": "Deploy the Next.js frontend to localhost port 3000.",
        "phonetic_hint": "dɪˈplɔɪ ðə nɛkst dɑt ʤeɪ ɛs ˈfrʌntˌɛnd tu ˈloʊkəlˌhoʊst pɔrt θri ˈθaʊzənd.",
        "notes": "Complex punctuation and numeric technical expression: Next.js, localhost, 3000.",
    },
    {
        "id": "en_08",
        "language": "en",
        "category": "control_command",
        "reference_text": "Stop playback immediately and silence audio.",
        "english_translation": "Stop playback immediately and silence audio.",
        "phonetic_hint": "stɑp ˈpleɪˌbæk ɪˈmidiətli ænd ˈsaɪləns ˈɔdiˌoʊ.",
        "notes": "Physical stop and audio playback interlock control.",
    },
    {
        "id": "en_09",
        "language": "en",
        "category": "control_command",
        "reference_text": "Arm the microphone for owner voice interaction.",
        "english_translation": "Arm the microphone for owner voice interaction.",
        "phonetic_hint": "ɑrm ðə ˈmaɪkrəˌfoʊn fɔr ˈoʊnər vɔɪs ˌɪntəˈrækʃən.",
        "notes": "Voice capture arming command (requires enrolled profile).",
    },
    {
        "id": "en_10",
        "language": "en",
        "category": "system_query",
        "reference_text": "Display running tasks and workspace artifact files.",
        "english_translation": "Display running tasks and workspace artifact files.",
        "phonetic_hint": "dɪˈspleɪ ˈrʌnɪŋ tæsks ænd ˈwɜrkˌspeɪs ˈɑrtəˌfækt faɪlz.",
        "notes": "Activity and task workspace inspection query.",
    },
]


def _levenshtein_distance(s1: str, s2: str) -> int:
    """Compute character Levenshtein distance."""
    if len(s1) < len(s2):
        return _levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def evaluate_transcription(reference: str, hypothesis: str) -> dict[str, Any]:
    """Compute word error rate (WER) and character error rate (CER)."""
    ref_norm = reference.strip().lower()
    hyp_norm = hypothesis.strip().lower()

    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()

    # Word match
    matched_words = sum(1 for w in hyp_words if w in ref_words)
    total_words = max(1, len(ref_words))
    wer = round(max(0.0, 1.0 - (matched_words / total_words)), 3)

    # Character match
    edit_distance = _levenshtein_distance(ref_norm, hyp_norm)
    total_chars = max(1, len(ref_norm))
    cer = round(min(1.0, edit_distance / total_chars), 3)
    accuracy = round(max(0.0, 1.0 - cer) * 100, 1)

    return {
        "reference": reference,
        "hypothesis": hypothesis,
        "word_error_rate": wer,
        "character_error_rate": cer,
        "character_accuracy_pct": accuracy,
        "verdict": "PASS" if cer <= 0.20 else "REVIEW_NEEDED",
    }


def generate_benchmark_report(
    simulated_results: dict[str, str] | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Generate the comprehensive transcript review report."""
    results = simulated_results or {}
    evaluated_cases = []

    for item in BENCHMARK_UTTERANCES:
        case_id = item["id"]
        ref = item["reference_text"]
        hyp = results.get(case_id)
        metrics = evaluate_transcription(ref, hyp) if hyp is not None else {
            "reference": ref, "hypothesis": "", "word_error_rate": None,
            "character_error_rate": None, "character_accuracy_pct": None,
            "verdict": "NOT_EVALUATED",
        }

        evaluated_cases.append({
            "id": case_id,
            "language": item["language"],
            "category": item["category"],
            "english_translation": item["english_translation"],
            "notes": item["notes"],
            **metrics,
        })

    bn_cases = [c for c in evaluated_cases if c["language"] == "bn"]
    en_cases = [c for c in evaluated_cases if c["language"] == "en"]
    mixed_cases = [c for c in evaluated_cases if c["category"] == "mixed_language"]
    short_cases = [c for c in evaluated_cases if c["category"] == "short_query"]

    def mean_accuracy(cases):
        measured = [case["character_accuracy_pct"] for case in cases if case["character_accuracy_pct"] is not None]
        return round(sum(measured) / len(measured), 1) if measured else None

    bn_avg_acc = mean_accuracy(bn_cases)
    en_avg_acc = mean_accuracy(en_cases)
    mixed_avg_acc = mean_accuracy(mixed_cases)
    evaluated_count = sum(case["hypothesis"] is not None and case["verdict"] != "NOT_EVALUATED" for case in evaluated_cases)

    report = {
        "title": "ADIX Bilingual Speech Transcript Review Benchmark",
        "date": datetime.now(timezone.utc).date().isoformat(),
        "evidence_kind": "simulated_text" if simulated_results is not None else "reference_corpus",
        "acceptance_gate": "Documatiation.md Section 15 Line 574",
        "summary": {
            "total_cases": len(evaluated_cases),
            "evaluated_cases": evaluated_count,
            "bengali_cases": len(bn_cases),
            "english_cases": len(en_cases),
            "short_queries_count": len(short_cases),
            "mixed_language_cases_count": len(mixed_cases),
            "bengali_mean_accuracy_pct": bn_avg_acc,
            "english_mean_accuracy_pct": en_avg_acc,
            "mixed_language_accuracy_pct": mixed_avg_acc,
            "overall_status": "SIMULATED TEXT COMPARISON · NOT MICROPHONE ACCEPTANCE" if evaluated_count else "NOT EVALUATED · NO RECORDED TRANSCRIPTS",
        },
        "findings": {
            "coverage": "Reference phrases and optional simulated text comparisons only. No microphone recording, recognizer inference, duration or acoustic quality is measured by this function.",
        },
        "cases": evaluated_cases,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    return report
