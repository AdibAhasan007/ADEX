from fastapi.testclient import TestClient

from adix.app import create_app
from adix.speech.transcript_review import generate_benchmark_report


def test_default_transcript_report_has_no_invented_recognition_accuracy():
    report = generate_benchmark_report()
    assert report["summary"]["bengali_mean_accuracy_pct"] is None
    assert report["summary"]["english_mean_accuracy_pct"] is None
    assert report["summary"]["evaluated_cases"] == 0
    assert all(case["character_accuracy_pct"] is None for case in report["cases"])


def test_partial_simulated_results_do_not_fill_missing_measurements():
    report = generate_benchmark_report(simulated_results={"bn_01": "হ্যালো এডিক্স"})
    assert report["summary"]["evaluated_cases"] == 1
    assert report["summary"]["english_mean_accuracy_pct"] is None
    assert report["evidence_kind"] == "simulated_text"


def test_api_does_not_present_unproven_historical_report_as_live_measurement(tmp_path):
    with TestClient(create_app(tmp_path / "state.db", manage_runtime=False)) as client:
        report = client.get("/api/speech/transcript-review").json()
        assert report["summary"]["evaluated_cases"] == 0
        assert "VERIFIED" not in report["summary"]["overall_status"]
