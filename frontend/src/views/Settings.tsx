import { lazy, Suspense, useEffect, useRef, useState } from "react";
import {
  AudioLines,
  Check,
  CheckCircle2,
  ChevronRight,
  Cpu,
  FolderLock,
  LockKeyhole,
  Palette,
  Radio,
  RefreshCw,
  ShieldCheck,
  Brain,
  Camera,
  LayoutGrid,
  Trash2,
  Upload,
  User,
  FileText,
  X,
} from "lucide-react";
import { extractPdfText } from "../utils/documentText";
import { SectionHeading } from "../components/Primitives";
import type { AdixState } from "../useAdix";
import { GlowSlider } from "../components/GlowSlider";
import { LocalModelChecks } from "../components/LocalModelChecks";
import { SpeechChecks } from "../components/SpeechChecks";
import { AIProvidersSettings } from "../components/AIProvidersSettings";
import { api } from "../api";
import type {
  AudioCalibrationResult,
  AudioDevice,
  DesktopHotkeysStatus,
  DesktopStatusResponse,
  RemotePairing,
  TranscriptReviewReport,
} from "../types";
import {
  encodeWav,
  arrayBufferToBase64,
} from "../audioUtils";


const VoiceAuditionPanel = lazy(() => import("../components/VoiceAuditionPanel").then(module => ({ default: module.VoiceAuditionPanel })));
const BuildWorkerReadinessPanel = lazy(() => import("../components/BuildWorkerReadinessPanel").then(module => ({ default: module.BuildWorkerReadinessPanel })));

