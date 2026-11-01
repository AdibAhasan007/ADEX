import { useState, useRef, useEffect } from "react";
import {
  Mic,
  MicOff,
  Square,
  X,
  Minimize2,
  Pin,
  Sparkles,
  Keyboard,
  Target,
} from "lucide-react";
import { api } from "../api";
import { VoiceRing } from "./VoiceRing";
import type { AdixState } from "../useAdix";
import type { ActiveWindowInfo } from "../types";

interface Props {
  state: AdixState;
  visible: boolean;
  onClose: () => void;
}

export function FloatingOverlay({ state, visible, onClose }: Props) {
  const [mode, setMode] = useState<"compact_orb" | "voice_hud">("compact_orb");
  const [position, setPosition] = useState({ x: 28, y: 80 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragOffset, setDragOffset] = useState({ x: 0, y: 0 });
  const [activeWindow, setActiveWindow] = useState<ActiveWindowInfo | null>(null);
  const [pinned, setPinned] = useState(true);
  const dictationActive = false;

  const containerRef = useRef<HTMLDivElement>(null);

  // Poll active foreground window when HUD is expanded
  useEffect(() => {
    if (!visible || mode !== "voice_hud") return;
    let mounted = true;
    const fetchActive = async () => {
      try {
        const info = await api.getActiveWindow();
        if (mounted && info.supported) {
          setActiveWindow(info);
        }
      } catch {
        // Desktop window inspection optional fallback
      }
    };
    fetchActive();
    const interval = setInterval(fetchActive, 2500);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, [visible, mode]);

  // Handle Dragging
  const handleMouseDown = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest("button") || (e.target as HTMLElement).closest("input")) {
      return;
    }
    setIsDragging(true);
    setDragOffset({
      x: e.clientX - position.x,
      y: e.clientY - position.y,
    });
  };

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      if (!isDragging) return;
      const newX = Math.max(10, Math.min(window.innerWidth - 120, e.clientX - dragOffset.x));
      const newY = Math.max(10, Math.min(window.innerHeight - 120, e.clientY - dragOffset.y));
      setPosition({ x: newX, y: newY });
    };

    const handleMouseUp = () => {
      if (isDragging) {
        setIsDragging(false);
      }
    };

    if (isDragging) {
      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
    }
    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
    };
  }, [isDragging, dragOffset]);

  // This overlay has no trusted microphone-to-utterance implementation yet.
  const isListening = false;
  const isVerifying = false;

  if (!visible) return null;


  return (
    <div
      ref={containerRef}
      className={`adix-floating-overlay ${mode} ${isDragging ? "dragging" : ""}`}
      style={{
        left: `${position.x}px`,
        top: `${position.y}px`,
        position: "fixed",
        zIndex: 9999,
      }}
      onMouseDown={handleMouseDown}
      role="region"
      aria-label="ADIX Floating Assistant Overlay"
    >
      {mode === "compact_orb" ? (
        <div className="overlay-orb-card" title="ADIX Assistant · Click to Expand">
          <button
            className="orb-button"
            onClick={() => setMode("voice_hud")}
            aria-label="Expand ADIX Voice HUD"
          >
            <div className="orb-ring-halo">
              <VoiceRing
                label="ADIX"
                reduced={state.snapshot?.settings.reduced_motion ?? false}
                level={state.ringLevel}
                state={state.ringState}
              />
            </div>
            <div className="orb-center-tag">
              <Sparkles size={14} className="orb-sparkle-icon" />
            </div>
          </button>
          <button
            className="orb-close-tiny"
            onClick={onClose}
            aria-label="Close Floating Overlay"
            title="Hide Overlay"
          >
            <X size={12} />
          </button>
        </div>
      ) : (
        <div className="overlay-hud-card">
          <header className="hud-header">
            <div className="hud-title-wrap">
              <span className="hud-dot" />
              <span className="hud-title">ADIX FLOATING HUD</span>
            </div>
            <div className="hud-controls">
              <button
                className={`hud-icon-btn ${pinned ? "active" : ""}`}
                onClick={() => setPinned(!pinned)}
                title={pinned ? "Pinned to Top" : "Pin Overlay"}
                aria-label="Toggle Pin"
              >
                <Pin size={13} />
              </button>
              <button
                className="hud-icon-btn"
                onClick={() => setMode("compact_orb")}
                title="Minimize to Compact Orb"
                aria-label="Minimize to Orb"
              >
                <Minimize2 size={13} />
              </button>
              <button
                className="hud-icon-btn close"
                onClick={onClose}
                title="Hide Overlay"
                aria-label="Close Overlay"
              >
                <X size={13} />
              </button>
            </div>
          </header>

          <div className="hud-body">
            {/* Target Windows Application Badge */}
            {activeWindow && activeWindow.supported && (
              <div className="hud-target-dock" title={`PID: ${activeWindow.process_id}`}>
                <Target size={13} className="hud-target-icon" />
                <span className="hud-target-text">
                  Target: <b>{activeWindow.process_name || activeWindow.title.slice(0, 24)}</b>
                </span>
                <span className="hud-target-tag">FOCUS</span>
              </div>
            )}

            {/* Central Mini Reactive Ring */}
            <div className="hud-ring-center">
              <VoiceRing
                label="ADIX"
                reduced={state.snapshot?.settings.reduced_motion ?? false}
                level={state.ringLevel}
                state={state.ringState}
              />
              <span className="hud-status-badge">
                {isListening
                  ? "LISTENING…"
                  : isVerifying
                  ? "VERIFYING VOICE…"
                  : state.ringState.toUpperCase()}
              </span>
            </div>

            {/* Dictation Mode Toggle */}
            <div className="hud-dictation-bar">
              <button
                className={`hud-dictate-btn ${dictationActive ? "active" : ""}`}
                disabled
                title="Dictation requires trusted backend utterance authorization."
              >
                <Keyboard size={13} />
                <span>Dictation: {dictationActive ? "ACTIVE" : "STANDBY"}</span>
              </button>
            </div>

            {/* Controls Row */}
            <div className="hud-action-row">
              <button
                className={`button ${isListening ? "danger" : "primary"} hud-ptt-btn`}
                disabled
                title="Floating voice intake is unavailable. Use Dashboard after owner verification is ready."
                aria-label="Push to Talk Voice Intake"
              >
                {isListening ? <MicOff size={16} /> : <Mic size={16} />}
                <span>{isListening ? "Release to Send" : "Hold to Talk"}</span>
              </button>

              <button
                className="button quiet hud-stop-btn"
                onClick={() => void state.control("stop")}
                title="Emergency Physical Stop"
                aria-label="Emergency Stop"
              >
                <Square size={14} />
                <span>Stop</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
