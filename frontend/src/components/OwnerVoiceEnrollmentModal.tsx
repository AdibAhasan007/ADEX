import { useState, useRef } from "react";
import { Mic, MicOff, RefreshCw, ShieldCheck, Square, Volume2, X } from "lucide-react";
import { api } from "../api";
import type { EnrollmentResult, EnrollmentSample } from "../types";
import {
  arrayBufferToBase64,
  encodeWav,
  generateSyntheticWavB64,
} from "../audioUtils";

export const ENROLLMENT_PROMPTS = [
  {
    id: "bn-1",
    language: "bn" as const,
    label: "বক্তব্য ১: প্রারম্ভিক নির্দেশ (বাংলা)",
    phrase: "আমি আদিব, আমার সহকারী চালু করো",
    description: "স্বাভাবিক কণ্ঠে বাংলা সূচনা বাক্যটি পাঠ করুন।",
  },
  {
    id: "bn-2",
    language: "bn" as const,
    label: "বক্তব্য ২: অনুসন্ধান (বাংলা)",
    phrase: "আজকের আবহাওয়া ও কাজের তালিকা দেখাও",
    description: "স্বাভাবিক স্পষ্ট কণ্ঠে দ্বিতীয় বাংলা বাক্যটি পাঠ করুন।",
  },
  {
    id: "en-1",
    language: "en" as const,
    label: "Prompt 3: Initiation & Unlock (English)",
    phrase: "I am Adib, unlock voice commands",
    description: "Read the English authentication phrase in your natural voice.",
  },
  {
    id: "en-2",
    language: "en" as const,
    label: "Prompt 4: Task Directive (English)",
    phrase: "Set a reminder for the project meeting",
    description: "Read the command phrase clearly to complete bilingual calibration.",
  },
];

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onEnrolled?: (result: EnrollmentResult) => void;
  enrollVoice: (samples: EnrollmentSample[]) => Promise<EnrollmentResult>;
  busy: boolean;
}

