from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["auto", "bn", "en"] | None = None
    reduced_motion: bool | None = None
    glow: float | None = Field(default=None, ge=0, le=1)
    voice_gender: Literal["male", "female"] | None = None


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["mute", "unmute", "stop", "stop_all"]


class EnrollmentSample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["bn", "en"]
    audio_base64: str
    prompt_id: str | None = None


class OwnerEnrollmentRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    samples: list[EnrollmentSample] | None = None


class TaskRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str | None = None
    input_source: str | None = None
    audio_base64: str | None = None
    request_id: str | None = None


class VoiceInteractionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    audio_base64: str | None = None
    request_id: str | None = None
    text: str | None = None
    language: Literal["auto", "bn", "en"] | None = None
    attachments: list[dict[str, Any]] | None = None


class CareerMatchRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    cv_text: str
    filter: str = ""


class CareerLiveCrawlRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    career_url: str
    cv_text: str = ""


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
    target: Literal["web", "android", "ios", "game"]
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
    method: Literal["mailto", "smtp"] = "mailto"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    use_tls: bool = True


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

