import { useState, useRef, useEffect } from "react";
import { Mic, MicOff, RefreshCw, ShieldCheck, Square, Volume2, X } from "lucide-react";
import type { EnrollmentResult, EnrollmentSample } from "../types";
import {
  arrayBufferToBase64,
  encodeWav,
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
    label: "Prompt 3: Introduction (English)",
    phrase: "I am Adib, this is my voice enrollment",
    description: "Read the English sample in your natural voice.",
  },
  {
    id: "en-2",
    language: "en" as const,
    label: "Prompt 4: Task Directive (English)",
    phrase: "Set a reminder for the project meeting",
    description: "Read the sample clearly to complete bilingual enrollment.",
  },
];

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onEnrolled?: (result: EnrollmentResult) => void;
  enrollVoice: (samples: EnrollmentSample[]) => Promise<EnrollmentResult>;
  busy: boolean;
  modelReady: boolean;
  identityVerified: boolean;
  cancelEnrollment?: () => Promise<unknown>;
}

export function OwnerVoiceEnrollmentModal({
  isOpen,
  onClose,
  onEnrolled,
  enrollVoice,
  busy,
  modelReady,
  identityVerified,
  cancelEnrollment,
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
  const [voiceDetected, setVoiceDetected] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const animationFrameRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const generationRef = useRef(0);
  const sampleUrlsRef = useRef(new Map<string, string>());
  const recordingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const captureBytesRef = useRef(0);
  const submittingRef = useRef(false);
  const cancelEnrollmentRef = useRef(cancelEnrollment);
  cancelEnrollmentRef.current = cancelEnrollment;

  function clearRecordingTimer() {
    if (recordingTimerRef.current !== null) clearTimeout(recordingTimerRef.current);
    recordingTimerRef.current = null;
  }

  function discardCapture() {
    generationRef.current++;
    clearRecordingTimer();
    const recorder = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    if (recorder) {
      recorder.ondataavailable = recorder.onstop = null;
      try { if (recorder.state !== "inactive") recorder.stop(); } catch {}
    }
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (animationFrameRef.current) cancelAnimationFrame(animationFrameRef.current);
    animationFrameRef.current = null;
    void audioCtxRef.current?.close().catch(() => {});
    audioCtxRef.current = null;
    audioChunksRef.current = [];
    setRecordingId(null);
    setAudioLevel(0);
    setVoiceDetected(false);
  }

  useEffect(() => {
    const stop = () => {
      discardCapture(); stopPlaying();
      if (submittingRef.current) void cancelEnrollmentRef.current?.().catch(() => {});
    };
    window.addEventListener("adix-stop-speech-preview", stop);
    return () => {
      window.removeEventListener("adix-stop-speech-preview", stop);
      stop();
      sampleUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
      sampleUrlsRef.current.clear();
    };
  }, [isOpen]);
  useEffect(() => {
    if (!modelReady || !identityVerified) discardCapture();
  }, [modelReady, identityVerified]);
  useEffect(() => {
    if (!isOpen) {
      setRecordedSamples({});
      setError(null);
    }
  }, [isOpen]);

  const sampleCount = Object.keys(recordedSamples).length;
  const hasBengali = Object.keys(recordedSamples).some((id) =>
    id.startsWith("bn-"),
  );
  const hasEnglish = Object.keys(recordedSamples).some((id) =>
    id.startsWith("en-"),
  );
  const setupReady = modelReady && identityVerified;
  const canSubmit = setupReady && sampleCount >= 3 && hasBengali && hasEnglish && !submitting && !busy && recordingId === null;

  const stopPlaying = () => {
    if (audioPlayerRef.current) {
      audioPlayerRef.current.onended = audioPlayerRef.current.onerror = null;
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
    if (!setupReady || recordingId !== null || submitting || busy) return;
    const generation = ++generationRef.current;
    setError(null);
    stopPlaying();
    audioChunksRef.current = [];
    captureBytesRef.current = 0;

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      setError("Microphone capture is unavailable. A real recording is required for enrollment.");
      return;
    }

    setRecordingId(promptId);
    try {
      // Prefer unattenuated raw microphone input without WebRTC echoCancellation / AGC gating,
      // falling back to basic audio constraint if specific constraints are unsupported.
      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            echoCancellation: false,
            noiseSuppression: false,
            autoGainControl: false,
          },
        });
      } catch {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      }

      if (generation !== generationRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      streamRef.current = stream;

      try {
        const AudioContextClass =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext })
            .webkitAudioContext;
        const ctx = new AudioContextClass();
        audioCtxRef.current = ctx;

        if (ctx.state === "suspended") {
          await ctx.resume().catch(() => {});
        }

        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        analyser.smoothingTimeConstant = 0.3;
        source.connect(analyser);

        // Keep-alive routing: route through a gain=0 node to destination so Chrome's
        // audio renderer watchdog does NOT put the unrouted audio context to sleep.
        const silenceGain = ctx.createGain();
        silenceGain.gain.setValueAtTime(0, ctx.currentTime);
        analyser.connect(silenceGain);
        silenceGain.connect(ctx.destination);

        ctx.onstatechange = () => {
          if (ctx.state === "suspended" && mediaRecorderRef.current?.state === "recording") {
            void ctx.resume().catch(() => {});
          }
        };

        const freqData = new Uint8Array(analyser.frequencyBinCount);
        const timeData = new Uint8Array(analyser.fftSize);
        let smoothedLevel = 0;
        let lastSpeechTime = 0;

        const updateMeter = () => {
          if (
            generation !== generationRef.current ||
            !mediaRecorderRef.current ||
            mediaRecorderRef.current.state !== "recording"
          ) {
            setAudioLevel(0);
            setVoiceDetected(false);
            return;
          }

          if (ctx.state === "suspended") {
            void ctx.resume().catch(() => {});
          }

          analyser.getByteFrequencyData(freqData);
          analyser.getByteTimeDomainData(timeData);

          // 1. Time-domain RMS & peak amplitude
          let sumSquare = 0;
          let maxDev = 0;
          for (let i = 0; i < timeData.length; i++) {
            const dev = Math.abs(timeData[i] - 128);
            if (dev > maxDev) maxDev = dev;
            const norm = dev / 128;
            sumSquare += norm * norm;
          }
          const rms = Math.sqrt(sumSquare / timeData.length);

          // 2. Speech frequency band (150 Hz to ~4000 Hz)
          let speechSum = 0;
          const speechBins = Math.min(24, freqData.length);
          for (let i = 1; i < speechBins; i++) {
            speechSum += freqData[i];
          }
          const speechAvg = speechSum / Math.max(1, speechBins - 1);

          // Balanced sensitivity scaling:
          const rmsLevel = Math.min(100, Math.round(rms * 500));
          const peakLevel = Math.min(100, Math.round((maxDev / 128) * 140));
          const freqLevel = Math.min(100, Math.round((Math.max(0, speechAvg - 12) / 130) * 100));

          const instantLevel = Math.min(100, Math.max(rmsLevel, peakLevel, freqLevel));

          // Smooth release decay (0.92 per frame ≈ 350ms release time)
          smoothedLevel = instantLevel > smoothedLevel
            ? instantLevel
            : Math.max(instantLevel, smoothedLevel * 0.92);
          setAudioLevel(Math.round(smoothedLevel));

          // Voice detected when voice energy is present or held across word pauses (1.8s)
          const isSpeaking = instantLevel >= 4 || rms >= 0.004 || speechAvg >= 20;
          const now = Date.now();
          if (isSpeaking) {
            lastSpeechTime = now;
          }
          setVoiceDetected(now - lastSpeechTime < 1800);

          animationFrameRef.current = requestAnimationFrame(updateMeter);
        };
        animationFrameRef.current = requestAnimationFrame(updateMeter);
      } catch {
        // Meter optional fallback
      }

      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (e) => {
        if (generation === generationRef.current && e.data && e.data.size > 0) {
          captureBytesRef.current += e.data.size;
          if (captureBytesRef.current > 5_000_000) {
            discardCapture();
            setError("Recording exceeded the size limit. Record a phrase of 1–20 seconds.");
            return;
          }
          audioChunksRef.current.push(e.data);
        }
      };

      mediaRecorder.onerror = () => {
        if (generation !== generationRef.current) return;
        discardCapture();
        setError("Microphone recording failed. Please record the phrase again.");
      };

      mediaRecorder.onstop = async () => {
        if (generation !== generationRef.current) return;
        clearRecordingTimer();
        mediaRecorderRef.current = null;
        if (animationFrameRef.current) {
          cancelAnimationFrame(animationFrameRef.current);
          animationFrameRef.current = null;
        }
        if (audioCtxRef.current) {
          audioCtxRef.current.close().catch(() => {});
          audioCtxRef.current = null;
        }
        setAudioLevel(0);
        setVoiceDetected(false);
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        const blob = new Blob(audioChunksRef.current, {
          type: mediaRecorder.mimeType || "audio/webm",
        });
        let decodingContext: AudioContext | null = null;
        try {
          const arrayBuffer = await blob.arrayBuffer();
          const AudioContextClass =
            window.AudioContext ||
            (window as unknown as { webkitAudioContext: typeof AudioContext })
              .webkitAudioContext;
          try {
            decodingContext = new AudioContextClass({ sampleRate: 16000 });
          } catch {
            decodingContext = new AudioContextClass();
          }
          const audioBuffer = await decodingContext.decodeAudioData(arrayBuffer);
          if (generation !== generationRef.current) return;
          const pcmFloat32 = audioBuffer.getChannelData(0);
          const sampleRate = audioBuffer.sampleRate;
          const durationS = pcmFloat32.length / sampleRate;
          if (!Number.isFinite(sampleRate) || sampleRate < 8000 || sampleRate > 48000 ||
              !Number.isFinite(durationS) || durationS < 1 || durationS > 20) {
            throw new Error("Record a phrase of 1–20 seconds with an 8–48 kHz microphone.");
          }

          let sumSquares = 0;
          for (let i = 0; i < pcmFloat32.length; i++) {
            sumSquares += pcmFloat32[i] * pcmFloat32[i];
          }
          const rms = Math.sqrt(sumSquares / Math.max(1, pcmFloat32.length));

          const wavBuffer = encodeWav(pcmFloat32, sampleRate);
          const b64 = arrayBufferToBase64(wavBuffer);
          const wavBlob = new Blob([wavBuffer], { type: "audio/wav" });
          const audioUrl = URL.createObjectURL(wavBlob);
          const previousUrl = sampleUrlsRef.current.get(promptId);
          if (previousUrl) URL.revokeObjectURL(previousUrl);
          sampleUrlsRef.current.set(promptId, audioUrl);

          setRecordedSamples((prev) => ({
            ...prev,
            [promptId]: {
              audio_base64: b64,
              duration_s: durationS,
              audio_url: audioUrl,
              rms: rms,
            },
          }));
        } catch (error) {
          if (generation === generationRef.current)
            setError(error instanceof Error && error.message.startsWith("Record a phrase")
              ? error.message : "Could not decode the microphone recording. Please record the phrase again.");
        } finally {
          void decodingContext?.close().catch(() => {});
          if (generation === generationRef.current) setRecordingId(null);
        }
      };

      mediaRecorder.start(100);
      // Leave a little scheduling margin under the backend's strict 20 second limit.
      recordingTimerRef.current = setTimeout(() => {
        if (generation === generationRef.current) stopRecording();
      }, 19000);
      setRecordingId(promptId);
    } catch (err: unknown) {
      if (generation !== generationRef.current) return;
      discardCapture();
      const message = err instanceof Error ? err.message : "Microphone not available";
      setError(`Microphone error: ${message}. Check browser permissions.`);
      setRecordingId(null);
    }
  };

  const stopRecording = () => {
    clearRecordingTimer();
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
      discardCapture();
    }
  };

  const handleSubmit = async () => {
    if (!canSubmit) return;
    setError(null);
    setSubmitting(true);
    submittingRef.current = true;
    const generation = generationRef.current;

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
      if (generation !== generationRef.current) return;
      if (onEnrolled) onEnrolled(res);
      onClose();
    } catch (e) {
      if (generation === generationRef.current) setError(
        e instanceof Error ? e.message : "Enrollment failed. Please check audio quality.",
      );
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  const handleClose = async () => {
    discardCapture();
    stopPlaying();
    try {
      await cancelEnrollment?.();
      submittingRef.current = false;
      setSubmitting(false);
      onClose();
    } catch (error) {
      setError(error instanceof Error ? error.message : "Could not confirm enrollment cancellation. Use Stop and retry.");
    }
  };

  if (!isOpen) return null;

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
            <h2 id="enrollment-dialog-title">Bilingual Voice Enrollment</h2>
            <p>
              Record at least 3 phrases in Bengali and English. Your voice embeddings are
              encrypted locally via Windows DPAPI and never leave your PC.
              Each recording lasts 1–20 seconds. Enrollment does not enable commands;
              real owner, non-owner and replay acceptance is still required.
            </p>
          </div>
          <button
            className="icon-button"
            aria-label="Close enrollment"
            onClick={() => void handleClose()}
          >
            <X size={18} />
          </button>
        </header>

        {!setupReady && (
          <div className="settings-callout" role="status">
            {!modelReady ? "Install the pinned speaker model and runtime before recording." : "Verify your Windows identity before recording. The temporary check may have expired."}
          </div>
        )}

        {error && (
          <div className="settings-callout error" role="alert">
            <p>{error}</p>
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
                      <span className={`meter-status ${voiceDetected ? "active" : ""}`}>
                        {voiceDetected ? "Voice detected ✓ (Recording…)" : "Speak into microphone…"}
                      </span>
                    </div>
                    <div className="meter-track">
                      <div
                        className="meter-bar"
                        style={{ width: `${Math.max(4, Math.min(100, audioLevel))}%` }}
                      />
                    </div>
                    <small className="meter-hint">
                      Speak the phrase clearly. When finished speaking, click <strong>Stop recording</strong> below.
                    </small>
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
                      disabled={!setupReady || busy || submitting || (recordingId !== null && recordingId !== prompt.id)}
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
              onClick={() => void handleClose()}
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