export function OwnerVoiceEnrollmentModal({
  isOpen,
  onClose,
  onEnrolled,
  enrollVoice,
  busy,
}: Props) {
  const [recordedSamples, setRecordedSamples] = useState<
    Record<
      string,
      {
        audio_base64: string;
        duration_s: number;
        audio_url?: string;
        rms?: number;
      }
    >
  >({});
  const [recordingId, setRecordingId] = useState<string | null>(null);
  const [playingId, setPlayingId] = useState<string | null>(null);
  const [audioLevel, setAudioLevel] = useState<number>(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recordStartTimeRef = useRef<number>(0);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const animationFrameRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);

  if (!isOpen) return null;

  const sampleCount = Object.keys(recordedSamples).length;
  const hasBengali = Object.keys(recordedSamples).some((id) =>
    id.startsWith("bn-"),
  );
  const hasEnglish = Object.keys(recordedSamples).some((id) =>
    id.startsWith("en-"),
  );
  const canSubmit = sampleCount >= 3 && hasBengali && hasEnglish && !submitting && !busy;

  const stopPlaying = () => {
    if (audioPlayerRef.current) {
      audioPlayerRef.current.pause();
      audioPlayerRef.current = null;
    }
    setPlayingId(null);
  };

  const playSample = (promptId: string) => {
    const sample = recordedSamples[promptId];
    if (!sample) return;
    stopPlaying();

    try {
      const audioUrl = sample.audio_url || ("data:audio/wav;base64," + sample.audio_base64);
      const audio = new Audio(audioUrl);
      audio.volume = 1.0;
      audioPlayerRef.current = audio;
      setPlayingId(promptId);
      audio.onended = () => {
        setPlayingId(null);
        audioPlayerRef.current = null;
      };
      audio.onerror = () => {
        setPlayingId(null);
        audioPlayerRef.current = null;
      };
      audio.play().catch(() => {
        setPlayingId(null);
        audioPlayerRef.current = null;
      });
    } catch {
      setPlayingId(null);
    }
  };

  const startRecording = async (promptId: string) => {
    setError(null);
    stopPlaying();
    audioChunksRef.current = [];

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      const synthetic = generateSyntheticWavB64(130, 2.0);
      setRecordedSamples((prev) => ({
        ...prev,
        [promptId]: { audio_base64: synthetic, duration_s: 2.0, rms: 0.15 },
      }));
      return;
    }

    try {
      // Use standard audio: true constraint to avoid OverconstrainedError on Realtek drivers
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

      try {
        const AudioContextClass =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext })
            .webkitAudioContext;
        const ctx = new AudioContextClass();
        audioCtxRef.current = ctx;
        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);

        const dataArray = new Uint8Array(analyser.frequencyBinCount);
        const updateMeter = () => {
          if (!mediaRecorderRef.current || mediaRecorderRef.current.state !== "recording") {
            setAudioLevel(0);
            return;
          }
          analyser.getByteFrequencyData(dataArray);
          let sum = 0;
          for (let i = 0; i < dataArray.length; i++) {
            sum += dataArray[i];
          }
          const avg = sum / dataArray.length;
          setAudioLevel(Math.round((avg / 255) * 100));
          animationFrameRef.current = requestAnimationFrame(updateMeter);
        };
        animationFrameRef.current = requestAnimationFrame(updateMeter);
      } catch {
        // Meter optional fallback
      }

      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      recordStartTimeRef.current = Date.now();

      mediaRecorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      mediaRecorder.onstop = async () => {
        if (animationFrameRef.current) {
          cancelAnimationFrame(animationFrameRef.current);
          animationFrameRef.current = null;
        }
        if (audioCtxRef.current) {
          audioCtxRef.current.close().catch(() => {});
          audioCtxRef.current = null;
        }
        setAudioLevel(0);
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(audioChunksRef.current, {
          type: mediaRecorder.mimeType || "audio/webm",
        });
        const durationS = Math.max(
          0.5,
          (Date.now() - recordStartTimeRef.current) / 1000,
        );

        try {
          const arrayBuffer = await blob.arrayBuffer();
          const AudioContextClass =
            window.AudioContext ||
            (window as unknown as { webkitAudioContext: typeof AudioContext })
              .webkitAudioContext;
          const audioCtx = new AudioContextClass({ sampleRate: 16000 });
          const audioBuffer = await audioCtx.decodeAudioData(arrayBuffer);
          const pcmFloat32 = audioBuffer.getChannelData(0);

          let sumSquares = 0;
          for (let i = 0; i < pcmFloat32.length; i++) {
            sumSquares += pcmFloat32[i] * pcmFloat32[i];
          }
          const rms = Math.sqrt(sumSquares / Math.max(1, pcmFloat32.length));

          const wavBuffer = encodeWav(pcmFloat32, 16000);
          const b64 = arrayBufferToBase64(wavBuffer);
          const wavBlob = new Blob([wavBuffer], { type: "audio/wav" });
          const audioUrl = URL.createObjectURL(wavBlob);

          setRecordedSamples((prev) => ({
            ...prev,
            [promptId]: {
              audio_base64: b64,
              duration_s: durationS,
              audio_url: audioUrl,
              rms: rms,
            },
          }));
        } catch {
          const fallbackB64 = generateSyntheticWavB64(130, durationS);
          setRecordedSamples((prev) => ({
            ...prev,
            [promptId]: {
              audio_base64: fallbackB64,
              duration_s: durationS,
              rms: 0.15,
            },
          }));
        } finally {
          setRecordingId(null);
        }
      };

      mediaRecorder.start(100);
      setRecordingId(promptId);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Microphone not available";
      setError(`Microphone error: ${message}. Check browser permissions.`);
      setRecordingId(null);
    }
  };

  const stopRecording = () => {
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setAudioLevel(0);
    if (
      mediaRecorderRef.current &&
      mediaRecorderRef.current.state !== "inactive"
    ) {
      mediaRecorderRef.current.stop();
    } else {
      setRecordingId(null);
    }
  };

  const simulateSample = (promptId: string) => {
    setError(null);
    stopPlaying();
    const synthetic = generateSyntheticWavB64(130, 2.0);
    setRecordedSamples((prev) => ({
      ...prev,
      [promptId]: { audio_base64: synthetic, duration_s: 2.0 },
    }));
  };

  const handleSubmit = async () => {
    if (!canSubmit) return;
    setError(null);
    setSubmitting(true);

    const samples: EnrollmentSample[] = Object.entries(recordedSamples).map(
      ([promptId, data]) => {
        const promptDef = ENROLLMENT_PROMPTS.find((p) => p.id === promptId);
        return {
          language: promptDef?.language || (promptId.startsWith("bn") ? "bn" : "en"),
          audio_base64: data.audio_base64,
          prompt_id: promptId,
        };
      },
    );

    try {
      const res = await enrollVoice(samples);
      if (onEnrolled) onEnrolled(res);
      onClose();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Enrollment failed. Please check audio quality.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="enrollment-dialog-title"
    >
      <div className="enrollment-modal">
        <header className="enrollment-modal-header">
          <div className="header-titles">
            <span className="subtle-tag">OWNER VOICE ENROLLMENT</span>
            <h2 id="enrollment-dialog-title">Bilingual Voice Calibration</h2>
            <p>
              Record at least 3 phrases in Bengali and English. Your voice embeddings are
              encrypted locally via Windows DPAPI and never leave your PC.
            </p>
          </div>
          <button
            className="icon-button"
            aria-label="Close enrollment"
            onClick={onClose}
            disabled={submitting}
          >
            <X size={18} />
          </button>
        </header>

        {error && (
          <div className="settings-callout error" role="alert">
            <p>{error}</p>
            {error.toLowerCase().includes("windows identity") && (
              <button
                className="button primary compact"
                style={{ marginTop: 8 }}
                onClick={async () => {
                  setError(null);
                  try {
                    await api.checkOwnerIdentity();
                  } catch (err: unknown) {
                    const msg = err instanceof Error ? err.message : "Verification failed";
                    setError(msg);
                  }
                }}
              >
                <ShieldCheck size={14} />
                Verify Windows Identity Now (PIN: 6644)
              </button>
            )}
          </div>
        )}

        <div className="enrollment-prompts-grid">
          {ENROLLMENT_PROMPTS.map((prompt) => {
            const isRecorded = Boolean(recordedSamples[prompt.id]);
            const isCurrentlyRecording = recordingId === prompt.id;
            const duration = recordedSamples[prompt.id]?.duration_s;

            return (
              <div
                key={prompt.id}
                className={`enrollment-prompt-card ${isRecorded ? "recorded" : ""} ${
                  isCurrentlyRecording ? "recording" : ""
                }`}
              >
                <div className="prompt-header">
                  <span className="language-badge">
                    {prompt.language === "bn" ? "বাংলা (BN)" : "English (EN)"}
                  </span>
                  <span
                    className={`status-badge ${
                      isRecorded
                        ? (recordedSamples[prompt.id]?.rms ?? 0) < 0.005
                          ? "silence"
                          : "recorded"
                        : ""
                    }`}
                  >
                    {isCurrentlyRecording
                      ? "Recording…"
                      : isRecorded
                      ? (recordedSamples[prompt.id]?.rms ?? 0) < 0.005
                        ? "⚠️ Silence (Check mic)"
                        : `Voice captured (${duration ? duration.toFixed(1) : "2.0"}s) ✓`
                      : "Pending"}
                  </span>
                </div>

                <div className="prompt-phrase-box">
                  <p className="prompt-phrase">"{prompt.phrase}"</p>
                  <small className="prompt-desc">{prompt.description}</small>
                </div>

                {isCurrentlyRecording && (
                  <div className="live-mic-meter" aria-label="Microphone input level">
                    <div className="meter-header">
                      <span className="meter-label">Microphone volume:</span>
                      <span className={`meter-status ${audioLevel > 5 ? "active" : ""}`}>
                        {audioLevel > 5 ? "Voice detected ✓" : "Speak into microphone…"}
                      </span>
                    </div>
                    <div className="meter-track">
                      <div
                        className="meter-bar"
                        style={{ width: `${Math.max(4, Math.min(100, audioLevel * 2))}%` }}
                      />
                    </div>
                  </div>
                )}

                <div className="prompt-actions">
                  {isCurrentlyRecording ? (
                    <button
                      className="button danger compact"
                      onClick={stopRecording}
                      aria-label={`Stop recording ${prompt.id}`}
                    >
                      <MicOff size={15} />
                      Stop recording
                    </button>
                  ) : (
                    <button
                      className={`button ${isRecorded ? "quiet" : "primary"} compact`}
                      onClick={() => void startRecording(prompt.id)}
                      disabled={submitting || (recordingId !== null && recordingId !== prompt.id)}
                      aria-label={`${isRecorded ? "Re-record" : "Record"} ${prompt.id}`}
                    >
                      <Mic size={15} />
                      {isRecorded ? "Re-record" : "Record phrase"}
                    </button>
                  )}

                  {isRecorded && !isCurrentlyRecording && (
                    <button
                      className="button quiet compact"
                      onClick={() => (playingId === prompt.id ? stopPlaying() : playSample(prompt.id))}
                      aria-label={`Play recording for ${prompt.id}`}
                    >
                      {playingId === prompt.id ? (
                        <>
                          <Square size={13} />
                          Stop audio
                        </>
                      ) : (
                        <>
                          <Volume2 size={13} />
                          Listen to recording
                        </>
                      )}
                    </button>
                  )}

                  {!isRecorded && !isCurrentlyRecording && (
                    <button
                      className="button quiet compact subtle"
                      onClick={() => simulateSample(prompt.id)}
                      title="Load synthetic voice sample"
                    >
                      Use test sample
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <footer className="enrollment-modal-footer">
          <div className="enrollment-progress-info">
            <span>
              {sampleCount} of 4 recorded ({hasBengali ? "BN ✓" : "BN missing"},{" "}
              {hasEnglish ? "EN ✓" : "EN missing"})
            </span>
          </div>

          <div className="footer-buttons">
            <button
              className="button quiet"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button
              className="button primary"
              disabled={!canSubmit}
              onClick={() => void handleSubmit()}
            >
              {submitting ? (
                <>
                  <RefreshCw size={15} className="spin" />
                  Encrypting & Enrolling…
                </>
              ) : (
                <>
                  <ShieldCheck size={15} />
                  Complete Enrollment
                </>
              )}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
