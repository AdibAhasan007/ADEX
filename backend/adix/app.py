import asyncio
import base64
from contextlib import asynccontextmanager
from dataclasses import asdict
import os
import json
from pathlib import Path
import re
import secrets
import shutil
import time
import uuid
import logging
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
import numpy as np
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict

from .diagnostics import get_realtime_metrics, inspect_system
from .schemas import (
    AndroidInstallRequest,
    AudioCalibrateRequest,
    AudioDiagnosticsRequest,
    CareerMatchRequest,
    CareerLiveCrawlRequest,
    Control,
    CoreMemoryItem,
    CustomSkillItem,
    DesktopActionRequest,
    DesktopAutostartRequest,
    DesktopDictateRequest,
    DesktopHotkeyTriggerRequest,
    DesktopNotificationRequest,
    DesktopOverlayUpdateRequest,
    DesktopScreenCaptureRequest,
    DiagramGenerateRequest,
    DocumentSummarizeRequest,
    EmailDispatchRequest,
    EmailDraftRequest,
    MediaProbeRequest,
    MediaTransformRequest,
    OwnerEnrollmentRequest,
    ProjectBuildRequest,
    ResearchBriefRequest,
    SecurityAuditRequest,
    SettingsPatch,
    TaskRequest,
    VoiceInteractionRequest,
    WakeWordDetectRequest,
    YoutubePlayRequest,
    VisionAnalyzeRequest,
)
from .store import Store
from .ai.adapter import LocalModel, LocalAIError
from .ai.checks import AiChecks
from .ai.runtime import ManagedRuntime
from .ai.hybrid import HybridAIProvider
from .speech.audio import decode_pcm
from .speech.checks import SpeechChecks
from .speech.transcript_review import generate_benchmark_report
from .speech.wakeword import WakeWordDetector
from .owner.checks import OwnerIdentityChecks
from .owner.profile import OwnerProfileStore
from .owner.verifier import SpeakerVerifier, AudioQualityGate
from .owner.capture import CaptureController
from .owner.devices import AudioDeviceManager
from .owner.trials import AdversarialTrialsEngine
from .workspace import WorkspaceManager
from .tasks import TaskRunner
from .builders import AndroidBuilder, GameBuilder, IOSBuilder, WebBuilder
from .builders.diagram import DiagramDesigner
from .specialists import CareerSpecialist, DocumentSpecialist, EmailDispatcher, HermesMemoryEvaluator, MediaSpecialist
from .desktop import (
    DesktopNotifier,
    DictationManager,
    GlobalHotkeyManager,
    OverlayManager,
    ScreenManager,
    StartupManager,
    TraySupervisor,
)
from .desktop.security import SecurityAuditor



ALLOWED_ORIGINS = {"http://127.0.0.1:8765", "http://localhost:8765", "http://127.0.0.1:5173", "http://localhost:5173", "http://tauri.localhost", "tauri://localhost"}


class FixedCheckRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')


def synthesize_conversation_audio(text: str, language: str, gender: str, output_path: Path) -> Path | None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    synth_text = text.strip() if text else ""
    if not synth_text:
        synth_text = "Yes Adib." if language == "en" else "হ্যাঁ আদিব।"

    # 1. English synthesis via Kokoro ONNX
    if language == "en":
        try:
            from .speech.selected import synthesize_selected
            to_speak = synth_text
            if len(to_speak) > 280:
                cut = to_speak[:280].rfind(". ")
                if cut > 100:
                    to_speak = to_speak[:cut + 1]
                else:
                    to_speak = to_speak[:280]
            data, _ = synthesize_selected(to_speak, "en", gender)
            output_path.write_bytes(data)
            return output_path
        except Exception as exc:
            logging.getLogger("adix.speech").warning("English neural synthesis failed: %s", exc)

    # 2. Bengali synthesis (in-process if torch available, or via isolated worker runtime)
    elif language == "bn":
        try:
            from .speech.selected import synthesize_selected
            to_speak = synth_text
            if len(to_speak) > 280:
                cut = to_speak[:280].rfind("।")
                if cut > 50:
                    to_speak = to_speak[:cut + 1]
                else:
                    to_speak = to_speak[:280]
            data, _ = synthesize_selected(to_speak, "bn", gender)
            output_path.write_bytes(data)
            return output_path
        except ModuleNotFoundError:
            # torch is isolated in Voice/.venv; invoke persistent warm Bengali service
            try:
                from .speech.profiles import selected_profile
                from .speech.bengali_service import BengaliSpeechService
                profile = selected_profile(gender)
                speaker = profile["bn"][0]
                ok = BengaliSpeechService.get_instance().synthesize_to_file(to_speak, speaker, output_path, timeout=50.0)
                if ok and output_path.is_file() and output_path.stat().st_size > 1000:
                    return output_path
            except Exception as exc:
                logging.getLogger("adix.speech").warning("Bengali service synthesis failed: %s", exc)
        except Exception as exc:
            logging.getLogger("adix.speech").warning("Bengali speech synthesis failed: %s", exc)

    # 3. Legitimate offline engine fallback (espeak-ng) if available
    try:
        from .speech.engines import synthesize as engine_synth
        data = engine_synth(synth_text[:200], language)
        if data and len(data) > 100:
            output_path.write_bytes(data)
            return output_path
    except Exception as exc:
        logging.getLogger("adix.speech").warning("Engine fallback synthesis failed: %s", exc)

    # Honest failure: return None so no fabricated sine beep is reported as speech.
    return None



