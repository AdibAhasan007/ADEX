import json
import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.speech import engines, selected
from adix.store import Store


def test_hindi_setting_is_rejected_but_supported_languages_still_save(tmp_path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as client:
        token = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        response = client.patch("/api/settings", headers=token, json={"language": "hi"})
        assert response.status_code == 422
        for language in ("bn", "en", "auto"):
            response = client.patch("/api/settings", headers=token, json={"language": language})
            assert response.status_code == 200 and response.json()["language"] == language
        assert client.get("/api/snapshot").json()["voice"]["capturing"] is False


def test_saved_hindi_preference_migrates_to_auto_without_changing_other_preferences(tmp_path):
    path = tmp_path / "state.sqlite3"
    old = Store(path)
    old.update_settings({"language": "hi", "voice_gender": "female", "glow": 0.4})
    current = Store(path)
    assert current.settings()["language"] == "auto"
    assert current.settings()["voice_gender"] == "female"
    assert current.settings()["glow"] == 0.4
    with sqlite3.connect(path) as db:
        assert (
            json.loads(db.execute("SELECT value FROM settings WHERE key='language'").fetchone()[0])
            == "auto"
        )


def test_legacy_hindi_rows_and_audio_are_not_served_in_current_diagnostics(tmp_path):
    root = tmp_path / "speech"
    root.mkdir()
    run_id = str(uuid.uuid4())
    rows = [{"id": language} for language in ("bn", "en", "hi")]
    (root / "checks.json").write_text(
        json.dumps({"state": "completed", "id": run_id, "results": rows})
    )
    directory = root / "previews" / run_id
    directory.mkdir(parents=True)
    (directory / "hi.wav").write_bytes(b"legacy public sample")
    (tmp_path / "local-ai-checks.json").write_text(
        json.dumps({"state": "completed", "id": "old", "results": [*rows, {"id": "code"}]})
    )
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as client:
        snapshot = client.get("/api/snapshot").json()
        assert [r["id"] for r in snapshot["speech"]["check"]["results"]] == ["bn", "en"]
        assert [r["id"] for r in snapshot["ai"]["check"]["results"]] == ["bn", "en", "code"]
        assert client.get(f"/api/speech/audio/{run_id}/hi").status_code == 404
    # Historical diagnostics are not rewritten or removed just to hide an unsupported row.
    assert (directory / "hi.wav").is_file()


def test_hindi_cannot_reach_synthesis_or_transcription():
    with pytest.raises(ValueError, match="Unsupported"):
        selected.synthesize_selected("नमस्ते", "hi", "male")
    with pytest.raises(ValueError):
        engines.synthesize("नमस्ते", "hi")
    transcriber = object.__new__(engines.LocalTranscriber)
    with pytest.raises(ValueError, match="Unsupported"):
        transcriber.transcribe(b"not audio", "hi")
