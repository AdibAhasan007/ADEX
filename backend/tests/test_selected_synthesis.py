import hashlib
import io
import json
import wave

import pytest

from adix.speech import bengali, selected, worker


def wav():
    target = io.BytesIO()
    with wave.open(target, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes((b"\x10\x10\xf0\xef") * 8000)
    return target.getvalue()


@pytest.mark.parametrize(
    "gender,english,bn", [("male", "am_puck", "Tapan"), ("female", "af_heart", "Rashmi")]
)
def test_selected_synthesis_uses_the_approved_pairs(monkeypatch, gender, english, bn):
    calls = []
    monkeypatch.setattr(
        selected, "synthesize_english", lambda text, **kw: calls.append(kw) or wav()
    )
    monkeypatch.setattr(
        selected, "synthesize_bengali", lambda text, **kw: calls.append(kw) or wav()
    )
    data, label = selected.synthesize_selected("Public fixed phrase", "en", gender)
    assert data == wav() and calls[-1]["voice"] == english and calls[-1]["speed"] == 1.0
    assert ("Puck" if gender == "male" else "Heart") in label
    data, label = selected.synthesize_selected("বাংলা", "bn", gender)
    assert data == wav() and calls[-1]["speaker"] == bn and bn in label
    with pytest.raises(ValueError):
        selected.synthesize_selected("hello", "en", "../voice")


def test_bengali_rejects_bad_requests_before_loading_any_model():
    for text, speaker in [("", "Tapan"), ("x" * 301, "Rashmi"), ("বাংলা", "Heart")]:
        with pytest.raises(ValueError):
            bengali.synthesize_bengali(text, speaker=speaker)


def test_changed_bengali_asset_is_rejected_even_after_validation(tmp_path, monkeypatch):
    data = b"original"
    monkeypatch.setattr(
        bengali, "FILES", {"model.safetensors": (len(data), hashlib.sha256(data).hexdigest())}
    )
    path = tmp_path / "model.safetensors"
    assert bengali.validate_assets(tmp_path) is False
    path.write_bytes(data)
    assert bengali.validate_assets(tmp_path) is True
    path.write_bytes(b"corrupted")
    assert bengali.validate_assets(tmp_path) is False


def test_worker_keeps_library_noise_out_of_its_json_report(tmp_path, monkeypatch, capsys):
    events = []
    monkeypatch.setattr(worker, "validate_weights", lambda path: True)
    monkeypatch.setattr(worker.sys, "argv", ["worker", str(tmp_path), "female"])

    class Transcriber:
        def __init__(self, path):
            events.append("transcriber")
            print("Library initialization noise")

        def transcribe(self, data, language):
            return {"text": "test", "elapsed_seconds": 0.1}

    monkeypatch.setattr(worker, "LocalTranscriber", Transcriber)

    def synthesize(text, lang, gender):
        events.append("synthesis")
        return wav(), gender

    monkeypatch.setattr(worker, "synthesize_selected", synthesize)
    worker.main()
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert [r["voice_profile"] for r in report["results"]] == ["female"] * 2
    assert "Library initialization noise" in captured.err
    assert events[0] == "synthesis"
    assert report.get("recognition_model") == worker.MODEL_LABEL
    assert report.get("recognition_revision") == worker.REVISION
