import {
  BookOpen,
  Brain,
  Camera,
  CircleCheck,
  LockKeyhole,
  Plus,
  Sparkles,
  Trash2,
  Volume2,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import {
  arrayBufferToBase64,
  encodeWav,
} from "../audioUtils";
import type { AdixState } from "../useAdix";
import { CommandCenterStage } from "../components/CommandCenterStage";
import "../commandCenter.css";
import type { ConversationMessage, SystemMetrics, View } from "../types";
import { disposePlaybackMeter, startPlaybackMeter } from "../audio/playbackMeter";
import {
  createSpeechGate,
  SPEECH_MIN_VOICED_MS,
  updateSpeechGate,
  type SpeechGate,
} from "../audio/voiceActivity";

const LIVE_REARM_DELAY_MS = 1400;

function progressiveConversationText(text: string, progress: number): string {
  if (progress >= 0.999) return text;
  const chunks = text.match(/\S+\s*/g) ?? [text];
  const visibleCount = Math.max(1, Math.ceil(chunks.length * Math.max(0, progress)));
  return `${chunks.slice(0, visibleCount).join("").trimEnd()} …`;
}

export function Dashboard({
  state,
  navigate,
  initialPanel,
  onPanelHandled,
}: {
  state: AdixState;
  navigate: (v: View) => void;
  initialPanel?: "memory" | "skills" | "camera" | "screen" | "system" | "mission" | "history";
  onPanelHandled?: () => void;
}) {
  const [activeMicLang, setActiveMicLang] = useState<"bn" | "en">(
    state.snapshot?.settings.language === "en" ? "en" : "bn"
  );
  const [spectrumData, setSpectrumData] = useState<number[]>([]);
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const commandsReady = state.snapshot?.voice?.command_authorization_ready === true;

  // Stonic-style HUD & Multi-tab states
  const [detailPanel, setDetailPanel] = useState<"mission" | "conversation" | "system" | null>(null);
  const detailPanelRef = useRef<HTMLElement | null>(null);
  const cameraPanelRef = useRef<HTMLElement | null>(null);
  const memoryPanelRef = useRef<HTMLDivElement | null>(null);
  const skillsPanelRef = useRef<HTMLDivElement | null>(null);
  const [activeConvTab, setActiveConvTab] = useState<"VOICE" | "AGENT" | "NOTES">("VOICE");
  const [showMemoryModal, setShowMemoryModal] = useState<boolean>(false);
  const [showSkillsModal, setShowSkillsModal] = useState<boolean>(false);
  const [coreMemories, setCoreMemories] = useState<{ id: string; category: string; key: string; fact: string; source: string; updated_at: string }[]>([]);
  const [customSkills, setCustomSkills] = useState<{ id: string; name: string; description: string; instructions: string; created_at: string }[]>([]);
  const [isCreatingSkill, setIsCreatingSkill] = useState<boolean>(false);
  const [newSkillName, setNewSkillName] = useState<string>("");
  const [newSkillDesc, setNewSkillDesc] = useState<string>("");
  const [newSkillInst, setNewSkillInst] = useState<string>("");

  const [showCameraModal, setShowCameraModal] = useState<boolean>(false);
  const [cameraIntroOpen, setCameraIntroOpen] = useState(false);
  const [isScreenAnalyzing, setIsScreenAnalyzing] = useState<boolean>(false);
  const [isCameraAnalyzing, setIsCameraAnalyzing] = useState<boolean>(false);
  const cameraVideoRef = useRef<HTMLVideoElement | null>(null);
  const cameraStreamRef = useRef<MediaStream | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const isListeningRef = useRef<boolean>(false);
  const captureGenerationRef = useRef(0);
  const pendingRecorderStopRef = useRef<(() => void) | null>(null);
  const recordingStartTimeRef = useRef<number>(0);
  const pointerDownTimeRef = useRef<number>(0);
  const isClickModeRef = useRef<boolean>(false);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const playbackMeterCleanupRef = useRef<(() => void) | null>(null);
  const [conversationInput, setConversationInput] = useState("");
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(null);
  const [speakingProgress, setSpeakingProgress] = useState(0);

  const releasePlaybackMeter = (audio: HTMLAudioElement | null) => {
    if (audio && audioPlayerRef.current !== audio) {
      disposePlaybackMeter(audio);
      return;
    }
    playbackMeterCleanupRef.current?.();
    playbackMeterCleanupRef.current = null;
    if (audio) disposePlaybackMeter(audio);
  };
  const [activeWindow, setActiveWindow] = useState<{ title: string; hwnd: number; process_name?: string } | null>(null);
  const [isLiveMode, setIsLiveMode] = useState<boolean>(false);
  const isLiveModeRef = useRef<boolean>(false);
  const liveSilenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hasSpokenInTurnRef = useRef<boolean>(false);
  const speechGateRef = useRef<SpeechGate | null>(null);

  useEffect(() => {
    if (state.snapshot?.settings.language === "bn") {
      setActiveMicLang("bn");
    } else if (state.snapshot?.settings.language === "en") {
      setActiveMicLang("en");
    }
  }, [state.snapshot?.settings.language]);

  useEffect(() => {
    if (showMemoryModal) {
      void api.getCoreMemory().then((res) => {
        if (res?.items) setCoreMemories(res.items);
      }).catch(() => {});
    }
  }, [showMemoryModal]);

  useEffect(() => {
    if (showSkillsModal) {
      void api.getCustomSkills().then((res) => {
        if (res?.skills) setCustomSkills(res.skills);
      }).catch(() => {});
    }
  }, [showSkillsModal]);

  useEffect(() => {
    let active = true;
    const fetchMetrics = () => {
      api
        .getSystemMetrics()
        .then((m) => {
          if (active && m && m.cpu && m.ram) setMetrics(m);
        })
        .catch(() => {});
    };
    fetchMetrics();
    const interval = setInterval(fetchMetrics, 4500);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    let active = true;
    const fetchWindow = () => {
      api
        .getActiveWindow()
        .then((res) => {
          if (active && res.supported) {
            setActiveWindow({
              title: res.title,
              hwnd: res.hwnd,
              process_name: res.process_name,
            });
          }
        })
        .catch(() => {});
    };
    fetchWindow();
    const interval = setInterval(fetchWindow, 4000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    if (showMemoryModal) {
      api.getCoreMemory().then((res) => {
        if (res?.items) setCoreMemories(res.items);
      }).catch(() => {});
    }
  }, [showMemoryModal]);

  useEffect(() => {
    if (showSkillsModal) {
      api.getCustomSkills().then((res) => {
        if (res?.skills) setCustomSkills(res.skills);
      }).catch(() => {});
    }
  }, [showSkillsModal]);

  const discardInput = () => {
    captureGenerationRef.current++;
    isListeningRef.current = false;
    isClickModeRef.current = false;
    isLiveModeRef.current = false;
    setIsLiveMode(false);
    if (liveSilenceTimerRef.current) clearTimeout(liveSilenceTimerRef.current);
    liveSilenceTimerRef.current = null;
    stopLevelMeter();
    const recorder = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    if (recorder) {
      recorder.ondataavailable = recorder.onstop = null;
      try { if (recorder.state !== "inactive") recorder.stop(); } catch {}
    }
    pendingRecorderStopRef.current?.();
    pendingRecorderStopRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    audioChunksRef.current = [];
    hasSpokenInTurnRef.current = false;
    speechGateRef.current = null;
    state.setRingState("mic_off");
  };

  const handleTerminate = async () => {
    discardInput();
    if (audioPlayerRef.current) {
      releasePlaybackMeter(audioPlayerRef.current);
      try {
        audioPlayerRef.current.pause();
        audioPlayerRef.current.currentTime = 0;
      } catch {}
    }
    setSpeakingMessageId(null);
    setSpeakingProgress(0);
    await state.control("stop_all");
  };

  useEffect(() => {
    const stopOutput = () => {
      discardInput();
      const audio = audioPlayerRef.current;
      if (!audio) return;
      audio.onended = audio.onerror = null;
      audio.pause();
      releasePlaybackMeter(audio);
      audioPlayerRef.current = null;
      setSpeakingMessageId(null);
      setSpeakingProgress(0);
      state.setRingLevel(0);
    };
    window.addEventListener("adix-stop-speech-preview", stopOutput);
    return () => window.removeEventListener("adix-stop-speech-preview", stopOutput);
  }, []);

  const handleToggleCamera = async () => {
    if (showCameraModal) {
      if (cameraStreamRef.current) {
        cameraStreamRef.current.getTracks().forEach((t) => t.stop());
        cameraStreamRef.current = null;
      }
      setShowCameraModal(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      });
      cameraStreamRef.current = stream;
      setShowCameraModal(true);
      setTimeout(() => {
        if (cameraVideoRef.current) {
          cameraVideoRef.current.srcObject = stream;
          void cameraVideoRef.current.play().catch(() => {});
        }
      }, 100);
    } catch (err: any) {
      state.setNotice("Camera access failed: " + (err?.message || "Unavailable"));
    }
  };

  const handleSnapAndAnalyzeCamera = async () => {
    if (!cameraVideoRef.current || isCameraAnalyzing) return;
    setIsCameraAnalyzing(true);
    try {
      const video = cameraVideoRef.current;
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
        const res = await api.analyzeVision({
          source: "camera",
          image_base64: dataUrl,
          language: state.snapshot?.settings.language || "auto",
        });
        if (res.assistant_message) {
          if (res.assistant_message.audio_url) {
            void playAssistantAudio(res.assistant_message);
          }
        }
      }
    } catch (err: any) {
      state.setNotice("Camera vision analysis failed: " + (err?.message || "Error"));
    } finally {
      setIsCameraAnalyzing(false);
    }
  };

  const handleAnalyzeScreen = async () => {
    if (isScreenAnalyzing) return;
    setIsScreenAnalyzing(true);
    try {
      const res = await api.analyzeVision({
        source: "screen",
        language: state.snapshot?.settings.language || "auto",
      });
      if (res.assistant_message) {
        if (res.assistant_message.audio_url) {
          void playAssistantAudio(res.assistant_message);
        }
      }
    } catch (err: any) {
      state.setNotice("Screen vision analysis failed: " + (err?.message || "Error"));
    } finally {
      setIsScreenAnalyzing(false);
    }
  };

  useEffect(() => {
    return () => {
      captureGenerationRef.current++;
      pendingRecorderStopRef.current?.();
      pendingRecorderStopRef.current = null;
      stopLevelMeter();

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        try {
          mediaRecorderRef.current.ondataavailable = mediaRecorderRef.current.onstop = null;
          mediaRecorderRef.current.stop();
        } catch {
          // ignore
        }
      }
      if (audioPlayerRef.current) {
        audioPlayerRef.current.onended = audioPlayerRef.current.onerror = null;
        releasePlaybackMeter(audioPlayerRef.current);
        try {
          audioPlayerRef.current.pause();
        } catch {
          // ignore in jsdom
        }
        audioPlayerRef.current = null;
      }
      if (liveSilenceTimerRef.current) {
        clearTimeout(liveSilenceTimerRef.current);
        liveSilenceTimerRef.current = null;
      }
      isLiveModeRef.current = false;
    };
  }, []);

  const startLevelMeter = (stream: MediaStream) => {
    try {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext })
          .webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      audioContextRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyserRef.current = analyser;

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const freqArray = new Uint8Array(analyser.frequencyBinCount);
      const tick = () => {
        if (!isListeningRef.current) return;
        analyser.getByteTimeDomainData(dataArray);
        analyser.getByteFrequencyData(freqArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) {
          const val = (dataArray[i] - 128) / 128;
          sum += val * val;
        }
        const rms = Math.sqrt(sum / dataArray.length);
        state.setRingLevel(Math.min(1, rms * 4));

        const bins: number[] = [];
        const step = Math.max(1, Math.floor(freqArray.length / 24));
        for (let b = 0; b < 24; b++) {
          bins.push((freqArray[b * step] || 0) / 255);
        }
        setSpectrumData(bins);

        // Calibrate ambient noise before accepting a sustained voiced onset.
        const gate = speechGateRef.current;
        if (gate) {
          const result = updateSpeechGate(gate, rms, Date.now());
          if (result.speechStarted) {
            hasSpokenInTurnRef.current = true;
            state.setRingState("listening");
          } else if (isLiveModeRef.current && result.shouldEnd) {
            hasSpokenInTurnRef.current = false;
            if (liveSilenceTimerRef.current) {
              clearTimeout(liveSilenceTimerRef.current);
              liveSilenceTimerRef.current = null;
            }
            void handlePttEnd();
            return;
          }
        }

        animFrameRef.current = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      // AudioContext unavailable in mock/test
    }
  };

  const stopLevelMeter = () => {
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (audioContextRef.current) {
      void audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
    }
    setSpectrumData([]);
    state.setRingLevel(0);
  };

  const playAssistantAudio = async (msg: ConversationMessage) => {
    const generation = captureGenerationRef.current;
    const audioUrl =
      msg.audio_url || (msg.id ? `/api/conversation/audio/${msg.id}` : "");
    if (!audioUrl) return;

    try {
      setSpeakingMessageId(msg.id ?? null);
      setSpeakingProgress(0);
      if (audioPlayerRef.current) {
        audioPlayerRef.current.onended = audioPlayerRef.current.onerror = null;
        releasePlaybackMeter(audioPlayerRef.current);
        audioPlayerRef.current.pause();
        audioPlayerRef.current = null;
      }
      await api.setPlaybackState(true);
      if (generation !== captureGenerationRef.current) {
        void api.setPlaybackState(false);
        return;
      }
      state.setRingState("speaking");
      state.setRingLevel(0);

      if (typeof Audio !== "undefined") {
        const audio = new Audio(audioUrl);
        audio.volume = 1.0;
        audioPlayerRef.current = audio;
        playbackMeterCleanupRef.current = startPlaybackMeter(audio, state.setRingLevel);
        audio.ontimeupdate = () => {
          if (audioPlayerRef.current !== audio) return;
          const duration = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
          setSpeakingProgress(duration ? Math.min(1, audio.currentTime / duration) : 0);
        };

        audio.onended = () => {
          if (audioPlayerRef.current !== audio) return;
          setSpeakingProgress(1);
          setSpeakingMessageId(null);
          releasePlaybackMeter(audio);
          void api.setPlaybackState(false);
          audioPlayerRef.current = null;
          if (isLiveModeRef.current) {
            state.setRingState("armed");
            state.setRingLevel(0);
            setTimeout(() => {
              if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
                hasSpokenInTurnRef.current = false;
                void handlePttStart();
              }
            }, LIVE_REARM_DELAY_MS);
          } else {
            state.setRingState(
              state.snapshot?.voice?.capturing ? "armed" : "mic_off",
            );
            state.setRingLevel(0);
          }
        };
        audio.onerror = (e) => {
          if (audioPlayerRef.current !== audio) return;
          setSpeakingMessageId(null);
          setSpeakingProgress(0);
          releasePlaybackMeter(audio);
          console.warn("Audio playback error:", e, audioUrl);
          void api.setPlaybackState(false);
          audioPlayerRef.current = null;
          if (isLiveModeRef.current) {
            state.setRingState("armed");
            state.setRingLevel(0);
            setTimeout(() => {
              if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
                hasSpokenInTurnRef.current = false;
                void handlePttStart();
              }
            }, LIVE_REARM_DELAY_MS);
          } else {
            state.setRingState(
              state.snapshot?.voice?.capturing ? "armed" : "mic_off",
            );
            state.setRingLevel(0);
          }
        };

        try {
          const promise = audio.play();
          if (promise !== undefined) {
            await promise.catch((err) => {
              if (audioPlayerRef.current !== audio) return;
              setSpeakingMessageId(null);
              setSpeakingProgress(0);
              releasePlaybackMeter(audio);
              console.warn("Audio play() rejected:", err);
              if (err instanceof Error && err.name === "NotAllowedError") {
                state.setNotice(
                  "Autoplay blocked by browser. Click the 🔊 button on the message to hear ADIX.",
                );
              }
              void api.setPlaybackState(false);
              audioPlayerRef.current = null;
              if (isLiveModeRef.current) {
                state.setRingState("armed");
                state.setRingLevel(0);
                setTimeout(() => {
                  if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
                    hasSpokenInTurnRef.current = false;
                    void handlePttStart();
                  }
                }, LIVE_REARM_DELAY_MS);
              } else {
                state.setRingState(
                  state.snapshot?.voice?.capturing ? "armed" : "mic_off",
                );
                state.setRingLevel(0);
              }
            });
          }
        } catch (err) {
          if (audioPlayerRef.current !== audio) return;
          setSpeakingMessageId(null);
          setSpeakingProgress(0);
          releasePlaybackMeter(audio);
          console.warn("Audio play() threw:", err);
          void api.setPlaybackState(false);
          audioPlayerRef.current = null;
          if (isLiveModeRef.current) {
            state.setRingState("armed");
            state.setRingLevel(0);
            setTimeout(() => {
              if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
                hasSpokenInTurnRef.current = false;
                void handlePttStart();
              }
            }, LIVE_REARM_DELAY_MS);
          } else {
            state.setRingState(
              state.snapshot?.voice?.capturing ? "armed" : "mic_off",
            );
            state.setRingLevel(0);
          }
        }
      } else {
        setTimeout(() => {
          setSpeakingMessageId(null);
          setSpeakingProgress(1);
          void api.setPlaybackState(false);
          state.setRingState(
            state.snapshot?.voice?.capturing ? "armed" : "mic_off",
          );
          state.setRingLevel(0);
        }, 300);
      }
    } catch {
      setSpeakingMessageId(null);
      setSpeakingProgress(0);
      void api.setPlaybackState(false);
      state.setRingState(
        state.snapshot?.voice?.capturing ? "armed" : "mic_off",
      );
      state.setRingLevel(0);
    }
  };

  const handleConversationSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const text = conversationInput.trim();
    if (!text || state.busy || !state.connected) return;
    setConversationInput("");
    try {
      const response = await state.sendVoiceInteraction({
        text,
        language: state.snapshot?.settings.language ?? "auto",
      });
      if (response?.assistant_message) {
        void playAssistantAudio(response.assistant_message);
      }
    } catch {
      // sendVoiceInteraction exposes the backend error through shared state.
    }
  };

  const handlePttStart = async () => {
    if (
      isListeningRef.current ||
      !state.connected ||
      !commandsReady ||
      state.busy
    )
      return;
    if (!navigator?.mediaDevices?.getUserMedia) {
      state.setNotice("Microphone capture is unavailable. No synthetic voice request was created.");
      return;
    }
    const generation = ++captureGenerationRef.current;
    // Instant barge-in interruption: halt active assistant speech playback
    if (audioPlayerRef.current) {
      try {
        audioPlayerRef.current.pause();
        audioPlayerRef.current.currentTime = 0;
      } catch {
        // ignore in jsdom
      }
      audioPlayerRef.current = null;
      void api.setPlaybackState(false);
    }

    isListeningRef.current = true;
    recordingStartTimeRef.current = Date.now();
    hasSpokenInTurnRef.current = false;
    speechGateRef.current = createSpeechGate(recordingStartTimeRef.current);
    state.setRingState(isLiveModeRef.current ? "armed" : "listening");

    try {
      if (navigator?.mediaDevices?.getUserMedia) {
        let stream: MediaStream;
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            audio: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
        } catch {
          stream = await navigator.mediaDevices.getUserMedia({
            audio: true,
          });
        }
        if (generation !== captureGenerationRef.current || !isListeningRef.current) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        startLevelMeter(stream);
        audioChunksRef.current = [];
        if (typeof MediaRecorder !== "undefined") {
          const recorder = new MediaRecorder(stream);
          mediaRecorderRef.current = recorder;
          recorder.ondataavailable = (e) => {
            if (generation === captureGenerationRef.current && e.data.size > 0) audioChunksRef.current.push(e.data);
          };
          recorder.start(100);
          recordingStartTimeRef.current = Date.now();
        }
      }
    } catch {
      if (generation !== captureGenerationRef.current) return;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      isListeningRef.current = false;
      isClickModeRef.current = false;
      state.setRingLevel(0);
      state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
    }
  };

  const handlePttEnd = async () => {
    if (!isListeningRef.current) return;
    const generation = captureGenerationRef.current;
    const speechEvidence = speechGateRef.current;
    const hasReliableSpeech =
      speechEvidence?.hasSpeech === true &&
      speechEvidence.voicedMs >= SPEECH_MIN_VOICED_MS;
    isListeningRef.current = false;
    isClickModeRef.current = false;
    stopLevelMeter();
    speechGateRef.current = null;

    const duration = Date.now() - recordingStartTimeRef.current;

    if (hasReliableSpeech) state.setRingState("verifying");

    try {
      let base64Audio = "";
      if (
        mediaRecorderRef.current &&
        mediaRecorderRef.current.state !== "inactive"
      ) {
        await new Promise<void>((resolve) => {
          if (!mediaRecorderRef.current) return resolve();
          const timer = setTimeout(() => finish(), 1000);
          const finish = () => {
            clearTimeout(timer);
            pendingRecorderStopRef.current = null;
            resolve();
          };
          pendingRecorderStopRef.current = finish;
          mediaRecorderRef.current.onstop = finish;
          mediaRecorderRef.current.stop();
        });
        if (generation !== captureGenerationRef.current) return;
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        if (audioChunksRef.current.length > 0) {
          const mimeType = mediaRecorderRef.current?.mimeType || "audio/webm";
          const blob = new Blob(audioChunksRef.current, { type: mimeType });
          let decodingContext: AudioContext | null = null;
          try {
            const arrayBuffer = await blob.arrayBuffer();
            if (generation !== captureGenerationRef.current) return;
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
            if (generation !== captureGenerationRef.current) return;
            const pcmFloat32 = audioBuffer.getChannelData(0);
            const wavBuffer = encodeWav(pcmFloat32, audioBuffer.sampleRate);
            base64Audio = arrayBufferToBase64(wavBuffer);
          } catch {
            base64Audio = "";
          } finally {
            await decodingContext?.close().catch(() => {});
          }
        }
      }

      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      if (generation !== captureGenerationRef.current) return;
      if (!base64Audio || !hasReliableSpeech) {
        const notice = !isLiveModeRef.current
          ? duration < 600
            ? "Voice input was too brief. Hold or click to speak, then release or click when finished."
            : "No intentional speech detected. Please speak clearly into your microphone."
          : "";
        if (notice) state.setNotice(notice);
        state.setRingState(
          state.snapshot?.voice?.capturing ? "armed" : "mic_off",
        );
        return;
      }

      state.setRingState("thinking");
      const resp = await state.sendVoiceInteraction({
        audio_base64: base64Audio,
        language: state.snapshot?.settings.language || "auto",
      });
      if (generation !== captureGenerationRef.current) return;

      hasSpokenInTurnRef.current = false;

      if (resp && resp.assistant_message) {
        void playAssistantAudio(resp.assistant_message);
      } else if (isLiveModeRef.current) {
        setTimeout(() => {
          if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
            void handlePttStart();
          }
        }, LIVE_REARM_DELAY_MS);
      }
    } catch {
      if (generation !== captureGenerationRef.current) return;
      state.setRingState(
        state.snapshot?.voice?.capturing ? "armed" : "mic_off",
      );
      if (isLiveModeRef.current) {
        setTimeout(() => {
          if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
            void handlePttStart();
          }
        }, 800);
      }
    }
  };

  const toggleLiveMode = async () => {
    if (isLiveMode) {
      discardInput();
      setIsLiveMode(false);
      isLiveModeRef.current = false;
      void state.patchSettings({ live_voice: false });
      if (liveSilenceTimerRef.current) {
        clearTimeout(liveSilenceTimerRef.current);
        liveSilenceTimerRef.current = null;
      }
      hasSpokenInTurnRef.current = false;
      if (isListeningRef.current) {
        isListeningRef.current = false;
        stopLevelMeter();
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
        state.setRingLevel(0);
      }
    } else {
      if (!commandsReady || !state.connected || state.busy) return;
      setIsLiveMode(true);
      isLiveModeRef.current = true;
      void state.patchSettings({ live_voice: true });
      hasSpokenInTurnRef.current = false;
      if (!isListeningRef.current) {
        await handlePttStart();
      }
    }
  };

  const handlePointerDown = () => {
    if (state.busy || !state.connected) return;
    if (!commandsReady) return;
    pointerDownTimeRef.current = Date.now();
    if (isListeningRef.current) {
      return;
    }
    void handlePttStart();
    isClickModeRef.current = false;
  };

  const handlePointerUp = () => {
    if (!state.connected || state.busy) return;
    if (!isListeningRef.current) return;
    const holdDuration = Date.now() - pointerDownTimeRef.current;
    if (holdDuration >= 400) {
      isClickModeRef.current = false;
      void handlePttEnd();
    } else {
      isClickModeRef.current = true;
    }
  };

  const handleClick = async () => {
    if (!state.connected || state.busy) return;
    if (!commandsReady) return;
    const isHeadless = !navigator?.mediaDevices?.getUserMedia;
    if (isHeadless) {
      if (!isListeningRef.current) {
        await handlePttStart();
      }
      await handlePttEnd();
      return;
    }
    if (isListeningRef.current && isClickModeRef.current) {
      const elapsed = Date.now() - recordingStartTimeRef.current;
      if (elapsed >= 300) {
        isClickModeRef.current = false;
        void handlePttEnd();
      }
    }
  };

  const voiceLabel = state.loading
    ? "CONNECTING"
    : state.connected
      ? commandsReady
        ? "VOICE READY"
        : "VOICE UNAVAILABLE"
      : "SERVICE OFFLINE";

  const persona = state.snapshot?.persona?.active ?? "adex";
  const personaBusy = state.personaBusy ?? false;
  const personaName = persona === "mimi" ? "MIMI" : "ADEX";
  const phoneActivity = state.snapshot?.remote_activity;

  useEffect(() => {
    if (!initialPanel) return;
    if (initialPanel === "memory") setShowMemoryModal(true);
    else if (initialPanel === "skills") setShowSkillsModal(true);
    else if (initialPanel === "camera") setCameraIntroOpen(true);
    else setDetailPanel(initialPanel === "history" ? "conversation" : initialPanel === "screen" ? "system" : initialPanel);
    onPanelHandled?.();
  }, [initialPanel, onPanelHandled]);

  useEffect(() => {
    if (!detailPanel && !cameraIntroOpen && !showMemoryModal && !showSkillsModal) return;
    const previous = document.activeElement as HTMLElement | null;
    const panel = showSkillsModal ? skillsPanelRef : showMemoryModal ? memoryPanelRef : cameraIntroOpen ? cameraPanelRef : detailPanelRef;
    panel.current?.querySelector<HTMLButtonElement>("button")?.focus();
    const keydown = (event: KeyboardEvent) => {
      if (event.key === "Escape") { event.preventDefault(); setDetailPanel(null); setCameraIntroOpen(false); setShowMemoryModal(false); setShowSkillsModal(false); setIsCreatingSkill(false); }
      if (event.key === "Tab") {
        const elements = Array.from(panel.current?.querySelectorAll<HTMLElement>('button:not(:disabled), [href], input:not(:disabled), textarea:not(:disabled), select:not(:disabled), [tabindex="0"]') ?? []);
        const first = elements[0], last = elements[elements.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    document.addEventListener("keydown", keydown);
    return () => { document.removeEventListener("keydown", keydown); previous?.focus(); };
  }, [detailPanel, cameraIntroOpen, showMemoryModal, showSkillsModal]);

  return (
    <div className="dashboard command-center" data-persona={persona}>
      {phoneActivity?.active && (
        <div className="phone-activity-banner" role="status">
          <span className="phone-activity-dot" aria-hidden="true" />
          <span>
            Phone is talking to {personaName}
            <small>{phoneActivity.last_activity_kind === "phone_voice" ? "Voice request in progress" : "Remote request in progress"}</small>
          </span>
        </div>
      )}
      <CommandCenterStage
        persona={persona}
        label={voiceLabel}
        state={state.error ? "error" : state.ringState}
        level={state.ringLevel}
        spectrumData={spectrumData}
        reduced={state.snapshot?.settings.reduced_motion ?? false}
        connected={state.connected}
        enrolled={true}
        commandsReady={commandsReady}
        busy={state.busy}
        personaBusy={personaBusy}
        capturing={state.snapshot?.voice?.capturing === true}
        liveMode={isLiveMode}
        taskCount={state.snapshot?.tasks?.length ?? 0}
        turnCount={state.snapshot?.conversation?.length ?? 0}
        language={activeMicLang}
        screenAnalyzing={isScreenAnalyzing}
        ownerNickname={state.snapshot?.settings?.owner_profile?.nickname || "Adib"}
        setupMessage={!commandsReady ? "Voice commands are currently unavailable." : undefined}
        onMemory={() => setShowMemoryModal(true)}
        onSkills={() => setShowSkillsModal(true)}
        onCamera={() => setCameraIntroOpen(true)}
        onScreen={() => void handleAnalyzeScreen()}
        onSystem={() => setDetailPanel("system")}
        onMission={() => setDetailPanel("mission")}
        onConversation={() => setDetailPanel("conversation")}
        onSetup={() => navigate("Settings")}
        onNavigate={navigate}
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUp}
        onClickSpeak={handleClick}
        onLiveMode={toggleLiveMode}
        onToggleMic={() => void state.control(state.snapshot?.voice?.capturing ? "mute" : "unmute")}
        onStop={() => void handleTerminate()}
        onSwitchPersona={(next) => { void state.switchPersona(next); }}
      />
      {detailPanel && <div className="cc-panel-backdrop" onClick={() => setDetailPanel(null)}>
        <aside className="cc-detail-panel" ref={detailPanelRef} role="dialog" aria-modal="true" aria-labelledby="cc-detail-title" onClick={event => event.stopPropagation()}>
          <header className="cc-detail-header"><h2 id="cc-detail-title">{detailPanel === "mission" ? "Mission Control" : detailPanel === "conversation" ? "Conversation" : "Your system"}</h2><button type="button" aria-label="Close workspace panel" onClick={() => setDetailPanel(null)}><X size={17} /></button></header>
          {detailPanel === "mission" ? <div className="cc-detail-body">
            <p>{state.snapshot?.tasks?.length ?? 0} tasks in your local workspace.</p>
            {state.snapshot?.tasks?.length ? state.snapshot.tasks.map(task => <div key={task.id}>
              <button type="button" className="mission-item" onClick={() => navigate("Activity")}><CircleCheck size={18} /><span>{task.title}<small>{task.stage} · {task.status}</small></span></button>
              {["queued", "running", "verifying", "paused"].includes(task.status) && <button type="button" className="cc-panel-link" onClick={() => void state.cancelTask(task.id)}>Cancel task</button>}
            </div>) : <p>No tasks running. Your workspace is clear.</p>}
            <button type="button" className="cc-panel-link" onClick={() => navigate("Activity")}>Open full activity history</button>
          </div> : detailPanel === "system" ? <div className="cc-detail-body">
            <div className="cc-system-grid">
              <div><strong>CPU</strong><span>{metrics?.cpu ? `${metrics.cpu.percent.toFixed(1)}%` : "—"}</span><small>Current utilization</small></div>
              <div><strong>MEMORY</strong><span>{metrics?.ram ? `${metrics.ram.used_gb.toFixed(1)} GB` : "—"}</span><small>{metrics?.ram ? `${metrics.ram.total_gb.toFixed(1)} GB total` : "Not available"}</small></div>
              <div><strong>GPU</strong><span>{metrics?.gpu?.utilization_percent != null ? `${metrics.gpu.utilization_percent}%` : "—"}</span><small>{metrics?.gpu?.name ?? "GPU not detected"}</small></div>
              <div><strong>BATTERY</strong><span>{metrics?.battery?.percent != null ? `${metrics.battery.percent}%` : "—"}</span><small>{metrics?.battery?.power_plugged ? "Plugged in" : metrics?.battery ? "On battery" : "Not available"}</small></div>
            </div>
            <p>Active window: {activeWindow?.title && activeWindow.title !== "None" ? activeWindow.title : "Focus unavailable"}</p>
            <button type="button" className="cc-panel-link" disabled={!commandsReady || !state.connected || isScreenAnalyzing} onClick={() => void handleAnalyzeScreen()}>{isScreenAnalyzing ? "Analyzing screen…" : "Analyze current screen"}</button>
            <button type="button" className="cc-panel-link" onClick={() => navigate("Settings")}>Open system settings & diagnostics</button>
          </div> : <>
            <div className="cc-panel-tabs" role="tablist" aria-label="Conversation views">
              {(["VOICE", "AGENT", "NOTES"] as const).map(tab => <button type="button" role="tab" key={tab} aria-selected={activeConvTab === tab} onClick={() => setActiveConvTab(tab)}>{tab === "VOICE" ? "Conversation" : tab === "AGENT" ? "Task activity" : "Memory"}</button>)}
            </div>
            {activeConvTab === "VOICE" ? <div className="cc-detail-body">
              <div className="cc-conversation-actions"><small>{state.snapshot?.conversation?.length ?? 0} messages</small>{Boolean(state.snapshot?.conversation?.length) && <button type="button" aria-label="Clear conversation history" onClick={() => void state.clearConversation()}><Trash2 size={12} /> Clear</button>}</div>
              {state.snapshot?.conversation?.length ? <div role="log" aria-label="Conversation history">{state.snapshot.conversation.map((msg, index) => {
                const isSpeaking = msg.role === "assistant" && msg.id === speakingMessageId;
                return <article key={msg.id || index} className={`conversation-item ${msg.role} ${isSpeaking ? "is-speaking" : ""}`} data-speaking={isSpeaking ? "true" : undefined}>
                <div className="conversation-item-header"><span className="role-tag">{msg.role === "owner" ? <><LockKeyhole size={11} />YOU</> : personaName}</span>{msg.source === "phone" && <span className="phone-source-pill">PHONE</span>}{msg.language && <span className="lang-pill">{msg.language.toUpperCase()}</span>}{isSpeaking && <span className="speaking-pill" role="status" aria-label={`Speaking response from ${personaName}`}>SPEAKING {Math.round(speakingProgress * 100)}%</span>}{msg.role === "assistant" && msg.audio_url && <button type="button" className="play-audio-button" aria-label="Play audio response" onClick={() => void playAssistantAudio(msg)}><Volume2 size={13} /></button>}</div>
                {Boolean(msg.modules?.length) && <div className="module-chips-tray">{msg.modules?.map((mod, i) => <span className="action-module-chip" key={i}>{mod.name}{mod.duration_s != null ? ` · ${mod.duration_s.toFixed(1)}s` : ""}</span>)}</div>}
                <p className="conversation-text">{isSpeaking ? progressiveConversationText(msg.text, speakingProgress) : msg.text}</p>
              </article>;
              })}</div> : <p>Your requests and responses will appear here after a conversation.</p>}
              <form className="cc-conversation-composer" onSubmit={(event) => void handleConversationSubmit(event)}>
                <label htmlFor="conversation-text-input">Ask {personaName}</label>
                <div className="cc-conversation-input-row">
                  <input
                    id="conversation-text-input"
                    type="text"
                    value={conversationInput}
                    onChange={(event) => setConversationInput(event.target.value)}
                    placeholder={`Message ${personaName} in English or বাংলা…`}
                    aria-label={`Message ${personaName}`}
                    disabled={state.busy || !state.connected}
                    autoComplete="off"
                  />
                  <button type="submit" className="cc-conversation-send" aria-label={`Send to ${personaName}`} disabled={!conversationInput.trim() || state.busy || !state.connected}>
                    {state.busy ? "…" : "Send"}
                  </button>
                </div>
                <small>Response will be spoken by {personaName} and shown here as it plays.</small>
              </form>
            </div> : activeConvTab === "AGENT" ? <div className="cc-detail-body"><p>Activity reflects tasks recorded by the backend.</p>{state.snapshot?.tasks?.length ? state.snapshot.tasks.map(task => <button type="button" className="mission-item" key={task.id} onClick={() => navigate("Activity")}><span>{task.title}<small>{task.status} · {task.stage}</small></span></button>) : <p>No tasks recorded.</p>}<button type="button" className="cc-panel-link" onClick={() => navigate("Activity")}>Open Activity</button></div> : <div className="cc-detail-body"><p>ADEX and MIMI share your existing local memory. Review stored facts in Memory.</p><button type="button" className="cc-panel-link" onClick={() => { setDetailPanel(null); setShowMemoryModal(true); }}>Open Core Memory</button></div>}
          </>}
        </aside>
      </div>}

      {cameraIntroOpen && <div className="cc-panel-backdrop" onClick={() => setCameraIntroOpen(false)}>
        <aside className="cc-detail-panel" ref={cameraPanelRef} role="dialog" aria-modal="true" aria-labelledby="cc-camera-title" onClick={event => event.stopPropagation()}>
          <header className="cc-detail-header"><h2 id="cc-camera-title">Camera & visual understanding</h2><button type="button" aria-label="Close camera setup" onClick={() => setCameraIntroOpen(false)}><X size={17} /></button></header>
          <div className="cc-detail-body"><p>Start a live preview when you are ready. Your browser will ask for camera permission; nothing starts automatically.</p><p>Use Snap & Ask to send a selected frame to the configured vision service.</p><button type="button" className="cc-panel-link" disabled={!state.connected} onClick={() => { setCameraIntroOpen(false); void handleToggleCamera(); }}>Start camera preview</button></div>
        </aside>
      </div>}

      {/* --- Core Memory Modal (Stonic Style) --- */}
      {showMemoryModal && (
        <div className="hud-modal-overlay" onClick={() => setShowMemoryModal(false)}>
          <div className="hud-modal-content" ref={memoryPanelRef} role="dialog" aria-modal="true" aria-label="Core Memory" onClick={(e) => e.stopPropagation()}>
            <div className="hud-modal-header">
              <div>
                <h3>
                  <Brain size={18} style={{ color: "#38bdf8" }} />
                  Core Memory <small>[READ-ONLY]</small>
                </h3>
                <small>MANAGED BY HERMES · CURATED PERSISTENT MEMORY GRAPH</small>
              </div>
              <button
                type="button"
                className="clear-history-button"
                onClick={() => setShowMemoryModal(false)}
                title="Close modal"
              >
                <X size={16} />
              </button>
            </div>
            <div className="hud-modal-body">
              {coreMemories.length ? (
                coreMemories.map((mem) => (
                  <div key={mem.id} className="hud-fact-card">
                    <div className="fact-header">
                      <span>{mem.category} · {mem.key}</span>
                      <span>{mem.source}</span>
                    </div>
                    <p>{mem.fact}</p>
                  </div>
                ))
              ) : (
                <div style={{ textAlign: "center", padding: "30px", color: "#64748b" }}>
                  <Brain size={32} style={{ opacity: 0.4, marginBottom: "8px" }} />
                  <p>No memories indexed yet. Talk with ADIX to build your personal memory graph.</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* --- Custom Skills Modal (Stonic Style) --- */}
      {showSkillsModal && (
        <div className="hud-modal-overlay" onClick={() => { setShowSkillsModal(false); setIsCreatingSkill(false); }}>
          <div className="hud-modal-content" ref={skillsPanelRef} role="dialog" aria-modal="true" aria-label="Skills" onClick={(e) => e.stopPropagation()}>
            <div className="hud-modal-header">
              <div>
                <h3>
                  <BookOpen size={18} style={{ color: "#fb923c" }} />
                  Skills Manager
                </h3>
                <small>TEACH YOUR AI AGENT CUSTOM WORKFLOWS</small>
              </div>
              <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                {!isCreatingSkill && (
                  <button
                    type="button"
                    className="circuit-hud-btn"
                    style={{ padding: "5px 10px", fontSize: "11px" }}
                    onClick={() => setIsCreatingSkill(true)}
                  >
                    <Plus size={13} />
                    <span>New Skill</span>
                  </button>
                )}
                <button
                  type="button"
                  className="clear-history-button"
                  onClick={() => { setShowSkillsModal(false); setIsCreatingSkill(false); }}
                  title="Close modal"
                >
                  <X size={16} />
                </button>
              </div>
            </div>
            <div className="hud-modal-body">
              {isCreatingSkill ? (
                <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
                  <div>
                    <label style={{ display: "block", fontSize: "11px", fontWeight: 700, color: "#38bdf8", marginBottom: "6px" }}>
                      SKILL NAME *
                    </label>
                    <input
                      type="text"
                      className="chat-text-input"
                      placeholder="e.g. Write Weekly Report or সোনার দাম রিসার্চ"
                      value={newSkillName}
                      onChange={(e) => setNewSkillName(e.target.value)}
                    />
                  </div>
                  <div>
                    <label style={{ display: "block", fontSize: "11px", fontWeight: 700, color: "#38bdf8", marginBottom: "6px" }}>
                      DESCRIPTION *
                    </label>
                    <input
                      type="text"
                      className="chat-text-input"
                      placeholder="What does this skill do? The AI uses this to decide when to activate it."
                      value={newSkillDesc}
                      onChange={(e) => setNewSkillDesc(e.target.value)}
                    />
                  </div>
                  <div>
                    <label style={{ display: "block", fontSize: "11px", fontWeight: 700, color: "#38bdf8", marginBottom: "6px" }}>
                      INSTRUCTIONS (Markdown supported) *
                    </label>
                    <textarea
                      className="chat-text-input"
                      rows={5}
                      placeholder="Step-by-step instructions the AI should follow..."
                      value={newSkillInst}
                      onChange={(e) => setNewSkillInst(e.target.value)}
                    />
                  </div>
                  <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end", marginTop: "10px" }}>
                    <button
                      type="button"
                      className="circuit-hud-btn"
                      onClick={() => setIsCreatingSkill(false)}
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      className="circuit-hud-btn"
                      style={{ background: "#38bdf8", color: "#000", borderColor: "#38bdf8" }}
                      onClick={async () => {
                        if (!newSkillName.trim()) return;
                        await api.addCustomSkill(newSkillName, newSkillDesc, newSkillInst);
                        const res = await api.getCustomSkills();
                        if (res?.skills) setCustomSkills(res.skills);
                        setNewSkillName("");
                        setNewSkillDesc("");
                        setNewSkillInst("");
                        setIsCreatingSkill(false);
                      }}
                    >
                      Save Skill
                    </button>
                  </div>
                </div>
              ) : customSkills.length ? (
                customSkills.map((sk) => (
                  <div key={sk.id} className="hud-fact-card">
                    <div className="fact-header">
                      <span>{sk.name}</span>
                      <button
                        type="button"
                        style={{ background: "transparent", border: "none", color: "#f87171", cursor: "pointer" }}
                        onClick={async () => {
                          await api.deleteCustomSkill(sk.id);
                          setCustomSkills((prev) => prev.filter((s) => s.id !== sk.id));
                        }}
                      >
                        Delete
                      </button>
                    </div>
                    <p style={{ fontWeight: 600, color: "#94a3b8", marginBottom: "4px" }}>{sk.description}</p>
                    <p style={{ whiteSpace: "pre-wrap", fontSize: "11px", color: "#64748b" }}>{sk.instructions}</p>
                  </div>
                ))
              ) : (
                <div style={{ textAlign: "center", padding: "30px", color: "#64748b" }}>
                  <BookOpen size={32} style={{ opacity: 0.4, marginBottom: "8px" }} />
                  <p>No custom skills yet. Click "+ New Skill" to teach ADIX new custom workflows.</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {showCameraModal && (
        <div className="hud-modal-overlay" onClick={() => void handleToggleCamera()}>
          <div className="live-camera-modal" onClick={(e) => e.stopPropagation()}>
            <div className="hud-modal-header" style={{ borderBottomColor: "rgba(0, 240, 255, 0.2)" }}>
              <h3>
                <Camera size={16} style={{ color: "#00f0ff" }} />
                <span>ADIX CYBER VISION FEED</span>
              </h3>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => void handleToggleCamera()}
                aria-label="Close Camera"
                style={{ background: "none", border: "none", color: "#94a3b8", cursor: "pointer" }}
              >
                <X size={18} />
              </button>
            </div>
            <div className="live-camera-viewport">
              <video
                ref={cameraVideoRef}
                className="live-camera-video"
                autoPlay
                playsInline
                muted
              />
              <div className="camera-hud-overlay">
                <div className="camera-hud-badge">
                  <span className="live-dot" />
                  <span>LIVE CAM · 720P</span>
                </div>
                <div className="camera-hud-corners" />
              </div>
            </div>
            <div className="camera-controls-bar">
              <span className="mono" style={{ fontSize: "11px", color: "#64748b" }}>
                Hold objects up to the lens for identification
              </span>
              <button
                type="button"
                className="camera-snap-btn"
                onClick={() => void handleSnapAndAnalyzeCamera()}
                disabled={isCameraAnalyzing}
              >
                <Sparkles size={14} />
                <span>{isCameraAnalyzing ? "Analyzing Frame..." : "Snap & Ask ADIX"}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
