from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["auto", "bn", "en"] | None = None
    reduced_motion: bool | None = None
    glow: float | None = Field(default=None, ge=0, le=1)
    voice_gender: Literal["male", "female"] | None = None
    live_voice: bool | None = None
    owner_profile: dict[str, Any] | None = None


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["mute", "unmute", "stop", "stop_all"]


class RemotePairingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_name: str = Field(default="ADEX phone", min_length=1, max_length=80)


class RemoteExchangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=10, max_length=16)
    device_name: str = Field(default="ADEX phone", min_length=1, max_length=80)


class RemoteAskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2000)
    language: Literal["auto", "bn", "en"] = "auto"


class RemoteVoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audio_base64: str = Field(min_length=1, max_length=8_000_000)
    language: Literal["auto", "bn", "en"] = "auto"


class RemoteControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["mute", "stop", "stop_all"]


class RemotePushSubscriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    endpoint: str = Field(min_length=1, max_length=2048)
    keys: dict[str, str]


class RemoteNotificationReadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[str] = Field(default_factory=list, max_length=100)


class PersonaSwitchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    persona: Literal["adex", "mimi"]
    language: Literal["bn", "en"]
    request_id: str = Field(min_length=36, max_length=36)


class PersonaCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=36, max_length=36)


class VoiceAuditionStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=36, max_length=36)
    plan_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    consent: StrictBool


class VoiceAuditionCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str | None = Field(default=None, min_length=36, max_length=36)


class VoiceAuditionReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(min_length=36, max_length=36)
    case_id: Literal["adex_en", "adex_bn", "mimi_en", "mimi_bn"]
    clarity: Literal["not_reviewed", "clear", "unclear"]
    voice_match: Literal["not_reviewed", "matches", "does_not_match"]


class EnrollmentSample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["bn", "en"]
    audio_base64: str = Field(min_length=1, max_length=2_666_668)
    prompt_id: str | None = Field(default=None, max_length=80)


class OwnerEnrollmentRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    samples: list[EnrollmentSample] | None = Field(default=None, max_length=10)
    request_id: str | None = Field(default=None, min_length=36, max_length=36)


class OwnerEnrollmentCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=36, max_length=36)


class OwnerValidationChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["owner", "non_owner", "replay"]
    language: Literal["bn", "en"]
    consent: StrictBool


class OwnerValidationCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str = Field(min_length=36, max_length=36)


class OwnerValidationSubmitRequest(OwnerValidationCancelRequest):
    audio_base64: str = Field(min_length=1, max_length=2_666_668)


class TaskRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str | None = None
    input_source: str | None = None
    audio_base64: str | None = None
    request_id: str | None = None
    execution_mode: Literal["legacy", "agentic"] | None = None


class VoiceInteractionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    audio_base64: str | None = None
    request_id: str | None = None
    text: str | None = None
    input_source: Literal["pc", "phone"] = "pc"
    language: Literal["auto", "bn", "en"] | None = None
    attachments: list[dict[str, Any]] | None = None


class CareerMatchRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    cv_text: str
    filter: str = ""


class OwnerCvParseRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    cv_text: str = Field(min_length=1, max_length=500_000)
    filename: str | None = Field(default=None, max_length=255)


class CareerLiveCrawlRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    career_url: str
    cv_text: str = ""


class ProposalGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    job_title: str = Field(min_length=1, max_length=200)
    job_description: str = Field(min_length=5, max_length=50_000)
    company_name: str | None = Field(default=None, max_length=100)
    client_budget: str | None = Field(default=None, max_length=50)
    target_timeline: str | None = Field(default=None, max_length=50)
    cv_text: str | None = Field(default=None, max_length=500_000)
    language: Literal["en", "bn", "auto"] = "en"
    tone: Literal["executive", "technical", "consultative"] = "executive"


class JobLeadAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    lead_text: str = Field(min_length=5, max_length=50_000)
    source_url: str | None = Field(default=None, max_length=500)
    cv_text: str | None = Field(default=None, max_length=500_000)


class CareerDispatchRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    job_title: str = Field(min_length=1, max_length=200)
    company_name: str = Field(min_length=1, max_length=100)
    quote: str | None = Field(default=None, max_length=50)
    timeline: str | None = Field(default=None, max_length=50)
    status: str | None = Field(default="Proposal Active · Swarm Engaging", max_length=100)
    proposal_markdown: str | None = Field(default=None, max_length=100_000)
    match_score: int | None = Field(default=None, ge=0, le=100)
    raw_proposal: dict[str, Any] | None = None


class EnterpriseWorkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    department_id: int = Field(ge=1, le=25)
    title: str = Field(min_length=1, max_length=240)
    payload: dict[str, Any] = Field(default_factory=dict)
    source: Literal["manual", "career_event", "task_event"] = "manual"


class EnterpriseCycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=1, max_length=500)


class DiagramGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str
    diagram_type: Literal["architecture", "sequence", "pipeline"] = "architecture"
    components: list[dict[str, Any]] = []
    connections: list[dict[str, Any]] = []
    theme: Literal["dark", "light"] = "dark"


class SecurityAuditRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    code_snippet: str | None = None
    language: str = "python"
    audit_ports: bool = False
    audit_workspace_secrets: bool = False


class MediaProbeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    file_path: str


class MediaTransformRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    input_path: str
    output_path: str
    operation: str
    params: dict = {}


class DocumentSummarizeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str


class EmailDraftRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    intent: str
    recipient: str = ""
    tone: str = "professional"
    context: str = ""


class ResearchBriefRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    topic: str
    notes: str = ""


class AudioDiagnosticsRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    audio_base64: str


class DesktopAutostartRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    enabled: bool


class DesktopNotificationRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str
    message: str


class DesktopActionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    action: str
    params: dict = {}


class WakeWordDetectRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    phrase: str | None = None
    audio_base64: str | None = None


class DesktopDictateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str
    target_hwnd: int | None = None
    delay_between_chars_s: float = 0.005
    request_id: str | None = None
    audio_base64: str | None = None



class DesktopScreenCaptureRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    hwnd: int | None = None
    max_dim: int = 1280


class AndroidInstallRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    apk_path: str
    device_serial: str | None = None


class ProjectBuildRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    target: Literal["web", "android", "ios", "game", "fullstack"]
    title: str
    prompt: str = ""
    game_type: str | None = None


class DesktopOverlayUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    visible: bool | None = None
    mode: Literal["compact_orb", "voice_hud", "dock"] | None = None
    position: dict[str, int] | None = None
    pin_to_top: bool | None = None


class DesktopHotkeyTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    shortcut_id: str


class AudioCalibrateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    audio_base64: str
    check_profile: bool = True


class EmailDispatchRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    to: str
    subject: str = ""
    body: str = ""
    method: Literal["mailto", "gmail_web", "smtp"] = "mailto"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    use_tls: bool = True
    approval_id: str | None = None


class ApprovalActionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    approval_id: str
    token: str = ""


class CoreMemoryItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    key: str
    fact: str
    category: str = "personal"
    source: str = "user"


class CustomSkillItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str
    description: str
    instructions: str


class YoutubePlayRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str | None = None
    url: str | None = None


class VisionAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    image_base64: str | None = None
    source: Literal["camera", "screen"] = "camera"
    prompt: str | None = None
    language: str = "auto"


class EmailConfigRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    smtp_host: str
    smtp_port: int = 587
    use_tls: bool = True
    username: str
    password: str
    from_address: str | None = None
    from_name: str | None = "ADIX Personal Assistant"


class EmailSendDirectRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    recipients: list[str]
    subject: str
    body: str
    attachments: list[str] | None = None
    confirmed: bool = False
    request_id: str | None = None


class OcrExtractRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    file_path: str | None = None
    file_base64: str | None = None
    filename: str | None = "document.png"
    language: str = "eng+ben"


class StartupPreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    start_on_boot: bool | None = None
    start_minimized: bool | None = None
    start_listening: bool | None = None
    show_notification: bool | None = None


class AIProviderConfigRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str | None = None
    provider_type: str = "custom"
    enabled: bool | None = None
    endpoint_url: str | None = None
    api_key: str | None = None
    default_model: str | None = None
    supported_capabilities: list[str] | None = None
    custom_headers: dict[str, str] | None = None
    timeout_seconds: float | None = Field(default=None, gt=0, le=1800, allow_inf_nan=False)


class AIProviderTestRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    provider_id: str
    endpoint_url: str | None = None
    api_key: str | None = None
    model: str | None = None


class AISettingsPatchRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    mode: Literal["local_only", "cloud_only", "hybrid"] | None = None
    default_provider: str | None = None
    default_model: str | None = None
    cloud_enabled: bool | None = None
    allow_cloud_fallback: bool | None = None
    routing: dict[str, dict[str, str]] | None = None
    daily_budget_usd: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    daily_token_limit: int | None = Field(default=None, ge=0)


class AIStreamRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    messages: list[dict[str, Any]]
    task: str = "general_chat"
    provider: str | None = None
    model: str | None = None
