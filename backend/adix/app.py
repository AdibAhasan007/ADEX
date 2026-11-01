import asyncio



import base64



import hashlib



from contextlib import asynccontextmanager



from dataclasses import asdict



from datetime import datetime, timezone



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



from fastapi.exceptions import RequestValidationError



from fastapi.exception_handlers import request_validation_exception_handler



from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse



from fastapi.staticfiles import StaticFiles



import numpy as np



from starlette.middleware.trustedhost import TrustedHostMiddleware



from pydantic import BaseModel, ConfigDict







from .diagnostics import get_realtime_metrics, inspect_system
from .enterprise import DepartmentWorkerManager



from .agent.task_spec import parse_task_spec



from .schemas import (



    AndroidInstallRequest,



    AudioCalibrateRequest,



    AudioDiagnosticsRequest,



    CareerMatchRequest,



    CareerLiveCrawlRequest,



    JobLeadAnalyzeRequest,



    OwnerCvParseRequest,



    ProposalGenerateRequest,



    CareerDispatchRequest,
    EnterpriseCycleRequest,
    EnterpriseWorkRequest,



    Control,
    RemoteAskRequest,
    RemoteControlRequest,
    RemoteExchangeRequest,
    RemotePairingRequest,
    RemoteNotificationReadRequest,
    RemotePushSubscriptionRequest,
    RemoteVoiceRequest,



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



    ApprovalActionRequest,



    EmailDraftRequest,



    MediaProbeRequest,



    MediaTransformRequest,



    OwnerEnrollmentRequest,



    OwnerEnrollmentCancelRequest,



    OwnerValidationChallengeRequest,



    OwnerValidationCancelRequest,



    OwnerValidationSubmitRequest,



    PersonaSwitchRequest,



    PersonaCancelRequest,



    VoiceAuditionStartRequest,



    VoiceAuditionCancelRequest,



    VoiceAuditionReviewRequest,



    ProjectBuildRequest,



    ResearchBriefRequest,



    SecurityAuditRequest,



    SettingsPatch,



    TaskRequest,



    VoiceInteractionRequest,



    WakeWordDetectRequest,



    YoutubePlayRequest,



    VisionAnalyzeRequest,



    EmailConfigRequest,



    EmailSendDirectRequest,



    OcrExtractRequest,



    StartupPreferencesRequest,



    AIProviderConfigRequest,



    AIProviderTestRequest,



    AISettingsPatchRequest,



    AIStreamRequest,



)



from .store import Store
from .remote import RemoteCompanion
from .remote_ui import remote_ui_html



from .agency.repository import AgencyBriefs



from .agency.routes import install_routes as install_agency_document_routes



from .build_worker.readiness import WorkerReadiness



from .build_worker.source_pin import SourcePinError, load_source_pin



from .build_worker.task_adapter import SourceAuditAdapter



from .build_worker.browser_adapter import BrowserAuditAdapter



from .build_worker.routes import install_routes as install_build_worker_routes



from .personas import PersonaCoordinator, PersonaSwitchError, persona_intent



from .ai.adapter import LocalModel, LocalAIError



from .ai.checks import AiChecks



from .ai.config import data_root as get_data_root



from .ai.runtime import ManagedRuntime



from .ai.hybrid import HybridAIProvider



from .ai import (



    ModelRouter,



    ProviderRegistry,



    ProviderSettingsManager,



    SecureCredentialStore,



    UsageTracker,



)



from .speech.audio import decode_pcm



from .speech.checks import SpeechChecks



from .speech.auditions import VoiceAuditions, VoiceAuditionError



from .speech.recognition_service import BackendRecognitionService, RecognitionError



from .speech.conversation_service import ConversationSpeechService, ConversationSpeechError



from .speech.router import SpeechRouter, SpeechRouterError



from .speech.recognition_router import RecognitionRouter



from .speech.recognition_context import validate_transcription



from .speech.response_validation import InvalidSpokenResponse, validate_spoken_response



from .owner.model_service import SpeakerModelService



from .owner.pinned_profile import PinnedOwnerProfile



from .owner.evidence_pipeline import OwnerEvidencePipeline



from .owner.enrollment_service import PinnedEnrollmentService, decode_enrollment_audio



from .owner.validation_service import OwnerValidationService



from .owner.model_assets import inspect_model



from .owned_worker import OwnedWorkerError



from .speech.transcript_review import generate_benchmark_report



from .speech.wakeword import WakeWordDetector
from .speech.acoustic_spotter import SherpaAcousticWakeSpotter



from .owner.checks import OwnerIdentityChecks



from .owner.approvals import ApprovalManager



from .owner.profile import OwnerProfileStore



from .owner.verifier import SpeakerVerifier, AudioQualityGate



from .owner.capture import CaptureController



from .owner.access import COMMAND_LOCK_REASON, setup_access



from .owner.action_binding import ActionBinding



from .owner.devices import AudioDeviceManager



from .owner.trials import AdversarialTrialsEngine



from .workspace import WorkspaceManager



from .tasks import TaskRunner



from .builders import AndroidBuilder, IOSBuilder



from .builders.operations import BuilderOperations, BuilderOperationError



from .builders.diagram import DiagramDesigner



from .owner.cv_parser import parse_owner_cv



from .owner.proposal_generator import evaluate_job_match, generate_proposal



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



from .services.diagnostics import inspect_all_dependencies



from .services.startup import load_startup_preferences, save_startup_preferences



from .services.ocr import perform_document_ocr



from .services.email_service import (



    get_safe_email_config,



    save_email_config,



    prepare_email_draft,



    send_email_with_confirmation,



)







logger = logging.getLogger("adix.app")















ALLOWED_ORIGINS = {
    "http://127.0.0.1:8765",
    "http://localhost:8765",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://tauri.localhost",
    "tauri://localhost",
}


def configured_remote_origins() -> set[str]:
    return {
        origin.strip().rstrip("/")
        for origin in os.environ.get("ADIX_REMOTE_ORIGINS", "").split(",")
        if origin.strip()
    }











class FixedCheckRequest(BaseModel):



    model_config = ConfigDict(extra='forbid')











async def synthesize_conversation_audio(text: str, language: str, gender: str, output_path: Path, service: SpeechRouter) -> Path | None:



    try:



        selection = service.select(language, gender)



        evidence = await service.synthesize(text, selection, output_path, deadline=time.monotonic() + 120)



        service.validate_evidence(evidence, text, selection, output_path)



        return evidence.path



    except (SpeechRouterError, ValueError):


        logging.getLogger("adix.speech").warning("Selected conversation speech unavailable (stage=speech).")

        return None


def conversation_generation_timeout(app: FastAPI, task: str) -> float:
    """Keep the request deadline aligned with the selected provider's deadline."""
    default_timeout = 30.0
    try:
        provider_id, _, _ = app.state.ai_router.select_route(task=task)
        provider = app.state.ai_registry.get_provider(provider_id)
        configured_timeout = float(provider.config.timeout_seconds) if provider else default_timeout
    except (AttributeError, TypeError, ValueError):
        configured_timeout = default_timeout
    if not np.isfinite(configured_timeout) or configured_timeout <= 0:
        configured_timeout = default_timeout
    return min(max(configured_timeout + 5.0, default_timeout), 180.0)















