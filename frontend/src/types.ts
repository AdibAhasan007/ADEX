export type View =
  | "Assistant"
  | "Virtual Office"
  | "Projects"
  | "Career"
  | "Documents"
  | "Media"
  | "Activity"
  | "Settings";
export type PersonaId = "adex" | "mimi";
export type PersonaStatus = {
  active: PersonaId;
  name: "ADEX" | "MIMI";
  gender: "male" | "female";
  voice: { en: string; bn: string } | Record<string, string>;
  engine?: { provider_id: string; model_id: string; voice_id: string; language: "bn" | "en" } | null;
  state: "unverified" | "switching" | "ready" | "unavailable";
  message: string;
};
export type PersonaSwitchResult = { persona: PersonaStatus; audio_url: string; response_text: string };
export type RemotePairing = {
  pairing_id: string;
  code: string;
  expires_at: number;
  companion_url: string;
  lan_mode_required: boolean;
  host?: string;
};
export type Settings = {
  language: "auto" | "bn" | "en";
  reduced_motion: boolean;
  glow: number;
  voice_gender?: "male" | "female";
  owner_only: boolean;
  typed_commands: boolean;
  live_voice?: boolean;
  owner_profile?: {
    full_name: string;
    nickname: string;
    title_or_bio: string;
    avatar_data: string | null;
  };
};
export type VoiceAuditionClarity = "not_reviewed" | "clear" | "unclear";
export type BuildWorkerState = "runtime_missing" | "inspection_required" | "runtime_unavailable" | "runtime_invalid"
  | "image_not_configured" | "image_missing" | "image_invalid" | "isolation_unaccepted" | "check_failed";
export type BuildWorkerStatus = {
  schema_version: 1; backend: "docker_desktop_linux"; state: BuildWorkerState;
  runtime_detected: boolean; image_pinned: boolean; inspection: "not_run" | "passed" | "failed";
  execution_allowed: false; acceptance: "not_run"; checked_at: string | null; reason_code: BuildWorkerState;
  required_checks: ("filesystem" | "host_secrets" | "network" | "resources" | "timeout" | "cleanup")[];
};

export type AgencyBriefDocument = {
  title: string; language: "auto" | "en" | "bn"; client_brief: string;
  included_scope: string[]; excluded_scope: string[]; acceptance_criteria: string[]; assumptions: string[];
};
export type AgencyBriefVersion = {
  brief_id: string; revision: number; digest: string; document: AgencyBriefDocument; created_at: string;
  review: null | { revision: number; digest: string; reviewed_at: string };
};
export type AgencyBriefList = {
  items: { brief_id: string; title: string; language: "auto" | "en" | "bn"; revision: number; digest: string; created_at: string; reviewed: boolean }[];
  next_cursor: number | null;
};
export type AgencyBriefHistory = { items: { revision: number; digest: string; created_at: string; reviewed: boolean }[]; next_cursor: number | null };
export type AgencyBriefProposal = { brief_id: string; revision: number; digest: string; filename: string; media_type: "text/markdown"; content: string; content_sha256: string };
export type VoiceAuditionMatch = "not_reviewed" | "matches" | "does_not_match";
export type VoiceAuditionSelection = {
  provider_id: string; model_id: string; voice_id: string;
  language: "en" | "bn"; gender: "male" | "female"; policy_sha256: string;
};
export type VoiceAuditionCaseId = "adex_en" | "adex_bn" | "mimi_en" | "mimi_bn";
export type VoiceAuditionState = {
  plan: {
    digest: string | null; ready: boolean; mode: string; error_code: string | null;
    cases: { id: VoiceAuditionCaseId; persona: "adex" | "mimi"; language: "en" | "bn"; text: string; selection: VoiceAuditionSelection | null }[];
  };
  run: null | {
    run_id: string; plan_digest: string; state: "running" | "completed" | "failed" | "cancelled" | "interrupted";
    started_at: string; finished_at?: string | null; error_code?: string | null; stale?: boolean;
    cases: {
      id: VoiceAuditionCaseId; state: "pending" | "running" | "generated" | "failed" | "cancelled" | "not_run";
      selection: VoiceAuditionSelection | null; audio_url?: string; elapsed_ms?: number; error_code?: string | null;
      review: { clarity: VoiceAuditionClarity; voice_match: VoiceAuditionMatch };
    }[];
  };
};

