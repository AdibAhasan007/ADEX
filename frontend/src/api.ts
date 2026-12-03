import type {
  AgencyBriefDocument, AgencyBriefVersion, AgencyBriefList, AgencyBriefHistory, AgencyBriefProposal, BuildWorkerStatus,
  VoiceAuditionState,
  VoiceAuditionClarity,
  VoiceAuditionMatch,
  ActiveWindowInfo,
  AdversarialTrialsReport,
  AIConnectionTestResult,
  AIModelInfo,
  AIProviderConfig,
  AISettings,
  AIState,
  AIUsageSummary,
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
  JobLeadAnalysis,
  CareerProposal,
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
  DepartmentWorkerStatus,
  DepartmentWorkerWork,
  VoiceInteractionRequest,
  VoiceInteractionResponse,
  SystemMetrics,
  ActionModuleCall,
  ConversationMessage,
  EmailDispatchResult,
  TranscriptReviewReport,
  WakeWordDetectResponse,
  VoiceTrialKind,
  VoiceValidationSummary,
  VoiceValidationChallenge,
  VoiceValidationResult,
  PersonaId,
  PersonaStatus,
  PersonaSwitchResult,
  RemotePairing,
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
      ? 180000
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
  signal?: AbortSignal,
) {
  token = (await request<{ token: string }>("session", { signal })).token;
  return request<T>(
    path,
    {
      method,
      headers: { "Content-Type": "application/json", "X-Adix-Token": token },
      body: JSON.stringify(body),
      signal,
    },
    timeoutMs,
  );
}
export const api = {
  getBuildWorkerStatus: (signal?: AbortSignal) => request<BuildWorkerStatus>("builders/worker/status", { signal }),
  checkBuildWorker: (signal?: AbortSignal) => mutate<BuildWorkerStatus>("builders/worker/check", "POST", {}, 20000, signal),
  agencyBriefs: (limit = 20, before?: number, signal?: AbortSignal) =>
    request<AgencyBriefList>(`agency/briefs?limit=${limit}${before === undefined ? "" : `&before=${before}`}`, { signal }),
  createAgencyBrief: (requestId: string, document: AgencyBriefDocument, signal?: AbortSignal) =>
    mutate<AgencyBriefVersion>("agency/briefs", "POST", { request_id: requestId, document }, undefined, signal),
  getAgencyBrief: (id: string, revision?: number, signal?: AbortSignal) =>
    request<AgencyBriefVersion>(`agency/briefs/${encodeURIComponent(id)}${revision === undefined ? "" : `/revisions/${revision}`}`, { signal }),
  updateAgencyBrief: (id: string, requestId: string, expectedRevision: number, document: AgencyBriefDocument, signal?: AbortSignal) =>
    mutate<AgencyBriefVersion>(`agency/briefs/${encodeURIComponent(id)}`, "PUT", { request_id: requestId, expected_revision: expectedRevision, document }, undefined, signal),
  agencyBriefRevisions: (id: string, limit = 20, before?: number, signal?: AbortSignal) =>
    request<AgencyBriefHistory>(`agency/briefs/${encodeURIComponent(id)}/revisions?limit=${limit}${before === undefined ? "" : `&before=${before}`}`, { signal }),
  reviewAgencyBrief: (id: string, requestId: string, expectedRevision: number, digest: string, confirmed: boolean, signal?: AbortSignal) =>
    mutate<AgencyBriefVersion>(`agency/briefs/${encodeURIComponent(id)}/review`, "POST", { request_id: requestId, expected_revision: expectedRevision, digest, confirmed }, undefined, signal),
  agencyBriefProposal: (id: string, revision?: number, signal?: AbortSignal) =>
    request<AgencyBriefProposal>(`agency/briefs/${encodeURIComponent(id)}/proposal${revision === undefined ? "" : `?revision=${revision}`}`, { signal }),
  voiceAuditions: (signal?: AbortSignal) => request<VoiceAuditionState>("speech/auditions", { signal }),
  startVoiceAuditions: (requestId: string, planDigest: string, consent: boolean, signal?: AbortSignal) =>
    mutate<VoiceAuditionState>("speech/auditions/start", "POST", { request_id: requestId, plan_digest: planDigest, consent }, undefined, signal),
  reviewVoiceAudition: (runId: string, caseId: string, clarity: VoiceAuditionClarity, voiceMatch: VoiceAuditionMatch) =>
    mutate<VoiceAuditionState>("speech/auditions/review", "POST", { run_id: runId, case_id: caseId, clarity, voice_match: voiceMatch }),
  cancelVoiceAuditions: (requestId?: string) =>
    mutate<{ cancelled: boolean }>("speech/auditions/cancel", "POST", requestId ? { request_id: requestId } : {}),
  personaStatus: (signal?: AbortSignal) => request<PersonaStatus>("persona/status", { signal }),
  switchPersona: (persona: PersonaId, language: "bn" | "en", requestId: string, signal?: AbortSignal) =>
    mutate<PersonaSwitchResult>("persona/switch", "POST", { persona, language, request_id: requestId }, 180000, signal),
  cancelPersonaSwitch: (requestId: string) => mutate<{ cancelled: boolean }>("persona/cancel", "POST", { request_id: requestId }),
  ownerValidationStatus: (signal?: AbortSignal) =>
    request<VoiceValidationSummary>("owner/validation/status", { signal }),
  ownerValidationChallenge: (kind: VoiceTrialKind, language: "bn" | "en", consent: boolean) =>
    mutate<VoiceValidationChallenge>("owner/validation/challenge", "POST", { kind, language, consent }),
  submitOwnerValidation: (challengeId: string, audio: string, signal?: AbortSignal) =>
    mutate<VoiceValidationResult>("owner/validation/submit", "POST", { challenge_id: challengeId, audio_base64: audio }, 180000, signal),
  cancelOwnerValidation: (challengeId: string) =>
    mutate<{ cancelled: boolean }>("owner/validation/cancel", "POST", { challenge_id: challengeId }),
  resetOwnerValidation: () =>
    mutate<VoiceValidationSummary>("owner/validation", "DELETE", {}),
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
  createRemotePairing: (deviceName = "ADEX phone") =>
    mutate<RemotePairing>("remote/pairing", "POST", { device_name: deviceName }),
  diagnostics: () => request<Diagnostics>("diagnostics"),
  enrollOwnerVoice: (samples: EnrollmentSample[], requestId: string, signal?: AbortSignal) =>
    mutate<EnrollmentResult>("owner/enroll", "POST", { samples, request_id: requestId }, 180000, signal),
  cancelOwnerEnrollment: (requestId: string) =>
    mutate<{ cancelled: boolean }>("owner/enroll/cancel", "POST", { request_id: requestId }),
  settings: (patch: Preferences) =>
    mutate<Settings>("settings", "PATCH", patch),
  patchSettings: (patch: Preferences) =>
    mutate<Settings>("settings", "PATCH", patch),
  control: (action: "mute" | "unmute" | "stop" | "stop_all") =>
    mutate<{ message: string; capturing?: boolean }>("control", "POST", { action }),
  voiceInteraction: (req: VoiceInteractionRequest, signal?: AbortSignal) =>
    mutate<VoiceInteractionResponse>("voice/interaction", "POST", req, 180000, signal),
  setPlaybackState: (speaking: boolean) =>
    mutate<{ half_duplex_muted: boolean }>("conversation/playback", "POST", { speaking }),
  clearConversation: () =>
    mutate<{ cleared: boolean }>("conversation", "DELETE", {}),
  getTasks: () => request<Task[]>("tasks"),
  getEnterpriseWorkers: (signal?: AbortSignal) =>
    request<{ workers: DepartmentWorkerStatus[]; department_count: number; runtime: string }>("enterprise/workers", { signal }),
  getEnterpriseWork: (limit = 100, signal?: AbortSignal) =>
    request<{ work: DepartmentWorkerWork[] }>(`enterprise/work?limit=${limit}`, { signal }),
  getEnterpriseHandoffs: (limit = 100, signal?: AbortSignal) =>
    request<{ handoffs: Record<string, any>[] }>(`enterprise/handoffs?limit=${limit}`, { signal }),
  startEnterpriseCycle: (goal: string, signal?: AbortSignal) =>
    mutate<{ accepted: boolean; cycle: { cycle_id: string; department_count: number; work: DepartmentWorkerWork[] } }>(
      "enterprise/cycle",
      "POST",
      { goal },
      30000,
      signal,
    ),
  cancelEnterpriseWork: (workId: string) =>
    mutate<{ cancelled: boolean; work: DepartmentWorkerWork }>(
      `enterprise/work/${encodeURIComponent(workId)}/cancel`,
      "POST",
      {},
    ),
  cancelTask: (taskId: string) =>
    mutate<Task>(`tasks/${taskId}/cancel`, "POST", {}),
  resumeTask: (taskId: string) =>
    mutate<Task>(`tasks/${taskId}/resume`, "POST", {}),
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
  analyzeJobLead: (leadText: string, sourceUrl?: string, cvText?: string) =>
    mutate<{ status: string; analysis: JobLeadAnalysis }>("career/job-lead/analyze", "POST", {
      lead_text: leadText,
      source_url: sourceUrl,
      cv_text: cvText,
    }),
  generateCareerProposal: (payload: {
    job_title: string;
    job_description: string;
    company_name?: string;
    client_budget?: string;
    target_timeline?: string;
    cv_text?: string;
    language?: "en" | "bn" | "auto";
    tone?: "executive" | "technical" | "consultative";
  }) =>
    mutate<{ status: string; proposal: CareerProposal }>("career/proposal/generate", "POST", payload),
  dispatchCareerLead: (payload: {
    job_title: string;
    company_name: string;
    quote?: string;
    timeline?: string;
    status?: string;
    proposal_markdown?: string;
    match_score?: number;
    raw_proposal?: any;
  }) =>
    mutate<{ success: boolean; deal_id: string; task_id?: string; deal: any }>("career/dispatch", "POST", payload),
  getActiveCareerLead: () => request<{ lead: any }>("career/active-lead"),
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
    mutate<{ sent: boolean; title: string; message: string; error?: string }>("desktop/notify", "POST", { title, message }),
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
  buildProject: (target: "web" | "android" | "ios" | "game" | "fullstack", title: string, prompt?: string, gameType?: string) =>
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
    method?: "mailto" | "gmail_web" | "smtp";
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
  getDependencies: () => request<Record<string, any>>("system/dependencies"),
  getStartupPreferences: () => request<{
    start_on_boot: boolean;
    start_minimized: boolean;
    start_listening: boolean;
    show_notification: boolean;
    is_registered_in_windows: boolean;
  }>("system/startup"),
  saveStartupPreferences: (prefs: Partial<{
    start_on_boot: boolean;
    start_minimized: boolean;
    start_listening: boolean;
    show_notification: boolean;
  }>) => mutate<any>("system/startup", "POST", prefs),
  extractOcr: (data: { file_path?: string; file_base64?: string; filename?: string; language?: string }) =>
    mutate<any>("ocr/extract", "POST", data),
  getEmailConfig: () => request<any>("email/config"),
  saveEmailConfig: (cfg: any) => mutate<any>("email/config", "POST", cfg),
  sendEmailDirect: (data: { recipients: string[]; subject: string; body: string; attachments?: string[]; confirmed: boolean }) =>
    mutate<any>("email/send", "POST", data),
  verifyOwnerTest: (audioBase64: string) => mutate<any>("owner/verify-test", "POST", { audio_base64: audioBase64 }),
  getAISettings: () => request<AISettings>("ai/settings"),
  updateAISettings: (patch: Partial<AISettings>) =>
    mutate<{ status: string; settings: AISettings }>("ai/settings", "POST", patch),
  getAIProviders: () => request<{ providers: AIProviderConfig[] }>("ai/providers"),
  saveAIProvider: (provider: Partial<AIProviderConfig> & { id: string; api_key?: string }) =>
    mutate<{ status: string; provider: AIProviderConfig }>("ai/providers", "POST", provider),
  deleteAIProvider: (providerId: string) =>
    mutate<{ status: string; provider_id: string }>(`ai/providers/${providerId}`, "DELETE", {}),
  testAIProviderConnection: (params: { provider_id: string; endpoint_url?: string; api_key?: string; model?: string }) =>
    mutate<AIConnectionTestResult>("ai/providers/test", "POST", params),
  getAIProviderModels: (providerId: string) =>
    request<{ provider_id: string; models: AIModelInfo[] }>(`ai/providers/${providerId}/models`),
  getAIUsage: () => request<AIUsageSummary>("ai/usage"),
  resetAIUsage: () => mutate<{ status: string; usage: AIUsageSummary }>("ai/usage/reset", "POST", {}),
  getCustomProfile: () =>
    request<{ full_name: string; nickname: string; title_or_bio: string; avatar_data: string | null }>("owner/profile/custom"),
  updateCustomProfile: (profile: { full_name?: string; nickname?: string; title_or_bio?: string; avatar_data?: string | null }) =>
    mutate<{ status: string; profile: any }>("owner/profile/custom", "POST", profile),
  parseOwnerCv: (cvText: string, filename?: string) =>
    mutate<{ status: string; parsed: { full_name: string; nickname: string; title_or_bio: string; skills: string[]; raw_length: number } }>("owner/cv/parse", "POST", { cv_text: cvText, filename }),
  getQuickFolders: () =>
    request<{ quick: Array<{ name: string; path: string; category: string; icon: string }>; drives: Array<{ name: string; path: string; category: string; icon: string }> }>("fs/quick-folders"),
  browsePcFolder: (path?: string) =>
    request<{ path: string; parent: string | null; name: string; entries: Array<{ name: string; path: string; is_dir: boolean; size: number | null; modified: string; ext: string }>; total: number }>(`fs/browse${path ? `?path=${encodeURIComponent(path)}` : ""}`),
  openInExplorer: (path: string) =>
    mutate<{ success: boolean; path: string }>("fs/open", "POST", { path }),
};

