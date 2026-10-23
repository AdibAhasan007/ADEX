import {
  ArrowUpRight,
  BookOpen,
  Brain,
  Camera,
  CircleCheck,
  Globe2,
  LockKeyhole,
  Mic,
  Monitor,
  Plus,
  Radio,
  Settings2,
  Sparkles,
  StopCircle,
  Trash2,
  Volume2,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import {
  arrayBufferToBase64,
  createSampleWavBase64,
  encodeWav,
} from "../audioUtils";
import type { AdixState } from "../useAdix";
import { AgentVisualization } from "../components/AgentVisualization";
import type { ConversationMessage, SystemMetrics, View } from "../types";
import { cleanSpeechDuplicates } from "../utils/speechClean";
import { disposePlaybackMeter, startPlaybackMeter } from "../audio/playbackMeter";

export function Dashboard({
  state,
  navigate,
}: {
  state: AdixState;
  navigate: (v: View) => void;
}) {
  const [liveTranscript, setLiveTranscript] = useState<string>("");
  const [activeMicLang, setActiveMicLang] = useState<"bn" | "en">(
    state.snapshot?.settings.language === "en" ? "en" : "bn"
  );
  const [spectrumData, setSpectrumData] = useState<number[]>([]);
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);

  // Stonic-style HUD & Multi-tab states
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
  const [isScreenAnalyzing, setIsScreenAnalyzing] = useState<boolean>(false);
  const [isCameraAnalyzing, setIsCameraAnalyzing] = useState<boolean>(false);
  const cameraVideoRef = useRef<HTMLVideoElement | null>(null);
  const cameraStreamRef = useRef<MediaStream | null>(null);

  const speechTranscriptRef = useRef<string>("");
  const finalSpeechRef = useRef<string>("");
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const isListeningRef = useRef<boolean>(false);
  const recordingStartTimeRef = useRef<number>(0);
  const pointerDownTimeRef = useRef<number>(0);
  const isClickModeRef = useRef<boolean>(false);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const playbackMeterCleanupRef = useRef<(() => void) | null>(null);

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
  const lastSpeechTimeRef = useRef<number>(0);
  const hasSpokenInTurnRef = useRef<boolean>(false);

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

  const handleTerminate = async () => {
    if (audioPlayerRef.current) {
      releasePlaybackMeter(audioPlayerRef.current);
      try {
        audioPlayerRef.current.pause();
        audioPlayerRef.current.currentTime = 0;
      } catch {}
    }
    setIsLiveMode(false);
    isLiveModeRef.current = false;
    if (isListeningRef.current) {
      await handlePttEnd();
    }
    await api.control("stop_all").catch(() => {});
  };

  useEffect(() => {
    const stopOutput = () => {
      const audio = audioPlayerRef.current;
      if (!audio) return;
      audio.onended = audio.onerror = null;
      audio.pause();
      releasePlaybackMeter(audio);
      audioPlayerRef.current = null;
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
      stopLevelMeter();

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        try {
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
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
        recognitionRef.current = null;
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

        // Fallback acoustic energy VAD for hands-free live conversation
        if (isLiveModeRef.current) {
          if (rms > 0.038) {
            hasSpokenInTurnRef.current = true;
            lastSpeechTimeRef.current = Date.now();
          } else if (
            hasSpokenInTurnRef.current &&
            Date.now() - lastSpeechTimeRef.current > 1600 &&
            Date.now() - recordingStartTimeRef.current > 1200
          ) {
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
    const audioUrl =
      msg.audio_url || (msg.id ? `/api/conversation/audio/${msg.id}` : "");
    if (!audioUrl) return;

    try {
      if (audioPlayerRef.current) {
        audioPlayerRef.current.onended = audioPlayerRef.current.onerror = null;
        releasePlaybackMeter(audioPlayerRef.current);
        audioPlayerRef.current.pause();
        audioPlayerRef.current = null;
      }
      await api.setPlaybackState(true);
      state.setRingState("speaking");
      state.setRingLevel(0);

      if (typeof Audio !== "undefined") {
        const audio = new Audio(audioUrl);
        audio.volume = 1.0;
        audioPlayerRef.current = audio;
        playbackMeterCleanupRef.current = startPlaybackMeter(audio, state.setRingLevel);

        audio.onended = () => {
          if (audioPlayerRef.current !== audio) return;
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
            }, 500);
          } else {
            state.setRingState(
              state.snapshot?.voice?.capturing ? "armed" : "mic_off",
            );
            state.setRingLevel(0);
          }
        };
        audio.onerror = (e) => {
          if (audioPlayerRef.current !== audio) return;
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
            }, 600);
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
                }, 600);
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
            }, 600);
          } else {
            state.setRingState(
              state.snapshot?.voice?.capturing ? "armed" : "mic_off",
            );
            state.setRingLevel(0);
          }
        }
      } else {
        setTimeout(() => {
          void api.setPlaybackState(false);
          state.setRingState(
            state.snapshot?.voice?.capturing ? "armed" : "mic_off",
          );
          state.setRingLevel(0);
        }, 300);
      }
    } catch {
      void api.setPlaybackState(false);
      state.setRingState(
        state.snapshot?.voice?.capturing ? "armed" : "mic_off",
      );
      state.setRingLevel(0);
    }
  };

  const startSpeechRecognition = () => {
    speechTranscriptRef.current = "";
    finalSpeechRef.current = "";
    setLiveTranscript("");
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: any; webkitSpeechRecognition?: any })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: any })
        .webkitSpeechRecognition;
    if (!SpeechRec) return;

    try {
      const rec = new SpeechRec();
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      const prefLang = state.snapshot?.settings.language;
      const targetLang =
        prefLang === "bn"
          ? "bn-BD"
          : prefLang === "en"
            ? "en-US"
            : (activeMicLang === "en" ? "en-US" : "bn-BD");
      rec.lang = targetLang;

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      rec.onresult = (event: any) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; ++i) {
          const item = event.results[i];
          const piece = item[0]?.transcript || "";
          if (item.isFinal) {
            const trimmedPiece = piece.trim();
            if (trimmedPiece) {
              const currentFinal = finalSpeechRef.current.trim();
              if (!currentFinal) {
                finalSpeechRef.current = trimmedPiece;
              } else if (!currentFinal.toLowerCase().endsWith(trimmedPiece.toLowerCase())) {
                finalSpeechRef.current = `${currentFinal} ${trimmedPiece}`;
              }
            }
          } else {
            interim += piece;
          }
        }

        const rawCombined = `${finalSpeechRef.current} ${interim}`.trim();
        const cleaned = cleanSpeechDuplicates(rawCombined);

        if (cleaned) {
          speechTranscriptRef.current = cleaned;
          setLiveTranscript(cleaned);
          lastSpeechTimeRef.current = Date.now();
          hasSpokenInTurnRef.current = true;

          // If in continuous Live Mode, detect end of user's sentence (silence debounce)
          if (isLiveModeRef.current) {
            if (liveSilenceTimerRef.current) {
              clearTimeout(liveSilenceTimerRef.current);
            }
            liveSilenceTimerRef.current = setTimeout(() => {
              if (
                isListeningRef.current &&
                isLiveModeRef.current &&
                speechTranscriptRef.current.trim().length > 0 &&
                Date.now() - recordingStartTimeRef.current >= 900
              ) {
                hasSpokenInTurnRef.current = false;
                void handlePttEnd();
              }
            }, 1250); // 1.25s of natural silence after speaking triggers auto-turn completion
          }
        }
      };
      rec.onerror = () => {};
      rec.start();
      recognitionRef.current = rec;
    } catch {
      // SpeechRecognition not supported or disabled
    }
  };

  const stopSpeechRecognition = () => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
  };

  const handlePttStart = async () => {
    if (
      isListeningRef.current ||
      !state.connected ||
      !state.snapshot?.voice?.owner_enrolled ||
      state.busy
    )
      return;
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
    state.setRingState("listening");
    startSpeechRecognition();

    try {
      if (navigator?.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        streamRef.current = stream;
        startLevelMeter(stream);
        audioChunksRef.current = [];
        if (typeof MediaRecorder !== "undefined") {
          const recorder = new MediaRecorder(stream);
          mediaRecorderRef.current = recorder;
          recorder.ondataavailable = (e) => {
            if (e.data.size > 0) audioChunksRef.current.push(e.data);
          };
          recorder.start(100);
        }
      }
    } catch {
      isListeningRef.current = false;
      isClickModeRef.current = false;
      stopSpeechRecognition();
      state.setRingLevel(0);
      state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
    }
  };

  const handlePttEnd = async () => {
    if (!isListeningRef.current) return;
    isListeningRef.current = false;
    isClickModeRef.current = false;
    stopLevelMeter();
    stopSpeechRecognition();

    const isHeadless = !navigator?.mediaDevices?.getUserMedia;
    const duration = Date.now() - recordingStartTimeRef.current;

    state.setRingState("verifying");

    try {
      let base64Audio = "";
      if (
        mediaRecorderRef.current &&
        mediaRecorderRef.current.state !== "inactive"
      ) {
        await new Promise<void>((resolve) => {
          if (!mediaRecorderRef.current) return resolve();
          mediaRecorderRef.current.onstop = () => resolve();
          mediaRecorderRef.current.stop();
        });
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        if (audioChunksRef.current.length > 0) {
          const mimeType = mediaRecorderRef.current?.mimeType || "audio/webm";
          const blob = new Blob(audioChunksRef.current, { type: mimeType });
          try {
            const arrayBuffer = await blob.arrayBuffer();
            const AudioContextClass =
              window.AudioContext ||
              (window as unknown as { webkitAudioContext: typeof AudioContext })
                .webkitAudioContext;
            const audioCtx = new AudioContextClass({ sampleRate: 16000 });
            const audioBuffer = await audioCtx.decodeAudioData(arrayBuffer);
            const pcmFloat32 = audioBuffer.getChannelData(0);
            const wavBuffer = encodeWav(pcmFloat32, 16000);
            base64Audio = arrayBufferToBase64(wavBuffer);
            await audioCtx.close().catch(() => {});
          } catch {
            base64Audio = "";
          }
        }
      }

      if (!base64Audio && isHeadless) {
        base64Audio = createSampleWavBase64(130, 2.0);
      }

      if (!base64Audio) {
        state.setNotice(
          duration < 600
            ? "Voice input was too brief. Hold or click to speak, then release or click when finished."
            : "No speech detected. Please speak clearly into your microphone.",
        );
        state.setRingState(
          state.snapshot?.voice?.capturing ? "armed" : "mic_off",
        );
        return;
      }

      const spokenText = speechTranscriptRef.current.trim();
      state.setRingState("thinking");
      const resp = await state.sendVoiceInteraction({
        audio_base64: base64Audio,
        text: spokenText || undefined,
        language: state.snapshot?.settings.language === "auto" ? activeMicLang : state.snapshot?.settings.language,
      });

      speechTranscriptRef.current = "";
      setLiveTranscript("");
      hasSpokenInTurnRef.current = false;

      if (resp && resp.assistant_message) {
        void playAssistantAudio(resp.assistant_message);
      } else if (isLiveModeRef.current) {
        setTimeout(() => {
          if (isLiveModeRef.current && !isListeningRef.current && !state.busy) {
            void handlePttStart();
          }
        }, 600);
      }
    } catch {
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
      setIsLiveMode(false);
      isLiveModeRef.current = false;
      if (liveSilenceTimerRef.current) {
        clearTimeout(liveSilenceTimerRef.current);
        liveSilenceTimerRef.current = null;
      }
      hasSpokenInTurnRef.current = false;
      if (isListeningRef.current) {
        isListeningRef.current = false;
        stopLevelMeter();
        stopSpeechRecognition();
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
        state.setRingLevel(0);
      }
    } else {
      if (!state.connected || !state.snapshot?.voice?.owner_enrolled || state.busy) return;
      setIsLiveMode(true);
      isLiveModeRef.current = true;
      hasSpokenInTurnRef.current = false;
      if (!isListeningRef.current) {
        await handlePttStart();
      }
    }
  };

  const handlePointerDown = () => {
    if (state.busy || !state.snapshot?.voice?.owner_enrolled || !state.connected) return;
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
    if (!state.connected || state.busy || !state.snapshot?.voice?.owner_enrolled) return;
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
      ? state.snapshot?.voice?.owner_enrolled
        ? "VOICE READY"
        : "SETUP NEEDED"
      : "SERVICE OFFLINE";

  return (
    <div className="dashboard">
      <section className="assistant-stage">
        <div className="greeting">
          <h1>
            Welcome back, <span>Adib.</span>
          </h1>
          <p>Your voice. Your workspace.</p>
        </div>
        <AgentVisualization
          label={voiceLabel}
          reduced={state.snapshot?.settings.reduced_motion ?? false}
          level={state.ringLevel}
          state={state.ringState}
          spectrumData={spectrumData}
          forceMode="core"
        />
        <div className="circuit-hud-bar" role="toolbar" aria-label="HUD circuit controls">
          <button
            type="button"
            className="circuit-hud-btn"
            onClick={() => setShowMemoryModal(true)}
            title="Open Adib Core Memory Profile"
          >
            <Brain size={14} style={{ color: "#38bdf8" }} />
            <span>Memory</span>
          </button>
          <button
            type="button"
            className="circuit-hud-btn"
            onClick={() => setShowSkillsModal(true)}
            title="Open Custom Skills Manager"
          >
            <BookOpen size={14} style={{ color: "#fb923c" }} />
            <span>Skills</span>
          </button>
          <button
            type="button"
            className={`circuit-hud-btn ${showCameraModal ? "active" : ""}`}
            onClick={() => void handleToggleCamera()}
            title="Live Camera Vision Feed"
          >
            <Camera size={14} style={{ color: "#38bdf8" }} />
            <span>{showCameraModal ? "Camera On" : "Camera"}</span>
          </button>
          <button
            type="button"
            className="circuit-hud-btn"
            onClick={() => void handleAnalyzeScreen()}
            disabled={isScreenAnalyzing}
            title="Analyze Current Desktop Screen & Active Window"
          >
            <Monitor size={14} style={{ color: "#a78bfa" }} />
            <span>{isScreenAnalyzing ? "Analyzing Screen..." : "Screen Vision"}</span>
          </button>
          <button
            type="button"
            className="circuit-hud-btn"
            onClick={() => {
              const nextGender = state.snapshot?.settings.voice_gender === "female" ? "male" : "female";
              void state.save({ voice_gender: nextGender });
            }}
            title={`Current Voice: ${state.snapshot?.settings.voice_gender === "female" ? "Rashmi / Heart" : "Tapan / Puck"}. Click to toggle.`}
          >
            <Volume2 size={14} style={{ color: "#4ade80" }} />
            <span>{state.snapshot?.settings.voice_gender === "female" ? "Female Voice" : "Male Voice"}</span>
          </button>
          <button
            type="button"
            className="circuit-hud-btn terminate-btn"
            onClick={() => void handleTerminate()}
            title="Emergency Stop: Halt speech, cancel running tasks, and mute mic"
          >
            <StopCircle size={14} style={{ color: "#f87171" }} />
            <span>Terminate</span>
          </button>
        </div>
        <div className="stage-caption">
          <div className="stage-status-badge">
            <i
              className={`dot ${
                state.connected
                  ? state.snapshot?.voice?.owner_enrolled
                    ? "green"
                    : "amber"
                  : "red"
              }`}
            />
            <span className="stage-state">
              {state.loading
                ? "Connecting to your local service"
                : !state.connected
                  ? "Backend offline"
                  : !state.snapshot?.voice?.owner_enrolled
                    ? "Set up your voice"
                    : state.ringState === "listening"
                      ? liveTranscript
                        ? `“${liveTranscript}”`
                        : (activeMicLang === "bn" || state.snapshot?.settings.language === "bn")
                          ? "আপনার কণ্ঠ শুনছি... বাংলায় বলুন"
                          : "Listening to your voice..."
                      : state.ringState === "verifying"
                        ? "Verifying speaker identity..."
                        : state.ringState === "thinking"
                          ? "Processing request..."
                          : state.ringState === "speaking"
                            ? "Assistant speaking..."
                            : (activeMicLang === "bn" || state.snapshot?.settings.language === "bn")
                              ? "বাংলা কণ্ঠ নির্দেশ প্রস্তুত"
                              : "Voice command intake ready"}
            </span>
          </div>

          <div className="ptt-wrapper">
            <button
              type="button"
              className={`live-mode-toggle ${isLiveMode ? "active" : ""}`}
              disabled={
                !state.connected ||
                !state.snapshot?.voice?.owner_enrolled ||
                state.busy
              }
              onClick={() => void toggleLiveMode()}
              title={
                isLiveMode
                  ? "লাইভ মোড বন্ধ করতে ক্লিক করুন"
                  : "Gemini-র মতো হাত ছাড়া নিরবচ্ছিন্ন কথা বলতে লাইভ মোড চালু করুন"
              }
              aria-label="Toggle Live Conversation Mode"
            >
              {isLiveMode ? (
                <>
                  <span className="live-pulse-dot" />
                  <Radio size={14} className="mic-active" />
                  <span>লাইভ মোড চালু (Gemini Live)</span>
                </>
              ) : (
                <>
                  <Sparkles size={14} style={{ color: "#38bdf8" }} />
                  <span>লাইভ মোড (ক্লিক ছাড়া কথা বলুন)</span>
                </>
              )}
            </button>

            <button
              type="button"
              className={`ptt-button ${state.ringState}`}
              disabled={
                !state.connected ||
                !state.snapshot?.voice?.owner_enrolled ||
                state.busy
              }
              onPointerDown={handlePointerDown}
              onPointerUp={handlePointerUp}
              onClick={handleClick}
              aria-label={
                !state.connected
                  ? "Push to talk offline"
                  : !state.snapshot?.voice?.owner_enrolled
                    ? "Push to talk requires voice enrollment"
                    : "Push to talk"
              }
            >
              <Mic
                size={18}
                className={state.ringState === "listening" ? "mic-active" : ""}
              />
              <span>
                {state.ringState === "listening"
                  ? liveTranscript
                    ? `“${liveTranscript.slice(0, 28)}${liveTranscript.length > 28 ? "…" : ""}”`
                    : isLiveMode
                      ? "লাইভ শুনছি… কথা শেষ হলে নিজে থেকেই উত্তর দেবে"
                      : (activeMicLang === "bn" || state.snapshot?.settings.language === "bn")
                        ? "বাংলায় শুনছি… কথা বলুন"
                        : "Listening… Click or release to send"
                  : state.ringState === "verifying"
                    ? "Verifying owner..."
                    : state.ringState === "thinking"
                      ? "Processing request..."
                      : state.ringState === "speaking"
                        ? "Assistant speaking..."
                        : isLiveMode
                          ? "লাইভ মোড সক্রিয় — বলুন"
                          : (activeMicLang === "bn" || state.snapshot?.settings.language === "bn")
                            ? "ধরে রাখুন বা ক্লিক করে বাংলায় বলুন"
                            : "Hold or Click to Speak"}
              </span>
            </button>
          </div>

          <div className="speech-lang-bar" role="group" aria-label="Speech recognition language mode">
            <button
              type="button"
              className={`speech-lang-btn ${state.snapshot?.settings.language === "bn" || (state.snapshot?.settings.language === "auto" && activeMicLang === "bn") ? "active" : ""}`}
              onClick={() => {
                setActiveMicLang("bn");
                void state.save({ language: "bn" });
              }}
              title="বাংলা ভাষা (bn-BD) — গুগল স্পিচ মডেল দিয়ে নির্ভুল বাংলা রিকগনিশন"
              aria-label="বাংলা মোড"
            >
              <span className="flag">🇧🇩</span>
              <span>বাংলা</span>
            </button>
            <button
              type="button"
              className={`speech-lang-btn ${state.snapshot?.settings.language === "en" || (state.snapshot?.settings.language === "auto" && activeMicLang === "en") ? "active" : ""}`}
              onClick={() => {
                setActiveMicLang("en");
                void state.save({ language: "en" });
              }}
              title="English Mode (en-US) — Optimized for English speech"
              aria-label="English mode"
            >
              <span className="flag">🇺🇸</span>
              <span>English</span>
            </button>
            <button
              type="button"
              className={`speech-lang-btn ${state.snapshot?.settings.language === "auto" ? "active" : ""}`}
              onClick={() => {
                void state.save({ language: "auto" });
              }}
              title="Auto Language — স্বয়ংক্রিয় ভাষা ট্র্যাকিং"
              aria-label="Auto language mode"
            >
              <Globe2 size={12} />
              <span>Auto</span>
            </button>
          </div>

          <p className="lang-hint">
            {(activeMicLang === "bn" || state.snapshot?.settings.language === "bn")
              ? "বাংলা স্পিচ সক্রিয় (bn-BD): বাংলায় স্পষ্ট করে বলুন"
              : "English speech active (en-US): Speak clearly in English"}
          </p>

          <div className="cockpit-telemetry-strip">
            <div
              className="telemetry-target-chip"
              title={activeWindow?.title || "Tracking active Windows application"}
            >
              <span className="target-pill">TARGET</span>
              <span className="target-title">
                {activeWindow?.title && activeWindow.title !== "None"
                  ? `${activeWindow.process_name ? `[${activeWindow.process_name}] ` : ""}${activeWindow.title}`
                  : "Desktop Focus Active"}
              </span>
            </div>

            {metrics?.cpu && metrics?.ram && (
              <>
                <div className="telemetry-divider" />
                <div className="telemetry-hardware-chips">
                  <span className="chip-metric"><b>CPU</b> {metrics.cpu.percent ?? 0}%</span>
                  <span className="chip-metric"><b>RAM</b> {metrics.ram.used_gb ?? 0}/{metrics.ram.total_gb ?? 0}GB</span>
                  <span className="chip-metric">
                    <b>GPU</b> {metrics.gpu ? `${metrics.gpu.utilization_percent ?? 0}%` : "RTX 4060"}
                  </span>
                  {metrics.battery && (
                    <span className="chip-metric">
                      <b>PWR</b> {metrics.battery.percent ?? 100}%{metrics.battery.power_plugged ? "⚡" : "🔋"}
                    </span>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </section>
      <aside className="mission-panel">
        <section className="mission-control-section">
          <div className="panel-title">
            <h2>MISSION CONTROL</h2>
            <span className="subtle-tag">
              {state.snapshot?.tasks.length ?? 0} TASKS
            </span>
          </div>
          {state.snapshot?.tasks.length ? (
            state.snapshot.tasks.slice(0, 3).map((task) => (
              <button
                key={task.id}
                className="mission-item"
                onClick={() => navigate("Activity")}
              >
                <CircleCheck size={20} />
                <span>
                  {task.title}
                  <small>{task.stage}</small>
                </span>
                <ArrowUpRight size={15} />
              </button>
            ))
          ) : (
            <div className="mission-compact-card">
              <CircleCheck size={16} style={{ color: "#44dce2", flexShrink: 0 }} />
              <div>
                <h4>All clear.</h4>
                <small>No tasks running. Workspace ready.</small>
              </div>
            </div>
          )}
          <button className="setup-card" onClick={() => navigate("Settings")}>
            <LockKeyhole size={16} />
            <span>
              Owner voice setup
              <small>
                {state.snapshot?.voice?.owner_enrolled
                  ? "Voice Profile Active ✓"
                  : "Enrollment required"}
              </small>
            </span>
            <ArrowUpRight size={14} />
          </button>
        </section>

        <section className="conversation-panel">
          <div className="conversation-header-row">
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <h2>CONVERSATION</h2>
              {state.snapshot?.conversation && state.snapshot.conversation.length > 0 && (
                <span className="turns-pill mono" style={{ fontSize: "10px", color: "var(--cyan)", background: "rgba(0, 240, 255, 0.1)", padding: "2px 6px", borderRadius: "4px", border: "1px solid rgba(0, 240, 255, 0.25)" }}>
                  {state.snapshot.conversation.length} TURNS
                </span>
              )}
            </div>
            {state.snapshot?.conversation &&
            state.snapshot.conversation.length > 0 &&
            activeConvTab === "VOICE" && (
              <button
                type="button"
                className="clear-history-button"
                onClick={() => void state.clearConversation()}
                title="Clear conversation history"
                aria-label="Clear conversation history"
              >
                <Trash2 size={12} />
                <span>Clear</span>
              </button>
            )}
          </div>

          <div className="conversation-subtabs">
            <button
              type="button"
              className={`conv-subtab-btn ${activeConvTab === "VOICE" ? "active" : ""}`}
              onClick={() => setActiveConvTab("VOICE")}
            >
              VOICE
            </button>
            <button
              type="button"
              className={`conv-subtab-btn ${activeConvTab === "AGENT" ? "active" : ""}`}
              onClick={() => setActiveConvTab("AGENT")}
            >
              AGENT
            </button>
            <button
              type="button"
              className={`conv-subtab-btn ${activeConvTab === "NOTES" ? "active" : ""}`}
              onClick={() => setActiveConvTab("NOTES")}
            >
              NOTES
            </button>
          </div>

          {activeConvTab === "VOICE" ? (
            state.snapshot?.conversation &&
            state.snapshot.conversation.length > 0 ? (
              <div
                className="conversation-scroll"
                role="log"
                aria-label="Conversation history"
              >
                {state.snapshot.conversation.map((msg, index) => (
                  <div
                    key={msg.id || index}
                    className={`conversation-item ${msg.role}`}
                  >
                    <div className="conversation-item-header">
                      <span className="role-tag">
                        {msg.role === "owner" ? (
                          <>
                            <LockKeyhole size={11} />
                            {msg.verified ? "VERIFIED OWNER" : "UNVERIFIED"}
                          </>
                        ) : (
                          "ADIX"
                        )}
                      </span>
                      {msg.language && (
                        <span className="lang-pill">
                          {msg.language.toUpperCase()}
                        </span>
                      )}
                      {msg.role === "assistant" && (
                        <button
                          type="button"
                          className="play-audio-button"
                          onClick={() => void playAssistantAudio(msg)}
                          title="Play audio response"
                          aria-label="Play audio response"
                        >
                          <Volume2 size={13} />
                        </button>
                      )}
                    </div>

                    {msg.modules && msg.modules.length > 0 && (
                      <div className="module-chips-tray">
                        {msg.modules.map((mod, i) => (
                          <div key={i} className="action-module-chip">
                            <span className="module-dot" />
                            <span className="module-name">
                              Module: <code>{mod.name}</code>
                            </span>
                            <span className="module-dur">&gt;_ {mod.duration_s?.toFixed(1) ?? "1.0"}s &gt;</span>
                          </div>
                        ))}
                      </div>
                    )}

                    <p className="conversation-text">{msg.text}</p>
                  </div>
                ))}
              </div>
            ) : (
              <div className="conversation-empty">
                <span className="assistant-avatar">A</span>
                <p>
                  Once your voice is set up, your verified requests and ADIX
                  responses will appear here.
                </p>
              </div>
            )
          ) : activeConvTab === "AGENT" ? (
            <div className="agent-transcript-box">
              <h4>[Hermes Memory Curator & Agent Swarm]</h4>
              <p style={{ color: "#71717a", marginBottom: "10px", fontSize: "11px" }}>
                Active workers continually evaluate sessions and curate durable facts into Core Memory.
              </p>
              <div>
                <div className="agent-resident-card">
                  <span><strong>Alice</strong> · Web Research Specialist</span>
                  <span style={{ color: "#4ade80", fontSize: "10px", fontWeight: 700 }}>ONLINE</span>
                </div>
                <div className="agent-resident-card">
                  <span><strong>Bob</strong> · Desktop & File Automation</span>
                  <span style={{ color: "#4ade80", fontSize: "10px", fontWeight: 700 }}>ONLINE</span>
                </div>
                <div className="agent-resident-card">
                  <span><strong>Carol</strong> · Hermes Memory Curator</span>
                  <span style={{ color: "#38bdf8", fontSize: "10px", fontWeight: 700 }}>ACTIVE</span>
                </div>
                <div className="agent-resident-card">
                  <span><strong>Dave</strong> · Software & Code Builder</span>
                  <span style={{ color: "#4ade80", fontSize: "10px", fontWeight: 700 }}>ONLINE</span>
                </div>
              </div>
            </div>
          ) : (
            <div className="agent-transcript-box">
              <h4>[Active Notes & Briefings]</h4>
              <p style={{ color: "#71717a", marginBottom: "10px", fontSize: "11px" }}>
                Generated documents, morning briefings, and persistent workspace notes.
              </p>
              <div className="agent-resident-card">
                <div>
                  <strong style={{ color: "#38bdf8" }}>Daily Morning Briefing</strong>
                  <div style={{ fontSize: "10px", color: "#94a3b8" }}>Weather, workstation health & pending tasks.</div>
                </div>
                <span style={{ fontSize: "10px", color: "#64748b" }}>Ready</span>
              </div>
              <div className="agent-resident-card" style={{ marginTop: "6px" }}>
                <div>
                  <strong style={{ color: "#fb923c" }}>Workspace Tasks & Schedule</strong>
                  <div style={{ fontSize: "10px", color: "#94a3b8" }}>Personal schedule and desktop productivity.</div>
                </div>
                <span style={{ fontSize: "10px", color: "#64748b" }}>Synced</span>
              </div>
            </div>
          )}
        </section>

        <div className="mission-panel-footer">
          <div className="privacy-caption">
            <LockKeyhole size={12} />
            <span>Only verified requests are retained.</span>
          </div>
          <button className="readiness-link" onClick={() => navigate("Settings")}>
            <Settings2 size={14} />
            <span>Local model & tool readiness</span>
            <ArrowUpRight size={13} />
          </button>
        </div>
      </aside>

      {/* --- Core Memory Modal (Stonic Style) --- */}
      {showMemoryModal && (
        <div className="hud-modal-overlay" onClick={() => setShowMemoryModal(false)}>
          <div className="hud-modal-content" onClick={(e) => e.stopPropagation()}>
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
          <div className="hud-modal-content" onClick={(e) => e.stopPropagation()}>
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