export type TaskStep = {
  step_index: number;
  thought: string;
  tool_call?: { call_id: string; tool_name: string; arguments?: Record<string, any> } | null;
  tool_result?: { call_id?: string; tool_name?: string; success: boolean; output?: any; error?: string | null } | null;
  verdict?: string | null;
};

export type Task = {
  id: string;
  title: string;
  status: string;
  stage: string;
  created_at: string;
  updated_at?: string;
  project_id?: string | null;
  artifacts?: string[];
  steps?: TaskStep[];
  attempt_id?: string | null;
  execution_mode?: "legacy" | "agentic" | "invalid";
  error_code?: string | null;
  error_stage?: string | null;
  recovery_action?: string | null;
  verification_records?: { criterion_id: string; passed: boolean; summary: string; verifier_name: string; artifacts: string[] }[];
};

export type DepartmentWorkerStatus = {
  worker_id: string;
  department_id: number;
  name: string;
  category: string;
  mandate: string;
  room: string;
  capability: string;
  approval_required: boolean;
  status: "idle" | "working" | "blocked" | "failed" | "stopped";
  current_work_id?: string | null;
  last_event?: string | null;
  last_error?: string | null;
  completed_count: number;
  blocked_count: number;
  failed_count: number;
  last_heartbeat: string;
  started_at: string;
  updated_at: string;
};

export type DepartmentWorkerWork = {
  work_id: string;
  worker_id: string;
  department_id: number;
  title: string;
  source: string;
  status: "queued" | "working" | "completed" | "blocked" | "failed" | "cancelled" | "interrupted";
  payload: Record<string, any> | null;
  result: Record<string, any> | null;
  error_code?: string | null;
  created_at: string;
  claimed_at?: string | null;
  finished_at?: string | null;
  updated_at: string;
};

export type ArtifactItem = {
  path: string;
  size_bytes: number;
  modified_at: string;
};
export type OwnerIdentity = {
  available: boolean;
  state:
    | "not_checked"
    | "checking"
    | "verified"
    | "expired"
    | "cancelled"
    | "failed"
    | "unavailable";
  message: string;
  checked_at?: string;
  expires_at?: string;
};
export type OwnerProfile = {
  enrolled: boolean;
  enrolled_at?: string | null;
  sample_count: number;
  languages: string[];
  version: number;
  pinned_profile?: {
    pinned_enrolled: boolean;
    sample_count: number;
    authorization_ready: boolean;
    acceptance: string;
  };
  pinned_model?: {
    state: string;
    model_valid: boolean;
    runtime_pinned: boolean;
    authorization_ready: boolean;
    reason?: string;
  };
};
export type VoiceTrialKind = "owner" | "non_owner" | "replay";
export type VoiceValidationSummary = {
  state: "not_run" | "collecting" | "comparison_available" | "inconclusive" | "stale";
  running: boolean;
  counts: Record<VoiceTrialKind, { bn: number; en: number }>;
  candidate_threshold: number | null;
  owner_min: number | null;
  non_owner_max: number | null;
  replay_max: number | null;
  authorization_ready: false;
  liveness: "not_validated";
  message: string;
};
export type VoiceValidationChallenge = {
  challenge_id: string;
  kind: VoiceTrialKind;
  language: "bn" | "en";
  prompt: string;
  expires_in_seconds: number;
  authorization_ready: false;
};
export type VoiceValidationResult = {
  trial: {
    kind: VoiceTrialKind;
    language: "bn" | "en";
    score: number;
    transcript: string;
    prompt: string;
    word_error_rate: number | null;
    phrase_match: boolean | null;
    wake_phrase_match: boolean;
  };
  summary: VoiceValidationSummary;
};
export type Snapshot = {
  persona?: PersonaStatus;
  engine_mode?: "local_only" | "cloud_only" | "hybrid";
  version: string;
  mode: string;
  settings: Settings;
  voice: {
    state: string;
    capturing: boolean;
    owner_enrolled: boolean;
    owner_pinned_enrolled?: boolean;
    command_authorization_ready?: boolean;
    reason: string;
  };
  tasks: Task[];
  conversation: ConversationMessage[];
  remote_activity?: {
    active: boolean;
    active_requests: number;
    last_activity_at?: number;
    last_activity_kind?: string | null;
  };
  ai?: AIState;
  speech?: SpeechState;
  owner_identity?: OwnerIdentity;
  owner_profile?: OwnerProfile;
};

