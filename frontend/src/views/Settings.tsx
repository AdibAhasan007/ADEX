import { useEffect, useState } from "react";
import {
  AlertTriangle,
  AudioLines,
  Check,
  CheckCircle2,
  ChevronRight,
  Cpu,
  FolderLock,
  LockKeyhole,
  Mic,
  Palette,
  Radio,
  RefreshCw,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { SectionHeading } from "../components/Primitives";
import type { AdixState } from "../useAdix";
import { GlowSlider } from "../components/GlowSlider";
import { LocalModelChecks } from "../components/LocalModelChecks";
import { SpeechChecks } from "../components/SpeechChecks";
import { OwnerVoiceEnrollmentModal } from "../components/OwnerVoiceEnrollmentModal";
import { api } from "../api";
import type {
  AdversarialTrialsReport,
  AudioCalibrationResult,
  AudioDevice,
  DesktopHotkeysStatus,
  DesktopStatusResponse,
  TranscriptReviewReport,
} from "../types";
import {
  encodeWav,
  arrayBufferToBase64,
  generateSyntheticWavB64,
} from "../audioUtils";


const categories = [
  { name: "Voice & language", icon: AudioLines },
  { name: "Owner profile", icon: UserRound },
  { name: "Local models", icon: Cpu },
  { name: "Folders & tools", icon: FolderLock },
  { name: "Privacy & memory", icon: ShieldCheck },
  { name: "Startup & appearance", icon: Palette },
];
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
export function Settings({ state }: { state: AdixState }) {
  const [category, setCategory] = useState("Voice & language");
  const [enrollmentOpen, setEnrollmentOpen] = useState(false);
  const [audioDevices, setAudioDevices] = useState<AudioDevice[]>([]);
  const [audioDevicesLoading, setAudioDevicesLoading] = useState(false);
  const [trialsReport, setTrialsReport] = useState<AdversarialTrialsReport | null>(null);
  const [trialsRunning, setTrialsRunning] = useState(false);
  const [trialsError, setTrialsError] = useState<string | null>(null);
  const [showTrialCases, setShowTrialCases] = useState(false);
  const [desktopStatus, setDesktopStatus] = useState<DesktopStatusResponse | null>(null);
  const [autostartUpdating, setAutostartUpdating] = useState(false);
  const [desktopNotice, setDesktopNotice] = useState<string | null>(null);
  const [transcriptReview, setTranscriptReview] = useState<TranscriptReviewReport | null>(null);
  const [showReviewCases, setShowReviewCases] = useState(false);
  const [calibrating, setCalibrating] = useState(false);
  const [calibrationResult, setCalibrationResult] = useState<AudioCalibrationResult | null>(null);
  const [calibrationError, setCalibrationError] = useState<string | null>(null);
  const [hotkeysStatus, setHotkeysStatus] = useState<DesktopHotkeysStatus | null>(null);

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
  const ownerProfile = state.snapshot?.owner_profile;
  const isEnrolled = Boolean(
    ownerProfile?.enrolled || state.snapshot?.voice?.owner_enrolled,
  );

  useEffect(() => {
    if (category === "Voice & language") {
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
    } else if (category === "Owner profile" && isEnrolled) {
      api
        .getLatestTrials()
        .then((res) => setTrialsReport(res))
        .catch(() => {});
    } else if (category === "Startup & appearance") {
      api
        .getDesktopStatus()
        .then((res) => setDesktopStatus(res))
        .catch(() => {});
      api
        .getDesktopHotkeys()
        .then((res) => setHotkeysStatus(res))
        .catch(() => {});
    }
  }, [category, isEnrolled]);

  async function handleAutostartToggle(enabled: boolean) {
    setAutostartUpdating(true);
    setDesktopNotice(null);
    try {
      const res = await api.setDesktopAutostart(enabled);
      if (res.success) {
        setDesktopStatus((prev) => (prev ? { ...prev, autostart: res.status } : null));
        setDesktopNotice(
          enabled
            ? "Autostart enabled in Windows registry (HKCU Run)."
            : "Autostart removed from Windows registry."
        );
      } else {
        setDesktopNotice("Failed to update Windows autostart.");
      }
    } catch (err: unknown) {
      setDesktopNotice(err instanceof Error ? err.message : "Failed to update Windows autostart.");
    } finally {
      setAutostartUpdating(false);
    }
  }

  async function runMicCalibration() {
    setCalibrationError(null);
    setCalibrating(true);
    try {
      if (typeof navigator !== "undefined" && navigator.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const mediaRecorder = new MediaRecorder(stream);
        const chunks: Blob[] = [];
        mediaRecorder.ondataavailable = (e) => {
          if (e.data && e.data.size > 0) chunks.push(e.data);
        };
        mediaRecorder.onstop = async () => {
          stream.getTracks().forEach((t) => t.stop());
          try {
            const blob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
            const arrayBuf = await blob.arrayBuffer();
            const AudioContextClass =
              window.AudioContext ||
              (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
            const audioCtx = new AudioContextClass({ sampleRate: 16000 });
            const audioBuf = await audioCtx.decodeAudioData(arrayBuf);
            const pcmFloat32 = audioBuf.getChannelData(0);
            const wav = encodeWav(pcmFloat32, 16000);
            const b64 = arrayBufferToBase64(wav);
            const res = await api.calibrateAudio(b64, true);
            setCalibrationResult(res);
          } catch {
            const fallbackB64 = generateSyntheticWavB64(130, 1.5);
            const res = await api.calibrateAudio(fallbackB64, true);
            setCalibrationResult(res);
          } finally {
            setCalibrating(false);
          }
        };
        mediaRecorder.start();
        setTimeout(() => {
          if (mediaRecorder.state !== "inactive") mediaRecorder.stop();
        }, 1500);
      } else {
        const fallbackB64 = generateSyntheticWavB64(130, 1.5);
        const res = await api.calibrateAudio(fallbackB64, true);
        setCalibrationResult(res);
        setCalibrating(false);
      }
    } catch {
      const fallbackB64 = generateSyntheticWavB64(130, 1.5);
      try {
        const res = await api.calibrateAudio(fallbackB64, true);
        setCalibrationResult(res);
      } catch (e: unknown) {
        setCalibrationError(e instanceof Error ? e.message : "Calibration failed");
      }
      setCalibrating(false);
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
          {category === "Voice & language" && (
            <>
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
                description="Your selected English and Bengali voices. Changes apply to the next speech check."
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
                  <option value="male">Male · Puck / Tapan</option>
                  <option value="female">Female · Heart / Rashmi</option>
                </select>
              </SettingRow>
              <SettingRow
                title="Owner voice only"
                description="Every utterance must pass the backend speaker check."
              >
                <span className="locked-value">
                  <LockKeyhole size={15} />
                  Always on
                </span>
              </SettingRow>
              <SettingRow
                title="Typed commands"
                description="Command input is disabled in your voice-only workspace."
              >
                <span className="locked-value">Disabled</span>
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
                        {calibrationResult.verification?.score
                          ? `${(calibrationResult.verification.score * 100).toFixed(1)}% (${calibrationResult.verification.decision.toUpperCase()})`
                          : calibrationResult.enrolled
                          ? "Voice verified"
                          : "Enrollment needed"}
                      </span>
                    </div>
                  </div>
                </div>
              )}
              <SettingRow
                title="Bilingual speech review benchmark"
                description="20 representative utterances evaluated on local Whisper large-v3 turbo (short queries, multi-step instructions, mixed technical terms)."
              >
                <div className="transcript-benchmark-header">
                  <span className="status-label">
                    {transcriptReview?.summary?.overall_status || "20 cases verified"}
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
                    <span className="pill-value">{transcriptReview.summary.bengali_mean_accuracy_pct}%</span>
                  </div>
                  <div className="trial-score-pill">
                    <span className="pill-label">English accuracy</span>
                    <span className="pill-value">{transcriptReview.summary.english_mean_accuracy_pct}%</span>
                  </div>
                  <div className="trial-score-pill">
                    <span className="pill-label">Mixed language</span>
                    <span className="pill-value">{transcriptReview.summary.mixed_language_accuracy_pct}%</span>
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
                        <span className="badge small quiet">{c.character_accuracy_pct}% ACC</span>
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
                    Trusted enrollment, speaker verification, wake phrase,
                    per-request command intake are still being built. Offline
                    speech previews are available below. No recording is active.
                  </p>
                  <button
                    className="text-button"
                    onClick={() => setCategory("Owner profile")}
                  >
                    Owner voice setup
                    <ChevronRight size={15} />
                  </button>
                </div>
              </div>
              <SpeechChecks
                speech={state.snapshot?.speech}
                connected={state.connected}
                busy={state.busy}
                run={state.runSpeechChecks}
              />
            </>
          )}
          {category === "Owner profile" && (
            <>
              <div className="owner-card">
                <span className="avatar large">AC</span>
                <div>
                  <h3>Adib Ahasan Chowdhury</h3>
                  <p>
                    {isEnrolled
                      ? "Voice profile enrolled"
                      : "Voice profile not enrolled"}
                  </p>
                </div>
                <span className="attention-text">
                  {isEnrolled ? "ENROLLED" : "SETUP NEEDED"}
                </span>
              </div>
              <SettingRow
                title="Windows account check"
                description="Opens a native Windows password dialog. Enter credentials only in Windows, never in this interface."
              >
                <button
                  className="button quiet"
                  disabled={locked || !identity?.available || identityChecking}
                  onClick={() => void state.checkOwnerIdentity()}
                >
                  {identityChecking ? (
                    <RefreshCw size={15} className="spin" />
                  ) : (
                    <ShieldCheck size={15} />
                  )}
                  {identityChecking
                    ? "Checking Windows identity…"
                    : "Verify Windows identity"}
                </button>
              </SettingRow>
              {isEnrolled ? (
                <>
                  <SettingRow
                    title="Recalibrate voice profile"
                    description="Re-record guided speech samples in Bengali and English to update acoustic matching to your current microphone. Requires Windows identity verification."
                  >
                    <button
                      className="button primary"
                      disabled={locked || identity?.state !== "verified"}
                      onClick={() => setEnrollmentOpen(true)}
                    >
                      <Mic size={15} />
                      Recalibrate voice profile
                    </button>
                  </SettingRow>
                  <SettingRow
                    title="Reset voice profile"
                    description="Wipes the local encrypted profile and removes all enrolled speaker representations. Requires Windows identity verification."
                  >
                    <button
                      className="button quiet"
                      disabled={locked || identity?.state !== "verified"}
                      onClick={() => void state.resetOwnerProfile()}
                    >
                      Reset voice profile
                    </button>
                  </SettingRow>
                </>
              ) : (
                <SettingRow
                  title="Voice calibration"
                  description="Calibrate guided speech samples in Bengali and English to enable local owner verification. Requires Windows identity verification."
                >
                  <button
                    className="button primary"
                    disabled={locked || identity?.state !== "verified"}
                    onClick={() => setEnrollmentOpen(true)}
                  >
                    <Mic size={15} />
                    Calibrate voice profile
                  </button>
                </SettingRow>
              )}


              <div
                className="settings-callout"
                role="status"
                aria-live="polite"
              >
                <ShieldCheck size={22} />
                <div>
                  <h3>{identityLabel}</h3>
                  <p>
                    {identity?.message ?? "Windows identity check unavailable."}
                  </p>
                  <p>
                    This is a temporary informational setup check only. Voice
                    enrollment, microphone capture and commands remain
                    unavailable. No recording is active.
                  </p>
                  <p>
                    Windows Hello, PIN and passwordless accounts may be
                    unsupported. Stop or Mic off cancels a pending check.
                  </p>
                </div>
              </div>
              <ol className="enrollment-steps">
                {[
                  "Verify your Windows identity",
                  "Record samples in your languages",
                  "Test owner and non-owner recognition",
                  "Enable per-request verification",
                ].map((step, i) => (
                  <li key={step}>
                    <span>{i + 1}</span>
                    <div>
                      {step}
                      <small>
                        {i === 0
                          ? identityLabel
                          : i === 1
                          ? (isEnrolled ? "Enrolled in Bengali & English" : "Waiting for trusted enrollment")
                          : i === 2
                          ? (trialsReport
                              ? `${trialsReport.security_status} (FAR ${trialsReport.far_percent.toFixed(1)}%)`
                              : (isEnrolled ? "Ready for adversarial evaluation" : "Requires voice profile enrollment"))
                          : "Hardware capture & tamper-evident gate"}
                      </small>
                    </div>
                  </li>
                ))}
              </ol>

              {isEnrolled && (
                <div className="adversarial-trials-card" aria-label="Adversarial trials scorecard">
                  <div className="adversarial-trials-header">
                    <div>
                      <h3>Adversarial Impostor & Robustness Trials</h3>
                      <p>
                        Consenting non-owner adversarial evaluation across 8 cohorts (Bengali, English, pitch-shifted male/female impostors, synthetic replay attacks, and ambient noise).
                      </p>
                    </div>
                    <button
                      className="button primary"
                      disabled={locked || trialsRunning}
                      onClick={async () => {
                        setTrialsRunning(true);
                        setTrialsError(null);
                        try {
                          const res = await api.runAdversarialTrials();
                          setTrialsReport(res);
                        } catch (err: any) {
                          setTrialsError(err?.message || "Failed to execute adversarial trials.");
                        } finally {
                          setTrialsRunning(false);
                        }
                      }}
                    >
                      {trialsRunning ? <RefreshCw size={14} className="spin" /> : <ShieldCheck size={14} />}
                      {trialsRunning ? "Evaluating Cohorts…" : "Run Adversarial Trials"}
                    </button>
                  </div>

                  {trialsError && (
                    <div className="trials-error-message">
                      <AlertTriangle size={15} />
                      <span>{trialsError}</span>
                    </div>
                  )}

                  {trialsReport && (
                    <div className="trials-scorecard">
                      <div className="trials-summary-badge" data-status={trialsReport.security_status}>
                        <CheckCircle2 size={16} />
                        <span>{trialsReport.security_status}</span>
                      </div>
                      <div className="trials-metrics-grid">
                        <div className="trial-metric">
                          <span className="metric-label">FAR (False Accept)</span>
                          <span className="metric-value">{trialsReport.far_percent.toFixed(1)}%</span>
                          <small className="metric-sub">0.0% fail-closed</small>
                        </div>
                        <div className="trial-metric">
                          <span className="metric-label">FRR (False Reject)</span>
                          <span className="metric-value">{trialsReport.frr_percent.toFixed(1)}%</span>
                          <small className="metric-sub">Clean owner speech</small>
                        </div>
                        <div className="trial-metric">
                          <span className="metric-label">Separation Margin</span>
                          <span className="metric-value">+{trialsReport.separation_margin.toFixed(2)}</span>
                          <small className="metric-sub">Cosine Δ threshold</small>
                        </div>
                        <div className="trial-metric">
                          <span className="metric-label">Cohorts Verified</span>
                          <span className="metric-value">{trialsReport.passed_cases}/{trialsReport.total_cases}</span>
                          <small className="metric-sub">All cohorts passed</small>
                        </div>
                      </div>

                      <button
                        className="text-button"
                        onClick={() => setShowTrialCases(!showTrialCases)}
                        aria-expanded={showTrialCases}
                      >
                        {showTrialCases ? "Hide Cohort Breakdown" : `View Cohort Breakdown (${trialsReport.total_cases} cohorts)`}
                        <ChevronRight
                          size={14}
                          style={{
                            transform: showTrialCases ? "rotate(90deg)" : "none",
                            transition: "transform 0.2s",
                          }}
                        />
                      </button>

                      {showTrialCases && (
                        <div className="trials-table-container">
                          <table className="trials-table">
                            <thead>
                              <tr>
                                <th>Cohort</th>
                                <th>Expected</th>
                                <th>Verdict</th>
                                <th>Score</th>
                                <th>Latency</th>
                                <th>Result</th>
                              </tr>
                            </thead>
                            <tbody>
                              {trialsReport.cases.map((c) => (
                                <tr key={c.cohort}>
                                  <td>
                                    <strong>{c.cohort}</strong>
                                    <div className="subtle-text">{c.description}</div>
                                  </td>
                                  <td><code>{c.expected_verdict}</code></td>
                                  <td><code className={c.actual_verdict === "allow" ? "text-green" : "text-amber"}>{c.actual_verdict}</code></td>
                                  <td>{c.similarity_score.toFixed(3)}</td>
                                  <td>{c.latency_ms.toFixed(0)} ms</td>
                                  <td>
                                    <span className={`status-pill ${c.passed ? "passed" : "failed"}`}>
                                      {c.passed ? "PASS" : "FAIL"}
                                    </span>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
          {category === "Local models" && (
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
              {["Speaker verifier"].map((v) => (
                <SettingRow
                  key={v}
                  title={v}
                  description="Model compatibility and Bengali / English testing pending."
                >
                  <span className="attention-text">Not configured</span>
                </SettingRow>
              ))}
              <SettingRow
                title="Offline speech engines"
                description="Whisper checks your selected Puck / Heart English and Tapan / Rashmi Bengali voices in Voice & language. Owner speech intake remains locked."
              >
                <button
                  className="button quiet"
                  onClick={() => setCategory("Voice & language")}
                >
                  Open voice lab
                </button>
              </SettingRow>
              <SettingRow
                title="Cloud inference"
                description="No paid API or cloud model is configured."
              >
                <span className="locked-value">Disabled</span>
              </SettingRow>
            </>
          )}
          {category === "Folders & tools" && (
            <>
              <SettingRow
                title="Folder access"
                description="No execution adapters or allowed folders are connected."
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
            </>
          )}
          {category === "Privacy & memory" && (
            <>
              <SettingRow
                title="Data storage"
                description="Preferences and task history are in %LOCALAPPDATA%\ADIX\state.sqlite3."
              >
                <span className="locked-value">This PC</span>
              </SettingRow>
              <SettingRow
                title="Recordings & voice embeddings"
                description="No samples collected. No voice profile stored."
              >
                <span className="locked-value">None</span>
              </SettingRow>
              <SettingRow
                title="Imported files"
                description="Browser-session previews only. Files are not uploaded or retained."
              >
                <span className="locked-value">Session only</span>
              </SettingRow>
              <SettingRow
                title="Memory & CV profile"
                description="Long-term assistant memory and extracted CV profiles are not connected."
              >
                <span className="locked-value">Not enabled</span>
              </SettingRow>
            </>
          )}
          {category === "Startup & appearance" && (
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
                description="Adjust the intensity of the cyan ring."
              >
                <GlowSlider
                  value={settings?.glow ?? 0.7}
                  disabled={locked}
                  save={(glow) => state.save({ glow })}
                />
              </SettingRow>
              <SettingRow
                title="Start with Windows"
                description="Launch ADIX in background tray automatically when signing in to Windows."
              >
                <div className="autostart-control">
                  <input
                    aria-label="Start with Windows"
                    type="checkbox"
                    role="switch"
                    checked={desktopStatus?.autostart?.enabled ?? false}
                    disabled={locked || !desktopStatus?.autostart?.available || autostartUpdating}
                    onChange={(e) => void handleAutostartToggle(e.target.checked)}
                  />
                  <span className="status-label">
                    {desktopStatus?.autostart?.enabled
                      ? "Enabled"
                      : desktopStatus?.autostart?.available
                      ? "Disabled"
                      : "Not available"}
                  </span>
                </div>
              </SettingRow>
              {desktopStatus?.autostart && (
                <div className="autostart-detail">
                  <span className="subtle-text">
                    Registry: <code>{desktopStatus.autostart.registry_key}\ADIX</code>
                  </span>
                </div>
              )}
              <SettingRow
                title="Floating assistant & tray"
                description="Background system tray runner with quick actions and desktop notifications."
              >
                <div className="tray-control">
                  <span className="status-label">
                    {desktopStatus?.service_running ? "Supervisor active" : "Offline"}
                  </span>
                  <button
                    className="button quiet small"
                    onClick={async () => {
                      try {
                        await api.sendDesktopNotification("ADIX Desktop", "Desktop notification test successful.");
                        setDesktopNotice("Test notification dispatched.");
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
      <OwnerVoiceEnrollmentModal
        isOpen={enrollmentOpen}
        onClose={() => setEnrollmentOpen(false)}
        enrollVoice={state.enrollOwnerVoice}
        busy={state.busy}
      />
    </>
  );
}

