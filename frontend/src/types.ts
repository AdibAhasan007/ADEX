export type View =
  | "Assistant"
  | "Projects"
  | "Career"
  | "Documents"
  | "Media"
  | "Activity"
  | "Settings";
export type Settings = {
  language: "auto" | "bn" | "en";
  reduced_motion: boolean;
  glow: number;
  voice_gender?: "male" | "female";
  owner_only: boolean;
  typed_commands: boolean;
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
};
export type Snapshot = {
  version: string;
  mode: string;
  settings: Settings;
  voice: {
    state: string;
    capturing: boolean;
    owner_enrolled: boolean;
    reason: string;
  };
  tasks: Task[];
  conversation: ConversationMessage[];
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
export type Preferences = Partial<
  Pick<Settings, "language" | "reduced_motion" | "glow" | "voice_gender">
>;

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
  enrolled: boolean;
  total_cases: number;
  passed_cases: number;
  failed_cases: number;
  far_percent: number;
  frr_percent: number;
  separation_margin: number;
  security_status: "PASSED · HIGH SECURITY" | "WARNING · ELEVATED ERROR" | "FAILED · SECURITY BREACH";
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
  word_error_rate: number;
  character_error_rate: number;
  character_accuracy_pct: number;
  verdict: "PASS" | "REVIEW_NEEDED";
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
    bengali_mean_accuracy_pct: number;
    english_mean_accuracy_pct: number;
    mixed_language_accuracy_pct: number;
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
  method: "mailto" | "smtp";
  to: string;
  subject: string;
  mailto_url?: string;
  message?: string;
  error?: string;
};