export type SpeechState = {
  availability: {
    state: string;
    message: string;
    model?: string;
    tts?: string;
    local_only?: boolean;
  };
  check: {
    state: string;
    stage: string;
    id?: string;
    storage_error?: string;
    load_seconds?: number;
    voice_gender?: "male" | "female";
    recognition_model?: string;
    recognition_revision?: string;
    results: {
      id: "bn" | "en";
      language: string;
      source_text: string;
      recognized_text: string;
      duration_seconds: number;
      tts_seconds: number;
      voice_profile?: string;
      stt_seconds: number | null;
      recognition_state: string;
      quality?: {
        state: string;
        expected_script_present: boolean;
        repetitive: boolean;
        normalized_source_match: boolean;
      };
      review: string;
      error?: string;
    }[];
  };
};
export type AIState = {
  availability: {
    state: string;
    model: string;
    local_only: boolean;
    message: string;
    runtime_version?: string;
    digest?: string;
    context_tokens?: number;
  };
  runtime: string;
  check: {
    state: string;
    stage: string;
    id?: string;
    started_at?: string;
    completed_at?: string;
    storage_error?: string;
    results: {
      id: string;
      language: string;
      text: string;
      elapsed_seconds: number;
      output_tokens: number | null;
      tokens_per_second: number | null;
      review: string;
      signals: Record<string, boolean>;
      truncated?: boolean;
    }[];
  };
};
export type Diagnostics = {
  checked_at: string;
  os: string;
  python: string;
  ram_gb: number;
  ram_available_gb: number;
  gpu: { name: string; vram_mb: number } | null;
  tools: Record<string, boolean>;
  ollama: { state: string; models: { name: string; size: number }[] };
  voice: Record<string, string>;
};
export type Preferences = Partial<Settings>;

export type EnrollmentSample = {
  language: "bn" | "en";
  audio_base64: string;
  prompt_id?: string;
};

export type EnrollmentResult = {
  enrolled: boolean;
  sample_count: number;
  languages: string[];
  enrolled_at?: string;
  version?: number;
  pinned_profile?: OwnerProfile["pinned_profile"];
  pinned_model?: OwnerProfile["pinned_model"];
};

export type FileAttachment = {
  name: string;
  type: string;
  size: number;
  data_base64?: string;
  preview_url?: string;
  content_text?: string;
};

export type ActionModuleCall = {
  name: string;
  duration_s?: number;
};

export type ConversationMessage = {
  id?: string;
  role: "owner" | "assistant";
  text: string;
  language?: "bn" | "en";
  verified?: boolean;
  audio_path?: string;
  audio_url?: string;
  created_at?: string;
  source?: "pc" | "phone";
  attachments?: FileAttachment[];
  modules?: ActionModuleCall[];
};

export type VoiceInteractionRequest = {
  audio_base64?: string;
  request_id?: string;
  text?: string;
  language?: "auto" | "bn" | "en";
  attachments?: FileAttachment[];
};

export type VoiceInteractionResponse = {
  persona?: PersonaStatus;
  verified: boolean;
  decision: "allow" | "reject" | "uncertain";
  language: "bn" | "en";
  dictating: boolean;
  duration_s: number;
  owner_message: ConversationMessage;
  assistant_message: ConversationMessage & { audio_url: string };
};
export type RingState =
  | "mic_off"
  | "armed"
  | "listening"
  | "verifying"
  | "thinking"
  | "speaking";

export type BuilderTarget = "website" | "android" | "ios" | "game";

export type BuilderToolStatus = {
  ready: boolean;
  tools: Record<string, boolean>;
  missing?: string[];
  summary?: string;
  truthful_boundary?: string;
};

export type BuilderStatus = {
  website: BuilderToolStatus;
  game?: BuilderToolStatus;
  android: BuilderToolStatus;
  ios: BuilderToolStatus;
};

export type ActiveWindowInfo = {
  supported: boolean;
  title: string;
  hwnd: number;
  process_id: number;
  process_name?: string;
  rect?: {
    left: number;
    top: number;
    right: number;
    bottom: number;
    width: number;
    height: number;
  };
};

export type ScreenMetrics = {
  supported: boolean;
  primary_width: number;
  primary_height: number;
  virtual_x?: number;
  virtual_y?: number;
  virtual_width?: number;
  virtual_height?: number;
};


