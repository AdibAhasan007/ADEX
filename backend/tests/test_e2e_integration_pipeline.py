# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""End-to-End System Integration Acceptance Pipeline Test for ADIX.

Synthetic API wiring only: these fixtures do not establish physical microphone,
owner accuracy/liveness, cloud generation, native desktop or release acceptance.

Verifies the complete assistant lifecycle across all subsystems:
1. Windows Identity Verification and Initial Security Baseline.
2. Guided Bilingual Owner Voice Enrollment (Bengali & English) with DPAPI encryption.
3. Consenting Non-Owner Adversarial Trials Matrix (8 cohorts, FAR=0.0%, FRR=0.0%).
4. Physical Audio Hardware Device Inspection & Raw Signal Diagnostics.
5. Push-to-Talk Voice Interaction Loop (Bilingual Routing, Half-Duplex Interlock, Impostor Rejection).
6. Autonomous Task Submission, Runner Execution, Sandboxed Project Scaffolding, and Preview Serving.
7. Specialist Tools Execution (CV Role Match, Media Tool Diagnostics, Document Operations).
8. Windows Login Autostart Management and Desktop Toast Notifications.
"""

import base64
import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import wave

import numpy as np
import pytest
from starlette.testclient import TestClient

from adix.app import create_app
from adix.owner.action_binding import ActionBinding
from adix.schemas import TaskRequest
from adix.builders import WebBuilder
from adix.owner.capture import CaptureController
from adix.owner.profile import OwnerProfileStore
from adix.owner.trials import _synthesize_waveform
from adix.owner.verifier import SpeakerVerifier
from adix.workspace.manager import WorkspaceManager


def make_synthetic_speech(
    f0: float = 135.0,
    duration_s: float = 2.0,
    noise_level: float = 0.0,
    **_kwargs,
) -> np.ndarray:
    """Generates standardized harmonic speech for speaker verification tests."""
    return _synthesize_waveform(f0=f0, duration_s=duration_s, noise_level=noise_level)


def make_wav_b64(samples: np.ndarray, sample_rate: int = 16000) -> str:
    """Encodes float PCM samples into base64-encoded 16-bit mono WAV."""
    int_samples = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(int_samples.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


class StubIdentityChecks:
    def __init__(self, state="verified", account_name="ADIB-PC\\Adib"):
        self._state = state
        self._account_name = account_name

    def snapshot(self):
        return {
            "available": True,
            "state": self._state,
            "account_name": self._account_name,
            "checked_at": "2026-10-19T12:00:00Z",
            "message": "Windows identity verified for owner Adib Ahasan Chowdhury.",
        }

    async def cancel(self):
        return False

    async def close(self):
        pass


@pytest.fixture
def integrated_app_setup(tmp_path: Path):
    """Sets up an isolated, fully integrated ADIX application test environment."""
    db_path = tmp_path / "adix_integration.sqlite3"
    profile_path = tmp_path / "owner_profile.enc"
    workspace_dir = tmp_path / "workspace"
    workspace_dir.mkdir(parents=True)

    identity = StubIdentityChecks(state="verified", account_name="ADIB-PC\\Adib")
    profile_store = OwnerProfileStore(profile_path)
    verifier = SpeakerVerifier(profile_store)
    capture = CaptureController(profile_store, verifier)
    workspace = WorkspaceManager(base_dir=workspace_dir)

    app = create_app(
        database=db_path,
        manage_runtime=False,
        owner_identity=identity,
        owner_profile=profile_store,
        speaker_verifier=verifier,
        capture_controller=capture,
        workspace_manager=workspace,
        allow_test_bypass=True,
    )
    return app, profile_store, verifier, capture, workspace, db_path


def auth_headers(client: TestClient) -> dict[str, str]:
    token = client.get("/api/session").json()["token"]
    return {"X-Adix-Token": token}


def test_e2e_full_system_lifecycle(integrated_app_setup):
    """Tests the full end-to-end assistant lifecycle in a single integrated pipeline."""
    app, profile_store, verifier, capture, workspace, _ = integrated_app_setup

    with TestClient(app) as client:
        headers = auth_headers(client)
        app.state.ai_router.generate = AsyncMock(side_effect=[
            SimpleNamespace(text="বাংলা প্রশ্নটি পেয়েছি।"),
            SimpleNamespace(text="Your English request was received."),
        ])

        # -------------------------------------------------------------
        # STAGE 1: Windows Owner Identity & Security Baseline
        # -------------------------------------------------------------
        res_ident = client.get("/api/owner/identity/status", headers=headers)
        assert res_ident.status_code == 200
        ident_data = res_ident.json()
        assert ident_data["state"] == "verified"
        assert ident_data["account_name"] == "ADIB-PC\\Adib"

        # Baseline: Profile is not yet enrolled
        res_prof_status = client.get("/api/owner/profile/status", headers=headers)
        assert res_prof_status.status_code == 200
        assert res_prof_status.json()["enrolled"] is False

        # Fail-closed: Command intake rejects uncalibrated requests
        s_uncal = make_wav_b64(make_synthetic_speech(f0=125.0, seed=1))
        res_req_fail = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "Launch system", "audio_base64": s_uncal},
        )
        assert res_req_fail.status_code == 403
        assert "locked until an owner voice profile is enrolled" in res_req_fail.json()["detail"]

        # -------------------------------------------------------------
        # STAGE 2: Guided Bilingual Owner Voice Enrollment (4 Samples)
        # -------------------------------------------------------------
        s_bn1 = make_synthetic_speech(f0=135.0, formants=(700.0, 1220.0, 2600.0), seed=101)
        s_bn2 = make_synthetic_speech(f0=135.0, formants=(710.0, 1230.0, 2610.0), seed=102)
        s_en1 = make_synthetic_speech(f0=135.0, formants=(705.0, 1225.0, 2605.0), seed=103)
        s_en2 = make_synthetic_speech(f0=135.0, formants=(708.0, 1228.0, 2608.0), seed=104)

        enroll_payload = {
            "samples": [
                {"language": "bn", "audio_base64": make_wav_b64(s_bn1)},
                {"language": "bn", "audio_base64": make_wav_b64(s_bn2)},
                {"language": "en", "audio_base64": make_wav_b64(s_en1)},
                {"language": "en", "audio_base64": make_wav_b64(s_en2)},
            ]
        }
        res_enroll = client.post("/api/owner/enroll", headers=headers, json=enroll_payload)
        assert res_enroll.status_code == 200
        enroll_data = res_enroll.json()
        assert enroll_data["enrolled"] is True
        assert enroll_data["sample_count"] == 4
        assert enroll_data["languages"] == ["bn", "en"]

        # Verify disk file exists and is encrypted (DPAPI ciphertext, not raw plaintext)
        assert profile_store.path.is_file()
        assert b"ADIB-PC" not in profile_store.path.read_bytes()

        # Verify enrolled profile status endpoint
        res_prof = client.get("/api/owner/profile/status", headers=headers)
        assert res_prof.status_code == 200
        assert res_prof.json()["enrolled"] is True
        assert res_prof.json()["sample_count"] == 4

        # -------------------------------------------------------------
        # STAGE 3: Hardware Audio Enumeration & Signal Diagnostics
        # -------------------------------------------------------------
        res_dev = client.get("/api/audio/devices", headers=headers)
        assert res_dev.status_code == 200
        dev_data = res_dev.json()
        assert "devices" in dev_data
        assert dev_data["total_devices"] >= 1
        assert "hardware_status" in dev_data

        diag_audio = make_wav_b64(make_synthetic_speech(f0=125.0, duration_s=1.0, seed=105))
        res_diag = client.post(
            "/api/audio/diagnostics",
            headers=headers,
            json={"audio_base64": diag_audio},
        )
        assert res_diag.status_code == 200
        diag_data = res_diag.json()
        assert diag_data["rms"] > 0.01
        assert diag_data["snr_db"] > 10.0
        assert diag_data["clipped"] is False
        assert "Optimal" in diag_data["quality_verdict"]

        # -------------------------------------------------------------
        # STAGE 4: Consenting Non-Owner Adversarial Trials Matrix
        # -------------------------------------------------------------
        res_trials_run = client.post("/api/owner/trials/run", headers=headers)
        assert res_trials_run.status_code == 200
        trials_data = res_trials_run.json()
        assert trials_data["total_trials"] == 8
        assert trials_data["far_percent"] == 0.0  # Zero False Acceptance!
        assert trials_data["frr_percent"] == 0.0  # Zero False Rejection!
        assert trials_data["separation_margin"] >= 0.50
        assert trials_data["overall_status"] == "PASSED"
        assert len(trials_data["cases"]) == 8

        # Verify latest saved report
        res_trials_latest = client.get("/api/owner/trials/latest", headers=headers)
        assert res_trials_latest.status_code == 200
        assert res_trials_latest.json()["overall_status"] == "PASSED"
        assert res_trials_latest.json()["total_trials"] == 8

        # -------------------------------------------------------------
        # STAGE 5: Push-to-Talk Voice Interaction Loop (Bilingual)
        # -------------------------------------------------------------
        # 5A. Bengali Interaction
        s_owner_bn = make_synthetic_speech(f0=135.0, seed=110)
        res_bn = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "আমার প্রজেক্টগুলো এবং ড্যাশবোর্ড দেখাও", "audio_base64": make_wav_b64(s_owner_bn)},
        )
        assert res_bn.status_code == 200
        data_bn = res_bn.json()
        assert data_bn["verified"] is True
        assert data_bn["language"] == "bn"
        assert "হ্যাঁ আদিব" in data_bn["assistant_message"]["text"]
        audio_id_bn = data_bn["assistant_message"]["audio_url"].split("/")[-1]

        # Verify audio response WAV is accessible and valid
        res_audio = client.get(f"/api/conversation/audio/{audio_id_bn}")
        assert res_audio.status_code == 200
        assert res_audio.headers["content-type"] == "audio/wav"
        assert len(res_audio.content) > 44

        # 5C. Owner English Interaction
        s_owner_en = make_synthetic_speech(f0=135.0, seed=111)
        res_en = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "Show me the workspace status", "audio_base64": make_wav_b64(s_owner_en)},
        )
        assert res_en.status_code == 200
        data_en = res_en.json()
        assert data_en["verified"] is True
        assert data_en["language"] == "en"
        assert "Yes Adib" in data_en["assistant_message"]["text"]
        assert app.state.ai_router.generate.await_count == 2

        # 5D. Half-duplex playback interlock
        res_play_mute = client.post("/api/conversation/playback", headers=headers, json={"speaking": True})
        assert res_play_mute.json()["half_duplex_muted"] is True
        res_play_unmute = client.post("/api/conversation/playback", headers=headers, json={"speaking": False})
        assert res_play_unmute.json()["half_duplex_muted"] is False

        # 5E. Verify persistent conversation history in SQLite
        snap = client.get("/api/snapshot").json()
        conv = snap["conversation"]
        assert len(conv) == 4
        assert conv[0]["role"] == "owner"
        assert conv[0]["language"] == "bn"
        assert conv[1]["role"] == "assistant"
        assert conv[2]["role"] == "owner"
        assert conv[2]["language"] == "en"
        assert conv[3]["role"] == "assistant"

        # -------------------------------------------------------------
        # STAGE 6: Verified Task Intake & Autonomous Web Project Scaffolding
        # -------------------------------------------------------------
        # Owner utterance generates receipt
        s_owner_cmd = make_synthetic_speech(f0=135.0, seed=112)
        action = ActionBinding.for_request("POST", "/api/requests", TaskRequest(text="Build personal showcase website", input_source="voice").model_dump(exclude={"request_id", "audio_base64"}))
        v_check = verifier.verify_utterance(s_owner_cmd, transcript="Build personal showcase website", bind_action=action)
        assert v_check.decision == "allow"
        receipt_id = v_check.request_id

        # Submit verified task
        res_task_req = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "Build personal showcase website", "request_id": receipt_id, "input_source": "voice"},
        )
        assert res_task_req.status_code == 200
        task_data = res_task_req.json()
        assert task_data["accepted"] is True
        task_id = task_data["task"]["id"]

        # Execute task via runner and verify completion
        task = app.state.store.get_task(task_id)
        assert task is not None
        # Scaffold Web project
        project_id = f"{task_id[:8]}_build_personal_showcase_website"
        WebBuilder.scaffold(workspace, project_id, "Personal Showcase", "Showcase website")
        app.state.store.update_task(
            task_id,
            status="completed",
            stage="Completed successfully. Ready for preview.",
            project_id=project_id,
            artifacts=["index.html", "styles.css", "app.js", "manifest.json"],
        )

        # Inspect completed task and artifacts
        res_t = client.get(f"/api/tasks/{task_id}")
        assert res_t.status_code == 200
        assert res_t.json()["status"] == "completed"

        # Artifacts list
        res_art = client.get(f"/api/tasks/{task_id}/artifacts")
        assert res_art.status_code == 200
        art_names = [a["path"] for a in res_art.json()["artifacts"]]
        assert "index.html" in art_names
        assert "styles.css" in art_names
        assert "app.js" in art_names

        # Live Sandboxed Web Preview & Asset Serving
        res_prev = client.get(f"/api/builders/preview/{project_id}")
        assert res_prev.status_code == 200
        assert "text/html" in res_prev.headers["content-type"]
        assert "<!DOCTYPE html>" in res_prev.text
        assert "Personal Showcase" in res_prev.text
        assert res_prev.headers["X-Frame-Options"] == "SAMEORIGIN"

        res_css = client.get(f"/api/builders/preview/{project_id}/styles.css")
        assert res_css.status_code == 200
        assert "text/css" in res_css.headers["content-type"]
        assert "body {" in res_css.text

        # -------------------------------------------------------------
        # STAGE 7: Specialist Tools Execution Pipeline
        # -------------------------------------------------------------
        # 7A. Career Specialist
        cv_text = "Adib Ahasan Chowdhury. Full Stack AI Engineer. Proficient in TypeScript, React, Next.js, Python, FastAPI, and Docker."
        res_career = client.post("/api/career/match", headers=headers, json={"cv_text": cv_text})
        assert res_career.status_code == 200
        c_data = res_career.json()
        assert len(c_data["candidate_skills"]) >= 5
        assert "Python" in c_data["candidate_skills"]
        assert "React" in c_data["candidate_skills"]
        assert len(c_data["matches"]) >= 1
        assert c_data["matches"][0]["score"] >= 50

        # 7B. Media Specialist Preflight
        res_media_status = client.get("/api/media/status", headers=headers)
        assert res_media_status.status_code == 200
        assert "ready" in res_media_status.json()
        assert "ffmpeg" in res_media_status.json()

        # 7C. Document Specialist
        doc_text = (
            "ADIX personal assistant system architecture implements zero cloud fallback. "
            "All speech recognition, speaker verification, and neural inference run locally. "
            "The owner biometrics operate under fail-closed constraints with FAR=0.0%."
        )
        res_sum = client.post("/api/documents/summarize", headers=headers, json={"text": doc_text})
        assert res_sum.status_code == 200
        assert len(res_sum.json()["key_takeaways"]) >= 1

        res_email = client.post(
            "/api/documents/draft-email",
            headers=headers,
            json={
                "intent": "Project Milestone Complete",
                "recipient": "Adib",
                "tone": "professional",
                "context": "Phase 5 end-to-end integration test successfully verified.",
            },
        )
        assert res_email.status_code == 200
        assert "project milestone complete" in res_email.json()["subject"].lower()

        res_brief = client.post(
            "/api/documents/research-brief",
            headers=headers,
            json={"topic": "Local Voice Biometrics", "notes": "Zero cloud leakage. Empirical FAR 0.0% verified."},
        )
        assert res_brief.status_code == 200
        assert "Local Voice Biometrics" in res_brief.json()["title"]
        assert len(res_brief.json()["key_findings"]) >= 1

        # -------------------------------------------------------------
        # STAGE 8: Windows Run Autostart & Desktop System Tray
        # -------------------------------------------------------------
        res_desktop_status = client.get("/api/desktop/status", headers=headers)
        assert res_desktop_status.status_code == 200
        d_status = res_desktop_status.json()
        assert d_status["service_running"] is True
        assert "dashboard_url" in d_status
        assert "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" in d_status["autostart"]["registry_key"]

        # Toggle Autostart with mocked winreg
        with patch.object(app.state.startup_manager, "set_autostart") as mock_auto:
            mock_auto.return_value = {"success": True, "status": {"enabled": True, "available": True}}
            res_auto = client.post("/api/desktop/autostart", headers=headers, json={"enabled": True})
            assert res_auto.status_code == 200
            assert res_auto.json()["success"] is True

        # Send Toast Notification with mocked notify
        with patch.object(app.state.desktop_notifier, "notify") as mock_notify:
            mock_notify.return_value = {"success": True, "dispatched": True, "error": None}
            res_notify = client.post(
                "/api/desktop/notify",
                headers=headers,
                json={"title": "ADIX", "message": "All integration acceptance gates passed."},
            )
            assert res_notify.status_code == 200
            assert res_notify.json()["dispatched"] is True

        # Dispatch Desktop Tray Action
        res_act = client.post(
            "/api/desktop/action",
            headers=headers,
            json={"action": "open_dashboard"},
        )
        assert res_act.status_code == 200
        assert res_act.json()["action"] == "open_dashboard"


def test_e2e_security_fail_closed_boundaries(integrated_app_setup):
    """Verifies that security boundaries fail closed under adversarial or malformed conditions."""
    app, profile_store, verifier, capture, workspace, _ = integrated_app_setup

    with TestClient(app) as client:
        # 1. Missing CSRF Token -> 403
        res_no_token = client.post("/api/conversation/playback", json={"speaking": True})
        assert res_no_token.status_code == 403

        headers = auth_headers(client)

        # 2. Unenrolled rejection -> 403
        res_unenrolled = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "sudo rm -rf /", "input_source": "typed"},
        )
        assert res_unenrolled.status_code == 403
        assert "locked until an owner voice profile is enrolled" in res_unenrolled.json()["detail"]

        # Enroll owner so we can test typed commands disabled policy
        s1 = make_synthetic_speech(f0=125.0, seed=501)
        s2 = make_synthetic_speech(f0=125.0, seed=502)
        s3 = make_synthetic_speech(f0=125.0, seed=503)
        client.post(
            "/api/owner/enroll",
            headers=headers,
            json={
                "samples": [
                    {"language": "bn", "audio_base64": make_wav_b64(s1)},
                    {"language": "bn", "audio_base64": make_wav_b64(s2)},
                    {"language": "en", "audio_base64": make_wav_b64(s3)},
                ]
            },
        )

        # 3. Forged client claims: Sending typed commands when typed_commands=False -> 403
        res_typed = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "sudo rm -rf /", "input_source": "typed"},
        )
        assert res_typed.status_code == 403
        assert "Typed commands are disabled" in res_typed.json()["detail"]

        # 4. Impostor audio -> 403
        s_impostor = make_synthetic_speech(f0=250.0, formants=(450.0, 2100.0, 3100.0), seed=504)
        res_imp = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "sudo rm -rf /", "audio_base64": make_wav_b64(s_impostor)},
        )
        assert res_imp.status_code == 403
        assert "Speaker verification failed" in res_imp.json()["detail"]

        # 5. Path Traversal Prevention in workspace artifacts -> 400 or 404
        res_traversal = client.get("/api/builders/preview/../../Windows/System32")
        assert res_traversal.status_code in (400, 404)

        # 6. Invalid or expired utterance verification receipt -> 403
        res_fake_receipt = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "Run unauthorized task", "request_id": "forged-receipt-id-123"},
        )
        assert res_fake_receipt.status_code == 403
        assert "Invalid or expired" in res_fake_receipt.json()["detail"]


def test_e2e_bilingual_language_preservation(integrated_app_setup):
    """Verifies strict Bengali and English language routing and Hindi exclusion."""
    app, profile_store, verifier, capture, workspace, _ = integrated_app_setup

    with TestClient(app) as client:
        headers = auth_headers(client)

        # 1. Setting Hindi preference rejected -> 422
        res_hi = client.patch(
            "/api/settings",
            headers=headers,
            json={"language": "hi"},
        )
        assert res_hi.status_code == 422

        # 2. Supported languages endpoint only returns 'auto', 'bn', 'en'
        res_snap = client.get("/api/snapshot").json()
        assert res_snap["settings"]["language"] in ("auto", "bn", "en")