const categories = [
  { name: "AI Engine & Providers", icon: Cpu },
  { name: "Voice & Personas", icon: AudioLines },
  { name: "Memory Management", icon: Brain },
  { name: "Skills & Integrations", icon: FolderLock },
  { name: "Camera & Screen Vision", icon: Camera },
  { name: "Appearance & Animations", icon: Palette },
  { name: "System & Diagnostics", icon: Cpu },
];
type EmailConfig = {
  smtp_host?: string;
  smtp_port?: number;
  use_tls?: boolean;
  username?: string;
  password?: string;
  from_address?: string;
  from_name?: string;
  configured?: boolean;
};
const gmailEmailDefaults: EmailConfig = {
  smtp_host: "smtp.gmail.com",
  smtp_port: 587,
  use_tls: true,
  username: "pranto7@gmail.com",
  from_address: "pranto7@gmail.com",
  from_name: "ADIX Personal Assistant",
};
function SettingRow({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <div className="setting-row">
      <div>
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
      {children}
    </div>
  );
}
export function Settings({ state, onOpenPanel }: {
  state: AdixState;
  onOpenPanel?: (panel: "memory" | "skills" | "camera" | "screen" | "system") => void;
}) {
  const [category, setCategory] = useState("Voice & Personas");
  const [audioDevices, setAudioDevices] = useState<AudioDevice[]>([]);
  const [audioDevicesLoading, setAudioDevicesLoading] = useState(false);
  const [desktopStatus, setDesktopStatus] = useState<DesktopStatusResponse | null>(null);
  const [autostartUpdating, setAutostartUpdating] = useState(false);
  const [desktopNotice, setDesktopNotice] = useState<string | null>(null);
  const [transcriptReview, setTranscriptReview] = useState<TranscriptReviewReport | null>(null);
  const [showReviewCases, setShowReviewCases] = useState(false);
  const [calibrating, setCalibrating] = useState(false);
  const [calibrationResult, setCalibrationResult] = useState<AudioCalibrationResult | null>(null);
  const [calibrationError, setCalibrationError] = useState<string | null>(null);
  const [hotkeysStatus, setHotkeysStatus] = useState<DesktopHotkeysStatus | null>(null);
  const [dependencies, setDependencies] = useState<Record<string, any> | null>(null);
  const [dependenciesLoading, setDependenciesLoading] = useState(false);
  const [startupPrefs, setStartupPrefs] = useState<{
    start_on_boot: boolean;
    start_minimized: boolean;
    start_listening: boolean;
    show_notification: boolean;
    is_registered_in_windows: boolean;
  } | null>(null);
  const [emailConfig, setEmailConfig] = useState<EmailConfig>({
    ...gmailEmailDefaults,
    password: "",
    configured: false,
  });
  const [emailSaving, setEmailSaving] = useState(false);
  const [emailStatusMsg, setEmailStatusMsg] = useState<string | null>(null);
  const [memoryCount, setMemoryCount] = useState<number | null>(null);
  const [memoryError, setMemoryError] = useState("");
  const [skillCount, setSkillCount] = useState<number | null>(null);
  const [editProfileOpen, setEditProfileOpen] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [parsingCv, setParsingCv] = useState(false);
  const [extractedSkills, setExtractedSkills] = useState<string[]>([]);
  const [cvParseError, setCvParseError] = useState<string | null>(null);
  const [remotePairing, setRemotePairing] = useState<RemotePairing | null>(null);
  const [remotePairingBusy, setRemotePairingBusy] = useState(false);
  const [remotePairingError, setRemotePairingError] = useState<string | null>(null);

  const createRemotePairing = async () => {
    setRemotePairingBusy(true);
    setRemotePairingError(null);
    try {
      setRemotePairing(await api.createRemotePairing());
    } catch (error: any) {
      setRemotePairingError(error.message || "Could not create a phone pairing.");
    } finally {
      setRemotePairingBusy(false);
    }
  };

  const handleCvUpload = async (file?: File) => {
    if (!file) return;
    setParsingCv(true);
    setCvParseError(null);
    try {
      let text = "";
      if (file.name.toLowerCase().endsWith(".pdf")) {
        text = await extractPdfText(file);
      } else {
        text = await file.text();
      }
      if (!text.trim()) {
        throw new Error("Could not extract readable text from this file.");
      }
      const res = await api.parseOwnerCv(text, file.name);
      if (res?.parsed) {
        setProfileForm((prev) => ({
          ...prev,
          full_name: res.parsed.full_name || prev.full_name,
          nickname: res.parsed.nickname || prev.nickname,
          title_or_bio: res.parsed.title_or_bio || prev.title_or_bio,
        }));
        if (res.parsed.skills?.length) {
          setExtractedSkills(res.parsed.skills);
        }
      }
    } catch (err: any) {
      setCvParseError(err.message || "Failed to parse CV");
    } finally {
      setParsingCv(false);
    }
  };
  const [profileForm, setProfileForm] = useState({
    full_name: "Adib Ahasan Chowdhury",
    nickname: "Adib",
    title_or_bio: "ADIX System Owner · Lead Engineer",
    avatar_data: null as string | null,
  });

  useEffect(() => {
    if (!editProfileOpen && state.snapshot?.settings?.owner_profile) {
      setProfileForm({
        full_name: state.snapshot.settings.owner_profile.full_name || "Adib Ahasan Chowdhury",
        nickname: state.snapshot.settings.owner_profile.nickname || "Adib",
        title_or_bio: state.snapshot.settings.owner_profile.title_or_bio || "ADIX System Owner · Lead Engineer",
        avatar_data: state.snapshot.settings.owner_profile.avatar_data || null,
      });
    }
  }, [state.snapshot?.settings?.owner_profile, editProfileOpen]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const saved = await state.patchSettings({ owner_profile: profileForm });
      if (saved) setEditProfileOpen(false);
    } catch {
      // ignore
    } finally {
      setSavingProfile(false);
    }
  };

  const handleAvatarFile = (file?: File) => {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) return;
    const reader = new FileReader();
    reader.onload = () => {
      setProfileForm((prev) => ({ ...prev, avatar_data: String(reader.result) }));
    };
    reader.readAsDataURL(file);
  };

  const settings = state.snapshot?.settings;
  const diagnostics = state.diagnostics;
  const locked = !state.connected || state.busy;
  const identity = state.snapshot?.owner_identity;
  const identityChecking = identity?.state === "checking";
  const identityLabels = {
    not_checked: "Windows identity not checked",
    checking: "Waiting for Windows",
    verified: "Windows account checked temporarily",
    expired: "Windows identity check expired",
    cancelled: "Windows identity check cancelled",
    failed: "Windows identity check failed",
    unavailable: "Windows identity check unavailable",
  } as const;
  const identityLabel = identity
    ? identityLabels[identity.state]
    : identityLabels.unavailable;
  const persona = state.snapshot?.persona;

  useEffect(() => {
    let active = true;
    if (category === "Voice & Personas") {
      setAudioDevicesLoading(true);
      api
        .getAudioDevices()
        .then((res) => setAudioDevices(Array.isArray(res?.devices) ? res.devices : []))
        .catch(() => setAudioDevices([]))
        .finally(() => setAudioDevicesLoading(false));

      api
        .getTranscriptReview()
        .then((res) => setTranscriptReview(res))
        .catch(() => {});
    } else if (category === "Skills & Integrations") {
      api.getCustomSkills().then(res => {
        if (active) setSkillCount(Array.isArray(res.skills) ? res.skills.length : null);
      }).catch(() => { if (active) setSkillCount(null); });
      api
        .getEmailConfig()
        .then((res) => setEmailConfig((current: EmailConfig) => {
          const isPlaceholderConfig =
            res.smtp_host === "smtp.office365.com" &&
            res.username === "adix@example.com";
          const defaults = isPlaceholderConfig ? gmailEmailDefaults : current;
          return {
            ...current,
            ...defaults,
            ...res,
            smtp_host: isPlaceholderConfig ? gmailEmailDefaults.smtp_host : res.smtp_host || current.smtp_host,
            smtp_port: res.smtp_port || defaults.smtp_port || current.smtp_port,
            use_tls: res.use_tls ?? defaults.use_tls ?? current.use_tls,
            username: isPlaceholderConfig ? gmailEmailDefaults.username : res.username || current.username,
            from_address: isPlaceholderConfig
              ? gmailEmailDefaults.from_address
              : res.from_address || res.username || current.from_address,
            from_name: res.from_name || defaults.from_name || current.from_name,
          };
        }))
        .catch(() => {});
    } else if (category === "System & Diagnostics") {
      setDependenciesLoading(true);
      api.getDependencies().then(res => { if (active) setDependencies(res); })
        .catch(() => {}).finally(() => { if (active) setDependenciesLoading(false); });
      api
        .getStartupPreferences()
        .then((res) => setStartupPrefs(res))
        .catch(() => {});
      api
        .getDesktopStatus()
        .then((res) => setDesktopStatus(res))
        .catch(() => {});
      api
        .getDesktopHotkeys()
        .then((res) => setHotkeysStatus(res))
        .catch(() => {});
    } else if (category === "Memory Management") {
      setMemoryError("");
      api.getCoreMemory().then(res => {
        if (active) setMemoryCount(Array.isArray(res.items) ? res.items.length : null);
      }).catch(() => { if (active) setMemoryError("Saved memory could not be read. Check the local service."); });
    }
    return () => { active = false; };
  }, [category]);

  async function saveStartup(patch: { start_on_boot?: boolean; start_minimized?: boolean }) {
    if (autostartUpdating) return;
    setAutostartUpdating(true);
    setDesktopNotice(null);
    try {
      const res = await api.saveStartupPreferences(patch);
      setStartupPrefs(res);
      setDesktopStatus((prev) => prev ? {
        ...prev, autostart: { ...prev.autostart, enabled: res.is_registered_in_windows },
      } : null);
      setDesktopNotice("Startup preference saved.");
    } catch (err: unknown) {
      setDesktopNotice(err instanceof Error ? err.message : "Failed to update Windows autostart.");
    } finally {
      setAutostartUpdating(false);
    }
  }

  const calibrationGeneration = useRef(0);
  const calibrationCleanup = useRef<(() => void) | null>(null);
  useEffect(() => {
    const stop = () => {
      calibrationGeneration.current++;
      calibrationCleanup.current?.();
      calibrationCleanup.current = null;
      setCalibrating(false);
    };
    window.addEventListener("adix-stop-speech-preview", stop);
    return () => {
      window.removeEventListener("adix-stop-speech-preview", stop);
      stop();
    };
  }, [category]);

  async function runMicCalibration() {
    const generation = ++calibrationGeneration.current;
    calibrationCleanup.current?.();
    calibrationCleanup.current = null;
    setCalibrationError(null);
    setCalibrationResult(null);
    setCalibrating(true);
    let stream: MediaStream | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let recorder: MediaRecorder | null = null;
    let decodingContext: AudioContext | null = null;
    const cleanup = () => {
      if (timer) clearTimeout(timer);
      if (recorder) {
        recorder.ondataavailable = recorder.onstop = null;
        try { if (recorder.state !== "inactive") recorder.stop(); } catch {}
      }
      stream?.getTracks().forEach((track) => track.stop());
      stream = null;
      void decodingContext?.close().catch(() => {});
      decodingContext = null;
    };
    calibrationCleanup.current = cleanup;
    try {
      if (!navigator?.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined")
        throw new Error("Microphone capture is unavailable. No calibration was performed.");
      const acquired = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (generation !== calibrationGeneration.current) {
        acquired.getTracks().forEach((track) => track.stop());
        return;
      }
      stream = acquired;
      recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => {
        if (generation === calibrationGeneration.current && event.data.size > 0) chunks.push(event.data);
      };
      recorder.onstop = async () => {
        if (generation !== calibrationGeneration.current) return;
        stream?.getTracks().forEach((track) => track.stop());
        stream = null;
        try {
          const blob = new Blob(chunks, { type: recorder?.mimeType || "audio/webm" });
          const arrayBuf = await blob.arrayBuffer();
          if (generation !== calibrationGeneration.current) return;
          const AudioContextClass = window.AudioContext ||
            (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
          decodingContext = new AudioContextClass({ sampleRate: 16000 });
          const audioBuf = await decodingContext.decodeAudioData(arrayBuf);
          if (generation !== calibrationGeneration.current) return;
          const wav = encodeWav(audioBuf.getChannelData(0), audioBuf.sampleRate);
          const result = await api.calibrateAudio(arrayBufferToBase64(wav), true);
          if (generation === calibrationGeneration.current) setCalibrationResult(result);
        } catch (error) {
          if (generation === calibrationGeneration.current)
            setCalibrationError(error instanceof Error ? error.message : "Could not decode the microphone recording.");
        } finally {
          cleanup();
          if (generation === calibrationGeneration.current) setCalibrating(false);
        }
      };
      recorder.start();
      timer = setTimeout(() => {
        if (generation === calibrationGeneration.current && recorder?.state !== "inactive") recorder?.stop();
      }, 1500);
    } catch (error) {
      cleanup();
      if (generation === calibrationGeneration.current) {
        setCalibrationError(error instanceof Error ? error.message : "Microphone calibration failed.");
        setCalibrating(false);
      }
    }
  }

  async function handleHotkeyTrigger(shortcutId: string) {
    try {
      const res = await api.triggerDesktopHotkey(shortcutId);
      setDesktopNotice(`Triggered: ${res.action} (${shortcutId})`);
    } catch (e: unknown) {
      setDesktopNotice(e instanceof Error ? e.message : "Hotkey trigger failed");
    }
  }
  return (
    <>
      <SectionHeading
        title="Settings"
        subtitle="Make ADIX feel like your own."
      />
      <div className="settings-layout">
        <nav className="settings-nav" aria-label="Settings sections">
          {categories.map(({ name, icon: Icon }) => (
            <button
              key={name}
              aria-current={category === name ? "page" : undefined}
              onClick={() => setCategory(name)}
            >
              <Icon size={18} />
              <span>{name}</span>
              <ChevronRight size={14} />
            </button>
          ))}
        </nav>
        <section className="settings-content">
          <div className="settings-section-title">
            <h2>{category}</h2>
            <span className="subtle-tag">LOCAL CONFIGURATION</span>
          </div>
          {category === "Voice & Personas" && (
            <>
              <SettingRow
                title="ADEX & MIMI"
                description="ADEX uses the selected male voice and MIMI the selected female voice in Bengali and English. Choose the speech engine in AI Engine & Providers. A persona changes after its audio is validated."
              >
                <div className="persona-settings-controls">
                  <div className="button-group" role="group" aria-label="Persona voice activation">
                    {(["adex", "mimi"] as const).map(id => <button
                      key={id}
                      className={`button ${persona?.active === id ? "primary" : "quiet"}`}
                      aria-pressed={(persona?.active ?? "adex") === id}
                      disabled={locked || state.personaBusy || !state.switchPersona || (persona?.active === id && persona.state === "ready")}
                      onClick={() => void state.switchPersona(id)}
                    >Activate {id.toUpperCase()}</button>)}
                  </div>
                  <p className="small muted" role="status">{persona?.message || "ADEX is selected at startup. Voice activation has not been verified."}</p>
                  <span className="status-label">{state.personaBusy ? "Activating voice…" : persona?.state === "ready" ? `${persona.name} voice active` : "Voice activation unverified"}</span>
                  {persona?.engine && <p className="small muted">{persona.engine.provider_id} · {persona.engine.voice_id} · {persona.engine.language.toUpperCase()}</p>}
                </div>
              </SettingRow>
              <SettingRow
                title="Response language"
                description="Auto follows the language of each verified request."
              >
                <select
                  aria-label="Response language"
                  value={settings?.language ?? "auto"}
                  disabled={locked}
                  onChange={(e) =>
                    void state.save({
                      language: e.target.value as "auto" | "bn" | "en",
                    })
                  }
                >
                  <option value="auto">Auto language</option>
                  <option value="bn">বাংলা</option>
                  <option value="en">English</option>
                </select>
              </SettingRow>
              <SettingRow
                title="Voice profile"
                description="Saved speech-lab preference for the next diagnostic preview. Active ADEX/MIMI voices are selected through persona activation above."
              >
                <select
                  aria-label="Voice profile"
                  value={settings?.voice_gender ?? "male"}
                  disabled={
                    locked || state.snapshot?.speech?.check?.state === "running"
                  }
                  onChange={(e) =>
                    void state.save({
                      voice_gender: e.target.value as "male" | "female",
                    })
                  }
                >
                  <option value="male">Male (ADEX) · Bilingual English & Bengali (Puck / Tapan)</option>
                  <option value="female">Female (MIMI) · Bilingual English & Bengali (Heart / Rashmi)</option>
                </select>
              </SettingRow>
              <SettingRow
                title="Microphone hardware"
                description="Physical audio capture devices enumerated from Windows audio subsystem."
              >
                <div className="audio-devices-header">
                  <span className="status-label">
                    {(audioDevices || []).length > 0
                      ? `${audioDevices.length} device(s) detected`
                      : audioDevicesLoading
                      ? "Scanning hardware…"
                      : "Mic off"}
                  </span>
                  <button
                    className="button quiet small"
                    onClick={() => {
                      setAudioDevicesLoading(true);
                      api
                        .getAudioDevices()
                        .then((res) => setAudioDevices(Array.isArray(res?.devices) ? res.devices : []))
                        .catch(() => setAudioDevices([]))
                        .finally(() => setAudioDevicesLoading(false));
                    }}
                    disabled={audioDevicesLoading}
                    title="Refresh detected audio hardware"
                  >
                    <RefreshCw size={13} className={audioDevicesLoading ? "spin" : ""} />
                    Refresh
                  </button>
                </div>
              </SettingRow>
              {(audioDevices || []).length > 0 && (
                <div className="audio-device-list" aria-label="Detected audio hardware">
                  {audioDevices.map((dev) => (
                    <div key={dev.id} className="audio-device-item">
                      <div className="audio-device-info">
                        <span className="audio-device-name">{dev.name}</span>
                        <span className="audio-device-meta">
                          {dev.manufacturer} · {dev.status}
                        </span>
                      </div>
                      {dev.is_default && <span className="subtle-tag">DEFAULT</span>}
                    </div>
                  ))}
                </div>
              )}
              <SettingRow
                title="Acoustic calibration & audition"
                description="Live 1.5s hardware microphone test analyzing SNR, clipping, RMS energy, and owner speaker match."
              >
                <button
                  className="button primary small"
                  onClick={() => void runMicCalibration()}
                  disabled={calibrating || locked}
                  title="Record 1.5s audio to analyze acoustic fidelity"
                >
                  <Radio size={13} className={calibrating ? "spin" : ""} />
                  {calibrating ? "Recording 1.5s…" : "Test Microphone"}
                </button>
              </SettingRow>
              {calibrationError && (
                <div className="settings-callout error">
                  <p>{calibrationError}</p>
                </div>
              )}
              {calibrationResult && (
                <div className="audio-calibration-card" aria-label="Microphone calibration scorecard">
                  <div className="calibration-header">
                    <span className="cal-verdict-tag">
                      {calibrationResult.signal_quality.quality_verdict}
                    </span>
                    <span className="cal-time-tag">
                      {calibrationResult.signal_quality.duration_s}s sample
                    </span>
                  </div>
                  <div className="calibration-metrics-grid">
                    <div className="cal-metric-pill">
                      <span className="pill-label">RMS Energy</span>
                      <span className="pill-value">{calibrationResult.signal_quality.rms}</span>
                    </div>
                    <div className="cal-metric-pill">
                      <span className="pill-label">Est. SNR</span>
                      <span className="pill-value">{calibrationResult.signal_quality.snr_db.toFixed(1)} dB</span>
                    </div>
                    <div className="cal-metric-pill">
                      <span className="pill-label">Distortion</span>
                      <span className={`pill-value ${calibrationResult.signal_quality.clipped ? "text-amber" : "text-green"}`}>
                        {calibrationResult.signal_quality.clipped ? "Clipped ⚠️" : "Clean ✓"}
                      </span>
                    </div>
                    <div className="cal-metric-pill">
                      <span className="pill-label">Owner Voice Match</span>
                      <span className="pill-value highlight">
                        {calibrationResult.verification
                          ? `${(calibrationResult.verification.score * 100).toFixed(1)}% (${calibrationResult.verification.decision.toUpperCase()})`
                          : calibrationResult.enrolled
                          ? "Owner match unavailable"
                          : "Enrollment needed"}
                      </span>
                    </div>
                  </div>
                </div>
              )}
              <SettingRow
                title="Bilingual speech review benchmark"
                description="20 reference phrases for Bengali/English review. Real microphone accuracy is unmeasured until recordings and recognizer transcripts are evaluated."
              >
                <div className="transcript-benchmark-header">
                  <span className="status-label">
                    {transcriptReview?.summary?.overall_status || "No benchmark results loaded"}
                  </span>
                  <button
                    className="button quiet small"
                    onClick={() => setShowReviewCases(!showReviewCases)}
                  >
                    {showReviewCases ? "Hide breakdown" : "View cases"}
                  </button>
                </div>
              </SettingRow>
              {transcriptReview?.summary && (
                <div className="transcript-benchmark-grid">
                  <div className="trial-score-pill">
                    <span className="pill-label">Bengali accuracy</span>
                    <span className="pill-value">{transcriptReview.summary.bengali_mean_accuracy_pct == null ? "Unmeasured" : `${transcriptReview.summary.bengali_mean_accuracy_pct}%`}</span>
                  </div>
                  <div className="trial-score-pill">
                    <span className="pill-label">English accuracy</span>
                    <span className="pill-value">{transcriptReview.summary.english_mean_accuracy_pct == null ? "Unmeasured" : `${transcriptReview.summary.english_mean_accuracy_pct}%`}</span>
                  </div>
                  <div className="trial-score-pill">
                    <span className="pill-label">Mixed language</span>
                    <span className="pill-value">{transcriptReview.summary.mixed_language_accuracy_pct == null ? "Unmeasured" : `${transcriptReview.summary.mixed_language_accuracy_pct}%`}</span>
                  </div>
                  <div className="trial-score-pill">
                    <span className="pill-label">Total utterances</span>
                    <span className="pill-value">{transcriptReview.summary.total_cases} cases</span>
                  </div>
                </div>
              )}
              {showReviewCases && transcriptReview?.cases && (
                <div className="transcript-cases-table" aria-label="Bilingual transcript review cases">
                  {transcriptReview.cases.map((c) => (
                    <div key={c.id} className="transcript-case-row">
                      <div className="case-header">
                        <span className="badge small">{c.id.toUpperCase()}</span>
                        <span className="case-category">{c.category.replace("_", " ")}</span>
                        <span className="badge small quiet">{c.character_accuracy_pct == null ? "Not evaluated" : `${c.character_accuracy_pct}% ACC`}</span>
                      </div>
                      <div className="case-text">
                        <div className="ref-text">"{c.reference}"</div>
                        <div className="trans-text">{c.english_translation}</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="settings-callout">
                <AudioLines size={23} />
                <div>
                  <h3>Your voice is the key.</h3>
                  <p>
                    Owner Voice Verification is disabled. Voice commands are available to all local speakers.
                    Offline speech previews and bilingual persona settings are available below.
                  </p>
                </div>
              </div>
              <Suspense fallback={<p className="small muted">Loading voice audition…</p>}>
                <VoiceAuditionPanel connected={state.connected} />
              </Suspense>
              <SpeechChecks
                speech={state.snapshot?.speech}
                connected={state.connected}
                busy={state.busy}
                run={state.runSpeechChecks}
              />
            </>
          )}
          {category === "AI Engine & Providers" && (
            <AIProvidersSettings />
          )}
          {category === "AI Engine & Providers" && (
            <>
              <SettingRow
                title="Ollama"
                description="Read-only check of 127.0.0.1:11434. Nothing is downloaded."
              >
                <button
                  className="button quiet"
                  onClick={() => void state.refreshDiagnostics()}
                  disabled={state.checking}
                >
                  <RefreshCw
                    size={15}
                    className={state.checking ? "spin" : ""}
                  />
                  {state.checking ? "Checking" : "Refresh"}
                </button>
              </SettingRow>
              <div className="model-list">
                {diagnostics?.ollama.models.length ? (
                  diagnostics.ollama.models.map((model) => (
                    <div className="model-row" key={model.name}>
                      <Cpu size={20} />
                      <div>
                        <strong>{model.name}</strong>
                        <small>
                          {(model.size / 1024 ** 3).toFixed(1)} GB on disk
                        </small>
                      </div>
                      <span className="status-label">
                        Installed · see checks
                      </span>
                    </div>
                  ))
                ) : (
                  <p className="muted">
                    {diagnostics?.ollama.state === "no_models"
                      ? "Ollama is reachable. No local models installed."
                      : "Ollama is not reachable. No model readiness is assumed."}
                  </p>
                )}
              </div>
              <LocalModelChecks
                ai={state.snapshot?.ai}
                connected={state.connected}
                busy={state.busy}
                run={state.runModelChecks}
              />
              <SettingRow
                title="Speaker verifier"
                description="Owner Voice Verification has been removed. Voice commands use the configured speech recognizer and are available to every local speaker."
              >
                <span className="attention-text" style={{ color: "var(--neon-green)" }}>Voice ready · open speaker access</span>
              </SettingRow>
              <SettingRow
                title="Offline speech engines"
                description="Whisper checks the unified Male (ADEX) and Female (MIMI) bilingual preview preferences in Voice & Personas."
              >
                <button
                  className="button quiet"
                  onClick={() => setCategory("Voice & Personas")}
                >
                  Open voice lab
                </button>
              </SettingRow>
              <SettingRow
                title="Cloud inference"
                description="Optional cloud inference follows the explicit provider settings above. Provider availability is reported by its connection test."
              >
                <span className="locked-value">Explicit configuration</span>
              </SettingRow>
            </>
          )}
          {category === "Skills & Integrations" && (
            <>
              <SettingRow title="Custom skills" description="Review and configure saved skill instructions in the shared assistant workspace. Tool execution continues to use the backend's existing authorization rules.">
                <div><span className="status-label">{skillCount === null ? "Skill count unavailable" : `${skillCount} saved skill${skillCount === 1 ? "" : "s"}`}</span>
                  <button className="button quiet" disabled={!onOpenPanel || locked} onClick={() => onOpenPanel?.("skills")}><LayoutGrid size={15} />Open skills manager</button>
                </div>
              </SettingRow>
              <SettingRow
                title="Folder access"
                description="Generated projects use ADIX's scoped workspace. Detected tools do not grant access to arbitrary folders."
              >
                <span className="locked-value">
                  <LockKeyhole size={14} />
                  No grants
                </span>
              </SettingRow>
              <div className="tools-grid">
                {Object.entries(diagnostics?.tools ?? {}).map(
                  ([tool, found]) => (
                    <div key={tool}>
                      <span>{tool}</span>
                      <span className={found ? "ready-text" : "muted"}>
                        {found ? (
                          <>
                            <Check size={14} />
                            Detected
                          </>
                        ) : (
                          "Not found"
                        )}
                      </span>
                    </div>
                  ),
                )}
              </div>
              <p className="small muted">
                Detected means available on PATH, not tested for compatibility.
                Tool execution remains locked.
              </p>

              <div className="settings-card" style={{ marginTop: 20 }}>
                <SectionHeading title="Email Integration (SMTP)" subtitle="Gmail is prefilled for pranto7@gmail.com. Sending still requires a local Gmail App Password and explicit confirmation." />
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 12 }}>
                  <div>
                    <label className="subtle-label" style={{ display: "block", marginBottom: 4, fontSize: 12, color: "#94a3b8" }}>SMTP Server Host</label>
                    <input
                      className="input"
                      placeholder="e.g. smtp.gmail.com or smtp.office365.com"
                      value={emailConfig.smtp_host || ""}
                      onChange={(e) => setEmailConfig({ ...emailConfig, smtp_host: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="subtle-label" style={{ display: "block", marginBottom: 4, fontSize: 12, color: "#94a3b8" }}>Port</label>
                    <input
                      className="input"
                      type="number"
                      placeholder="587"
                      value={emailConfig.smtp_port || 587}
                      onChange={(e) => setEmailConfig({ ...emailConfig, smtp_port: Number(e.target.value) })}
                    />
                  </div>
                  <div>
                    <label className="subtle-label" style={{ display: "block", marginBottom: 4, fontSize: 12, color: "#94a3b8" }}>Username / Account Email</label>
                    <input
                      className="input"
                      placeholder="pranto7@gmail.com"
                      value={emailConfig.username || ""}
                      onChange={(e) => setEmailConfig({ ...emailConfig, username: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="subtle-label" style={{ display: "block", marginBottom: 4, fontSize: 12, color: "#94a3b8" }}>Password / App Password</label>
                    <input
                      className="input"
                      type="password"
                      placeholder="App-specific password"
                      value={emailConfig.password || ""}
                      onChange={(e) => setEmailConfig({ ...emailConfig, password: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="subtle-label" style={{ display: "block", marginBottom: 4, fontSize: 12, color: "#94a3b8" }}>From Name</label>
                    <input
                      className="input"
                      placeholder="ADIX Personal Assistant"
                      value={emailConfig.from_name || ""}
                      onChange={(e) => setEmailConfig({ ...emailConfig, from_name: e.target.value })}
                    />
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 20 }}>
                    <input
                      type="checkbox"
                      id="email-tls"
                      checked={emailConfig.use_tls ?? true}
                      onChange={(e) => setEmailConfig({ ...emailConfig, use_tls: e.target.checked })}
                    />
                    <label htmlFor="email-tls" style={{ fontSize: 13, color: "#cbd5e1" }}>Use TLS Encryption</label>
                  </div>
                </div>
                <p className="small muted">
                  Gmail requires 2-Step Verification with an App Password. Do not use or paste your
                  normal Gmail password into chat; enter the App Password only in this local field.
                  Saving settings does not send mail. Delivery still requires an explicit confirmation.
                </p>
                <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 16 }}>
                  <button
                    className="button primary small"
                    disabled={emailSaving}
                    onClick={async () => {
                      if (!emailConfig.password) {
                        setEmailStatusMsg("Enter a Gmail App Password locally before saving SMTP credentials.");
                        return;
                      }
                      setEmailSaving(true);
                      setEmailStatusMsg(null);
                      try {
                        const saved = await api.saveEmailConfig(emailConfig);
                        setEmailConfig(saved);
                        setEmailStatusMsg("Email configuration saved securely.");
                      } catch (err: any) {
                        setEmailStatusMsg(`Failed to save: ${err.message}`);
                      } finally {
                        setEmailSaving(false);
                      }
                    }}
                  >
                    {emailSaving ? "Saving..." : "Save Email Configuration"}
                  </button>
                  {emailStatusMsg && <span className="subtle-text">{emailStatusMsg}</span>}
                </div>
              </div>
            </>
          )}
          {category === "Memory Management" && (
            <>
              <SettingRow title="Shared assistant memory" description="ADEX and MIMI use the same saved memory. Open the manager to inspect or change individual items under the existing backend permissions.">
                <div><span className="status-label">{memoryCount === null ? "Memory count unavailable" : `${memoryCount} saved memory item${memoryCount === 1 ? "" : "s"}`}</span>
                  <button className="button quiet" disabled={!onOpenPanel || locked} onClick={() => onOpenPanel?.("memory")}><Brain size={15} />Open memory manager</button>
                </div>
              </SettingRow>
              {memoryError && <p className="inline-error" role="status">{memoryError}</p>}
              <SettingRow
                title="Data storage"
                description="Preferences and task history are in %LOCALAPPDATA%\ADIX\state.sqlite3."
              >
                <span className="locked-value">This PC</span>
              </SettingRow>
              <SettingRow
                title="Recordings & voice embeddings"
                description="Routine voice interaction does not require owner enrollment. Audio is processed only through explicit capture controls."
              >
                <span className="locked-value">No owner profile required</span>
              </SettingRow>
              <SettingRow
                title="Imported files"
                description="Document previews stay in their browser session. Explicit media imports and exports use their own local file paths."
              >
                <span className="locked-value">Session only</span>
              </SettingRow>
              <SettingRow
                title="Memory & CV profile"
                description="Saved assistant memory is managed above. CV preview and matching controls remain in the Career workspace."
              >
                <span className="locked-value">Shared between personas</span>
              </SettingRow>
            </>
          )}
          {category === "Camera & Screen Vision" && (
            <>
              <SettingRow title="Camera permissions" description="Camera capture starts only after you choose Camera in the assistant and grant browser permission. Switching personas does not open or restart a camera stream.">
                <button className="button quiet" disabled={!onOpenPanel || locked} onClick={() => onOpenPanel?.("camera")}><Camera size={15} />Open camera controls</button>
              </SettingRow>
              <SettingRow title="Screen Vision" description="Screen capture and local image analysis remain explicit operations in the assistant workspace, governed by the existing backend permissions.">
                <button className="button quiet" disabled={!onOpenPanel || locked} onClick={() => onOpenPanel?.("screen")}>Open Screen Vision controls</button>
              </SettingRow>
              <p className="small muted">Camera images and screen captures are not requested by this Settings page. The assistant reports a failed or unavailable model instead of inventing visual observations.</p>
            </>
          )}
          {category === "Appearance & Animations" && (
            <>
              <SettingRow
                title="Reduced motion"
                description="Keep the interface calm and stop decorative ring motion."
              >
                <input
                  aria-label="Reduced motion"
                  type="checkbox"
                  role="switch"
                  checked={settings?.reduced_motion ?? false}
                  disabled={locked}
                  onChange={(e) =>
                    void state.save({ reduced_motion: e.target.checked })
                  }
                />
              </SettingRow>
              <SettingRow
                title="Ring glow"
                description="Adjust the live Core glow intensity for the active ADEX or MIMI theme."
              >
                <GlowSlider
                  value={settings?.glow ?? 0.7}
                  disabled={locked}
                  save={(glow) => state.save({ glow })}
                />
              </SettingRow>
              <SettingRow title="Energy Core presentation" description="ADEX uses the original cyan reactor. MIMI uses a purple and pink energy Core with gold orbits. Both react to measured microphone and playback levels; no human avatars are displayed.">
                <span className="locked-value">Follows the active persona</span>
              </SettingRow>
              <SettingRow
                title="Profile and avatar"
                description="Personalize the name, call sign, bio, and avatar shown throughout the local workspace."
              >
                <button className="button quiet" onClick={() => setEditProfileOpen(true)}>
                  Edit Profile
                </button>
              </SettingRow>
            </>
          )}
          {category === "System & Diagnostics" && (
            <>
              <SettingRow
                title={identityLabel}
                description={identity?.message ?? "Windows identity check unavailable."}
              >
                {identityChecking ? (
                  <button
                    className="button quiet"
                    disabled={locked}
                    onClick={() => void state.control("stop")}
                  >
                    Cancel Windows check
                  </button>
                ) : (
                  <button
                    className="button quiet"
                    disabled={locked || !identity?.available}
                    onClick={() => void state.checkOwnerIdentity()}
                  >
                    Verify Windows identity
                  </button>
                )}
              </SettingRow>
              <SettingRow
                title="Phone companion (LAN only)"
                description="Start explicit LAN mode, then pair one phone with a short-lived code. Remote access is limited to status, safe questions, Stop, and Mute; public internet relay is not enabled."
              >
                <div style={{ minWidth: 250, textAlign: "right" }}>
                <button className="button quiet" disabled={locked || remotePairingBusy} onClick={() => void createRemotePairing()}>
                  {remotePairingBusy ? "Creating…" : "Create pairing code"}
                </button>
                {remotePairing && (
                  <div className="small muted" style={{ marginTop: 8 }}>
                    <strong style={{ color: "var(--persona-accent, #6ee7ff)", letterSpacing: 2 }}>{remotePairing.code}</strong>
                    <br />
                    Open <code>{remotePairing.companion_url}</code> on the phone within 5 minutes.
                  </div>
                )}
                {remotePairingError && <p className="inline-error" role="status">{remotePairingError}</p>}
                </div>
              </SettingRow>
              <Suspense fallback={<p className="small muted">Loading worker prerequisites…</p>}>
                <BuildWorkerReadinessPanel connected={state.connected} identityVerified={state.snapshot?.owner_identity?.state === "verified"} />
              </Suspense>
              <div className="settings-card" style={{ marginTop: 20 }}>
                <SectionHeading title="Workstation Toolchain Health" subtitle="Real-time detection of local developer runtimes and external services." />
                {dependenciesLoading ? (
                  <p className="muted" style={{ marginTop: 8 }}>Scanning workstation toolchains...</p>
                ) : dependencies ? (
                  <div className="tools-grid" style={{ marginTop: 12 }}>
                    {Object.entries(dependencies).map(([key, info]: [string, any]) => (
                      <div key={key} style={{ display: "flex", flexDirection: "column", gap: 4, padding: "10px", background: "var(--persona-surface, rgba(15, 23, 42, 0.6))", borderRadius: 6, border: "1px solid var(--persona-accent-soft, rgba(56, 189, 248, 0.15))" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <strong style={{ color: "var(--persona-accent, #38bdf8)", fontSize: 13 }}>{info.name}</strong>
                          <span style={{ fontSize: 11, padding: "2px 6px", borderRadius: 4, background: info.installed ? "rgba(34, 197, 94, 0.2)" : "rgba(239, 68, 68, 0.2)", color: info.installed ? "#4ade80" : "#f87171" }}>
                            {info.installed ? (info.running !== undefined ? (info.running ? "Online" : "Stopped") : "Ready") : "Missing"}
                          </span>
                        </div>
                        {info.version && <span style={{ fontSize: 11, color: "#94a3b8" }}>{info.version}</span>}
                        <small style={{ fontSize: 11, color: "#64748b" }}>{info.required_for}</small>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>

              <SettingRow
                title="Start with Windows"
                description="Register the source launcher for your Windows sign-in. Native tray integration is not active."
              >
                <div className="autostart-control">
                  <input
                    aria-label="Start with Windows"
                    type="checkbox"
                    role="switch"
                    checked={startupPrefs?.is_registered_in_windows ?? (desktopStatus?.autostart?.enabled ?? false)}
                    disabled={locked || autostartUpdating || !startupPrefs || desktopStatus?.autostart?.available === false}
                    onChange={(e) => void saveStartup({ start_on_boot: e.target.checked })}
                  />
                  <span className="status-label">
                    {startupPrefs?.is_registered_in_windows ?? desktopStatus?.autostart?.enabled
                      ? "Enabled"
                      : "Disabled"}
                  </span>
                </div>
              </SettingRow>
              <SettingRow
                title="Open dashboard at startup"
                description="Open the browser dashboard when the Windows sign-in launcher starts ADIX. Otherwise only the local service starts."
              >
                <input
                  aria-label="Open dashboard at startup"
                  type="checkbox"
                  role="switch"
                  checked={startupPrefs ? !startupPrefs.start_minimized : false}
                  disabled={locked || autostartUpdating || !startupPrefs}
                  onChange={(e) => void saveStartup({ start_minimized: !e.target.checked })}
                />
              </SettingRow>
              <SettingRow
                title="Automatic microphone listening"
                description="Continuous listening automatically arms the microphone after responses. Use the physical Stop control to interrupt it."
              >
                <input
                  aria-label="Auto-arm microphone"
                  type="checkbox"
                  role="switch"
                  checked={Boolean(settings?.live_voice)}
                  disabled={locked}
                  onChange={(e) => void state.patchSettings({ live_voice: e.target.checked })}
                />
              </SettingRow>
              <SettingRow
                title="Startup notification"
                description="Automatic startup notifications are not implemented."
              >
                <input
                  aria-label="Show startup notification"
                  type="checkbox"
                  role="switch"
                  checked={false}
                  disabled
                />
              </SettingRow>
              {desktopStatus?.autostart && (
                <div className="autostart-detail">
                  <span className="subtle-text">
                    Registry: <code>{desktopStatus.autostart.registry_key}\ADIX</code>
                  </span>
                </div>
              )}
              <SettingRow
                title="Desktop service"
                description="Local desktop service status and a manual Windows notification check. A running service does not establish native tray support."
              >
                <div className="tray-control">
                  <span className="status-label">
                    {desktopStatus?.service_running ? "Supervisor active" : "Offline"}
                  </span>
                  <button
                    className="button quiet small"
                    onClick={async () => {
                      try {
                        const result = await api.sendDesktopNotification("ADIX Desktop", "Desktop notification test successful.");
                        setDesktopNotice(result.sent ? "Test notification dispatched." : result.error || "Notification dispatch failed.");
                      } catch {
                        setDesktopNotice("Notification dispatch failed.");
                      }
                    }}
                    disabled={locked}
                  >
                    Test Toast
                  </button>
                </div>
              </SettingRow>
              {desktopNotice && (
                <div className="desktop-notice-banner">
                  <CheckCircle2 size={14} />
                  <span>{desktopNotice}</span>
                </div>
              )}
              <SettingRow
                title="Global desktop hotkeys"
                description="System-wide Windows hotkeys registered via Win32 RegisterHotKey."
              >
                <div className="hotkeys-status-indicator">
                  <span className="status-label">
                    {hotkeysStatus?.listening ? "4 shortcuts active" : "Hotkey listener standby"}
                  </span>
                </div>
              </SettingRow>
              {hotkeysStatus?.shortcuts && (
                <div className="hotkeys-table" aria-label="Registered global hotkeys">
                  {hotkeysStatus.shortcuts.map((sc) => (
                    <div key={sc.id} className="hotkey-row">
                      <div className="hotkey-info">
                        <span className="hotkey-combo mono">{sc.combination}</span>
                        <span className="hotkey-label">{sc.label}</span>
                      </div>
                      <button
                        className="button quiet small"
                        onClick={() => void handleHotkeyTrigger(sc.id)}
                        disabled={locked}
                        title={`Simulate pressing ${sc.combination}`}
                      >
                        Test Trigger
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <p className="small muted">
                Your operating system’s reduced-motion setting is also
                respected.
              </p>
            </>
          )}
          <div className="settings-footnote">
            <ShieldCheck size={14} />
            Setup preferences cannot authorize a command.
          </div>
        </section>
      </div>
      {editProfileOpen && (
        <div className="modal-backdrop" onClick={() => setEditProfileOpen(false)}>
          <div className="modal-window profile-modal" role="dialog" aria-labelledby="edit-profile-heading" onClick={(e) => e.stopPropagation()}>
            <header className="modal-header">
              <h2 id="edit-profile-heading">Edit Owner Profile</h2>
              <button type="button" className="icon-button" onClick={() => setEditProfileOpen(false)} aria-label="Close dialog">
                <X size={17} />
              </button>
            </header>
            <form onSubmit={handleSaveProfile} className="profile-form">
              <div className="profile-photo-editor">
                <div className="avatar-preview-wrap">
                  {profileForm.avatar_data ? (
                    <img src={profileForm.avatar_data} alt="Avatar preview" className="avatar-preview-img" />
                  ) : (
                    <div className="avatar-preview-placeholder">
                      <User size={38} />
                    </div>
                  )}
                </div>
                <div className="avatar-controls">
                  <label className="button-small file-upload-label" style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "6px" }}>
                    <Upload size={14} />
                    <span>Choose Photo</span>
                    <input
                      type="file"
                      accept="image/*"
                      style={{ display: "none" }}
                      onChange={(e) => handleAvatarFile(e.target.files?.[0])}
                    />
                  </label>
                  {profileForm.avatar_data && (
                    <button
                      type="button"
                      className="button-small quiet"
                      style={{ marginLeft: "8px" }}
                      onClick={() => setProfileForm((prev) => ({ ...prev, avatar_data: null }))}
                    >
                      <Trash2 size={13} />
                      <span>Remove</span>
                    </button>
                  )}
                  <small className="muted-note" style={{ display: "block", marginTop: "6px", fontSize: "10px", color: "var(--text-muted, #82a7be)" }}>JPG, PNG, WebP up to 5MB. Stored locally.</small>
                </div>
              </div>

              <div className="cv-upload-zone" style={{ padding: "12px", background: "rgba(255, 255, 255, 0.03)", border: "1px dashed var(--persona-accent-soft, #214352)", borderRadius: "8px", margin: "10px 0" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div>
                    <span style={{ fontSize: "12px", fontWeight: 600, color: "#e9f5fa" }}>Import from CV / Resume</span>
                    <p style={{ margin: "2px 0 0", fontSize: "11px", color: "var(--text-muted, #82a7be)" }}>Upload PDF or text resume to auto-populate CEO dossier and skills.</p>
                  </div>
                  <label className="button-small file-upload-label" style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "6px" }}>
                    <FileText size={14} />
                    <span>{parsingCv ? "Analyzing..." : "Upload CV"}</span>
                    <input
                      type="file"
                      accept=".pdf,.txt,.md,.doc,.docx"
                      style={{ display: "none" }}
                      disabled={parsingCv}
                      onChange={(e) => handleCvUpload(e.target.files?.[0])}
                    />
                  </label>
                </div>
                {cvParseError && <p style={{ color: "var(--color-danger, #ff4c4c)", fontSize: "11px", margin: "6px 0 0" }}>{cvParseError}</p>}
                {extractedSkills.length > 0 && (
                  <div style={{ marginTop: "10px", display: "flex", flexWrap: "wrap", gap: "5px" }}>
                    {extractedSkills.map((s) => (
                      <span key={s} style={{ fontSize: "10px", padding: "2px 6px", background: "rgba(33, 67, 82, 0.6)", borderRadius: "4px", color: "#6fe7d2", border: "1px solid rgba(111, 231, 210, 0.2)" }}>
                        {s}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="setting-row" style={{ flexDirection: "column", alignItems: "flex-start", minHeight: "auto", padding: "12px 0", gap: "6px" }}>
                <label htmlFor="owner-full-name" style={{ fontSize: "12px", fontWeight: 600 }}>Full Name</label>
                <input
                  id="owner-full-name"
                  type="text"
                  value={profileForm.full_name}
                  onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
                  placeholder="e.g. Adib Ahasan Chowdhury"
                  style={{ width: "100%", padding: "8px 12px", background: "var(--persona-bg, #04101b)", border: "1px solid var(--persona-accent-soft, #214352)", borderRadius: "6px", color: "#e9f5fa" }}
                  required
                />
              </div>

              <div className="setting-row" style={{ flexDirection: "column", alignItems: "flex-start", minHeight: "auto", padding: "12px 0", gap: "6px" }}>
                <label htmlFor="owner-nickname" style={{ fontSize: "12px", fontWeight: 600 }}>Nickname / Call Sign</label>
                <input
                  id="owner-nickname"
                  type="text"
                  value={profileForm.nickname}
                  onChange={(e) => setProfileForm({ ...profileForm, nickname: e.target.value })}
                  placeholder="e.g. Adib"
                  style={{ width: "100%", padding: "8px 12px", background: "var(--persona-bg, #04101b)", border: "1px solid var(--persona-accent-soft, #214352)", borderRadius: "6px", color: "#e9f5fa" }}
                  required
                />
                <small style={{ fontSize: "10px", color: "var(--text-muted, #82a7be)" }}>Used in dashboard greetings and voice responses ("Welcome back, Adib").</small>
              </div>

              <div className="setting-row" style={{ flexDirection: "column", alignItems: "flex-start", minHeight: "auto", padding: "12px 0", gap: "6px" }}>
                <label htmlFor="owner-bio" style={{ fontSize: "12px", fontWeight: 600 }}>Title / Details</label>
                <input
                  id="owner-bio"
                  type="text"
                  value={profileForm.title_or_bio}
                  onChange={(e) => setProfileForm({ ...profileForm, title_or_bio: e.target.value })}
                  placeholder="e.g. ADIX System Owner · Lead Engineer"
                  style={{ width: "100%", padding: "8px 12px", background: "var(--persona-bg, #04101b)", border: "1px solid var(--persona-accent-soft, #214352)", borderRadius: "6px", color: "#e9f5fa" }}
                />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "10px", marginTop: "18px" }}>
                <button type="button" className="button quiet" onClick={() => setEditProfileOpen(false)}>
                  Cancel
                </button>
                <button type="submit" className="button" disabled={savingProfile}>
                  {savingProfile ? "Saving…" : "Save Profile"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