export type BuilderProject = {
  project_id: string;
  target: string;
  title: string;
  created_at: string;
  files: string[];
  status: string;
  viewports?: string[];
  preflight?: any;
  verification_status?: string;
  runtime_verification?: string;
  build_record?: any;
};

export type CareerRoleMatch = {
  id: string;
  title: string;
  company: string;
  location: string;
  career_url: string;
  score: number;
  fit_level: string;
  matched_skills: string[];
  gap_skills: string[];
  fit_rationale: string;
  candidate_skills_count: number;
};

export type CareerMatchResponse = {
  candidate_skills: string[];
  matches: CareerRoleMatch[];
  total_matches: number;
};

export type JobLeadAnalysis = {
  score: number;
  readiness: string;
  matched_skills: string[];
  gap_skills: string[];
  required_skills: string[];
  candidate_skills: string[];
  fit_rationale: string;
};

export type CareerProposal = {
  job_title: string;
  company_name: string;
  match_score: number;
  readiness: string;
  matched_skills: string[];
  gap_skills: string[];
  fit_rationale: string;
  estimated_timeline: string;
  estimated_quote: string;
  proposal_markdown: string;
  language: "en" | "bn";
  generated_by: string;
};

export type MediaToolStatus = {
  ready: boolean;
  ffmpeg: boolean;
  ffprobe: boolean;
  version: string | null;
  missing: string[];
  instructions: string;
};

export type DocumentSummary = {
  executive_summary: string;
  key_takeaways: string[];
  action_items: string[];
  word_count: number;
  char_count: number;
};

export type EmailDraft = {
  to: string;
  subject: string;
  tone: string;
  body: string;
};

export type ResearchBrief = {
  title: string;
  executive_overview: string;
  key_findings: string[];
  sources: string[];
  next_steps: string[];
};

export type AudioDevice = {
  id: string;
  name: string;
  manufacturer: string;
  status: string;
  is_default: boolean;
};

export type AudioDevicesResponse = {
  devices: AudioDevice[];
  total: number;
  capture_available: boolean;
  platform: string;
  source: string;
};

export type AudioSignalDiagnostics = {
  valid_pcm: boolean;
  sample_rate: number;
  channels: number;
  sample_width_bytes: number;
  duration_s: number;
  rms: number;
  peak: number;
  snr_db: number;
  dc_offset: number;
  is_clipped: boolean;
  quality_grade: "excellent" | "good" | "acceptable" | "poor";
};

export type AdversarialTrialCase = {
  cohort: string;
  description: string;
  f0_hz: number | null;
  expected_verdict: "allow" | "reject";
  actual_verdict: "allow" | "reject" | "uncertain";
  similarity_score: number;
  audio_duration_s: number;
  passed: boolean;
  latency_ms: number;
};

export type AdversarialTrialsReport = {
  timestamp: string;
  enrolled?: boolean;
  total_cases?: number;
  passed_cases?: number;
  failed_cases?: number;
  total_trials?: number;
  owner_trials_count?: number;
  impostor_trials_count?: number;
  environment_trials_count?: number;
  false_accepts?: number;
  false_rejects?: number;
  far_percent: number | null;
  frr_percent: number | null;
  separation_margin: number | null;
  security_status?: "PASSED · HIGH SECURITY" | "WARNING · ELEVATED ERROR" | "FAILED · SECURITY BREACH";
  overall_status?: "PASSED" | "FAILED" | "NOT_RUN";
  security_verdict?: string;
  cases: AdversarialTrialCase[];
};

export type DesktopAutostartStatus = {
  available: boolean;
  enabled: boolean;
  command: string | null;
  target_command: string;
  registry_key: string;
  matches_target?: boolean;
  reason?: string;
};

export type DesktopTrayAction = {
  id: string;
  label: string;
  enabled: boolean;
};

export type DesktopStatusResponse = {
  service_running: boolean;
  dashboard_url: string;
  tray_supported: boolean;
  autostart: DesktopAutostartStatus;
  actions: DesktopTrayAction[];
};

export type TranscriptReviewCase = {
  id: string;
  language: string;
  category: string;
  reference: string;
  hypothesis: string;
  word_error_rate: number | null;
  character_error_rate: number | null;
  character_accuracy_pct: number | null;
  verdict: "PASS" | "REVIEW_NEEDED" | "NOT_EVALUATED";
  english_translation: string;
  notes: string;
};