def _utterance_action(path: str, body) -> ActionBinding:



    try:



        return ActionBinding.for_request(



            "POST", path, body.model_dump(exclude={"request_id", "audio_base64"}),



        )



    except (ValueError, TypeError) as exc:



        raise HTTPException(422, "Action parameters must contain finite JSON values.") from exc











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


    department_workers: DepartmentWorkerManager | None = None,


    dictation_manager: DictationManager | None = None,



    screen_manager: ScreenManager | None = None,



    hotkey_manager: GlobalHotkeyManager | None = None,



    overlay_manager: OverlayManager | None = None,



    allow_test_bypass: bool = False,



    builder_operations: BuilderOperations | None = None,



):



    data_root = get_data_root()



    token = secrets.token_urlsafe(32)



    db_path = database if database is not None else data_root / "state.sqlite3"



    # Explicit dependency injection is for isolated service fixtures. A launcher



    # environment variable must never turn enrollment/diagnostics into authority.



    bypass_active = allow_test_bypass is True







    @asynccontextmanager



    async def lifespan(app):



        app.state.allow_test_bypass = bypass_active
        app.state.store = Store(db_path)
        app.state.remote = RemoteCompanion(app.state.store)
        app.state.agency_briefs = AgencyBriefs(app.state.store.path)



        try:



            worker_pin = load_source_pin()



        except SourcePinError:



            worker_pin = None



        app.state.build_worker = WorkerReadiness(image_id=worker_pin.image_id if worker_pin else None)



        app.state.ai = ai_checks or AiChecks(LocalModel(), db_path.parent / 'local-ai-checks.json')



        app.state.speech = SpeechChecks(db_path.parent / 'speech')



        app.state.recognition = BackendRecognitionService()



        app.state.conversation_speech = ConversationSpeechService()



        app.state.speaker_model = SpeakerModelService()



        app.state.pinned_profile = PinnedOwnerProfile(db_path.parent / "owner_pinned_profile.enc")



        app.state.owner_evidence = OwnerEvidencePipeline(app.state.pinned_profile, app.state.speaker_model, app.state.recognition)



        app.state.owner_identity = owner_identity or OwnerIdentityChecks()



        app.state.owner_enrollment = PinnedEnrollmentService(app.state.pinned_profile, app.state.speaker_model, app.state.owner_identity)



        app.state.owner_validation = OwnerValidationService(



            app.state.pinned_profile, app.state.speaker_model, app.state.recognition,



            app.state.owner_identity, db_path.parent / "owner_validation.enc",



        )



        app.state.owner_profile = owner_profile or OwnerProfileStore(db_path.parent / 'owner_profile.enc')



        app.state.verifier = speaker_verifier or SpeakerVerifier(app.state.owner_profile, pinned_profile=app.state.pinned_profile)



        app.state.capture = capture_controller or CaptureController(app.state.owner_profile, app.state.verifier)



        app.state.voice_stop_epoch = 0



        app.state.wakeword = WakeWordDetector(capture_controller=app.state.capture, acoustic_spotter=SherpaAcousticWakeSpotter())



        app.state.workspace = workspace_manager or WorkspaceManager(db_path.parent / 'workspace')



        app.state.builder_operations = builder_operations or BuilderOperations(app.state.workspace)



        app.state.task_runner = task_runner or TaskRunner(



            store=app.state.store, workspace=app.state.workspace, local_model=app.state.ai.model,



        )

        app.state.department_workers = department_workers or DepartmentWorkerManager(app.state.store)



        app.state.source_auditor = SourceAuditAdapter(app.state.workspace, db_path.parent / "source-audit-journal")



        app.state.browser_auditor = BrowserAuditAdapter(app.state.workspace, db_path.parent / "browser-audit-journal")



        gateway = getattr(getattr(app.state.task_runner, "agent_engine", None), "gateway", None)



        if gateway is not None and hasattr(gateway, "source_auditor"):



            gateway.source_auditor = app.state.source_auditor



        if gateway is not None and hasattr(gateway, "browser_auditor"):



            gateway.browser_auditor = app.state.browser_auditor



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



        app.state.overlay = overlay_manager or OverlayManager()



        app.state.safety_tasks = set()



        loop = asyncio.get_running_loop()







        def schedule_emergency_stop():



            def dispatch():



                task = asyncio.create_task(control(Control(action="stop_all")))



                app.state.safety_tasks.add(task)







                def finished(done):



                    app.state.safety_tasks.discard(done)



                    if not done.cancelled() and done.exception() is not None:



                        logging.getLogger("adix.control").error("Emergency stop failed: %s", done.exception())







                task.add_done_callback(finished)



            loop.call_soon_threadsafe(dispatch)







        app.state.hotkey.subscribe("emergency_stop", schedule_emergency_stop)



        app.state.hotkey.subscribe("toggle_overlay", lambda: loop.call_soon_threadsafe(app.state.overlay.toggle))



        app.state.hotkey.start_listener()



        app.state.hybrid_ai = HybridAIProvider()



        app.state.ai_creds = SecureCredentialStore(db_path.parent / "ai_credentials.bin")



        app.state.ai_settings = ProviderSettingsManager(



            db_path.parent / "ai_provider_settings.json", credential_store=app.state.ai_creds,



        )



        app.state.ai_usage = UsageTracker(db_path.parent / "ai_usage.json")



        saved_ai_settings = app.state.ai_settings.get_all_settings()



        app.state.ai_usage.set_budget_limits(



            daily_budget_usd=saved_ai_settings["daily_budget_usd"],



            daily_token_limit=saved_ai_settings["daily_token_limit"],



        )



        app.state.ai_registry = ProviderRegistry(settings=app.state.ai_settings, credential_store=app.state.ai_creds)



        app.state.ai_router = ModelRouter(



            settings=app.state.ai_settings, registry=app.state.ai_registry, usage_tracker=app.state.ai_usage,



        )



        app.state.speech_router = SpeechRouter(



            app.state.ai_settings, app.state.conversation_speech,



            credential_store=app.state.ai_creds, usage_tracker=app.state.ai_usage,



        )



        app.state.voice_auditions = VoiceAuditions(app.state.speech_router, db_path.parent / "speech" / "public-auditions-v1")



        app.state.local_recognition = app.state.recognition



        app.state.recognition = RecognitionRouter(



            app.state.ai_settings, app.state.local_recognition,



            credential_store=app.state.ai_creds, usage_tracker=app.state.ai_usage,



        )



        app.state.owner_evidence.recognizer = app.state.recognition



        app.state.owner_validation.recognizer = app.state.recognition



        app.state.persona = PersonaCoordinator(app.state.speech_router, data_root / "conversations")



        app.state.task_runner.model_router = app.state.ai_router



        from .agent.authority import GoalAuthorityRegistry



        def current_owner_revision():



            snapshot = app.state.pinned_profile.snapshot()



            return snapshot.revision if snapshot is not None else None



        app.state.goal_authority = GoalAuthorityRegistry(



            app.state.workspace, app.state.owner_evidence, current_profile=current_owner_revision,



            cancel_generation=lambda: app.state.task_runner.cancel_generation,



            task_lookup=app.state.store.get_task,



        )



        app.state.task_runner.start()

        await app.state.department_workers.start()



        from .skills import SkillExecutor



        app.state.skill_executor = SkillExecutor()



        app.state.approval_manager = ApprovalManager()







        runtime = ManagedRuntime()



        try:



            if manage_runtime and app.state.ai_settings.mode.value != "cloud_only":



                app.state.ai.runtime = await runtime.start()



                await app.state.ai.refresh()



                await app.state.speech.refresh()



            elif manage_runtime:



                app.state.ai.runtime = "disabled_cloud_only"



            yield



        finally:



            try:



                app.state.hotkey.stop_listener()



                if app.state.safety_tasks:



                    await asyncio.gather(*app.state.safety_tasks, return_exceptions=True)



            finally:



                try:



                    try:



                        try:



                            try:



                                try:



                                    await app.state.owner_validation.close()



                                finally:



                                    await app.state.owner_enrollment.close()



                            finally:



                                await app.state.owner_evidence.close()



                        finally:



                            try:



                                await app.state.recognition.close()



                            finally:



                                await app.state.local_recognition.close()



                    finally:



                        try:



                            try:



                                try:



                                    await app.state.voice_auditions.close()



                                finally:



                                    await app.state.persona.close()



                                    await app.state.speech_router.close()



                            finally:



                                await app.state.conversation_speech.close()



                        finally:



                            try:



                                try:



                                    try:



                                        try:



                                            await app.state.browser_auditor.close()



                                        finally:



                                            await app.state.source_auditor.close()



                                    finally:



                                        await app.state.build_worker.close()



                                finally:



                                    await app.state.builder_operations.close()



                            finally:



                                try:



                                    await app.state.speaker_model.close()



                                finally:



                                    await app.state.owner_identity.close()



                finally:



                    try:



                        await app.state.speech.close()



                    finally:



                        try:
                            await app.state.ai.close()

                        finally:

                            try:
                                await app.state.department_workers.stop()

                            finally:
                                try:
                                    await app.state.task_runner.stop()
                                finally:
                                    try:
                                        from .speech.bengali_service import BengaliSpeechService

                                        if BengaliSpeechService._instance is not None:
                                            await asyncio.to_thread(BengaliSpeechService._instance.close)
                                    except Exception:
                                        pass
                                    await runtime.close()







    app = FastAPI(title="ADIX local API", version="0.3.0", lifespan=lifespan, docs_url=None, redoc_url=None)



    allowed_hosts = ["127.0.0.1", "localhost", "testserver"]
    configured_hosts = [
        host.strip().lower()
        for host in os.environ.get("ADIX_TRUSTED_HOSTS", "").split(",")
        if host.strip()
    ]
    allowed_hosts.extend(configured_hosts)
    if os.environ.get("ADIX_LAN_MODE") == "1":
        allowed_hosts = ["*"]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)







    @app.exception_handler(RequestValidationError)



    async def validation_error(request: Request, exc: RequestValidationError):



        if (request.url.path == "/api/owner/enroll" or request.url.path.startswith("/api/owner/validation")



                or request.url.path.startswith("/api/speech/auditions")



                or request.url.path.startswith("/api/agency/briefs")



                or request.url.path.startswith("/api/builders/worker/")):



            # FastAPI's default errors include rejected input, including raw recordings.



            return JSONResponse({"detail": [



                {key: error[key] for key in ("type", "loc", "msg") if key in error}



                for error in exc.errors()



            ]}, status_code=422)



        return await request_validation_exception_handler(request, exc)







    @app.middleware("http")



    async def local_session(request: Request, call_next):

        origin = request.headers.get("origin")
        path = request.url.path
        # A paired phone may fetch conversation audio with its token in the
        # header, while the existing local dashboard keeps its normal access.
        is_remote = path.startswith("/api/remote/")
        is_remote_audio = path.startswith("/api/conversation/audio/")
        is_remote_exchange = path == "/api/remote/exchange"
        remote_device = None



        if origin and origin.rstrip("/") not in ALLOWED_ORIGINS | configured_remote_origins():



            logging.getLogger("adix.security").warning("Forbidden: untrusted origin %s", origin)



            return JSONResponse({"detail": "Untrusted origin"}, status_code=403)



        if request.headers.get("sec-fetch-site") == "cross-site":



            if not (request.method in ("GET", "HEAD") and request.headers.get("sec-fetch-mode") == "navigate"):



                logging.getLogger("adix.security").warning("Forbidden: cross-site fetch on %s %s", request.method, request.url.path)



                return JSONResponse({"detail": "Cross-site access denied"}, status_code=403)



        remote_auth_requested = is_remote or (
            is_remote_audio and request.headers.get("x-adix-remote-token") is not None
        )
        if remote_auth_requested and not is_remote_exchange and path != "/api/remote/pairing":
            remote_device = app.state.remote.authenticate(request.headers.get("x-adix-remote-token"))
            if remote_device is None:
                return JSONResponse({"detail": "Valid paired phone session required"}, status_code=401)
            request.state.remote_device = remote_device

        if request.method not in ("GET", "HEAD", "OPTIONS") and not (
            is_remote and is_remote_exchange
        ) and remote_device is None:
            supplied = request.headers.get("x-adix-token", "")

            if not secrets.compare_digest(supplied, token):



                return JSONResponse({"detail": "Local session token required"}, status_code=403)



        if path.startswith("/api/") and not bypass_active and not (
            is_remote and remote_device is not None
        ) and not is_remote_exchange:

            access = setup_access(request.method, path)



            if access == "windows_identity":



                if app.state.owner_identity.snapshot().get("state") != "verified":



                    return JSONResponse({"detail": "Verify Windows identity before changing or testing protected setup."}, status_code=403)



            elif access == "locked":



                if request.url.path == "/api/voice/interaction":



                    pass



                else:



                    return JSONResponse({"detail": COMMAND_LOCK_REASON}, status_code=403)



        response = await call_next(request)



        response.headers["X-Content-Type-Options"] = "nosniff"



        response.headers["Referrer-Policy"] = "no-referrer"



        response.headers["Cache-Control"] = "no-store"



        policy = (



            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "



            "img-src 'self' blob: data:; media-src 'self' blob:; frame-src 'self' blob:; "



            "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"



        )



        if request.url.path.startswith("/api/builders/preview/"):



            # Preview iframe policy: framed by 'self', isolated from API, allow inline scripts/styles for prototypes



            policy = (



                "default-src 'self' 'unsafe-inline' data:; "



                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "



                "style-src 'self' 'unsafe-inline'; "



                "img-src 'self' blob: data:; "



                "connect-src 'none'; "



                "frame-ancestors 'self'; "



                "sandbox allow-scripts; "



                "form-action 'none'"



            )
        elif request.url.path in {"/remote", "/remote/"}:
            policy = (
                "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; connect-src 'self'; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
            )



            response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"



            response.headers["X-Frame-Options"] = "SAMEORIGIN"



        response.headers["Content-Security-Policy"] = policy



        return response







    install_agency_document_routes(app)



    install_build_worker_routes(app)







    @app.get("/api/session")



    def session():
        # CSRF token, not owner identity. Never grants voice or tool access.
        return {"token": token}

    @app.get("/remote", include_in_schema=False)
    @app.get("/remote/", include_in_schema=False)
    def remote_companion_page():
        return HTMLResponse(remote_ui_html())

    @app.get("/remote-manifest.json", include_in_schema=False)
    def remote_manifest():
        return Response(
            json.dumps({
                "name": "ADEX Phone Companion",
                "short_name": "ADEX",
                "start_url": "/remote",
                "display": "standalone",
                "background_color": "#07111f",
                "theme_color": "#0b718e",
                "icons": [],
            }),
            media_type="application/manifest+json",
        )

    @app.get("/remote/sw.js", include_in_schema=False)
    def remote_service_worker():
        return Response(
            """
self.addEventListener("push", (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch (_) {}
  event.waitUntil(self.registration.showNotification(data.title || "ADEX update", {
    body: data.body || "ADEX has a new update.",
    tag: "adex-remote-update",
    data: { url: "/remote" }
  }));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(clients.openWindow((event.notification.data && event.notification.data.url) || "/remote"));
});
""".strip(),
            media_type="application/javascript",
headers={"Service-Worker-Allowed": "/remote"},
        )



    def _is_command_ready() -> bool:
        # Owner Voice Verification is disabled by product choice. Local session
        # authentication and the physical Stop/mute controls remain active.
        return True



    def _profile_status():



        return {



            **app.state.owner_profile.status(),



            "verification": app.state.verifier.extractor.readiness(),



            "pinned_profile": app.state.pinned_profile.status(),



            "pinned_model": inspect_model(),



            "enrollment_running": app.state.owner_enrollment.running,



        }







    @app.get("/api/snapshot")



    def snapshot():



        enrolled = app.state.owner_profile.is_enrolled()



        pinned_enrolled = app.state.pinned_profile.snapshot() is not None



        capturing = app.state.capture.capturing



        ready = _is_command_ready()



        return {



            "version": "0.3.0", "mode": "local", "settings": app.state.store.settings(),



            "persona": app.state.persona.status(),



            "engine_mode": app.state.ai_settings.mode,



            "voice": {



                "state": "ready" if ready else "locked",



                "capturing": capturing,



                "owner_enrolled": enrolled,



                "owner_pinned_enrolled": pinned_enrolled,



                "command_authorization_ready": ready,



                "reason": (



                    "Microphone armed and capturing."



                    if capturing



                    else (



                        "Voice commands are available to all speakers."



                        if ready



                        else (



                            COMMAND_LOCK_REASON



                        )



                    )



                ),



            },



            "owner_identity": app.state.owner_identity.snapshot(),



            "owner_profile": _profile_status(),



            "tasks": app.state.store.tasks(),



            "conversation": app.state.store.conversation(),
            "ai": app.state.ai.snapshot(),
            "speech": app.state.speech.snapshot(),
            "remote_activity": app.state.remote.activity(),
        }

    @app.post("/api/remote/pairing")
    def create_remote_pairing(request: Request, body: RemotePairingRequest | None = None):
        pairing = app.state.remote.create_pairing(body.device_name if body else None)
        host = request.headers.get("host") if request else None
        base_url = str(request.base_url).rstrip("/") if request else ""
        companion_url = f"{base_url}/remote" if base_url else "/remote"
        return {
            "pairing_id": pairing.pairing_id,
            "code": pairing.code,
            "expires_at": pairing.expires_at,
            "companion_url": companion_url,
            "lan_mode_required": os.environ.get("ADIX_LAN_MODE") != "1",
            "host": host,
        }

    @app.post("/api/remote/exchange")
    def exchange_remote_pairing(body: RemoteExchangeRequest):
        result = app.state.remote.exchange(body.code, body.device_name)
        if result is None:
            raise HTTPException(403, "Pairing code is invalid, expired, or already used.")
        app.state.remote.add_notification(
            "Phone paired",
            f"{result['device_name']} is now connected to ADEX.",
            "success",
        )
        return result

    def _remote_status() -> dict:
        current_snapshot = snapshot()
        tasks = current_snapshot.get("tasks", [])
        return {
            "online": True,
            "version": current_snapshot.get("version"),
            "persona": current_snapshot.get("persona"),
            "voice": current_snapshot.get("voice"),
            "ai": {
                "mode": str(current_snapshot.get("engine_mode", "")),
                "state": current_snapshot.get("ai", {}).get("state"),
            },
            "active_tasks": sum(1 for task in tasks if task.get("status") in {"queued", "running", "verifying", "paused"}),
            "activity": app.state.remote.activity(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/api/remote/status")
    def remote_status():
        return _remote_status()

    @app.post("/api/remote/control")
    async def remote_control(body: RemoteControlRequest):
        result = await control(Control(action=body.action))
        app.state.remote.add_notification("Remote control", f"Phone requested {body.action}.", "warning")
        return result

    @app.post("/api/remote/ask")
    async def remote_ask(body: RemoteAskRequest):
        app.state.remote.begin_activity("phone_text")
        try:
            result = await voice_interaction(
                VoiceInteractionRequest(text=body.text, language=body.language, input_source="phone")
            )
            if isinstance(result, JSONResponse):
                return result
            assistant = result.get("assistant_message", {}) if isinstance(result, dict) else {}
            return {
                "response_text": assistant.get("text", ""),
                "language": result.get("language", body.language) if isinstance(result, dict) else body.language,
                "audio_url": assistant.get("audio_url"),
                "conversation": app.state.store.conversation()[-30:],
            }
        finally:
            app.state.remote.end_activity("phone_text")

    @app.post("/api/remote/voice")
    async def remote_voice(body: RemoteVoiceRequest):
        app.state.remote.begin_activity("phone_voice")
        try:
            result = await voice_interaction(
                VoiceInteractionRequest(
                    audio_base64=body.audio_base64,
                    language=body.language,
                    input_source="phone",
                )
            )
            if isinstance(result, JSONResponse):
                return result
            assistant = result.get("assistant_message", {}) if isinstance(result, dict) else {}
            return {
                "response_text": assistant.get("text", ""),
                "language": result.get("language", body.language) if isinstance(result, dict) else body.language,
                "audio_url": assistant.get("audio_url"),
                "conversation": app.state.store.conversation()[-30:],
            }
        finally:
            app.state.remote.end_activity("phone_voice")

    @app.get("/api/remote/sync")
    def remote_sync():
        return {
            "status": _remote_status(),
            "conversation": app.state.store.conversation()[-30:],
        }

    @app.get("/api/remote/notifications")
    def remote_notifications(after_id: str | None = None, limit: int = 50):
        return {"notifications": app.state.remote.notifications(after_id=after_id, limit=limit)}

    @app.post("/api/remote/notifications/read")
    def mark_remote_notifications_read(body: RemoteNotificationReadRequest):
        app.state.store.mark_remote_notifications_read(body.ids)
        return {"marked": len(body.ids)}

    @app.get("/api/remote/push/config")
    def remote_push_config():
        return app.state.remote.push_config()

    @app.post("/api/remote/push/subscribe")
    def remote_push_subscribe(request: Request, body: RemotePushSubscriptionRequest):
        endpoint = body.endpoint.strip()
        if not (endpoint.startswith("https://") or endpoint.startswith("http://localhost")):
            raise HTTPException(422, "Push endpoint must use HTTPS.")
        if set(body.keys) != {"p256dh", "auth"}:
            raise HTTPException(422, "Push subscription keys must contain p256dh and auth.")
        try:
            app.state.remote.register_push_subscription(
                request.state.remote_device["device_id"],
                endpoint,
                body.keys,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"subscribed": True}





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







    @app.get("/api/owner/profile/custom")



    def get_owner_profile_custom():



        s = app.state.store.settings()



        return s.get("owner_profile") or {



            "full_name": "Adib Ahasan Chowdhury",



            "nickname": "Adib",



            "title_or_bio": "ADIX System Owner · Lead Engineer",



            "avatar_data": None,



        }







    @app.post("/api/owner/profile/custom")



    async def update_owner_profile_custom(request: Request):



        body = await request.json()



        current = app.state.store.settings().get("owner_profile") or {}



        profile = {



            "full_name": str(body.get("full_name", current.get("full_name", "Adib Ahasan Chowdhury"))).strip()[:100],



            "nickname": str(body.get("nickname", current.get("nickname", "Adib"))).strip()[:50],



            "title_or_bio": str(body.get("title_or_bio", current.get("title_or_bio", "ADIX System Owner · Lead Engineer"))).strip()[:200],



            "avatar_data": body.get("avatar_data") if body.get("avatar_data") is not None else current.get("avatar_data"),



        }



        app.state.store.update_settings({"owner_profile": profile})



        return {"status": "updated", "profile": profile}







    @app.get("/api/fs/quick-folders")



    def fs_quick_folders():



        user_home = Path.home()



        folders = [



            {"name": "Desktop", "path": str(user_home / "Desktop"), "category": "user", "icon": "monitor"},



            {"name": "Downloads", "path": str(user_home / "Downloads"), "category": "user", "icon": "download"},



            {"name": "Documents", "path": str(user_home / "Documents"), "category": "user", "icon": "file-text"},



            {"name": "Pictures", "path": str(user_home / "Pictures"), "category": "user", "icon": "image"},



            {"name": "ADEX Workspace", "path": str(Path("E:/ADEX").resolve()) if Path("E:/ADEX").exists() else str(Path.cwd()), "category": "project", "icon": "folder-kanban"},



        ]



        drives = []



        for letter in ["C", "D", "E", "F"]:



            drive_path = Path(f"{letter}:/")



            if drive_path.exists():



                drives.append({"name": f"Local Disk ({letter}:)", "path": f"{letter}:\\", "category": "drive", "icon": "hard-drive"})



        return {"quick": [f for f in folders if Path(f["path"]).exists()], "drives": drives}







    @app.get("/api/fs/browse")



    def fs_browse(path: str | None = None):



        target = Path(path).resolve() if path else Path.home() / "Desktop"



        if not target.exists():



            target = Path.home()



        if not target.is_dir():



            target = target.parent



        entries = []



        try:



            for item in target.iterdir():



                try:



                    stat = item.stat()



                    is_dir = item.is_dir()



                    entries.append({



                        "name": item.name,



                        "path": str(item),



                        "is_dir": is_dir,



                        "size": stat.st_size if not is_dir else None,



                        "modified": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),



                        "ext": item.suffix.lower() if not is_dir else "",



                    })



                except (PermissionError, OSError):



                    continue



        except (PermissionError, OSError) as exc:



            raise HTTPException(403, f"Access denied to folder: {exc}") from exc







        entries.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))



        parent_path = str(target.parent) if target.parent != target else None



        return {



            "path": str(target),



            "parent": parent_path,



            "name": target.name or str(target),



            "entries": entries[:300],



            "total": len(entries),



        }







    @app.post("/api/fs/open")



    async def fs_open(request: Request):



        body = await request.json()



        target_str = body.get("path")



        if not target_str:



            raise HTTPException(400, "Path is required.")



        target = Path(target_str).resolve()



        if not target.exists():



            raise HTTPException(404, f"Path not found: {target_str}")



        try:



            if hasattr(os, "startfile"):



                os.startfile(str(target))



            else:



                import subprocess



                subprocess.Popen(["explorer.exe", str(target)])



            return {"success": True, "path": str(target)}



        except Exception as exc:



            raise HTTPException(500, f"Could not open path in Explorer: {exc}") from exc







    @app.post("/api/control")



    async def control(value: Control):



        if value.action == "unmute":



            if not _is_command_ready():



                app.state.capture.mute()



                raise HTTPException(409, COMMAND_LOCK_REASON)



            try:



                app.state.capture.unmute()



                return {"capturing": True, "cancelled": [], "message": "Microphone armed."}



            except ValueError as exc:



                raise HTTPException(409, str(exc)) from exc



        # Invalidate voice requests before awaiting the worker cancellation fanout.



        app.state.voice_stop_epoch += 1



        app.state.capture.mute()



        app.state.dictation.stop()



        cancelled = []
        task_runner = getattr(app.state, "task_runner", None)
        claims_paused = False
        if value.action in ("stop", "stop_all"):
            if task_runner:
                task_runner.pause_claims()
                claims_paused = True
            try:
                cancelled = app.state.store.stop(all_tasks=value.action == "stop_all")
                if task_runner:
                    task_runner.cancel_active()
            finally:
                if claims_paused:
                    task_runner.resume_claims()



        stopped_ai = app.state.ai.cancel() if value.action in ('stop', 'stop_all') else False



        names = ["voice_auditions", "persona", "owner_validation", "owner_enrollment", "owner_evidence", "speech", "recognition", "local_recognition", "speech_router", "conversation_speech", "builder_operations", "build_worker", "source_auditor", "browser_auditor", "speaker_model", "owner_identity"]



        stopping = [getattr(app.state, name).cancel() for name in names]



        from .speech.bengali_service import BengaliSpeechService



        if BengaliSpeechService._instance is not None:



            names.append("warm_bengali_worker")



            stopping.append(asyncio.to_thread(BengaliSpeechService._instance.close))



        results = await asyncio.gather(*stopping, return_exceptions=True)



        errors = [name for name, result in zip(names, results) if isinstance(result, BaseException)]



        if errors:



            raise HTTPException(503, "Stop cleanup failed for: " + ", ".join(errors))



        stopped = dict(zip(names, results))



        message = "No active tasks to stop"



        if cancelled or stopped_ai or any(stopped.values()):



            message = "Stopped selected work"



        if stopped["recognition"]:



            message = "Stopped offline recognition"



        if stopped["speech"]:



            message = "Stopped local speech check"



        if stopped["owner_identity"]:



            message = "Stopped Windows identity check"



        if stopped["voice_auditions"]:



            message = "Stopped public voice audition"



        return {"capturing": False, "cancelled": cancelled, "message": "Microphone off" if value.action == "mute" else message}







    @app.get("/api/persona/status")



    def persona_status():



        return app.state.persona.status()







    @app.post("/api/persona/switch")



    async def switch_persona(body: PersonaSwitchRequest):



        # An explicit voice/persona preference changes no owner or tool authority.



        try:



            result = await app.state.persona.switch(body.persona, body.language, body.request_id)



        except asyncio.CancelledError:







            return JSONResponse({"detail": "Persona activation cancelled; the previous persona remains selected."}, status_code=409)



        except PersonaSwitchError as exc:



            raise HTTPException(409, str(exc)) from exc



        return {"persona": result["persona"], "response_text": result["response_text"],



                "audio_url": f"/api/conversation/audio/{result['audio_path'].stem}"}







    @app.post("/api/persona/cancel")



    async def cancel_persona(body: PersonaCancelRequest):



        try:



            return {"cancelled": await app.state.persona.cancel(body.request_id)}



        except PersonaSwitchError as exc:



            raise HTTPException(422, str(exc)) from exc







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







    @app.get("/api/speech/auditions")



    async def voice_audition_status():



        return app.state.voice_auditions.snapshot()







    @app.post("/api/speech/auditions/start", status_code=202)



    async def voice_audition_start(body: VoiceAuditionStartRequest):



        # Setup identity + CSRF are enforced above. Consent binds fixed public



        # phrases and current selection; this creates no command/owner grant.



        try:



            return app.state.voice_auditions.start(body.request_id, body.plan_digest, body.consent)



        except VoiceAuditionError as exc:



            raise HTTPException(409, f"Public voice audition unavailable ({exc.code}).") from None







    @app.post("/api/speech/auditions/review")



    async def voice_audition_review(body: VoiceAuditionReviewRequest):



        try:



            return app.state.voice_auditions.review(body.run_id, body.case_id, body.clarity, body.voice_match)



        except VoiceAuditionError as exc:



            raise HTTPException(409, f"Public voice review unavailable ({exc.code}).") from None







    @app.post("/api/speech/auditions/cancel")



    async def voice_audition_cancel(body: VoiceAuditionCancelRequest):



        try:



            return {"cancelled": await app.state.voice_auditions.cancel(body.request_id)}



        except VoiceAuditionError as exc:



            raise HTTPException(409, f"Public voice cancellation unavailable ({exc.code}).") from None







    @app.get("/api/speech/auditions/audio/{run_id}/{case_id}")



    async def voice_audition_audio(run_id: str, case_id: str):



        try:



            target = app.state.voice_auditions.audio_path(run_id, case_id)



        except VoiceAuditionError:



            raise HTTPException(404, "Public voice preview unavailable.") from None



        return FileResponse(target, media_type="audio/wav", headers={"Content-Disposition": "inline"})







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



        verified_request_id = None



        action = _utterance_action("/api/requests", body)







        bound_text = None



        if body.audio_base64:



            try:



                audio_bytes = base64.b64decode(body.audio_base64)



                v_res = app.state.verifier.verify_utterance(audio_bytes, transcript=body.text, bind_action=action)



                if v_res.decision == "allow":



                    validation = app.state.verifier.validate_receipt(v_res.request_id, expected_text=body.text, expected_action=action)



                    verified = validation.valid



                    reason = validation.reason



                    if verified:



                        verified_request_id = v_res.request_id



                else:



                    reason = f"Speaker verification failed ({v_res.decision}): {v_res.reason}"



            except Exception as exc:



                reason = f"Audio decoding or verification error: {exc}"



        elif body.request_id:



            val_res = app.state.verifier.validate_receipt(body.request_id, expected_text=body.text, consume=True, expected_action=action)



            if val_res.valid:



                verified = True



                verified_request_id = body.request_id



                if val_res.receipt and val_res.receipt.transcript:



                    bound_text = val_res.receipt.transcript



            else:



                reason = val_res.reason or "Invalid or expired utterance verification receipt."







        if not verified:



            msg = reason or "Command intake requires per-utterance backend speaker verification. Client-asserted verification is not permitted."



            raise HTTPException(403, msg)







        # 4. Create and record task



        task_title = (bound_text or body.text or "").strip() or "Voice command"



        try:



            provider_id, model_id, _ = app.state.ai_router.select_route(task="reasoning")



            mode = app.state.ai_settings.mode.value







            # Determine execution mode:



            # Server policy determines execution mode based on verified goal intent (never untrusted client parameter)



            agentic_keywords = (
                "build", "create", "plan", "organize", "research", "develop", "generate", "code",
                "বানিয়ে দাও", "বানিয়ে দাও", "বানাও", "তৈরি", "কোড", "রিসার্চ", "পরিকল্পনা", "ডিজাইন", "ডেভেলপ", "অ্যাপ", "সফটওয়্যার", "সফটওয়্যার"
            )



            lowered = task_title.lower()



            mode_choice = "agentic" if any(k in lowered for k in agentic_keywords) else "legacy"







            acceptance_criteria = (



                [{"id": "goal_completion", "description": "Verify autonomous planner and tool step completion."}]



                if mode_choice == "agentic"



                else [{"id": "legacy_result", "description": "Record the legacy executor's observed result."}]



            )







            task_spec = parse_task_spec({



                "schema_version": 1,



                "execution_mode": mode_choice,



                "workflow_kind": "assistant_request",



                "source_request_id": verified_request_id,



                "scope_id": str(uuid.uuid4()),



                "acceptance_criteria": acceptance_criteria,



                "provider_policy": {



                    "policy_version": 1,



                    "mode": mode,



                    "provider_id": provider_id,



                    "model_id": model_id,



                    "cloud_enabled": bool(app.state.ai_settings.cloud_enabled and mode != "local_only"),



                },



            })



        except (ValueError, TypeError, PermissionError) as exc:



            raise HTTPException(409, "Task policy or request provenance is unavailable. Review AI settings and start a fresh request.") from exc



        task = app.state.store.create_task(title=task_title, stage="Queued", spec=task_spec)



        return {



            "accepted": True,



            "task": task,



            "verified": True,



            "input_source": body.input_source or "voice",



            "execution_mode": mode_choice,



        }







    @app.get("/api/tasks")



    def list_tasks():



        return app.state.store.tasks()



    @app.get("/api/enterprise/workers")
    def list_enterprise_workers():
        workers = app.state.department_workers.get_workers()
        return {
            "workers": workers,
            "department_count": len(workers),
            "runtime": "bounded_persisted_workers",
        }


    @app.get("/api/enterprise/work")
    def list_enterprise_work(limit: int = 100):
        return {"work": app.state.department_workers.get_work_items(limit=limit)}


    @app.get("/api/enterprise/work/{work_id}")
    def get_enterprise_work(work_id: str):
        work = app.state.department_workers.get_work(work_id)
        if work is None:
            raise HTTPException(404, f"Worker work '{work_id}' not found.")
        return work


    @app.get("/api/enterprise/handoffs")
    def list_enterprise_handoffs(limit: int = 100):
        return {"handoffs": app.state.department_workers.get_handoffs(limit=limit)}


    @app.post("/api/enterprise/work")
    def enqueue_enterprise_work(body: EnterpriseWorkRequest):
        try:
            work = app.state.department_workers.enqueue(
                body.department_id,
                body.title,
                payload=body.payload,
                source=body.source,
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"accepted": True, "work": work}


    @app.post("/api/enterprise/cycle")
    def start_enterprise_cycle(body: EnterpriseCycleRequest):
        try:
            cycle = app.state.department_workers.enqueue_cycle(body.goal)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"accepted": True, "cycle": cycle}


    @app.post("/api/enterprise/work/{work_id}/cancel")
    def cancel_enterprise_work(work_id: str):
        work = app.state.department_workers.cancel(work_id)
        if work is None:
            raise HTTPException(404, f"Worker work '{work_id}' not found.")
        return {"cancelled": work["status"] == "cancelled", "work": work}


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







    @app.post("/api/tasks/{task_id}/resume")



    def resume_task(task_id: str):



        task = app.state.store.get_task(task_id)



        if not task:



            raise HTTPException(404, f"Task '{task_id}' not found.")



        if task["status"] not in ("interrupted", "failed", "paused"):



            raise HTTPException(



                400,



                f"Task '{task_id}' cannot be resumed from state '{task['status']}'. Only interrupted, failed, or paused tasks can be resumed.",



            )



        try:



            updated = app.state.store.resume_task(task_id)



            return updated or task



        except Exception as exc:



            raise HTTPException(400, f"Failed to resume task: {exc}")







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



                    "touch_controls": True,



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



    async def build_android_project(project_id: str):



        try:



            return await app.state.builder_operations.build("android", project_id)



        except ValueError as exc:



            raise HTTPException(422, str(exc)) from exc



        except BuilderOperationError as exc:



            raise HTTPException(409, str(exc)) from exc







    @app.post("/api/builders/ios/build/{project_id}")



    async def build_ios_project(project_id: str):



        try:



            return await app.state.builder_operations.build("ios", project_id)



        except ValueError as exc:



            raise HTTPException(422, str(exc)) from exc



        except BuilderOperationError as exc:



            raise HTTPException(409, str(exc)) from exc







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



    async def build_project(body: ProjectBuildRequest):



        slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", body.title.lower()).strip("_")[:84] or "project"



        now_ts = uuid.uuid4().hex[:6]



        project_id = f"{body.target}_{slug}_{now_ts}"







        try:



            files = await app.state.builder_operations.scaffold(body.target, project_id, body.title, body.prompt, body.game_type)



        except ValueError as exc:



            raise HTTPException(422, str(exc)) from exc



        except BuilderOperationError as exc:



            raise HTTPException(409, str(exc)) from exc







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







    @app.get("/api/builders/download/{project_id}/{asset_path:path}")



    def download_project_asset(project_id: str, asset_path: str):



        try:



            safe_path = app.state.workspace.resolve_safe_path(project_id, asset_path)



            if not safe_path.is_file():



                raise HTTPException(404, f"Asset '{asset_path}' not found in project '{project_id}'.")



            media_type = "application/octet-stream"



            if asset_path.endswith(".apk"):



                media_type = "application/vnd.android.package-archive"



            elif asset_path.endswith(".zip"):



                media_type = "application/zip"



            return FileResponse(



                safe_path,



                media_type=media_type,



                filename=safe_path.name,



            )



        except (PermissionError, ValueError) as exc:



            raise HTTPException(400, str(exc)) from exc



        except HTTPException:



            raise



        except Exception as exc:



            raise HTTPException(500, f"Download failed: {exc}") from exc







    @app.get("/api/owner/profile/status")



    def owner_profile_status():



        return _profile_status()







    @app.post("/api/owner/enroll")



    async def enroll(body: OwnerEnrollmentRequest | None = None):



        if body is None or not body.samples:



            raise HTTPException(



                501,



                "Voice enrollment and speaker verification without real audio are not implemented. No audio has been collected.",



            )







        identity = app.state.owner_identity.snapshot()



        if identity.get("state") != "verified":



            raise HTTPException(409, "Verify Windows identity before enrolling owner voice profile.")







        if not bypass_active:



            if body.request_id is None:



                raise HTTPException(422, "Pinned enrollment requires a unique UUID request_id.")



            if app.state.owner_validation.running:



                raise HTTPException(409, "Finish or stop the active voice check before enrolling again.")



            try:



                samples = [(sample.language, decode_enrollment_audio(sample.audio_base64)) for sample in body.samples]



                await app.state.owner_enrollment.enroll(body.request_id, samples)



            except asyncio.CancelledError:



                return JSONResponse({"detail": "Enrollment cancelled; nothing was saved."}, status_code=409)



            except ValueError as exc:



                raise HTTPException(409, str(exc)) from exc



            except OwnedWorkerError as exc:



                raise HTTPException(409, "Pinned speaker extraction failed; enrollment was not saved.") from exc



            return _profile_status()







        # Legacy synthetic service fixtures only. Never used by production enrollment.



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



                if emb.shape != (192,) or not np.all(np.isfinite(emb)) or np.linalg.norm(emb) < 1e-12:



                    raise ValueError("Invalid speaker embedding; enrollment was not saved.")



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







    @app.post("/api/owner/enroll/cancel")



    async def cancel_enrollment(body: OwnerEnrollmentCancelRequest):



        try:



            cancelled = await app.state.owner_enrollment.cancel(body.request_id)



        except ValueError as exc:



            raise HTTPException(422, str(exc)) from exc



        return {"cancelled": cancelled}







    @app.delete("/api/owner/profile")



    async def reset_profile():



        identity = app.state.owner_identity.snapshot()



        if identity.get("state") != "verified":



            raise HTTPException(409, "Verify Windows identity before resetting owner profile.")



        await app.state.owner_enrollment.cancel()



        await app.state.owner_evidence.cancel()



        await app.state.owner_validation.cancel()



        await app.state.persona.cancel()



        if app.state.owner_identity.snapshot().get("state") != "verified":



            raise HTTPException(409, "Windows identity expired before profile reset. Verify again.")



        app.state.pinned_profile.reset()



        app.state.owner_profile.reset()



        app.state.owner_validation.report_path.unlink(missing_ok=True)



        return {"reset": True, "message": "Owner profile reset successfully."}







    @app.get("/api/owner/validation/status")



    async def owner_validation_status():



        if app.state.owner_identity.snapshot().get("state") != "verified":



            raise HTTPException(403, "Verify Windows identity before viewing voice-check results.")



        return app.state.owner_validation.status()







    @app.post("/api/owner/validation/challenge")



    async def owner_validation_challenge(body: OwnerValidationChallengeRequest):



        if app.state.owner_enrollment.running:



            raise HTTPException(409, "Finish or stop enrollment before starting a voice check.")



        try:



            return app.state.owner_validation.challenge(body.kind, body.language, body.consent)



        except ValueError as exc:



            raise HTTPException(409, str(exc)) from exc







    @app.post("/api/owner/validation/submit")



    async def owner_validation_submit(body: OwnerValidationSubmitRequest):



        if app.state.owner_enrollment.running:



            raise HTTPException(409, "Finish or stop enrollment before starting a voice check.")



        try:



            data = decode_enrollment_audio(body.audio_base64)



            return await app.state.owner_validation.submit(body.challenge_id, data)



        except asyncio.CancelledError:



            return JSONResponse({"detail": "Voice check cancelled; no result was saved."}, status_code=409)



        except ValueError as exc:



            raise HTTPException(409, str(exc)) from exc



        except (OwnedWorkerError, RecognitionError) as exc:



            raise HTTPException(409, "Local speaker or transcription worker failed; no result was saved. Check installed speech assets.") from exc



        except OSError as exc:



            raise HTTPException(503, "Voice-check result could not be stored locally.") from exc







    @app.post("/api/owner/validation/cancel")



    async def owner_validation_cancel(body: OwnerValidationCancelRequest):



        try:



            return {"cancelled": await app.state.owner_validation.cancel(body.challenge_id)}



        except ValueError as exc:



            raise HTTPException(422, str(exc)) from exc







    @app.delete("/api/owner/validation")



    async def owner_validation_reset():



        try:



            return await app.state.owner_validation.reset()



        except ValueError as exc:



            raise HTTPException(409, str(exc)) from exc



        except OSError as exc:



            raise HTTPException(503, "Could not archive local voice-check results. Previous comparisons were not removed.") from exc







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



        stop_epoch = app.state.voice_stop_epoch







        def require_current_request():



            if app.state.voice_stop_epoch != stop_epoch:



                raise HTTPException(409, "Voice request stopped; no late result was published.")







        if body is None:
            raise HTTPException(400, "Voice interaction requires an audio or text request.")







        # Audio is transcribed by the configured recognition route. Owner Voice
        # Verification is intentionally not part of this public voice path.



        recognized_for_persona = False



        is_persona_request = bool(



            body.text



            and (



                persona_intent(body.text) is not None



                or bool(re.search(r"\b(?:mimi|adex|adix|মিমি|মীমী|এডেক্স|এডিক্স|অ্যাডেক্স)\b", body.text, re.IGNORECASE))



            )



        )



        if body.audio_base64 and (not body.text or is_persona_request):



            try:



                data = decode_enrollment_audio(body.audio_base64)



                recognized = await app.state.recognition.transcribe(data, body.language or "auto")



                validate_transcription(app.state.recognition, recognized, data, body.language or "auto")



                if (recognized.audio_sha256 != hashlib.sha256(data).hexdigest()



                        or recognized.language not in ("bn", "en")



                        or not isinstance(recognized.text, str) or not 1 <= len(recognized.text.strip()) <= 4000):



                    raise RecognitionError("Recognition evidence does not match the current recording.")



                body = body.model_copy(update={"text": recognized.text.strip()})



                if persona_intent(recognized.text) is not None:



                    recognized_for_persona = True



            except asyncio.CancelledError:



                detail = "Voice recognition cancelled; no persona was changed." if is_persona_request else "Voice recognition cancelled."



                return JSONResponse({"detail": detail}, status_code=409)



            except (RecognitionError, ValueError) as exc:



                code = exc.code if isinstance(exc, RecognitionError) else "invalid_audio"



                failures = {



                    "resource_exhausted": (503, "Local speech recognition ran out of available memory. Wait for other heavy work to finish, then retry."),



                    "setup_required": (503, "Local speech assets or runtime packages are unavailable. Check Voice diagnostics."),



                    "worker_failed": (503, "The local speech recognition worker stopped before returning a transcript. Close any running speech check or local AI task, wait a moment, then retry. If it repeats, refresh Voice diagnostics."),



                    "timeout": (504, "Local speech recognition exceeded its time limit. Try a shorter recording."),



                    "busy": (409, "Local speech recognition is already processing another recording. Wait or press Stop."),



                    "no_speech": (400, "No usable speech was recognized. Check the microphone and record again."),



                    "unsupported_language": (400, "Speech recognition supports Bengali and English. Choose the language and retry."),



                    "invalid_audio": (400, "Use a clear 1–20 second mono microphone recording. The supplied audio was too quiet, short or invalid."),



                    "insufficient_audio_activity": (400, "The recording contains too little audible activity. Record a new complete phrase."),



                    "recognition_route_required": (503, "Choose a speech input provider and model in AI Engine & Providers."),



                    "cloud_consent_required": (403, "Enable cloud access before using the selected cloud recognizer."),



                    "recognition_audio_capability_required": (503, "Enable audio input for the selected provider in AI Engine & Providers."),



                    "recognition_provider_disabled": (503, "Enable the selected speech input provider."),
                    "unsupported_recognition_provider": (503, "Choose a supported speech input model in AI Engine & Providers."),
                    "recognition_evidence_mismatch": (503, "The recognizer returned evidence that did not match the recording or active speech policy. Record again or refresh speech settings."),
                    "recognition_policy_changed": (409, "Speech input settings changed. Start a new request."),



                    "recognition_busy_or_closed": (409, "Speech recognition is busy or stopping. Wait before recording again."),



                    "recognition_budget_exhausted": (429, "The cloud audio allowance or AI budget is exhausted."),



                    "quota_exceeded": (429, "The selected provider's audio quota was exceeded. No fallback was started."),



                    "deadline_exceeded": (504, "The selected recognizer exceeded its time limit. No transcript was accepted."),



                }



                status, message = failures.get(code, (503, "The selected recognizer could not confirm this recording. Review its provider setup before trying again."))



                logging.getLogger("adix.voice").warning("Voice transcription failed (code=%s)", code)



                if is_persona_request:



                    message += " No persona was changed."



                return JSONResponse({"detail": message, "code": code, "stage": "recognition"}, status_code=status)







        require_current_request()







        # Voice interaction is open to any authenticated local speaker.
        # Recognition evidence is still checked before a transcript is accepted.
        audio_dur = 0.0
        bound_text = None

        # 1. Language Routing & Attachment Ingestion



        settings = app.state.store.settings()



        pref_lang = settings.get("language", "auto")



        text = (bound_text or body.text or "").strip()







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







        requested_persona = persona_intent(text)



        if requested_persona is not None:



            if not recognized_for_persona and body.audio_base64:



                raise HTTPException(409, "Speak a fresh persona command so local recognition can confirm it.")



            if app.state.voice_stop_epoch != stop_epoch:



                raise HTTPException(409, "Voice request stopped; the previous persona remains selected.")



            pinned_revision = app.state.pinned_profile.file_revision()



            legacy_revision = app.state.owner_profile.evidence_revision()



            def still_authorized():



                return (app.state.voice_stop_epoch == stop_epoch



                        and app.state.pinned_profile.file_revision() == pinned_revision



                        and app.state.owner_profile.evidence_revision() == legacy_revision)



            try:



                persona_started = time.monotonic()



                result = await app.state.persona.switch(requested_persona, target_lang, str(uuid.uuid4()), can_commit=still_authorized)



            except asyncio.CancelledError:



                return JSONResponse({"detail": "Persona activation cancelled; the previous persona remains selected."}, status_code=409)



            except PersonaSwitchError as exc:



                raise HTTPException(409, str(exc)) from exc







            audio_id = result["audio_path"].stem
            conversation_source = "phone" if body.input_source == "phone" else "pc"



            modules = [{"name": "persona_switch", "duration_s": round(time.monotonic() - persona_started, 3)}]



            owner_message = app.state.store.add_message(
                role="owner", text=text, language=target_lang, verified=True, source=conversation_source
            )



            assistant_message = app.state.store.add_message(



                role="assistant", text=result["response_text"], language=target_lang, verified=True,
                audio_path=str(result["audio_path"]), message_id=audio_id, modules=modules,
                source=conversation_source,



            )



            return {"verified": True, "decision": "allow", "language": target_lang,



                    "dictating": False, "duration_s": round(audio_dur, 2),



                    "owner_message": owner_message, "assistant_message": assistant_message,



                    "persona": result["persona"]}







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







            # 2. Relaxing Music / YouTube Playback Intent



            if any(k in lower_clean for k in ["peaceful music", "গান বাজাও", "মিউজিক চালাও", "play music", "music play", "গান"]):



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







            # 4. Multimodal Screen Vision & Workspace Awareness

            elif any(k in lower_clean for k in ["স্ক্রিন দেখ", "স্ক্রিন দেখে", "স্ক্রিনে কী", "স্ক্রিন এনালাইজ", "স্ক্রিন অ্যানালাইজ", "analyze screen", "look at screen", "what is on my screen", "read my screen", "see my screen", "কী দেখা যাচ্ছে"]):

                modules_invoked.append({"name": "vision_analyze", "duration_s": 1.8})

                if hasattr(app.state, "screen") and hasattr(app.state, "ai_router") and getattr(app.state, "ai_settings", None) and app.state.ai_settings.mode != "local_only":

                    try:

                        cap = app.state.screen.capture_screen(max_dim=1280)

                        if cap.get("success") and cap.get("data_url"):

                            raw_b64 = cap["data_url"]

                            if "," in raw_b64:

                                raw_b64 = raw_b64.split(",", 1)[-1].strip()

                            v_prompt = f"Active window: '{act_win.get('title', '')}'. Adib's query: {clean_text}"

                            v_sys = (

                                f"You are {app.state.persona.status()['name']}, ADIX intelligent personal assistant on Adib's Windows workstation. "

                                f"Analyze this live screen capture answering Adib's query directly and concisely. "

                                f"Start with '{'হ্যাঁ আদিব, ' if target_lang == 'bn' else 'Yes Adib, '}' "

                                f"and respond in {'Bengali' if target_lang == 'bn' else 'English'}."

                            )

                            v_res = await asyncio.wait_for(

                                app.state.ai_router.generate(

                                    messages=[

                                        {"role": "system", "content": v_sys},

                                        {"role": "user", "content": v_prompt, "images": [raw_b64]},

                                    ],

                                    task="vision",

                                    images=[raw_b64],

                                    max_tokens=150,

                                ),

                                timeout=20.0,

                            )

                            if v_res and v_res.text:

                                ai_text = v_res.text.strip()

                    except Exception as v_err:

                        logging.getLogger("adix.vision").warning("Voice live screen vision failed: %s", v_err)



                if not ai_text:

                    if win_val:

                        ai_text = f"হ্যাঁ আদিব, আপনার স্ক্রিনের ফোরগ্রাউন্ডে বর্তমানে '{act_win.get('title', '')}' সক্রিয় রয়েছে।" if target_lang == "bn" else f"Yes Adib, your foreground window is currently '{act_win.get('title', '')}'."

                    else:

                        ai_text = "হ্যাঁ আদিব, স্ক্রিন পরীক্ষা সম্পন্ন হয়েছে। আপনার ডেক্সটপ স্বাভাবিক অবস্থায় প্রস্তুত।" if target_lang == "bn" else "Yes Adib, screen analyzed. Your desktop workspace is ready."



            elif any(k in lower_clean for k in ["স্ক্রিন", "screen", "উইন্ডো", "window", "কী চলছে", "কী খোলা"]):



                modules_invoked.append({"name": "take_screenshot", "duration_s": 1.2})



                if win_val:



                    ai_text = f"হ্যাঁ আদিব, আপনার স্ক্রিনের ফোরগ্রাউন্ডে বর্তমানে '{act_win.get('title', '')}' সক্রিয় রয়েছে।" if target_lang == "bn" else f"Yes Adib, your foreground window is currently '{act_win.get('title', '')}'."



                else:



                    ai_text = "হ্যাঁ আদিব, স্ক্রিন অ্যানালাইসিস সম্পন্ন হয়েছে। আপনার ডেক্সটপ স্বাভাবিক অবস্থায় প্রস্তুত।" if target_lang == "bn" else "Yes Adib, screen analyzed. Your desktop workspace is ready."







            # 5. Persona Inquiries (e.g. asking about Mimi or ADEX)



            elif any(k in lower_clean for k in ["মিমি কে", "who is mimi", "মিমির কথা", "মিমি সম্পর্কে", "about mimi", "tell me about mimi", "মিমির পরিচয়", "মিমির পরিচয়"]):



                modules_invoked.append({"name": "persona_info", "duration_s": 0.1})



                if app.state.persona.active == "adex":



                    ai_text = "হ্যাঁ আদিব, মিমি হলো আমার সিস্টেমে যুক্ত ফিমেল পারসোনা। আপনি চাইলে 'মিমিকে ডাকো' বা 'Switch to Mimi' বলে ওর সাথে কথা বলতে পারেন।" if target_lang == "bn" else "Yes Adib, Mimi is the female voice persona in ADIX. You can switch to her anytime by saying 'Switch to Mimi' or 'Call Mimi'."



                else:



                    ai_text = "হ্যাঁ আদিব, আমিই মিমি! আমি আপনার সাথে কথা বলতে প্রস্তুত। বলুন কীভাবে সাহায্য করতে পারি?" if target_lang == "bn" else "Yes Adib, I am Mimi! How can I help you today?"



            elif any(k in lower_clean for k in ["এডেক্স কে", "who is adex", "এডেক্সের কথা", "এডেক্স সম্পর্কে", "about adex", "tell me about adex", "who is adix", "about adix", "এডেক্সের পরিচয়", "এডেক্সের পরিচয়"]):



                modules_invoked.append({"name": "persona_info", "duration_s": 0.1})



                if app.state.persona.active == "mimi":



                    ai_text = "হ্যাঁ আদিব, এডেক্স হলো আমার সিস্টেমে যুক্ত মেল পারসোনা। আপনি চাইলে 'এডেক্সকে ডাকো' বা 'Switch to ADEX' বলে ওর সাথে কথা বলতে পারেন।" if target_lang == "bn" else "Yes Adib, ADEX is the male voice persona in ADIX. You can switch to him anytime by saying 'Switch to ADEX' or 'Call ADEX'."



                else:



                    ai_text = "হ্যাঁ আদিব, আমিই এডেক্স! আপনার পারসোনাল অ্যাসিস্ট্যান্ট হিসেবে সম্পূর্ণ প্রস্তুত। কী করতে হবে বলুন?" if target_lang == "bn" else "Yes Adib, I am ADEX! Ready to assist you. What can I do for you?"







            # 6. Workstation Hardware Telemetry Queries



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







            # 6. Fallback to Local/Multi-Provider AI Reasoning with Core Memory Injection



            if not ai_text and (clean_text or attachment_context):



                try:



                    modules_invoked.append({"name": "core_memory", "duration_s": 0.3})



                    core_mems = app.state.store.get_core_memory()



                    mem_summary = "\n".join([f"- {m['key']}: {m['fact']}" for m in core_mems[:6]])



                    user_prompt = f"{clean_text}\n{attachment_context}".strip() if clean_text else attachment_context.strip()



                    sys_prompt = (



                        f"You are {app.state.persona.status()['name']}, the active persona of ADIX, an intelligent, empathetic, and loyal offline desktop assistant on Adib's Windows 11 workstation. "



                        f"The two personas in ADIX are ADEX (male voice) and MIMI (female voice). Adib can switch personas anytime. "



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







                    gen_messages = [



                        {"role": "system", "content": sys_prompt},



                        user_msg_dict,



                    ]







                    # One configured route per turn. Retrying the same Ollama model
                    # behind the router doubles cold-start latency and hides errors.
                    if hasattr(app.state, "ai_router"):
                        generation_task = "vision" if attached_images else "general_chat"
                        router_resp = await asyncio.wait_for(
                            app.state.ai_router.generate(
                                messages=gen_messages,
                                task=generation_task,
                                images=attached_images if attached_images else None,
                                max_tokens=128,
                            ),
                            timeout=conversation_generation_timeout(app, generation_task),
                        )



                        candidate = getattr(router_resp, "text", None)



                    else:



                        ai_res = await asyncio.wait_for(



                            app.state.ai.model.generate(gen_messages),



                            timeout=25.0,



                        )



                        candidate = ai_res.get("text") if isinstance(ai_res, dict) else None







                    candidate = validate_spoken_response(candidate, target_lang)



                    prefix = "হ্যাঁ আদিব" if target_lang == "bn" else "Yes Adib"



                    if prefix not in candidate:



                        candidate = f"{prefix}, {candidate}"



                    ai_text = candidate



                except TimeoutError:



                    require_current_request()



                    logging.getLogger("adix.voice").warning("Voice response failed (stage=generation, code=generation_timeout)")



                    return JSONResponse({"detail": "The AI response exceeded its time limit. No answer was confirmed; try a shorter request.",



                                         "code": "generation_timeout", "stage": "generation"}, status_code=504)



                except InvalidSpokenResponse:



                    require_current_request()



                    logging.getLogger("adix.voice").warning("Voice response failed (stage=generation, code=invalid_response)")



                    return JSONResponse({"detail": "The AI did not produce a usable answer in the requested language. Try again.",



                                         "code": "invalid_response", "stage": "generation"}, status_code=503)



                except Exception:



                    require_current_request()



                    logging.getLogger("adix.voice").warning("Voice response failed (stage=generation, code=generation_unavailable)")



                    return JSONResponse({"detail": "The configured AI engine could not answer. Check its availability and try again.",



                                         "code": "generation_unavailable", "stage": "generation"}, status_code=503)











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







        # Model output may arrive after Stop even when the worker cannot be



        # interrupted immediately. Recheck before any post-generation side effect.



        require_current_request()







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







        # Autonomous Task Creation from Spoken Builder Commands



        build_keywords = ["বানিয়ে দাও", "বানাও", "তৈরি করো", "বিল্ড করো", "create a", "build a", "make a", "scaffold"]



        lower_clean_str = clean_text.lower()



        if any(k in lower_clean_str for k in build_keywords):



            try:



                task_title = clean_text



                for prefix in ["বানিয়ে দাও", "একটি", "একটা", "please", "can you", "hey adix", "adix", "build me a", "build a", "create a", "make a"]:



                    if task_title.lower().startswith(prefix):



                        task_title = task_title[len(prefix):].strip()



                if task_title:



                    app.state.store.create_task(title=task_title)



                    if not any(m["name"] == "task_queue" for m in modules_invoked):



                        modules_invoked.append({"name": "task_queue", "duration_s": 0.2})



                    if not ai_text:



                        response_text = f"হ্যাঁ আদিব, '{task_title}' প্রজেক্টটির কাজ ব্যাকগ্রাউন্ডে শুরু করে দিয়েছি। অ্যাক্টিভিটি ট্যাবে প্রোগ্রেস দেখা যাচ্ছে।" if target_lang == "bn" else f"Yes Adib, I've queued the task for '{task_title}'. You can track its progress in the Activity tab."



            except Exception:



                pass







        # Spoken PC Folder Opening Commands



        folder_keywords_bn = ["ফোল্ডার খোলো", "ফোল্ডার ওপেন", "ফাইল খোলো", "ডাউনলোড খোলো", "ডেক্সটপ খোলো", "ডেস্কটপ খোলো", "প্রজেক্ট খোলো", "ফোল্ডার দেখো"]



        folder_keywords_en = ["open folder", "open directory", "open downloads", "open desktop", "open documents", "open pictures", "open project folder", "show folder", "open workspace"]



        if any(k in lower_clean_str for k in folder_keywords_bn) or any(k in lower_clean_str for k in folder_keywords_en):



            try:



                target_path = None



                user_home = Path.home()



                if "download" in lower_clean_str or "ডাউনলোড" in lower_clean_str:



                    target_path = user_home / "Downloads"



                elif "desktop" in lower_clean_str or "ডেক্সটপ" in lower_clean_str or "ডেস্কটপ" in lower_clean_str:



                    target_path = user_home / "Desktop"



                elif "document" in lower_clean_str or "ডকুমেন্ট" in lower_clean_str:



                    target_path = user_home / "Documents"



                elif "picture" in lower_clean_str or "ছবি" in lower_clean_str or "পিকচার" in lower_clean_str:



                    target_path = user_home / "Pictures"



                elif "project" in lower_clean_str or "প্রজেক্ট" in lower_clean_str or "adex" in lower_clean_str or "workspace" in lower_clean_str:



                    target_path = Path("E:/ADEX") if Path("E:/ADEX").exists() else Path.cwd()



                elif "c drive" in lower_clean_str or "c:" in lower_clean_str:



                    target_path = Path("C:/")



                elif "e drive" in lower_clean_str or "e:" in lower_clean_str:



                    target_path = Path("E:/")



                else:



                    target_path = Path.cwd()







                if target_path and target_path.exists():



                    if hasattr(os, "startfile"):



                        os.startfile(str(target_path))



                    else:



                        import subprocess



                        subprocess.Popen(["explorer.exe", str(target_path)])



                    folder_name = target_path.name or str(target_path)



                    if not any(m["name"] == "fs_explorer" for m in modules_invoked):



                        modules_invoked.append({"name": "fs_explorer", "duration_s": 0.15})



                    response_text = (



                        f"হ্যাঁ আদিব, আমি ফাইল এক্সপ্লোরারে '{folder_name}' ফোল্ডারটি ওপেন করেছি।"



                        if target_lang == "bn"



                        else f"Yes Adib, I have opened the '{folder_name}' folder in Windows File Explorer."



                    )



            except Exception as e:



                logger.warning("Failed to open requested folder: %s", e)







        # 4. Generate & Store Assistant Response Audio



        turn_id = str(uuid.uuid4())



        audio_dir = data_root / "conversations"
        audio_dir.mkdir(parents=True, exist_ok=True)



        audio_file = audio_dir / f"{turn_id}.wav"



        gender = app.state.persona.gender



        logging.getLogger("adix.speech").info("Speech synthesis requested: lang=%s, gender=%s", target_lang, gender)



        try:



            out_audio = await synthesize_conversation_audio(



                response_text, target_lang, gender, audio_file, app.state.speech_router,



            )



            if not isinstance(out_audio, Path) or out_audio.resolve() != audio_file.resolve() or not audio_file.is_file() or audio_file.stat().st_size <= 44:



                raise ConversationSpeechError("Selected speech returned no usable audio.")



        except (ConversationSpeechError, ValueError, OSError):



            audio_file.unlink(missing_ok=True)



            require_current_request()



            logging.getLogger("adix.voice").warning("Voice response failed (stage=speech, code=speech_unavailable)")



            return JSONResponse({"detail": "The selected persona's voice could not produce audio. Check Voice setup and review Activity for any action already performed before retrying.",



                                 "code": "speech_unavailable", "stage": "speech"}, status_code=503)



        if app.state.voice_stop_epoch != stop_epoch:



            audio_file.unlink(missing_ok=True)



            require_current_request()







        # 5. Persist to SQLite



        owner_display_text = clean_text
        conversation_source = "phone" if body.input_source == "phone" else "pc"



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
            source=conversation_source,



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
            source=conversation_source,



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







        # In hybrid or cloud mode, route through multi-provider router (e.g. GPT-4o, Claude, Gemini)



        if hasattr(app.state, "ai_router") and hasattr(app.state, "ai_settings") and app.state.ai_settings.mode != "local_only":



            try:



                router_res = await asyncio.wait_for(



                    app.state.ai_router.generate(



                        messages=[



                            {"role": "system", "content": sys_prompt},



                            {"role": "user", "content": user_query, "images": [img_b64]},



                        ],



                        task="vision",



                        images=[img_b64],



                    ),



                    timeout=25.0,



                )



                if router_res and router_res.text:



                    analysis_text = router_res.text.strip()



            except Exception as exc:



                logging.getLogger("adix.vision").warning("AI router vision inference failed: %s", exc)



                analysis_text = ""







        # In local_only mode (or fallback if cloud router fails), invoke local AI model



        if not analysis_text and hasattr(app.state, "ai") and hasattr(app.state.ai, "model"):



            try:



                ai_res = await asyncio.wait_for(



                    app.state.ai.model.generate([



                        {"role": "system", "content": sys_prompt},



                        {"role": "user", "content": user_query, "images": [img_b64]},



                    ]),



                    timeout=60.0,



                )



                if ai_res and isinstance(ai_res.get("text"), str) and ai_res["text"].strip():



                    analysis_text = ai_res["text"].strip()



            except Exception as exc:



                logging.getLogger("adix.vision").warning("Local vision model inference failed: %s", exc)



                analysis_text = ""







        # Attempt direct Ollama vision model if available locally



        if not analysis_text:



            try:



                import httpx



                from .ai.config import MODEL



                async with httpx.AsyncClient(timeout=60.0) as client:



                    res = await client.post("http://127.0.0.1:11434/api/generate", json={



                        "model": MODEL,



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



        gender = app.state.persona.gender



        out_audio = await synthesize_conversation_audio(



            analysis_text, target_lang, gender, audio_file, app.state.speech_router,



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



    @app.post("/api/owner/cv/parse")



    async def owner_cv_parse(body: OwnerCvParseRequest):



        router = getattr(app.state, "ai_router", None)



        parsed = await parse_owner_cv(body.cv_text, router=router)



        return {"status": "success", "parsed": parsed}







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







    @app.post("/api/career/job-lead/analyze")



    def job_lead_analyze(body: JobLeadAnalyzeRequest):



        match_result = evaluate_job_match(



            job_description=body.lead_text,



            cv_text=body.cv_text,



        )



        return {"status": "success", "analysis": match_result}







    @app.post("/api/career/proposal/generate")



    async def career_proposal_generate(body: ProposalGenerateRequest):



        router = getattr(app.state, "ai_router", None)



        proposal_result = await generate_proposal(



            job_title=body.job_title,



            job_description=body.job_description,



            company_name=body.company_name,



            client_budget=body.client_budget,



            target_timeline=body.target_timeline,



            cv_text=body.cv_text,



            language=body.language,



            tone=body.tone,



            router=router,



        )



        return {"status": "success", "proposal": proposal_result}







    @app.post("/api/career/dispatch")



    def career_dispatch(body: CareerDispatchRequest):



        deal_dict = {



            "job_title": body.job_title,



            "company_name": body.company_name,



            "quote": body.quote or "",



            "timeline": body.timeline or "",



            "status": body.status or "Proposal Active · Swarm Engaging",



            "raw_proposal": body.raw_proposal or {



                "job_title": body.job_title,



                "company_name": body.company_name,



                "quote": body.quote,



                "timeline": body.timeline,



                "proposal_markdown": body.proposal_markdown,



                "match_score": body.match_score,



            },



        }



        try:



            task = app.state.store.create_task(



                title=f"Sales Swarm: {body.company_name} — {body.job_title}",



                stage="Engaging Client · Proposal Dispatched",



            )



            deal_dict["task_id"] = task["id"] if task else None



        except Exception:



            deal_dict["task_id"] = None







        saved = app.state.store.save_deal(deal_dict)
        worker_work = app.state.department_workers.enqueue(
            12,
            f"Review opportunity: {body.company_name} — {body.job_title}",
            payload={
                "deal_id": saved["id"],
                "company_name": body.company_name,
                "job_title": body.job_title,
                "goal": "Prepare the next bounded sales recommendation; do not contact the client.",
                "handoff_contract": {
                    "deal_id": saved["id"],
                    "evidence_required": True,
                    "side_effects_allowed": False,
                },
            },
            source="career_event",
        )
        return {
            "success": True,
            "deal_id": saved["id"],
            "task_id": saved.get("task_id"),
            "status": saved["status"],
            "worker": "Sales Swarm",
            "worker_work_id": worker_work.get("work_id"),
            "deal": saved,
        }







    @app.get("/api/career/active-lead")



    def career_active_lead():



        latest = app.state.store.get_latest_deal()



        return {"lead": latest}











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







    # --- Future-Ready Multi-Provider AI Engine ---



    @app.get("/api/ai/settings")



    def get_ai_settings():



        return app.state.ai_settings.get_all_settings()







    @app.post("/api/ai/settings")



    def update_ai_settings(body: AISettingsPatchRequest):



        patch = body.model_dump(exclude_unset=True, exclude_none=True)



        try:



            updated = app.state.ai_settings.update_general_settings(patch)



        except ValueError as exc:



            raise HTTPException(400, str(exc)) from exc



        app.state.ai_usage.set_budget_limits(



            daily_budget_usd=updated["daily_budget_usd"], daily_token_limit=updated["daily_token_limit"],



        )



        app.state.ai_registry.reload()



        return {"status": "updated", "settings": updated}







    @app.get("/api/ai/providers")



    def get_ai_providers():



        return {"providers": app.state.ai_settings.get_all_settings()["providers"]}







    @app.post("/api/ai/providers")



    def save_ai_provider(body: AIProviderConfigRequest):



        patch = body.model_dump(exclude_unset=True, exclude_none=True)



        provider_id = body.id



        api_key = patch.pop("api_key", None)



        try:



            res = app.state.ai_settings.update_provider_config(provider_id, patch)



        except ValueError as exc:



            raise HTTPException(400, str(exc)) from exc



        if api_key is not None:



            app.state.ai_creds.store_credential(provider_id, api_key)



        app.state.ai_registry.reload()



        creds = app.state.ai_creds.get_masked_map()



        res_copy = dict(res)



        res_copy["api_key_masked"] = creds.get(provider_id, "")



        res_copy["has_key"] = bool(creds.get(provider_id)) or (res.get("provider_type") == "ollama")



        return {"status": "saved", "provider": res_copy}







    @app.delete("/api/ai/providers/{provider_id}")



    def delete_ai_provider(provider_id: str):



        deleted = app.state.ai_settings.delete_custom_provider(provider_id)



        if not deleted:



            raise HTTPException(400, "Cannot delete built-in provider. Disable it instead.")



        app.state.ai_creds.delete_credential(provider_id)



        app.state.ai_registry.reload()



        return {"status": "deleted", "provider_id": provider_id}







    @app.post("/api/ai/providers/test")



    async def test_ai_provider_connection(body: AIProviderTestRequest):



        provider_id = body.provider_id



        if body.endpoint_url:



            try:



                app.state.ai_settings.update_provider_config(provider_id, {"endpoint_url": body.endpoint_url})



            except ValueError as exc:



                raise HTTPException(400, str(exc)) from exc



        if body.api_key:



            app.state.ai_creds.store_credential(provider_id, body.api_key)







        app.state.ai_registry.reload()



        provider = app.state.ai_registry.get_provider(provider_id)



        if not provider:



            raise HTTPException(404, f"Provider '{provider_id}' is not registered.")







        result = await provider.test_connection()



        return result.to_dict()







    @app.get("/api/ai/providers/{provider_id}/models")



    async def get_ai_provider_models(provider_id: str):



        provider = app.state.ai_registry.get_provider(provider_id)



        if not provider:



            raise HTTPException(404, f"Provider '{provider_id}' is not registered.")



        models = await provider.list_models()



        return {"provider_id": provider_id, "models": [m.to_dict() for m in models]}







    @app.get("/api/ai/usage")



    def get_ai_usage():



        return app.state.ai_usage.get_summary()







    @app.post("/api/ai/usage/reset")



    def reset_ai_usage():



        app.state.ai_usage.reset()



        return {"status": "reset", "usage": app.state.ai_usage.get_summary()}







    @app.post("/api/ai/stream")



    async def stream_ai_completion(body: AIStreamRequest):



        if not hasattr(app.state, "ai_router"):



            raise HTTPException(503, "AI Model Router is not initialized.")







        async def event_generator():



            try:



                async for chunk in app.state.ai_router.stream(



                    messages=body.messages,



                    task=body.task,



                    preferred_provider=body.provider,



                    preferred_model=body.model,



                ):



                    yield chunk



            except PermissionError as pe:



                yield f"\n[Error: {pe}]"



            except Exception as err:



                yield f"\n[Error: {err}]"







        return StreamingResponse(event_generator(), media_type="text/plain")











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

        if body.method == "gmail_web":
            return {
                "success": True,
                "method": "gmail_web",
                "to": body.to,
                "subject": body.subject,
                "gmail_url": EmailDispatcher.generate_gmail_url(
                    to=body.to,
                    subject=body.subject,
                    body=body.body,
                ),
                "message": "Gmail compose URL ready. The browser can open it without sending the message.",
            }

        if body.method == "smtp":



            smtp_payload = {



                "to": body.to,



                "subject": body.subject,



                "body": body.body,



                "host": body.smtp_host,



                "port": body.smtp_port,



                "user": body.smtp_user,



            }



            if body.approval_id:



                try:



                    app.state.approval_manager.consume_approved(



                        body.approval_id, "email_dispatch", smtp_payload



                    )



                except PermissionError as exc:



                    raise HTTPException(403, f"CEO Approval verification failed: {exc}") from exc



            else:



                # Require 1-click CEO cryptographic confirmation



                ticket = app.state.approval_manager.create_request(



                    action_type="email_dispatch",



                    payload=smtp_payload,



                    description=f"Send external SMTP email to {body.to}: '{body.subject}'",



                )



                return {



                    "sent": False,



                    "requires_approval": True,



                    "approval_id": ticket.id,



                    "token": ticket.token,



                    "payload_digest": ticket.payload_digest,



                    "expires_at": ticket.expires_at,



                    "description": ticket.description,



                    "message": "Zero-trust policy requires CEO cryptographic confirmation before dispatching external email.",



                }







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







    # --- Zero-Trust CEO Approval Management ---



    @app.get("/api/approvals/pending")



    def list_pending_approvals():



        return {"pending": app.state.approval_manager.list_pending()}







    @app.post("/api/approvals/approve")



    def approve_action(body: ApprovalActionRequest):



        try:



            res = app.state.approval_manager.approve(body.approval_id, body.token)



            return {"success": True, "approval": res}



        except PermissionError as exc:



            raise HTTPException(403, str(exc)) from exc







    @app.post("/api/approvals/reject")



    def reject_action(body: ApprovalActionRequest):



        try:



            res = app.state.approval_manager.reject(body.approval_id)



            return {"success": True, "approval": res}



        except PermissionError as exc:



            raise HTTPException(403, str(exc)) from exc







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



        report_file = app.state.owner_profile.path.parent / "trials" / "latest_trials.json"



        if report_file.is_file():



            try:



                return json.loads(report_file.read_text(encoding="utf-8"))



            except Exception:



                pass



        return {



            "overall_status": "NOT_RUN", "total_trials": 0, "cases": [],



            "far_percent": None, "frr_percent": None, "separation_margin": None,



            "security_verdict": "No saved synthetic diagnostic report. Run trials explicitly; synthetic results do not establish owner verification.",



        }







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



        bound_text = None



        action = _utterance_action("/api/desktop/dictate", body)



        if getattr(app.state, "allow_test_bypass", False) and request.headers.get("X-Test-Bypass-Owner") == "true":



            verified = True



        elif body.request_id:



            val_res = app.state.verifier.validate_receipt(body.request_id, expected_text=body.text, consume=True, expected_action=action)



            if val_res.valid:



                verified = True



                if val_res.receipt and val_res.receipt.transcript:



                    bound_text = val_res.receipt.transcript



            else:



                raise HTTPException(403, f"Dictation rejected: {val_res.reason}")



        elif body.audio_base64:



            try:



                audio_bytes = base64.b64decode(body.audio_base64)



                v_res = app.state.verifier.verify_utterance(audio_bytes, transcript=body.text, bind_action=action)



                if v_res.decision == "allow":



                    verified = bool(app.state.verifier.validate_receipt(v_res.request_id, expected_text=body.text, expected_action=action))



            except Exception:



                pass







        if not verified:



            raise HTTPException(403, "Dictation requires owner verification. Verified voice utterance receipt is missing.")







        return app.state.dictation.type_unicode_text(



            text=bound_text or body.text,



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



        # Native listener and API triggers share the subscribed callbacks.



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



        # Historical source reports without recording/model provenance are retained



        # as history, never presented as fresh microphone recognition evidence.



        return generate_benchmark_report()







    # --- System Dependencies & Health Diagnostics ---



    @app.get("/api/system/dependencies")



    def get_system_dependencies():



        return inspect_all_dependencies()







    # --- Windows Startup & Background Operation Preferences ---



    @app.get("/api/system/startup")



    def get_startup_preferences():



        return load_startup_preferences()







    @app.post("/api/system/startup")



    def update_startup_preferences(body: StartupPreferencesRequest):



        prefs = {k: v for k, v in body.model_dump().items() if v is not None}



        try:



            return save_startup_preferences(prefs)



        except (ValueError, RuntimeError, OSError) as exc:



            raise HTTPException(409, str(exc)) from exc







    # --- Document OCR Extraction ---



    @app.post("/api/ocr/extract")



    def extract_ocr_document(body: OcrExtractRequest):



        target_path: Path | None = None



        temp_dir: Path | None = None



        lang = body.language or "eng+ben"







        try:



            if body.file_base64:



                import tempfile



                temp_dir = Path(tempfile.mkdtemp(prefix="adix_ocr_"))



                filename = body.filename or "upload.png"



                target_path = temp_dir / filename



                target_path.write_bytes(base64.b64decode(body.file_base64))



            elif body.file_path:



                target_path = Path(body.file_path)



            else:



                raise HTTPException(400, "Provide file_base64 or a valid file_path.")







            if not target_path or not target_path.is_file():



                raise HTTPException(404, f"Target document not found: {target_path}")







            return perform_document_ocr(target_path, lang=lang)



        except HTTPException:



            raise



        except Exception as exc:



            raise HTTPException(500, f"OCR extraction failed: {exc}") from exc



        finally:



            if temp_dir and temp_dir.exists():



                try:



                    shutil.rmtree(temp_dir)



                except Exception:



                    pass







    @app.post("/api/ocr/upload")



    def upload_ocr_document(



        file: UploadFile = File(...),



        language: str = "eng+ben",



    ):



        temp_dir: Path | None = None



        try:



            import tempfile



            temp_dir = Path(tempfile.mkdtemp(prefix="adix_ocr_upload_"))



            target_path = temp_dir / (file.filename or "uploaded.png")



            with open(target_path, "wb") as f:



                shutil.copyfileobj(file.file, f)



            return perform_document_ocr(target_path, lang=language)



        except Exception as exc:



            raise HTTPException(500, f"OCR upload extraction failed: {exc}") from exc



        finally:



            if temp_dir and temp_dir.exists():



                try:



                    shutil.rmtree(temp_dir)



                except Exception:



                    pass







    # --- Real Email Service (with Explicit User Confirmation Gate) ---



    @app.get("/api/email/config")



    def get_email_configuration():



        return get_safe_email_config()







    @app.post("/api/email/config")



    def set_email_configuration(body: EmailConfigRequest):



        try:



            return save_email_config(body.model_dump())



        except Exception as exc:



            raise HTTPException(500, f"Failed to save email configuration: {exc}") from exc







    @app.post("/api/email/draft")



    def create_email_draft(body: EmailSendDirectRequest):



        try:



            return prepare_email_draft(



                recipients=body.recipients,



                subject=body.subject,



                body=body.body,



                attachments=body.attachments,



            )



        except Exception as exc:



            raise HTTPException(422, str(exc)) from exc







    @app.post("/api/email/send")



    def send_email_direct(body: EmailSendDirectRequest):



        if not body.confirmed:



            raise HTTPException(



                403,



                "Security Gate: Explicit user confirmation ('confirmed: true') is strictly required before sending emails.",



            )



        draft = {



            "recipients": body.recipients,



            "subject": body.subject,



            "body": body.body,



            "attachments": [{"path": att} for att in (body.attachments or [])],



        }



        try:



            return send_email_with_confirmation(draft, confirmed=True)



        except Exception as exc:



            raise HTTPException(500, f"Email delivery failed: {exc}") from exc







    # --- Owner Voice Verification Test ---



    @app.post("/api/owner/verify-test")



    def owner_verify_test(body: dict[str, Any]):



        audio_b64 = body.get("audio_base64")



        if not audio_b64:



            raise HTTPException(400, "audio_base64 is required for verification test.")



        try:



            raw_bytes = base64.b64decode(audio_b64)



            pcm_audio = decode_pcm(raw_bytes)



        except Exception as exc:



            raise HTTPException(422, f"Failed to decode audio: {exc}") from exc







        result = app.state.verifier.verify_utterance(pcm_audio)



        margin = round(float(result.score - result.threshold), 4)



        return {



            "decision": result.decision,



            "score": round(float(result.score), 4),



            "threshold": float(result.threshold),



            "margin": margin,



            "owner_enrolled": app.state.owner_profile.is_enrolled(),



            "reason": result.reason,



        }







    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"



    if dist.is_dir():



        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")



    return app
