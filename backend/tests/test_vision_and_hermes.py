from fastapi.testclient import TestClient
from adix.specialists.hermes import HermesMemoryEvaluator
from adix.app import create_app


def test_hermes_evaluator_extracts_facts():
    # 1. Location in English & Bengali
    en_loc = HermesMemoryEvaluator.evaluate_utterance("I live in Sylhet near the tea gardens.")
    assert len(en_loc) == 1
    assert en_loc[0]["key"] == "adib_location"
    assert "Sylhet" in en_loc[0]["fact"]

    bn_loc = HermesMemoryEvaluator.evaluate_utterance("আমি থাকি ঢাকা শহরে")
    assert len(bn_loc) == 1
    assert bn_loc[0]["key"] == "adib_location"
    assert "ঢাকা" in bn_loc[0]["fact"]

    # 2. Occupation
    occ = HermesMemoryEvaluator.evaluate_utterance("I work as a Full Stack AI Engineer")
    assert len(occ) == 1
    assert occ[0]["key"] == "adib_role"
    assert "Full Stack AI Engineer" in occ[0]["fact"]

    # 3. Preference
    pref = HermesMemoryEvaluator.evaluate_utterance("আমার পছন্দের খাবার হলো কাচ্চি বিরিয়ানি")
    assert len(pref) == 1
    assert "pref_" in pref[0]["key"]
    assert "কাচ্চি" in pref[0]["fact"]

    # 4. Explicit note
    note = HermesMemoryEvaluator.evaluate_utterance("মনে রেখো আগামীকাল সকাল ১০টায় মিটিং আছে")
    assert len(note) == 1
    assert note[0]["key"].startswith("note_")
    assert "মিটিং" in note[0]["fact"]


def test_vision_analyze_api_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path))
    db_path = tmp_path / "test_state.sqlite3"
    app = create_app(database=db_path)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        async def mock_generate(messages):
            return {"text": "Yes Adib, the camera feed displays an active desk workspace with technical diagrams."}

        monkeypatch.setattr(app.state.ai.model, "generate", mock_generate)

        # 1x1 dummy image
        dummy_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

        res = client.post(
            "/api/vision/analyze",
            headers=headers,
            json={
                "image_base64": dummy_b64,
                "source": "camera",
                "prompt": "What do you see?",
                "language": "en",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "Yes Adib" in data["text"]
        assert "desk workspace" in data["text"]
        assert data["source"] == "camera"
        assert any(m["name"] == "camera_vision" for m in data["modules"])


def test_vision_analyze_screen_source(tmp_path, monkeypatch):
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path))
    db_path = tmp_path / "test_state.sqlite3"
    app = create_app(database=db_path)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        async def mock_generate(messages):
            return {"text": "Yes Adib, the desktop screen displays code editor and terminal windows."}

        monkeypatch.setattr(app.state.ai.model, "generate", mock_generate)

        res = client.post(
            "/api/vision/analyze",
            headers=headers,
            json={
                "source": "screen",
                "prompt": "Analyze desktop",
                "language": "en",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["source"] == "screen"
        assert "terminal" in data["text"]
        assert any(m["name"] == "screen_vision" for m in data["modules"])


def test_vision_analyze_disconnected_model_fails_honestly(tmp_path, monkeypatch):
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path))
    db_path = tmp_path / "test_state.sqlite3"
    app = create_app(database=db_path)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        async def failing_generate(messages):
            raise TimeoutError("Vision inference model timed out.")

        monkeypatch.setattr(app.state.ai.model, "generate", failing_generate)

        dummy_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        res = client.post(
            "/api/vision/analyze",
            headers=headers,
            json={
                "image_base64": dummy_b64,
                "source": "camera",
                "prompt": "What do you see?",
                "language": "en",
            },
        )
        # Must fail honestly with 503 instead of fabricating a canned observation!
        assert res.status_code == 503
        assert "cannot be fabricated" in res.json()["detail"]