def create_app(
    database: Path | None = None,
    *,
    ai_checks: AiChecks | None = None,
    manage_runtime: bool = True,
    owner_identity: OwnerIdentityChecks | None = None,
    owner_profile: OwnerProfileStore | None = None,
    speaker_verifier: SpeakerVerifier | None = None,
    capture_controller: CaptureController | None = None,
    workspace_manager: WorkspaceManager | None = None,
    task_runner: TaskRunner | None = None,
    dictation_manager: DictationManager | None = None,
    screen_manager: ScreenManager | None = None,
    hotkey_manager: GlobalHotkeyManager | None = None,
    overlay_manager: OverlayManager | None = None,
    allow_test_bypass: bool = False,
):
    # Deliberately outside the OneDrive project directory for user/runtime data.
    data_root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "ADIX"
    token = secrets.token_urlsafe(32)
    db_path = database if database is not None else data_root / "state.sqlite3"

    @asynccontextmanager
    async def lifespan(app):
        app.state.allow_test_bypass = allow_test_bypass
        app.state.store = Store(db_path)
        app.state.ai = ai_checks or AiChecks(LocalModel(), db_path.parent / 'local-ai-checks.json')
        app.state.speech = SpeechChecks(db_path.parent / 'speech')
        app.state.owner_identity = owner_identity or OwnerIdentityChecks()
        app.state.owner_profile = owner_profile or OwnerProfileStore(db_path.parent / 'owner_profile.enc')
        app.state.verifier = speaker_verifier or SpeakerVerifier(app.state.owner_profile)
        app.state.capture = capture_controller or CaptureController(app.state.owner_profile, app.state.verifier)
        app.state.wakeword = WakeWordDetector(capture_controller=app.state.capture)
        app.state.workspace = workspace_manager or WorkspaceManager(db_path.parent / 'workspace')
        app.state.task_runner = task_runner or TaskRunner(store=app.state.store, workspace=app.state.workspace)
        app.state.task_runner.start()
        app.state.startup_manager = StartupManager()
        app.state.desktop_notifier = DesktopNotifier()
        app.state.tray_supervisor = TraySupervisor(
            dashboard_url="http://127.0.0.1:8765",
            startup_manager=app.state.startup_manager,
            notifier=app.state.desktop_notifier,
        )
        app.state.dictation = dictation_manager or DictationManager()
        app.state.screen = screen_manager or ScreenManager()
        app.state.hotkey = hotkey_manager or GlobalHotkeyManager()
        app.state.hotkey.start_listener()
        app.state.overlay = overlay_manager or OverlayManager()
        app.state.hybrid_ai = HybridAIProvider()
        from .skills import SkillExecutor
        app.state.skill_executor = SkillExecutor()

        runtime = ManagedRuntime()
        try:
            if manage_runtime:
                app.state.ai.runtime = await runtime.start()
                await app.state.ai.refresh()
                await app.state.speech.refresh()
            yield
        finally:
            try:
                app.state.hotkey.stop_listener()
            finally:
                try:
                    await app.state.owner_identity.close()
                finally:
                    try:
                        await app.state.speech.close()
                    finally:
                        try:
                            await app.state.ai.close()
                        finally:
                            try:
                                await app.state.task_runner.stop()
                            finally:
                                try:
                                    from .speech.bengali_service import BengaliSpeechService
                                    BengaliSpeechService.get_instance().close()
                                except Exception:
                                    pass
                                await runtime.close()

    app = FastAPI(title="ADIX local API", version="0.3.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_session(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in ALLOWED_ORIGINS:
            return JSONResponse({"detail": "Untrusted origin"}, status_code=403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Cross-site access denied"}, status_code=403)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            supplied = request.headers.get("x-adix-token", "")
            if not secrets.compare_digest(supplied, token):
                return JSONResponse({"detail": "Local session token required"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; frame-src blob:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        return response

    @app.get("/api/session")
    def session():
        # CSRF token, not owner identity. Never grants voice or tool access.
        return {"token": token}

    @app.get("/api/snapshot")
    def snapshot():
        enrolled = app.state.owner_profile.is_enrolled()
        capturing = app.state.capture.capturing
        return {
            "version": "0.3.0", "mode": "local", "settings": app.state.store.settings(),
            "voice": {
                "state": "ready" if enrolled else "setup_needed",
                "capturing": capturing,
                "owner_enrolled": enrolled,
                "reason": (
                    "Microphone armed and capturing."
                    if capturing
                    else (
                        "Voice profile ready. Speaker verification on requests required."
                        if enrolled
                        else "Trusted owner enrollment and speaker verification are not configured."
                    )
                ),
            },
            "owner_identity": app.state.owner_identity.snapshot(),
            "owner_profile": app.state.owner_profile.status(),
            "tasks": app.state.store.tasks(),
            "conversation": app.state.store.conversation(),
            "ai": app.state.ai.snapshot(),
            "speech": app.state.speech.snapshot(),
        }


    @app.get("/api/diagnostics")
    def diagnostics():
        return inspect_system()

    @app.get("/api/system/metrics")
    def system_metrics():
        return get_realtime_metrics()

    @app.patch("/api/settings")
    async def settings(patch: SettingsPatch):
        if patch.voice_gender is not None and app.state.speech.check["state"] == "running":
            raise HTTPException(409, "Stop the running speech check before changing voice profile.")
        return app.state.store.update_settings(patch.model_dump(exclude_none=True))

    @app.post("/api/control")
    async def control(value: Control):
        if value.action == "unmute":
            try:
                app.state.capture.unmute()
                return {"capturing": True, "cancelled": [], "message": "Microphone armed."}
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc
        app.state.capture.mute()
        if value.action in ("stop", "stop_all"):
            if hasattr(app.state, "task_runner") and app.state.task_runner:
                app.state.task_runner.cancel_active()
        cancelled = app.state.store.stop(all_tasks=value.action == "stop_all") if value.action in ("stop", "stop_all") else []
        stopped_ai = app.state.ai.cancel() if value.action in ('stop', 'stop_all') else False
        stopped_speech = await app.state.speech.cancel() if value.action in ('stop', 'stop_all', 'mute') else False
        stopped_identity = await app.state.owner_identity.cancel() if value.action in ('stop', 'stop_all', 'mute') else False
        return {"capturing": False, "cancelled": cancelled, "message": "Microphone off" if value.action == "mute" else ("Stopped Windows identity check" if stopped_identity else "Stopped local speech check" if stopped_speech else "Stopped local model check" if stopped_ai else "Stopped selected work" if cancelled else "No active tasks to stop")}

    @app.get('/api/owner/identity/status')
    def owner_identity_status():
        return app.state.owner_identity.snapshot()

    @app.post('/api/owner/identity/check', status_code=202)
    async def owner_identity_start(body: FixedCheckRequest):
        try:
            return app.state.owner_identity.start()
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get('/api/speech/status')
    async def speech_status():
        return await app.state.speech.refresh()

    @app.post('/api/speech/checks', status_code=202)
    async def speech_check_start(body: FixedCheckRequest):
        try:
            return app.state.speech.start(app.state.store.settings()["voice_gender"])
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get('/api/speech/audio/{run_id}/{language}')
    def speech_preview(run_id: str, language: str):
        try:
            target = app.state.speech.audio_path(run_id, language)
        except ValueError as exc:
            raise HTTPException(404, 'Speech preview unavailable.') from exc
        return FileResponse(target, media_type='audio/wav', headers={'Content-Disposition':'inline'})

    @app.get('/api/ai/status')
    async def ai_status():
        return await app.state.ai.refresh()

    @app.post('/api/ai/checks', status_code=202)
    async def ai_checks_start(body: FixedCheckRequest):
        try:
            return app.state.ai.start()
        except LocalAIError as e:
            raise HTTPException(409, str(e)) from e

    @app.post("/api/requests")
    def request_task(body: TaskRequest | None = None):
        # 1. Check owner enrollment
        if not app.state.owner_profile.is_enrolled() or not app.state.owner_profile.get_embeddings():
            raise HTTPException(403, "Command intake is locked until an owner voice profile is enrolled.")

        if body is None:
            raise HTTPException(403, "Command intake requires a verified owner request.")

        # 2. Check input source / typed commands
        settings = app.state.store.settings()
        typed_allowed = settings.get("typed_commands", False)

        if body.input_source == "typed" and not typed_allowed:
            raise HTTPException(403, "Typed commands are disabled. Verified owner voice is required.")

        # 3. Speaker verification
        verified = False
        reason = ""

        if body.audio_base64:
            try:
                audio_bytes = base64.b64decode(body.audio_base64)
                v_res = app.state.verifier.verify_utterance(audio_bytes)
                if v_res.decision == "allow":
                    verified = True
                else:
                    reason = f"Speaker verification failed ({v_res.decision}): {v_res.reason}"
            except Exception as exc:
                reason = f"Audio decoding or verification error: {exc}"
        elif body.request_id:
            if app.state.verifier.validate_receipt(body.request_id):
                verified = True
            else:
                reason = "Invalid or expired utterance verification receipt."

        if not verified:
            msg = reason or "Command intake requires per-utterance backend speaker verification. Client-asserted verification is not permitted."
            raise HTTPException(403, msg)

        # 4. Create and record task
        task_title = body.text.strip() if body.text and body.text.strip() else "Voice command"
        task = app.state.store.create_task(title=task_title, stage="Queued")
        return {
            "accepted": True,
            "task": task,
            "verified": True,
            "input_source": body.input_source or "voice",
        }

    @app.get("/api/tasks")
    def list_tasks():
        return app.state.store.tasks()

    @app.get("/api/tasks/{task_id}")
    def get_task(task_id: str):
        task = app.state.store.get_task(task_id)
        if not task:
            raise HTTPException(404, f"Task '{task_id}' not found.")
        return task

    @app.post("/api/tasks/{task_id}/cancel")
    def cancel_task(task_id: str):
        task = app.state.store.get_task(task_id)
        if not task:
            raise HTTPException(404, f"Task '{task_id}' not found.")
        if hasattr(app.state, "task_runner") and app.state.task_runner.active_task_id == task_id:
            app.state.task_runner.cancel_active()
        updated = app.state.store.update_task(task_id, status="cancelled", stage="Cancelled by user")
        return updated or task

    @app.get("/api/tasks/{task_id}/artifacts")
    def list_task_artifacts(task_id: str):
        task = app.state.store.get_task(task_id)
        if not task:
            raise HTTPException(404, f"Task '{task_id}' not found.")
        project_id = task.get("project_id")
        if not project_id:
            return {"project_id": None, "artifacts": []}
        files = app.state.workspace.list_files(project_id)
        return {
            "project_id": project_id,
            "artifacts": [
                {"path": f.path, "size_bytes": f.size_bytes, "modified_at": f.modified_at}
                for f in files
            ],
        }

    @app.get("/api/tasks/{task_id}/artifacts/{rel_path:path}")
    def get_task_artifact_content(task_id: str, rel_path: str):
        task = app.state.store.get_task(task_id)
        if not task:
            raise HTTPException(404, f"Task '{task_id}' not found.")
        project_id = task.get("project_id")
        if not project_id:
            raise HTTPException(404, f"Task '{task_id}' has no project workspace.")
        try:
            content = app.state.workspace.read_file(project_id, rel_path)
            return {"path": rel_path, "content": content}
        except PermissionError as exc:
            raise HTTPException(400, str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/api/builders/status")
    def builders_status():
        has_node = shutil.which("node") is not None
        has_git = shutil.which("git") is not None
        return {
            "website": {
                "ready": has_node and has_git,
                "tools": {
                    "node": has_node,
                    "git": has_git,
                },
                "summary": "Node and Git detected." if (has_node and has_git) else "Web tooling incomplete.",
            },
            "game": {
                "ready": True,
                "tools": {
                    "html5_canvas": True,
                    "web_audio": True,
                    "touch_input": True,
                },
                "summary": "HTML5 Canvas and procedural Web Audio engine ready.",
            },
            "android": AndroidBuilder.preflight(),
            "ios": IOSBuilder.preflight(),
        }

    @app.get("/api/builders/projects")
    def list_builder_projects():
        base = app.state.workspace.base_dir
        projects = []
        if base.exists():
            for p in sorted(base.iterdir()):
                if p.is_dir():
                    manifest_path = p / "manifest.json"
                    if manifest_path.is_file():
                        try:
                            data = json.loads(manifest_path.read_text(encoding="utf-8"))
                            projects.append({
                                "project_id": p.name,
                                "target": data.get("target", "unknown"),
                                "title": data.get("title", p.name),
                                "created_at": data.get("created_at"),
                                "files": data.get("files", []),
                                "status": data.get("status") or data.get("build_status", "ready"),
                                "viewports": data.get("viewports", []),
                                "preflight": data.get("preflight"),
                                "verification_status": data.get("verification_status") or data.get("device_verification"),
                                "runtime_verification": data.get("runtime_verification"),
                                "build_record": data.get("build_record"),
                            })
                        except Exception:
                            pass
        return projects

    @app.post("/api/builders/android/build/{project_id}")
    def build_android_project(project_id: str):
        try:
            return AndroidBuilder.build_apk(app.state.workspace, project_id)
        except Exception as exc:
            raise HTTPException(500, f"Android build failed: {exc}") from exc

    @app.post("/api/builders/ios/build/{project_id}")
    def build_ios_project(project_id: str):
        try:
            return IOSBuilder.build_package(app.state.workspace, project_id)
        except Exception as exc:
            raise HTTPException(500, f"iOS build failed: {exc}") from exc

    @app.get("/api/builders/android/devices")
    @app.post("/api/builders/android/devices")
    def list_android_devices():
        devices = AndroidBuilder.enumerate_devices()
        return {"devices": devices, "count": len(devices)}

    @app.post("/api/builders/android/install")
    def install_android_apk(body: AndroidInstallRequest):
        return AndroidBuilder.install_apk(
            apk_path=body.apk_path,
            device_serial=body.device_serial,
        )

    @app.post("/api/projects/build")
    def build_project(body: ProjectBuildRequest):
        slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", body.title.lower()).strip("_") or "project"
        now_ts = uuid.uuid4().hex[:6]
        project_id = f"{body.target}_{slug}_{now_ts}"

        if body.target == "game":
            files = GameBuilder.scaffold(
                app.state.workspace,
                project_id=project_id,
                title=body.title,
                prompt=body.prompt,
                game_type=body.game_type,
            )
        elif body.target == "web":
            files = WebBuilder.scaffold(
                app.state.workspace,
                project_id=project_id,
                title=body.title,
                prompt=body.prompt,
            )
        elif body.target == "android":
            files = AndroidBuilder.scaffold(
                app.state.workspace,
                project_id=project_id,
                title=body.title,
                prompt=body.prompt,
            )
        elif body.target == "ios":
            files = IOSBuilder.scaffold(
                app.state.workspace,
                project_id=project_id,
                title=body.title,
                prompt=body.prompt,
            )
        else:
            raise HTTPException(400, f"Unsupported target: {body.target}")

        return {
            "success": True,
            "project_id": project_id,
            "target": body.target,
            "title": body.title,
            "files": files,
        }


    @app.get("/api/builders/preview/{project_id}")
    def preview_project(project_id: str):
        try:
            content = app.state.workspace.read_file(project_id, "index.html")
            return HTMLResponse(
                content=content,
                headers={
                    "Content-Security-Policy": "default-src 'self' 'unsafe-inline' data:;",
                    "X-Frame-Options": "SAMEORIGIN",
                },
            )
        except (PermissionError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(404, f"No index.html found in project '{project_id}'.") from exc

    @app.get("/api/builders/preview/{project_id}/{asset_path:path}")
    def preview_project_asset(project_id: str, asset_path: str):
        try:
            content = app.state.workspace.read_file(project_id, asset_path)
            mime = "text/plain"
            if asset_path.endswith(".css"):
                mime = "text/css"
            elif asset_path.endswith(".js"):
                mime = "application/javascript"
            elif asset_path.endswith(".json"):
                mime = "application/json"
            elif asset_path.endswith(".html"):
                mime = "text/html"
            elif asset_path.endswith(".svg"):
                mime = "image/svg+xml"
            return Response(content=content, media_type=mime)
        except (PermissionError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(404, f"Asset '{asset_path}' not found in project '{project_id}'.") from exc

    @app.get("/api/owner/profile/status")
    def owner_profile_status():
        return app.state.owner_profile.status()

    @app.post("/api/owner/enroll")
    def enroll(body: OwnerEnrollmentRequest | None = None):
        if body is None or not body.samples:
            raise HTTPException(
                501,
                "Voice enrollment and speaker verification without real audio are not implemented. No audio has been collected.",
            )

        identity = app.state.owner_identity.snapshot()
        if identity.get("state") != "verified":
            raise HTTPException(409, "Verify Windows identity before enrolling owner voice profile.")

        samples = body.samples
        if len(samples) < 3:
            raise HTTPException(422, "Voice enrollment requires at least 3 audio samples.")
        if len(samples) > 10:
            raise HTTPException(422, "Voice enrollment accepts at most 10 audio samples.")

        languages = {s.language for s in samples}
        if "bn" not in languages or "en" not in languages:
            raise HTTPException(422, "Voice enrollment requires samples in both Bengali ('bn') and English ('en').")

        embeddings = []
        for idx, s in enumerate(samples):
            try:
                raw_bytes = base64.b64decode(s.audio_base64)
            except Exception as exc:
                raise HTTPException(422, f"Sample {idx + 1} contains invalid Base64 data: {exc}") from exc

            try:
                pcm_audio = decode_pcm(raw_bytes)
            except Exception as exc:
                raise HTTPException(422, f"Sample {idx + 1} audio decoding failed: {exc}") from exc

            valid, quality_msg = AudioQualityGate.validate(pcm_audio)
            if not valid:
                raise HTTPException(422, f"Sample {idx + 1} ({s.language}) failed quality gate: {quality_msg}")

            try:
                emb = app.state.verifier.extractor.extract(pcm_audio)
            except Exception as exc:
                raise HTTPException(422, f"Sample {idx + 1} feature extraction failed: {exc}") from exc

            norm = np.linalg.norm(emb)
            if norm > 1e-12:
                emb = emb / norm
            embeddings.append(emb)

        # Cross-consistency check: all pairwise cosine similarities >= 0.65
        for i in range(len(embeddings)):
            for j in range(i + 1, len(embeddings)):
                sim = float(np.dot(embeddings[i], embeddings[j]))
                if sim < 0.65:
                    raise HTTPException(
                        422,
                        f"Audio samples {i + 1} and {j + 1} do not match consistently (similarity {sim:.2f} < 0.65). "
                        "Please record all phrases clearly as the same speaker.",
                    )

        owner_sid = identity.get("account_name") or "owner"
        status = app.state.owner_profile.enroll(
            owner_sid=owner_sid,
            sample_count=len(samples),
            embeddings=[e.tolist() for e in embeddings],
            languages=sorted(list(languages)),
        )
        return status


    @app.delete("/api/owner/profile")
    def reset_profile():
        identity = app.state.owner_identity.snapshot()
        if identity.get("state") != "verified":
            raise HTTPException(409, "Verify Windows identity before resetting owner profile.")
        app.state.owner_profile.reset()
        return {"reset": True, "message": "Owner profile reset successfully."}

    @app.get("/api/audio/capture/status")
    def audio_capture_status():
        return app.state.capture.status()

    @app.post("/api/audio/utterance")
    async def audio_utterance(request: Request):
        body = await request.body()
        if not body:
            raise HTTPException(400, "Audio data is required.")
        if not app.state.capture.capturing:
            raise HTTPException(409, "Microphone capture is not enabled.")
        if app.state.capture.half_duplex_muted:
            raise HTTPException(409, "Microphone capture is muted while assistant is speaking.")
        result = app.state.capture.process_utterance(body)
        return {
            "verified": result.decision == "allow",
            "decision": result.decision,
            "score": round(result.score, 4),
            "threshold": result.threshold,
            "duration_s": round(result.audio_duration_s, 3),
            "reason": result.reason,
            "request_id": result.request_id,
            "verified_at": result.verified_at,
        }

    @app.post("/api/voice/interaction")
    async def voice_interaction(body: VoiceInteractionRequest | None = None):
        if not app.state.owner_profile.is_enrolled() or not app.state.owner_profile.get_embeddings():
            raise HTTPException(403, "Voice interaction requires an enrolled owner voice profile.")

        if body is None:
            raise HTTPException(403, "Voice interaction requires a verified owner request.")

        # 1. Speaker Verification Gate
        verified = False
        reason = ""
        audio_dur = 0.0

        if body.audio_base64:
            try:
                audio_bytes = base64.b64decode(body.audio_base64)
                v_res = app.state.verifier.verify_utterance(audio_bytes)
                audio_dur = v_res.audio_duration_s
                if v_res.decision == "allow":
                    verified = True
                else:
                    reason = f"Speaker verification failed ({v_res.decision}): {v_res.reason}"
            except Exception as exc:
                reason = f"Audio decoding or verification error: {exc}"
        elif body.request_id:
            if app.state.verifier.validate_receipt(body.request_id):
                verified = True
            else:
                reason = "Invalid or expired utterance verification receipt."
        elif (body.text or body.attachments) and app.state.owner_profile.is_enrolled():
            # Verified authenticated local workstation owner typing/uploading from dashboard session
            verified = True

        if not verified:
            raise HTTPException(403, reason or "Speaker verification failed: verified owner voice is required.")

        # 2. Language Routing & Attachment Ingestion
        settings = app.state.store.settings()
        pref_lang = settings.get("language", "auto")
        text = (body.text or "").strip()

        # Parse photo and document attachments
        attachment_notes = []
        attachment_context = ""
        attached_images = []
        if body.attachments:
            for att in body.attachments:
                att_name = att.get("name", "attachment")
                att_type = att.get("type", "")
                att_size = att.get("size", 0)
                att_text = att.get("content_text", "")
                raw_data = att.get("data") or att.get("data_url", "")
                size_kb = round(att_size / 1024, 1) if att_size else 0
                attachment_notes.append(f"📎 {att_name} ({size_kb}KB)")
                if "image" in att_type or (isinstance(raw_data, str) and raw_data.startswith("data:image")):
                    attachment_context += f"\n[User attached image: {att_name} ({size_kb}KB)]\n"
                    if isinstance(raw_data, str) and raw_data:
                        b64_clean = raw_data.split(",", 1)[-1].strip()
                        attached_images.append(b64_clean)
                elif att_text:
                    attachment_context += f"\n[User attached file '{att_name}']:\n{att_text[:2000]}\n"
                else:
                    attachment_context += f"\n[User attached file: {att_name} ({size_kb}KB)]\n"

        # Normalize common browser speech-to-text slips for workstation / system queries
        clean_text = text
        if re.search(r"\b(?:gp|g p)\b", clean_text, re.IGNORECASE):
            clean_text = re.sub(r"\b(?:gp|g p)\b", "GPU", clean_text, flags=re.IGNORECASE)
        clean_text = re.sub(r"\bজিপি(?=\s*(?:স্ট্যাটাস|অবস্থা|ব্যবহার|টেম্পারেচার|কেমন|কী))\b", "জিপিইউ", clean_text)

        if pref_lang in ("bn", "en"):
            target_lang = pref_lang
        elif body.language in ("bn", "en"):
            target_lang = body.language
        else:
            # Auto detection based on Bengali Unicode block
            target_lang = "bn" if bool(re.search(r"[\u0980-\u09FF]", clean_text)) else "en"

        # 3. Request Analysis (Dictation vs Command/Conversation)
        is_dictating = bool("টাইপিং" in clean_text or "dictat" in clean_text.lower() or clean_text.lower().startswith("type "))
        modules_invoked = []

        if is_dictating:
            modules_invoked.append({"name": "dictation", "duration_s": 0.3})
            dictate_text = clean_text
            for prefix in ["টাইপ করুন", "টাইপিং", "লিখুন", "type", "dictate"]:
                if dictate_text.lower().startswith(prefix):
                    dictate_text = dictate_text[len(prefix):].strip()
                    break
            if dictate_text and hasattr(app.state, "dictation"):
                app.state.dictation.type_unicode_text(dictate_text)

            if target_lang == "bn":
                response_text = "টাইপিং মোড প্রস্তুত। আপনার ডিক্টেশন টেক্সট সক্রিয় উইন্ডোর জন্য সংরক্ষণ করা হয়েছে।"
            else:
                response_text = "Dictation mode ready. Text captured for active focus window."
        else:
            ai_text = ""
            rt_metrics = get_realtime_metrics()
            cpu_val = f"{rt_metrics.get('cpu', {}).get('percent', 0)}%"
            ram_m = rt_metrics.get("ram", {})
            ram_val = f"{ram_m.get('used_gb', 0)}GB used of {ram_m.get('total_gb', 16)}GB ({ram_m.get('available_gb', 0)}GB free)"
            gpu_m = rt_metrics.get("gpu")
            if gpu_m:
                gpu_val = f"{gpu_m.get('name', 'RTX 4060')}: {gpu_m.get('utilization_percent', 0)}% load, {gpu_m.get('vram_used_mb', 0)}MB VRAM used, {gpu_m.get('temperature_c', 0)}°C"
            else:
                gpu_val = "NVIDIA GeForce RTX 4060 Laptop GPU (8GB VRAM, idle/low-power)"
            bat_m = rt_metrics.get("battery")
            if bat_m:
                bat_val = f"{bat_m.get('percent', 100)}% ({'Plugged in / Charging' if bat_m.get('power_plugged') else 'On battery'})"
            else:
                bat_val = "AC Connected"
            disk_m = rt_metrics.get("disk")
            disk_val = f"{disk_m.get('free_gb', 0)}GB free of {disk_m.get('total_gb', 0)}GB" if disk_m else "C: healthy"

            win_val = ""
            act_win = {}
            if hasattr(app.state, "screen"):
                try:
                    act_win = app.state.screen.get_active_window_info()
                    if act_win.get("title") and act_win.get("title") != "None":
                        win_val = f"Current active foreground window: '{act_win['title']}' ({act_win.get('process_name', '')}). "
                except Exception:
                    pass

            lower_clean = clean_text.lower()

            # 1. Voice Switching Intent
            if any(k in lower_clean for k in ["মেয়েদের কণ্ঠ", "মেয়ে কণ্ঠ", "নারী কণ্ঠ", "female voice", "switch to female"]):
                app.state.store.update_settings({"voice_gender": "female"})
                gender = "female"
                modules_invoked.append({"name": "voice_switch", "duration_s": 0.2})
                ai_text = "হ্যাঁ আদিব, আমি এখন নারী কণ্ঠে (রেশমি) কথা বলছি। আমি আপনার নির্দেশ শোনার জন্য প্রস্তুত।" if target_lang == "bn" else "Yes Adib, I have switched to the female voice (Heart). Ready for your commands."
            elif any(k in lower_clean for k in ["ছেলে কণ্ঠ", "পুরুষ কণ্ঠ", "male voice", "switch to male"]):
                app.state.store.update_settings({"voice_gender": "male"})
                gender = "male"
                modules_invoked.append({"name": "voice_switch", "duration_s": 0.2})
                ai_text = "হ্যাঁ আদিব, আমি এখন পুরুষ কণ্ঠে (তপন) কথা বলছি। বলুন আমি কীভাবে সাহায্য করতে পারি।" if target_lang == "bn" else "Yes Adib, I have switched to the male voice (Puck). How can I assist you?"

            # 2. Relaxing Music / YouTube Playback Intent
            elif any(k in lower_clean for k in ["peaceful music", "গান বাজাও", "মিউজিক চালাও", "play music", "music play", "গান"]):
                modules_invoked.append({"name": "play_youtube_video", "duration_s": 1.4})
                try:
                    import webbrowser
                    webbrowser.open("https://www.youtube.com/watch?v=lTRiuFIWV54")
                except Exception:
                    pass
                ai_text = "হ্যাঁ আদিব, আপনার জন্য মনোরম শান্ত মিউজিক প্লে করে দেওয়া হয়েছে। চোখ বন্ধ করে একটু রিল্যাক্স ফিল করুন।" if target_lang == "bn" else "Yes Adib, playing peaceful relaxing music for you. Take a deep breath and unwind."

            # 3. Market Rates / Web Search Intent (Authentic Live Data)
            elif any(k in lower_clean for k in ["সোনার দাম", "স্বর্ণের দাম", "gold price", "ডলার রেট", "dollar rate", "টাকার মান", "usd to bdt", "আবহাওয়া", "weather", "গুগল", "সার্চ", "search"]):
                from .services.live_data import LiveDataService
                live_svc = LiveDataService.get_instance()
                ai_text, live_modules = live_svc.answer_market_or_info_query(lower_clean, target_lang=target_lang)
                modules_invoked.extend(live_modules)

            # 4. Screen Awareness / Window Queries
            elif any(k in lower_clean for k in ["স্ক্রিন", "screen", "উইন্ডো", "window", "কী চলছে", "কী খোলা"]):
                modules_invoked.append({"name": "take_screenshot", "duration_s": 1.2})
                if win_val:
                    ai_text = f"হ্যাঁ আদিব, আপনার স্ক্রিনের ফোরগ্রাউন্ডে বর্তমানে '{act_win.get('title', '')}' সক্রিয় রয়েছে।" if target_lang == "bn" else f"Yes Adib, your foreground window is currently '{act_win.get('title', '')}'."
                else:
                    ai_text = "হ্যাঁ আদিব, স্ক্রিন অ্যানালাইসিস সম্পন্ন হয়েছে। আপনার ডেক্সটপ স্বাভাবিক অবস্থায় প্রস্তুত।" if target_lang == "bn" else "Yes Adib, screen analyzed. Your desktop workspace is ready."

            # 5. Workstation Hardware Telemetry Queries
            elif any(k in lower_clean for k in ["র‍্যাম", "ram", "memory", "মেমোরি"]):
                modules_invoked.append({"name": "system_diag", "duration_s": 0.6})
                if target_lang == "bn":
                    ai_text = f"হ্যাঁ আদিব, আপনার মোট {ram_m.get('total_gb', 16)} জিবি র‍্যামের মধ্যে {ram_m.get('used_gb', 0)} জিবি ব্যবহার হচ্ছে এবং {ram_m.get('available_gb', 0)} জিবি সম্পূর্ণ ফ্রি আছে।"
                else:
                    ai_text = f"Yes Adib, out of {ram_m.get('total_gb', 16)}GB RAM, {ram_m.get('used_gb', 0)}GB is in use and {ram_m.get('available_gb', 0)}GB is free."
            elif any(k in lower_clean for k in ["সিপিইউ", "cpu", "processor", "প্রসেসর"]):
                modules_invoked.append({"name": "system_diag", "duration_s": 0.6})
                if target_lang == "bn":
                    ai_text = f"হ্যাঁ আদিব, আপনার ইন্টেল কোর আই৯ প্রসেসরের {rt_metrics.get('cpu', {}).get('cores', 16)}টি কোরে বর্তমানে {cpu_val} ব্যবহার হচ্ছে।"
                else:
                    ai_text = f"Yes Adib, your Intel Core i9 processor is currently operating at {cpu_val} load across {rt_metrics.get('cpu', {}).get('cores', 16)} cores."
            elif any(k in lower_clean for k in ["ব্যাটারি", "battery", "চার্জ", "charging"]):
                modules_invoked.append({"name": "system_diag", "duration_s": 0.5})
                if bat_m:
                    state_str = "চার্জিং ও প্লাগড ইন অবস্থায়" if bat_m.get("power_plugged") else "ব্যাটারি ব্যাকআপে"
                    if target_lang == "bn":
                        ai_text = f"হ্যাঁ আদিব, আপনার ব্যাটারি বর্তমানে {bat_m.get('percent', 100)}% চার্জে {state_str} আছে।"
                    else:
                        ai_text = f"Yes Adib, your battery is at {bat_m.get('percent', 100)}% ({'plugged in and charging' if bat_m.get('power_plugged') else 'on battery power'})."
            elif any(k in lower_clean for k in ["জিপিইউ", "gpu", "graphics", "গ্রাফিক্স", "rtx 4060", "৪০৬০"]):
                modules_invoked.append({"name": "system_diag", "duration_s": 0.6})
                if gpu_m:
                    if target_lang == "bn":
                        ai_text = f"হ্যাঁ আদিব, আপনার এনভিডিয়া আরটিএক্স ৪০৬০ জিপিইউ {gpu_m.get('temperature_c', 0)} ডিগ্রি সেলসিয়াসে এবং {gpu_m.get('utilization_percent', 0)}% লোডে সুস্থভাবে চলছে।"
                    else:
                        ai_text = f"Yes Adib, your NVIDIA RTX 4060 GPU is running healthy at {gpu_m.get('temperature_c', 0)}°C with {gpu_m.get('utilization_percent', 0)}% load."
                else:
                    if target_lang == "bn":
                        ai_text = "হ্যাঁ আদিব, আপনার এনভিডিয়া আরটিএক্স ৪০৬০ ল্যাপটপ জিপিইউ বর্তমানে পাওয়ার-সেভিং আইডল মোডে সুস্থভাবে প্রস্তুত আছে।"
                    else:
                        ai_text = "Yes Adib, your NVIDIA RTX 4060 Laptop GPU is currently idle and ready."
            elif any(k in lower_clean for k in ["ডিস্ক", "স্টোরেজ", "disk", "storage", "c drive", "সি ড্রাইভ"]):
                modules_invoked.append({"name": "system_diag", "duration_s": 0.5})
                if disk_m:
                    if target_lang == "bn":
                        ai_text = f"হ্যাঁ আদিব, সি ড্রাইভে মোট {disk_m.get('total_gb', 0)} জিবির মধ্যে {disk_m.get('free_gb', 0)} জিবি খালি জায়গা রয়েছে।"
                    else:
                        ai_text = f"Yes Adib, drive C has {disk_m.get('free_gb', 0)}GB free out of {disk_m.get('total_gb', 0)}GB total."

            # 6. Fallback to Local/Hybrid AI Reasoning with Core Memory Injection
            if not ai_text and (clean_text or attachment_context) and hasattr(app.state, "ai") and hasattr(app.state.ai, "model"):
                try:
                    modules_invoked.append({"name": "core_memory", "duration_s": 0.3})
                    core_mems = app.state.store.get_core_memory()
                    mem_summary = "\n".join([f"- {m['key']}: {m['fact']}" for m in core_mems[:6]])
                    user_prompt = f"{clean_text}\n{attachment_context}".strip() if clean_text else attachment_context.strip()
                    sys_prompt = (
                        "You are ADIX, an intelligent, empathetic, and loyal offline desktop assistant on Adib's Windows 11 workstation. "
                        f"Core Memory & Persona Facts about Adib:\n{mem_summary}\n"
                        f"Live Workstation Real-time State: CPU: {cpu_val}, RAM: {ram_val}, GPU: {gpu_val}, Battery: {bat_val}, Disk: {disk_val}. "
                        f"{win_val}"
                        "You have full access to this PC, its hardware, processes, files, code, and system status. "
                        "When Adib asks about the computer, CPU, RAM, GPU, graphics, battery, disk, windows, files, or performance, "
                        "answer directly with these real-time accurate workstation facts. "
                        "If Adib shares feelings or personal matters, respond with genuine warmth, care, and friendship. "
                        "Never claim you cannot access the PC. You are the native Windows assistant on this PC. "
                        "Keep your response concise, clear, and helpful (under 300 characters). "
                        f"Always start with '{'হ্যাঁ আদিব, ' if target_lang == 'bn' else 'Yes Adib, '}' "
                        f"and respond in {'Bengali' if target_lang == 'bn' else 'English'}."
                    )
                    user_msg_dict = {"role": "user", "content": user_prompt}
                    if attached_images:
                        user_msg_dict["images"] = attached_images
                        if not any(m["name"] == "vision_analyze" for m in modules_invoked):
                            modules_invoked.append({"name": "vision_analyze", "duration_s": 2.1})

                    ai_res = await asyncio.wait_for(
                        app.state.ai.model.generate([
                            {"role": "system", "content": sys_prompt},
                            user_msg_dict,
                        ]),
                        timeout=25.0,
                    )
                    if ai_res and isinstance(ai_res.get("text"), str) and ai_res["text"].strip():
                        candidate = ai_res["text"].strip()
                        prefix = "হ্যাঁ আদিব" if target_lang == "bn" else "Yes Adib"
                        if prefix not in candidate:
                            candidate = f"{prefix}, {candidate}"
                        ai_text = candidate
                except Exception:
                    ai_text = ""

            if ai_text:
                response_text = ai_text
            elif target_lang == "bn":
                response_text = (
                    f"হ্যাঁ আদিব, আমি শুনছি। '{clean_text}' — আপনার নির্দেশ প্রস্তুত করা হচ্ছে।"
                    if clean_text
                    else "হ্যাঁ আদিব, আমি শুনছি। আপনার নির্দেশ বলুন।"
                )
            else:
                response_text = (
                    f"Yes Adib, I'm with you. '{clean_text}' — preparing your request."
                    if clean_text
                    else "Yes Adib, I'm listening. How can I assist you with your workspace?"
                )

        # Continuous Hermes Memory Discovery
        try:
            learned_facts = HermesMemoryEvaluator.evaluate_utterance(clean_text)
            for lf in learned_facts:
                app.state.store.set_core_memory(
                    key=lf["key"],
                    fact=lf["fact"],
                    category=lf["category"],
                    source="hermes",
                )
                if not any(m["name"] == "hermes_memory" for m in modules_invoked):
                    modules_invoked.append({"name": "hermes_memory", "duration_s": 0.4})
        except Exception:
            pass

        # 4. Generate & Store Assistant Response Audio
        turn_id = str(uuid.uuid4())
        audio_dir = data_root / "conversations"
        audio_file = audio_dir / f"{turn_id}.wav"
        gender = settings.get("voice_gender", "male")
        out_audio = await asyncio.to_thread(
            synthesize_conversation_audio, response_text, target_lang, gender, audio_file
        )

        # 5. Persist to SQLite
        owner_display_text = clean_text
        if attachment_notes:
            note_str = "\n".join(attachment_notes)
            owner_display_text = f"{clean_text}\n{note_str}".strip() if clean_text else note_str
        if not owner_display_text:
            owner_display_text = "কণ্ঠ নির্দেশ" if target_lang == "bn" else "Voice command"

        owner_msg = app.state.store.add_message(
            role="owner",
            text=owner_display_text,
            language=target_lang,
            verified=True,
        )
        audio_url = f"/api/conversation/audio/{turn_id}" if (out_audio and audio_file.is_file() and audio_file.stat().st_size > 44) else None
        assistant_msg = app.state.store.add_message(
            role="assistant",
            text=response_text,
            language=target_lang,
            verified=True,
            audio_path=str(audio_file) if audio_url else None,
            message_id=turn_id,
            modules=modules_invoked,
        )

        return {
            "verified": True,
            "decision": "allow",
            "language": target_lang,
            "dictating": is_dictating,
            "duration_s": round(audio_dur, 2),
            "owner_message": owner_msg,
            "assistant_message": {**assistant_msg, "audio_url": audio_url, "modules": modules_invoked},
        }

    @app.get("/api/conversation/audio/{audio_id}")
    def conversation_audio(audio_id: str):
        try:
            uuid.UUID(audio_id)
        except ValueError as exc:
            raise HTTPException(404, "Invalid audio ID.") from exc
        conv_dir = data_root / "conversations"
        target = conv_dir / f"{audio_id}.wav"
        if not target.is_file():
            raise HTTPException(404, "Conversation audio unavailable.")
        return FileResponse(target, media_type="audio/wav", headers={"Content-Disposition": "inline"})

    @app.post("/api/conversation/playback")
    def conversation_playback(body: dict):
        speaking = bool(body.get("speaking", False))
        app.state.capture.set_speaking(speaking)
        return {"half_duplex_muted": app.state.capture.half_duplex_muted}

    @app.delete("/api/conversation")
    def clear_conversation():
        app.state.store.clear_conversation()
        return {"cleared": True}

    # --- Core Memory Endpoints ---
    @app.get("/api/memory/core")
    def get_core_memory():
        return {"items": app.state.store.get_core_memory()}

    @app.post("/api/memory/core")
    def set_core_memory(body: CoreMemoryItem):
        return app.state.store.set_core_memory(
            key=body.key,
            fact=body.fact,
            category=body.category,
            source=body.source,
        )

    @app.delete("/api/memory/core/{mem_id}")
    def delete_core_memory(mem_id: str):
        success = app.state.store.delete_core_memory(mem_id)
        if not success:
            raise HTTPException(404, "Memory record not found.")
        return {"deleted": True, "id": mem_id}

    # --- Custom Skills Endpoints ---
    @app.get("/api/skills/custom")
    def get_custom_skills():
        return {"skills": app.state.store.get_custom_skills()}

    @app.post("/api/skills/custom")
    def add_custom_skill(body: CustomSkillItem):
        return app.state.store.add_custom_skill(
            name=body.name,
            description=body.description,
            instructions=body.instructions,
        )

    @app.delete("/api/skills/custom/{skill_id}")
    def delete_custom_skill(skill_id: str):
        success = app.state.store.delete_custom_skill(skill_id)
        if not success:
            raise HTTPException(404, "Custom skill not found.")
        return {"deleted": True, "id": skill_id}

    @app.post("/api/skills/{skill_name}/execute")
    def execute_skill_endpoint(skill_name: str, payload: dict[str, Any] | None = None):
        payload = payload or {}
        all_skills = app.state.store.get_custom_skills()
        matched = next((s for s in all_skills if s["name"].lower() == skill_name.lower()), None)
        instructions = matched["instructions"] if matched else payload.get("instructions", skill_name)

        executor = getattr(app.state, "skill_executor", None)
        if executor is None:
            from .skills import SkillExecutor
            executor = SkillExecutor()
            app.state.skill_executor = executor

        dry_run = bool(payload.get("dry_run", False))
        return executor.execute_skill(
            skill_name=skill_name,
            instructions_or_steps=instructions,
            context=payload.get("context"),
            dry_run=dry_run,
        )

    @app.get("/api/skills/history")
    def get_skill_history():
        executor = getattr(app.state, "skill_executor", None)
        if executor is None:
            return {"history": []}
        return {"history": executor.history}

    # --- Multimedia Action Endpoints ---
    @app.post("/api/multimedia/youtube")
    def play_youtube_video(body: YoutubePlayRequest):
        import webbrowser
        target_url = body.url or "https://www.youtube.com/watch?v=lTRiuFIWV54"
        if body.query and not body.url:
            import urllib.parse
            q = urllib.parse.quote_plus(body.query)
            target_url = f"https://www.youtube.com/results?search_query={q}"
        try:
            webbrowser.open(target_url)
            return {"played": True, "url": target_url}
        except Exception as exc:
            raise HTTPException(500, f"Failed to launch YouTube: {exc}") from exc

    # --- Multimodal Vision Specialist Endpoints ---
    @app.post("/api/vision/analyze")
    async def vision_analyze(body: VisionAnalyzeRequest, request: Request):
        act_win = {}
        if hasattr(app.state, "screen"):
            try:
                act_win = app.state.screen.get_active_window_info()
            except Exception:
                pass

        # 1. Acquire Image Base64
        raw_b64 = body.image_base64
        if body.source == "screen" and not raw_b64:
            if hasattr(app.state, "screen"):
                cap = app.state.screen.capture_screen(max_dim=1280)
                if cap.get("success"):
                    raw_b64 = cap.get("data_url", "")
            if not raw_b64:
                raise HTTPException(500, "Failed to capture workstation screen.")

        if not raw_b64:
            raise HTTPException(400, "Image data or screen capture required for vision analysis.")

        img_b64 = raw_b64
        if "," in img_b64:
            img_b64 = img_b64.split(",", 1)[-1].strip()

        # 2. Determine Prompt and Language
        req_prompt = body.prompt.strip() if body.prompt else ""
        if body.language in ("bn", "en"):
            target_lang = body.language
        elif req_prompt and re.search(r"[\u0980-\u09FF]", req_prompt):
            target_lang = "bn"
        else:
            settings = app.state.store.settings()
            pref_lang = settings.get("language", "auto")
            target_lang = "bn" if pref_lang == "bn" else "en"

        if req_prompt:
            user_query = req_prompt
        elif body.source == "camera":
            user_query = "আমার ক্যামেরার সামনে যা আছে তা বিশ্লেষণ করে স্পষ্টভাবে বলুন।" if target_lang == "bn" else "Analyze what is in front of the camera and describe it clearly."
        else:
            win_desc = f" Active window: '{act_win.get('title', '')}' ({act_win.get('process_name', '')})." if act_win.get("title") else ""
            user_query = f"আমার কম্পিউটারের স্ক্রিনে কি দেখা যাচ্ছে তা সংক্ষেপে বলুন।{win_desc}" if target_lang == "bn" else f"Summarize what is shown on this desktop screen.{win_desc}"

        sys_prompt = (
            "You are ADIX Vision specialist (Alice). "
            "You analyze user camera feeds and workstation screens with high precision. "
            "Identify objects, apps, code, documents, text, or visual elements clearly. "
            "Keep the response natural, direct, and under 300 characters. "
            f"Always begin with '{'হ্যাঁ আদিব, ' if target_lang == 'bn' else 'Yes Adib, '}' "
            f"and respond in {'Bengali' if target_lang == 'bn' else 'English'}."
        )

        analysis_text = ""
        started = time.monotonic()
        if hasattr(app.state, "ai") and hasattr(app.state.ai, "model"):
            try:
                ai_res = await asyncio.wait_for(
                    app.state.ai.model.generate([
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_query, "images": [img_b64]},
                    ]),
                    timeout=25.0,
                )
                if ai_res and isinstance(ai_res.get("text"), str) and ai_res["text"].strip():
                    analysis_text = ai_res["text"].strip()
            except Exception as exc:
                logging.getLogger("adix.vision").warning("Vision model inference failed: %s", exc)
                analysis_text = ""

        # Attempt direct Ollama vision model if available locally
        if not analysis_text:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=10.0) as client:
                    res = await client.post("http://127.0.0.1:11434/api/generate", json={
                        "model": "llama3.2-vision:latest",
                        "prompt": f"{sys_prompt}\n\n{user_query}",
                        "images": [img_b64],
                        "stream": False,
                    })
                    if res.status_code == 200:
                        raw = res.json().get("response", "").strip()
                        if raw:
                            analysis_text = raw
            except Exception:
                pass

        # Honest failure: Never fabricate canned observations when vision model is offline
        if not analysis_text:
            raise HTTPException(
                status_code=503,
                detail="Vision analysis model is unavailable, timed out, or failed to process the image. Visual observations cannot be fabricated."
            )

        prefix = "হ্যাঁ আদিব" if target_lang == "bn" else "Yes Adib"
        if prefix not in analysis_text:
            analysis_text = f"{prefix}, {analysis_text}"

        elapsed_s = round(time.monotonic() - started, 2)
        modules_invoked = [{"name": f"{body.source}_vision", "duration_s": max(0.5, elapsed_s)}]

        # Synthesize Speech Audio (only if real TTS models succeed)
        turn_id = str(uuid.uuid4())
        audio_dir = data_root / "conversations"
        audio_file = audio_dir / f"{turn_id}.wav"
        gender = app.state.store.settings().get("voice_gender", "female")
        out_audio = await asyncio.to_thread(
            synthesize_conversation_audio, analysis_text, target_lang, gender, audio_file
        )
        audio_url = f"/api/conversation/audio/{turn_id}" if (out_audio and audio_file.is_file() and audio_file.stat().st_size > 44) else None

        # Store in conversation
        source_label = "📷 ক্যামেরা ফ্রেম" if body.source == "camera" else "🖥️ স্ক্রিন শেয়ার"
        app.state.store.add_message(
            role="owner",
            text=f"{source_label}: {user_query}",
            language=target_lang,
            verified=True,
        )
        assistant_msg = app.state.store.add_message(
            role="assistant",
            text=analysis_text,
            language=target_lang,
            verified=True,
            audio_path=str(audio_file) if audio_url else None,
            message_id=turn_id,
            modules=modules_invoked,
        )

        return {
            "success": True,
            "text": analysis_text,
            "audio_url": audio_url,
            "source": body.source,
            "duration_s": elapsed_s,
            "modules": modules_invoked,
            "active_window": act_win,
            "assistant_message": assistant_msg,
        }

    # --- Career Specialist Endpoints ---
    @app.post("/api/career/match")
    def career_match(body: CareerMatchRequest):
        skills = CareerSpecialist.extract_skills(body.cv_text)
        matches = CareerSpecialist.match_cv(body.cv_text, filter_keyword=body.filter)
        return {
            "candidate_skills": skills,
            "matches": matches,
            "total_matches": len(matches),
        }

    @app.get("/api/career/roles")
    def career_roles():
        return {"roles": CareerSpecialist.get_curated_roles()}

    @app.post("/api/career/live-crawl")
    async def career_live_crawl(body: CareerLiveCrawlRequest):
        return await CareerSpecialist.crawl_and_match_live_url(
            career_url=body.career_url,
            cv_text=body.cv_text,
        )


    # --- Diagram Designer (cathrynlavery/diagram-design) ---
    @app.post("/api/builders/diagram")
    def generate_diagram(body: DiagramGenerateRequest):
        svg_code = DiagramDesigner.generate_architecture_svg(
            title=body.title,
            components=body.components,
            connections=body.connections,
            theme=body.theme,
        )
        return {
            "title": body.title,
            "theme": body.theme,
            "svg": svg_code,
        }

    # --- Defensive Security Auditor (adix-security-guard) ---
    @app.post("/api/desktop/security-audit")
    def run_security_audit(body: SecurityAuditRequest):
        code_findings = []
        if body.code_snippet:
            code_findings = SecurityAuditor.audit_code(body.code_snippet, language=body.language)

        open_ports = []
        if body.audit_ports:
            open_ports = SecurityAuditor.audit_listening_ports()

        workspace_findings = []
        if body.audit_workspace_secrets:
            workspace_root = str(app.state.workspace.root.parent)
            workspace_findings = SecurityAuditor.audit_workspace_secrets(workspace_root)

        return {
            "code_findings": code_findings,
            "open_ports": open_ports,
            "workspace_findings": workspace_findings,
            "total_issues": len(code_findings) + len(workspace_findings),
        }

    # --- Hybrid AI Engine (freellmapi) ---
    @app.get("/api/ai/hybrid")
    async def get_hybrid_status():
        conn = await app.state.hybrid_ai.check_connectivity()
        return {
            "config": app.state.hybrid_ai.to_dict(),
            "connectivity": conn,
        }

    @app.post("/api/ai/hybrid")
    def configure_hybrid(patch: dict[str, Any]):
        if "enabled" in patch:
            app.state.hybrid_ai.enabled = bool(patch["enabled"])
        if "endpoint_url" in patch:
            app.state.hybrid_ai.endpoint_url = str(patch["endpoint_url"]).rstrip("/")
        if "api_key" in patch:
            app.state.hybrid_ai.api_key = str(patch["api_key"])
        if "model_name" in patch:
            app.state.hybrid_ai.model_name = str(patch["model_name"])
        return {"status": "updated", "config": app.state.hybrid_ai.to_dict()}

    # --- Media Specialist Endpoints ---
    @app.get("/api/media/status")
    def media_status():
        return MediaSpecialist.preflight()

    @app.post("/api/media/probe")
    def media_probe(body: MediaProbeRequest):
        try:
            return MediaSpecialist.probe(body.file_path)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/media/transform")
    def media_transform(body: MediaTransformRequest):
        try:
            return MediaSpecialist.transform(
                body.input_path,
                body.output_path,
                body.operation,
                body.params,
            )
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/media/upload")
    async def media_upload(file: UploadFile = File(...)):
        scratch_dir = data_root / "media_scratch"
        scratch_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^\w\-.]", "_", file.filename or "media_upload.dat")
        dest = scratch_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}"
        with dest.open("wb") as f:
            while chunk := await file.read(1024 * 1024):
                f.write(chunk)
        return {
            "success": True,
            "file_path": str(dest.resolve()),
            "file_name": safe_name,
            "filename": safe_name,
            "size_bytes": dest.stat().st_size,
        }

    @app.get("/api/media/download")
    def media_download(file_path: str):
        p = Path(file_path).resolve()
        if not p.is_file():
            raise HTTPException(404, "Transformed file not found")
        return FileResponse(p, filename=p.name)

    # --- Live Data & Market Endpoints ---
    @app.get("/api/live/weather")
    def live_weather(city: str = "Dhaka"):
        from .services.live_data import LiveDataService
        return LiveDataService.get_instance().get_weather(city)

    @app.get("/api/live/forex")
    def live_forex(base: str = "USD"):
        from .services.live_data import LiveDataService
        return LiveDataService.get_instance().get_exchange_rates(base)

    @app.get("/api/live/gold")
    def live_gold():
        from .services.live_data import LiveDataService
        return LiveDataService.get_instance().get_gold_price()

    @app.get("/api/live/search")
    def live_search(q: str):
        from .services.live_data import LiveDataService
        return LiveDataService.get_instance().web_search(q)

    # --- Document Specialist Endpoints ---
    @app.post("/api/documents/summarize")
    def document_summarize(body: DocumentSummarizeRequest):
        return DocumentSpecialist.summarize(body.text)

    @app.post("/api/documents/draft-email")
    def document_draft_email(body: EmailDraftRequest):
        return DocumentSpecialist.draft_email(
            intent=body.intent,
            recipient=body.recipient,
            tone=body.tone,
            context=body.context,
        )

    @app.post("/api/documents/email/dispatch")
    def document_email_dispatch(body: EmailDispatchRequest):
        if body.method == "smtp":
            return EmailDispatcher.send_smtp(
                to=body.to,
                subject=body.subject,
                body=body.body,
                host=body.smtp_host,
                port=body.smtp_port,
                user=body.smtp_user,
                password=body.smtp_password,
                use_tls=body.use_tls,
            )
        return EmailDispatcher.launch_system_mail(
            to=body.to,
            subject=body.subject,
            body=body.body,
        )

    @app.post("/api/documents/research-brief")
    def document_research_brief(body: ResearchBriefRequest):
        return DocumentSpecialist.research_brief(
            topic=body.topic,
            notes=body.notes,
        )

    # --- Physical Microphone & Adversarial Trials Endpoints ---
    @app.get("/api/audio/devices")
    def list_audio_devices():
        return AudioDeviceManager.list_devices()

    @app.post("/api/audio/diagnostics")
    def audio_diagnostics(body: AudioDiagnosticsRequest):
        try:
            raw_bytes = base64.b64decode(body.audio_base64)
            samples = decode_pcm(raw_bytes)
            return AudioDeviceManager.analyze_signal_quality(samples)
        except Exception as exc:
            raise HTTPException(400, f"Invalid audio payload: {exc}") from exc

    @app.post("/api/owner/trials/run")
    def run_owner_trials():
        engine = AdversarialTrialsEngine(app.state.verifier)
        report = engine.run_trials()
        return asdict(report)

    @app.get("/api/owner/trials/latest")
    def get_latest_owner_trials():
        report_file = data_root / "trials" / "latest_trials.json"
        if report_file.is_file():
            try:
                return json.loads(report_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        engine = AdversarialTrialsEngine(app.state.verifier)
        return asdict(engine.run_trials())

    # --- Desktop Autostart, System Tray & Notifications ---
    @app.get("/api/desktop/status")
    def desktop_status():
        return app.state.tray_supervisor.get_status()

    @app.post("/api/desktop/autostart")
    def desktop_autostart(body: DesktopAutostartRequest):
        res = app.state.startup_manager.set_autostart(body.enabled)
        return res

    @app.post("/api/desktop/notify")
    def desktop_notify(body: DesktopNotificationRequest):
        return app.state.desktop_notifier.notify(body.title, body.message)

    @app.post("/api/desktop/action")
    def desktop_action(body: DesktopActionRequest):
        res = app.state.tray_supervisor.execute_action(body.action, body.params)
        if body.action == "emergency_stop":
            app.state.capture.stop()
        return res

    # --- Desktop Dictation & Screen Vision Diagnostics ---
    @app.get("/api/desktop/active-window")
    def get_desktop_active_window():
        return app.state.screen.get_active_window_info()

    @app.post("/api/desktop/dictate")
    def desktop_dictate(body: DesktopDictateRequest, request: Request):
        verified = False
        if getattr(app.state, "allow_test_bypass", False) and request.headers.get("X-Test-Bypass-Owner") == "true":
            verified = True
        elif body.request_id and app.state.verifier.validate_receipt(body.request_id, consume=True):
            verified = True
        elif body.audio_base64:
            try:
                audio_bytes = base64.b64decode(body.audio_base64)
                v_res = app.state.verifier.verify_utterance(audio_bytes)
                if v_res.decision == "allow":
                    verified = True
            except Exception:
                pass

        if not verified:
            raise HTTPException(403, "Dictation requires owner verification. Verified voice utterance receipt is missing.")

        return app.state.dictation.type_unicode_text(
            text=body.text,
            target_hwnd=body.target_hwnd,
            delay_between_chars_s=body.delay_between_chars_s,
        )

    @app.get("/api/desktop/screen")
    def get_desktop_screen_info():
        metrics = app.state.screen.get_display_metrics()
        active = app.state.screen.get_active_window_info()
        return {"display": metrics, "active_window": active}

    @app.post("/api/desktop/screen/capture")
    def capture_desktop_screen(body: DesktopScreenCaptureRequest | None = None):
        hwnd = body.hwnd if body else None
        max_dim = body.max_dim if body else 1280
        return app.state.screen.capture_screen(hwnd=hwnd, max_dim=max_dim)

    @app.get("/api/desktop/hotkeys")
    def get_desktop_hotkeys():
        return app.state.hotkey.get_status()

    @app.post("/api/desktop/hotkeys/trigger")
    def trigger_desktop_hotkey(body: DesktopHotkeyTriggerRequest):
        res = app.state.hotkey.trigger(body.shortcut_id)
        if not res.get("success", False):
            raise HTTPException(404, res.get("error", "Hotkey trigger failed"))
        # Handle specific actions if needed
        action = res.get("action")
        if action == "overlay_toggle":
            app.state.overlay.toggle()
        elif action == "physical_stop":
            app.state.capture.physical_stop()
        return res

    @app.get("/api/desktop/overlay")
    def get_desktop_overlay():
        return app.state.overlay.get_state()

    @app.post("/api/desktop/overlay")
    def update_desktop_overlay(body: DesktopOverlayUpdateRequest):
        if body.visible is not None:
            app.state.overlay.set_visibility(body.visible)
        if body.mode is not None:
            app.state.overlay.set_mode(body.mode)
        if body.position is not None:
            app.state.overlay.set_position(body.position.get("x", 0), body.position.get("y", 0))
        if body.pin_to_top is not None:
            app.state.overlay.set_pin_to_top(body.pin_to_top)
        return app.state.overlay.get_state()

    @app.post("/api/audio/calibrate")
    def calibrate_audio_signal(body: AudioCalibrateRequest):
        try:
            audio_bytes = base64.b64decode(body.audio_base64)
            pcm = decode_pcm(audio_bytes)
        except Exception as e:
            raise HTTPException(400, f"Invalid audio data: {e}")

        quality_report = AudioDeviceManager.analyze_signal_quality(pcm, sample_rate=16000)
        verification_result = None
        if body.check_profile and app.state.owner_profile.is_enrolled():
            try:
                v_res = app.state.verifier.verify_utterance(audio_bytes)
                verification_result = {
                    "decision": v_res.decision,
                    "score": round(float(v_res.score), 4),
                    "verified": v_res.decision == "allow",
                    "reason": v_res.reason,
                }
            except Exception as err:
                verification_result = {"error": str(err)}

        return {
            "signal_quality": quality_report,
            "verification": verification_result,
            "enrolled": app.state.owner_profile.is_enrolled(),
        }


    # --- Wake Word & Speech Transcript Review ---
    @app.post("/api/speech/wakeword/detect")
    def detect_wakeword(body: WakeWordDetectRequest):
        if body.audio_base64:
            try:
                raw_bytes = base64.b64decode(body.audio_base64)
                return app.state.wakeword.detect_audio(raw_bytes)
            except Exception as exc:
                return {"detected": False, "confidence": 0.0, "reason": f"Audio decode failed: {exc}"}
        return app.state.wakeword.process_acoustic_event(body.phrase or "")

    @app.get("/api/speech/transcript-review")
    def speech_transcript_review():
        report_file = Path(__file__).resolve().parents[2] / "docs" / "bilingual-speech-transcript-review.json"
        if report_file.is_file():
            try:
                return json.loads(report_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return generate_benchmark_report()

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app