export type TranscriptReviewReport = {
  title: string;
  date: string;
  acceptance_gate: string;
  summary: {
    total_cases: number;
    bengali_cases: number;
    english_cases: number;
    short_queries_count: number;
    mixed_language_cases_count: number;
    bengali_mean_accuracy_pct: number | null;
    english_mean_accuracy_pct: number | null;
    mixed_language_accuracy_pct: number | null;
    overall_status: string;
  };
  findings: Record<string, string>;
  cases: TranscriptReviewCase[];
};

export type WakeWordDetectResponse = {
  detected: boolean;
  matched_phrase: string | null;
  confidence: number;
  language: string | null;
  reason: string;
};

export type DesktopOverlayState = {
  visible: boolean;
  mode: "compact_orb" | "voice_hud" | "dock";
  pin_to_top: boolean;
  position: { x: number; y: number };
  last_interaction: number;
};

export type DesktopHotkey = {
  id: string;
  label: string;
  combination: string;
  action: string;
  active: boolean;
};

export type DesktopHotkeysStatus = {
  supported: boolean;
  enabled: boolean;
  listening: boolean;
  shortcuts: DesktopHotkey[];
  last_triggered?: { shortcut_id: string; action: string; timestamp: number } | null;
};

export type AudioCalibrationResult = {
  signal_quality: {
    duration_s: number;
    rms: number;
    peak: number;
    dc_offset: number;
    snr_db: number;
    clipped_ratio: number;
    clipped: boolean;
    quality_verdict: string;
  };
  verification?: {
    decision: "allow" | "reject" | "uncertain";
    score: number;
    verified: boolean;
    reason: string;
    error?: string;
  } | null;
  enrolled: boolean;
};

export type SystemMetrics = {
  timestamp: string;
  cpu: {
    percent: number;
    cores: number;
  };
  ram: {
    used_gb: number;
    total_gb: number;
    percent: number;
    available_gb: number;
  };
  gpu?: {
    name: string;
    vram_used_mb: number;
    vram_total_mb: number;
    utilization_percent: number;
    temperature_c: number;
  } | null;
  battery?: {
    percent: number;
    power_plugged: boolean;
    secs_left: number | null;
  } | null;
  process_count: number;
};

export type EmailDispatchResult = {
  success: boolean;
  method: "mailto" | "gmail_web" | "smtp";
  to: string;
  subject: string;
  mailto_url?: string;
  gmail_url?: string;
  message?: string;
  error?: string;
};

export type AIProviderConfig = {
  id: string;
  name: string;
  provider_type: "ollama" | "openai" | "gemini" | "claude" | "deepseek" | "custom";
  enabled: boolean;
  endpoint_url: string;
  api_key_masked: string;
  has_key: boolean;
  default_model: string;
  supported_capabilities: string[];
  custom_headers?: Record<string, string>;
  timeout_seconds: number;
};

export type AISettings = {
  mode: "local_only" | "cloud_only" | "hybrid";
  default_provider: string;
  default_model: string;
  cloud_enabled: boolean;
  allow_cloud_fallback: boolean;
  routing: Record<string, { provider: string; model: string }>;
  providers: AIProviderConfig[];
  daily_budget_usd: number;
  daily_token_limit: number;
};

export type AIUsageSummary = {
  daily_audio_requests?: { tts: number; stt: number };
  daily_audio_request_limit?: number;
  audio_cost_metering?: "unavailable";
  total_requests: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tokens: number;
  total_cost_usd: number;
  total_errors: number;
  daily_requests: number;
  daily_tokens: number;
  daily_cost_usd: number;
  daily_budget_usd: number;
  daily_token_limit: number;
  providers: Record<
    string,
    {
      requests: number;
      input_tokens: number;
      output_tokens: number;
      cost_usd: number;
      errors: number;
      total_latency_seconds: number;
    }
  >;
  models: Record<
    string,
    {
      requests: number;
      input_tokens: number;
      output_tokens: number;
      cost_usd: number;
      errors: number;
    }
  >;
};

export type AIConnectionTestResult = {
  success: boolean;
  status: string;
  message: string;
  latency_ms: number;
  details?: Record<string, any>;
};

export type AIModelInfo = {
  id: string;
  name: string;
  provider_type: string;
  capabilities: string[];
  context_window?: number;
  is_local?: boolean;
  description?: string;
};
