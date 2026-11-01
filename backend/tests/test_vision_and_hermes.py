# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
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
    app = create_app(database=db_path, allow_test_bypass=True)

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
    app = create_app(database=db_path, allow_test_bypass=True)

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
    app = create_app(database=db_path, allow_test_bypass=True)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        async def failing_generate(messages):
            raise TimeoutError("Vision inference model timed out.")

        monkeypatch.setattr(app.state.ai.model, "generate", failing_generate)

        import httpx

        async def failing_ollama_post(*args, **kwargs):
            raise httpx.ConnectError("Ollama disconnected")

        monkeypatch.setattr(httpx.AsyncClient, "post", failing_ollama_post)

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


def test_voice_interaction_screen_vision_query(tmp_path, monkeypatch):
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path))
    db_path = tmp_path / "test_state.sqlite3"
    app = create_app(database=db_path, allow_test_bypass=True)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {
            "X-Adix-Token": token,
            "X-Test-Bypass-Owner": "true",
        }
        monkeypatch.setattr(app.state.owner_profile, "is_enrolled", lambda: True)
        monkeypatch.setattr(app.state.owner_profile, "get_embeddings", lambda: [[0.1] * 192])

        monkeypatch.setattr(
            app.state.screen,
            "capture_screen",
            lambda max_dim=1280: {
                "success": True,
                "data_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
            },
        )

        class MockProviderResponse:
            text = "Yes Adib, your screen shows VS Code with Python files open."

        class MockRouter:
            async def generate(self, *args, **kwargs):
                return MockProviderResponse()

        app.state.ai_router = MockRouter()
        app.state.ai_settings.mode = "cloud_only"

        class MockSpeechEvidence:
            def __init__(self, p):
                self.path = p

        class MockSpeechRouter:
            def select(self, *args, **kwargs):
                return "mock_selection"

            async def synthesize(self, text, selection, output_path, deadline):
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(b"RIFF" + b"\x00" * 100)
                return MockSpeechEvidence(output_path)

            def validate_evidence(self, *args, **kwargs):
                return True

            async def close(self):
                pass

        app.state.speech_router = MockSpeechRouter()

        res = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={
                "text": "আমার স্ক্রিন দেখে বলো কী সমস্যা",
                "language": "bn",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["verified"] is True
        assert any(m["name"] == "vision_analyze" for m in data["assistant_message"]["modules"])
        assert "VS Code" in data["assistant_message"]["text"]
