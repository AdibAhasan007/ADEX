import type {
  ActiveWindowInfo,
  AdversarialTrialsReport,
  AIState,
  ArtifactItem,
  AudioCalibrationResult,
  AudioDevicesResponse,
  AudioSignalDiagnostics,
  BuilderProject,
  BuilderStatus,
  ScreenMetrics,
  DesktopHotkeysStatus,
  DesktopOverlayState,

  CareerMatchResponse,
  CareerRoleMatch,
  DesktopAutostartStatus,
  DesktopStatusResponse,
  Diagnostics,
  DocumentSummary,
  EmailDraft,
  EnrollmentResult,
  EnrollmentSample,
  MediaToolStatus,
  OwnerIdentity,
  OwnerProfile,
  Preferences,
  ResearchBrief,
  Settings,
  Snapshot,
  SpeechState,
  Task,
  VoiceInteractionRequest,
  VoiceInteractionResponse,
  SystemMetrics,
  ActionModuleCall,
  ConversationMessage,
  EmailDispatchResult,
  TranscriptReviewReport,
  WakeWordDetectResponse,
} from "./types";



let token = "";
async function request<T>(path: string, init?: RequestInit, timeoutMs?: number): Promise<T> {
  const defaultTimeout =
    path.includes("voice/interaction") ||
    path.includes("checks") ||
    path.includes("trials") ||
    path.includes("build") ||
    path.includes("summarize") ||
    path.includes("brief") ||
    path.includes("match") ||
    path.includes("enroll")
      ? 60000
      : 25000;
  const ms = timeoutMs ?? defaultTimeout;
  const timeout = AbortSignal.timeout(ms);
  let response: Response;
  try {
    response = await fetch(`/api/${path}`, {
      ...init,
      signal: init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout,
    });
  } catch (err: any) {
    if (
      err?.name === "TimeoutError" ||
      err?.message?.toLowerCase().includes("timed out") ||
      err?.message?.toLowerCase().includes("timeout")
    ) {
      throw new Error(
        "Request timed out. Local AI engine or voice synthesis took longer than expected.",
      );
    }
    throw err;
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : `Local service returned ${response.status}`,
    );
  }
  return response.json() as Promise<T>;
}
async function mutate<T>(
  path: string,
  method: string,
  body: unknown,
  timeoutMs?: number,
) {
  token = (await request<{ token: string }>("session")).token;
  return request<T>(
    path,
    {
      method,
      headers: { "Content-Type": "application/json", "X-Adix-Token": token },
      body: JSON.stringify(body),
    },
    timeoutMs,
  );
}
export const api = {
  checkOwnerIdentity: () =>
    mutate<OwnerIdentity>("owner/identity/check", "POST", {}),
  ownerProfileStatus: () => request<OwnerProfile>("owner/profile/status"),
  resetOwnerProfile: () =>
    mutate<{ reset: boolean; message: string }>("owner/profile", "DELETE", {}),
  speechStatus: () => request<SpeechState>("speech/status"),
  runSpeechChecks: () => mutate<SpeechState>("speech/checks", "POST", {}),
  aiStatus: () => request<AIState>("ai/status"),
  runModelChecks: () => mutate<AIState>("ai/checks", "POST", {}),
  snapshot: (signal?: AbortSignal) => request<Snapshot>("snapshot", { signal }),
  diagnostics: () => request<Diagnostics>("diagnostics"),
  enrollOwnerVoice: (samples: EnrollmentSample[]) =>
    mutate<EnrollmentResult>("owner/enroll", "POST", { samples }),
  settings: (patch: Preferences) =>
    mutate<Settings>("settings", "PATCH", patch),
  control: (action: "mute" | "unmute" | "stop" | "stop_all") =>
    mutate<{ message: string; capturing?: boolean }>("control", "POST", { action }),
  voiceInteraction: (req: VoiceInteractionRequest) =>
    mutate<VoiceInteractionResponse>("voice/interaction", "POST", req, 60000),
  setPlaybackState: (speaking: boolean) =>
    mutate<{ half_duplex_muted: boolean }>("conversation/playback", "POST", { speaking }),
  clearConversation: () =>
    mutate<{ cleared: boolean }>("conversation", "DELETE", {}),
  cancelTask: (taskId: string) =>
    mutate<Task>(`tasks/${taskId}/cancel`, "POST", {}),
  getTaskArtifacts: (taskId: string) =>
    request<{ project_id: string | null; artifacts: ArtifactItem[] }>(`tasks/${taskId}/artifacts`),
  getArtifactContent: (taskId: string, path: string) =>
    request<{ path: string; content: string }>(`tasks/${taskId}/artifacts/${path}`),
  getBuilderStatus: () => request<BuilderStatus>("builders/status"),
  getBuilderProjects: () => request<BuilderProject[]>("builders/projects"),
  getPreviewUrl: (projectId: string) => `/api/builders/preview/${projectId}`,
  buildAndroidProject: (projectId: string) =>
    mutate<any>(`builders/android/build/${projectId}`, "POST", {}),
  buildIosProject: (projectId: string) =>
    mutate<any>(`builders/ios/build/${projectId}`, "POST", {}),
  matchCareer: (cvText: string, filter: string = "") =>
    mutate<CareerMatchResponse>("career/match", "POST", { cv_text: cvText, filter }),
  getCareerRoles: () => request<{ roles: CareerRoleMatch[] }>("career/roles"),
  getMediaStatus: () => request<MediaToolStatus>("media/status"),
  probeMedia: (filePath: string) =>
    mutate<any>("media/probe", "POST", { file_path: filePath }),
  uploadMedia: async (file: File): Promise<{ file_path: string; file_name: string; size_bytes: number }> => {
    const session = await request<{ token: string }>("session");
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch("/api/media/upload", {
      method: "POST",
      headers: {
        "x-adix-token": session.token,
      },
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Upload failed" }));
      throw new Error(err.detail || `Upload failed with HTTP ${res.status}`);
    }
    return res.json();
  },
  transformMedia: (inputPath: string, outputPath: string, operation: string, params: Record<string, any> = {}) =>
    mutate<any>("media/transform", "POST", { input_path: inputPath, output_path: outputPath, operation, params }),
  getLiveWeather: (city: string = "Dhaka") =>
    request<any>(`live/weather?city=${encodeURIComponent(city)}`),
  getLiveForex: (base: string = "USD") =>
    request<any>(`live/forex?base=${encodeURIComponent(base)}`),
  getLiveGold: () =>
    request<any>("live/gold"),
  getLiveSearch: (q: string) =>
    request<any>(`live/search?q=${encodeURIComponent(q)}`),
  summarizeDocument: (text: string) =>
    mutate<DocumentSummary>("documents/summarize", "POST", { text }),
  draftEmail: (intent: string, recipient: string = "", tone: string = "professional", context: string = "") =>
    mutate<EmailDraft>("documents/draft-email", "POST", { intent, recipient, tone, context }),
  researchBrief: (topic: string, notes: string = "") =>
    mutate<ResearchBrief>("documents/research-brief", "POST", { topic, notes }),
  getAudioDevices: () => request<AudioDevicesResponse>("audio/devices"),
  analyzeAudioSignal: (audioBase64: string, sampleRate: number = 16000) =>
    mutate<AudioSignalDiagnostics>("audio/diagnostics", "POST", { audio_base64: audioBase64, sample_rate: sampleRate }),
  runAdversarialTrials: () =>
    mutate<AdversarialTrialsReport>("owner/trials/run", "POST", {}),
  getLatestTrials: () =>
    request<AdversarialTrialsReport>("owner/trials/latest"),
  getDesktopStatus: () => request<DesktopStatusResponse>("desktop/status"),
  setDesktopAutostart: (enabled: boolean) =>
    mutate<{ success: boolean; status: DesktopAutostartStatus }>("desktop/autostart", "POST", { enabled }),
  sendDesktopNotification: (title: string, message: string) =>
    mutate<{ sent: boolean; title: string; message: string }>("desktop/notify", "POST", { title, message }),
  executeDesktopAction: (action: string, params: Record<string, any> = {}) =>
    mutate<any>("desktop/action", "POST", { action, params }),
  getTranscriptReview: () => request<TranscriptReviewReport>("speech/transcript-review"),
  detectWakeWord: (phrase: string) => mutate<WakeWordDetectResponse>("speech/wakeword/detect", "POST", { phrase }),

  getActiveWindow: () => request<ActiveWindowInfo>("desktop/active-window"),
  dictateText: (text: string, targetHwnd?: number) =>
    mutate<any>("desktop/dictate", "POST", { text, target_hwnd: targetHwnd }),
  getScreenInfo: () => request<{ display: ScreenMetrics; active_window: ActiveWindowInfo }>("desktop/screen"),
  captureScreen: (hwnd?: number, maxDim?: number) =>
    mutate<any>("desktop/screen/capture", "POST", { hwnd, max_dim: maxDim }),
  getAndroidDevices: () => request<{ devices: any[]; count: number }>("builders/android/devices"),
  installAndroidApk: (apkPath: string, deviceSerial?: string) =>
    mutate<any>("builders/android/install", "POST", { apk_path: apkPath, device_serial: deviceSerial }),
  buildProject: (target: "web" | "android" | "ios" | "game", title: string, prompt?: string, gameType?: string) =>
    mutate<any>("projects/build", "POST", { target, title, prompt: prompt || "", game_type: gameType }),
  getDesktopOverlay: () => request<DesktopOverlayState>("desktop/overlay"),
  updateDesktopOverlay: (params: Partial<DesktopOverlayState>) =>
    mutate<DesktopOverlayState>("desktop/overlay", "POST", params),
  getDesktopHotkeys: () => request<DesktopHotkeysStatus>("desktop/hotkeys"),
  triggerDesktopHotkey: (shortcutId: string) =>
    mutate<{ success: boolean; action: string; shortcut_id: string }>("desktop/hotkeys/trigger", "POST", { shortcut_id: shortcutId }),
  calibrateAudio: (audioBase64: string, checkProfile: boolean = true) =>
    mutate<AudioCalibrationResult>("audio/calibrate", "POST", { audio_base64: audioBase64, check_profile: checkProfile }),
  getSystemMetrics: () => request<SystemMetrics>("system/metrics"),
  dispatchEmail: (params: {
    to: string;
    subject?: string;
    body?: string;
    method?: "mailto" | "smtp";
    smtp_host?: string;
    smtp_port?: number;
    smtp_user?: string;
    smtp_password?: string;
    use_tls?: boolean;
  }) => mutate<EmailDispatchResult>("documents/email/dispatch", "POST", params),
  getCoreMemory: () => request<{ items: { id: string; category: string; key: string; fact: string; source: string; updated_at: string }[] }>("memory/core"),
  setCoreMemory: (key: string, fact: string, category: string = "personal", source: string = "user") =>
    mutate<any>("memory/core", "POST", { key, fact, category, source }),
  deleteCoreMemory: (id: string) => mutate<{ deleted: boolean; id: string }>(`memory/core/${id}`, "DELETE", null),
  getCustomSkills: () => request<{ skills: { id: string; name: string; description: string; instructions: string; created_at: string }[] }>("skills/custom"),
  addCustomSkill: (name: string, description: string, instructions: string) =>
    mutate<any>("skills/custom", "POST", { name, description, instructions }),
  deleteCustomSkill: (id: string) => mutate<{ deleted: boolean; id: string }>(`skills/custom/${id}`, "DELETE", null),
  playYoutube: (query?: string, url?: string) => mutate<{ played: boolean; url: string }>("multimedia/youtube", "POST", { query, url }),
  analyzeVision: (params: {
    image_base64?: string;
    source: "camera" | "screen";
    prompt?: string;
    language?: string;
  }) => mutate<{
    success: boolean;
    text: string;
    audio_url: string;
    source: string;
    duration_s: number;
    modules: ActionModuleCall[];
    active_window?: any;
    assistant_message?: ConversationMessage;
  }>("vision/analyze", "POST", params),
  captureDesktopScreen: (max_dim: number = 1280) =>
    mutate<{
      success: boolean;
      data_url: string;
      bytes: number;
      width: number;
      height: number;
      active_window?: any;
    }>("desktop/screen/capture", "POST", { max_dim }),
};




