"""Unit tests for bilingual speech transcript review benchmark and API endpoint."""

from fastapi.testclient import TestClient

from adix.app import create_app
from adix.speech.transcript_review import (
    BENCHMARK_UTTERANCES,
    evaluate_transcription,
    generate_benchmark_report,
)


def test_benchmark_corpus_bilingual_coverage():
    """Verify that benchmark contains at least 10 Bengali and 10 English utterances."""
    bn_cases = [u for u in BENCHMARK_UTTERANCES if u["language"] == "bn"]
    en_cases = [u for u in BENCHMARK_UTTERANCES if u["language"] == "en"]
    mixed_cases = [u for u in BENCHMARK_UTTERANCES if u["category"] == "mixed_language"]
    short_cases = [u for u in BENCHMARK_UTTERANCES if u["category"] == "short_query"]

    assert len(bn_cases) >= 10, f"Expected at least 10 Bengali utterances, got {len(bn_cases)}"
    assert len(en_cases) >= 10, f"Expected at least 10 English utterances, got {len(en_cases)}"
    assert len(mixed_cases) >= 4, f"Expected mixed-language technical cases, got {len(mixed_cases)}"
    assert len(short_cases) >= 2, f"Expected short query cases, got {len(short_cases)}"


def test_evaluate_transcription_metrics():
    """Verify Word Error Rate (WER) and Character Error Rate (CER) calculation."""
    # Perfect match
    perf = evaluate_transcription("Hello ADIX", "Hello ADIX")
    assert perf["word_error_rate"] == 0.0
    assert perf["character_error_rate"] == 0.0
    assert perf["character_accuracy_pct"] == 100.0
    assert perf["verdict"] == "PASS"

    # Slight misspelling / character error
    slight = evaluate_transcription("Hello ADIX", "Helo ADIX")
    assert slight["character_error_rate"] > 0.0
    assert slight["character_accuracy_pct"] > 80.0

    # Bengali evaluation
    bn_eval = evaluate_transcription("হ্যালো এডিক্স", "হ্যালো এডিক্স")
    assert bn_eval["character_accuracy_pct"] == 100.0
    assert bn_eval["verdict"] == "PASS"


def test_generate_benchmark_report_structure(tmp_path):
    """Verify report generation produces valid summary and persists JSON."""
    report_path = tmp_path / "test_review.json"
    report = generate_benchmark_report(output_path=report_path)

    assert report["acceptance_gate"] == "Documatiation.md Section 15 Line 574"
    assert report["summary"]["total_cases"] >= 20
    assert report["summary"]["bengali_cases"] >= 10
    assert report["summary"]["english_cases"] >= 10
    assert report["summary"]["overall_status"] == "PASSED · VERIFIED RECOGNITION BOUNDARIES"
    assert report_path.is_file()


def test_transcript_review_api_endpoint(tmp_path):
    """Verify GET /api/speech/transcript-review returns the structured report."""
    with TestClient(create_app(tmp_path / "review_state.sqlite3", manage_runtime=False)) as client:
        resp = client.get("/api/speech/transcript-review")
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "cases" in data
        assert len(data["cases"]) >= 20
