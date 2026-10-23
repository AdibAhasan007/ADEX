import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { VoiceRing } from "./VoiceRing";
import type { ParticleScene } from "../visualization/ParticleScene";
import type { VisualMode } from "../visualization/avatarGeometry";
import "../visualization/visualization.css";

const MODES: VisualMode[] = ["core", "female", "male"];
const STORAGE_KEY = "adix.visual-mode.v1";

function savedMode(): VisualMode {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return MODES.includes(saved as VisualMode) ? (saved as VisualMode) : "core";
  } catch {
    return "core";
  }
}

function useReducedMotion(preferred: boolean) {
  const [systemReduced, setSystemReduced] = useState(
    () =>
      typeof matchMedia === "function" &&
      matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const query = matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setSystemReduced(query.matches);
    query.addEventListener("change", update);
    update();
    return () => query.removeEventListener("change", update);
  }, []);
  return preferred || systemReduced;
}

/** Visual choice is independent of TTS and persists only in this browser/WebView. */
export function AgentVisualization({
  label,
  reduced,
  level = 0,
  state = "mic_off",
  spectrumData,
  transitionDurationMs = 1200,
  forceMode,
}: {
  label: string;
  reduced: boolean;
  level?: number;
  state?: string;
  spectrumData?: number[];
  transitionDurationMs?: number;
  forceMode?: VisualMode;
}) {
  const [mode, setMode] = useState<VisualMode>(forceMode ? () => forceMode : savedMode);
  const [requested3D, setRequested3D] = useState(mode !== "core");
  const [renderError, setRenderError] = useState("");
  const [storageError, setStorageError] = useState(false);
  const [ready, setReady] = useState(false);
  const [rendererAttempt, setRendererAttempt] = useState(0);
  const hostRef = useRef<HTMLDivElement>(null);
  const coreRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<ParticleScene | null>(null);
  const buttonRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const reducedMotion = useReducedMotion(reduced);
  const latest = useRef({
    mode,
    reducedMotion,
    state,
    level,
    transitionDurationMs,
  });
  latest.current = { mode, reducedMotion, state, level, transitionDurationMs };

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, mode);
      setStorageError(false);
    } catch {
      setStorageError(true);
    }
  }, [mode]);

  useEffect(() => {
    if (!requested3D) return;
    let disposed = false;
    // Loading Three on the first avatar request keeps the original CORE startup lightweight.
    void import("../visualization/ParticleScene")
      .then(({ ParticleScene: Scene }) => {
        if (disposed || !hostRef.current) return;
        const fail = (message: string) => {
          if (disposed) return;
          setRenderError(message || "WebGL unavailable");
          setReady(false);
          if (coreRef.current) coreRef.current.style.opacity = "1";
        };
        try {
          const scene = new Scene(hostRef.current, {
            mode: "core",
            reducedMotion: latest.current.reducedMotion,
            durationMs: latest.current.transitionDurationMs,
            onCoreVisibility: (visibility) => {
              if (coreRef.current)
                coreRef.current.style.opacity = String(visibility);
            },
            onError: fail,
            onReady: () => {
              if (!disposed) {
                setRenderError("");
                setReady(true);
              }
            },
          });
          sceneRef.current = scene;
          scene.setReducedMotion(latest.current.reducedMotion);
          scene.setActivity(latest.current.state, latest.current.level);
          scene.setMode(latest.current.mode);
        } catch (error) {
          sceneRef.current?.dispose();
          sceneRef.current = null;
          fail(error instanceof Error ? error.message : "WebGL unavailable");
        }
      })
      .catch((error: unknown) => {
        if (!disposed)
          setRenderError(
            error instanceof Error ? error.message : "3D module could not load",
          );
      });
    return () => {
      disposed = true;
      sceneRef.current?.dispose();
      sceneRef.current = null;
    };
  }, [requested3D, rendererAttempt]);

  useEffect(() => {
    sceneRef.current?.setMode(mode);
  }, [mode]);
  useEffect(() => {
    sceneRef.current?.setActivity(state, level);
  }, [state, level]);
  useEffect(() => {
    sceneRef.current?.setReducedMotion(reducedMotion);
  }, [reducedMotion]);
  useEffect(() => {
    sceneRef.current?.setDuration(transitionDurationMs);
  }, [transitionDurationMs]);

  function retryRenderer() {
    setRenderError("");
    setReady(false);
    if (coreRef.current) coreRef.current.style.opacity = "1";
    setRendererAttempt((attempt) => attempt + 1);
  }

  function choose(next: VisualMode) {
    setMode(next);
    if (next !== "core") {
      setRequested3D(true);
      if (renderError) retryRenderer();
    }
  }

  function navigateModes(event: KeyboardEvent<HTMLDivElement>) {
    const current = MODES.indexOf(mode);
    let next = current;
    if (event.key === "ArrowRight" || event.key === "ArrowDown")
      next = (current + 1) % 3;
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp")
      next = (current + 2) % 3;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = 2;
    else return;
    event.preventDefault();
    choose(MODES[next]);
    buttonRefs.current[next]?.focus();
  }

  const status =
    state === "listening"
      ? "LISTENING"
      : state === "thinking"
        ? "THINKING"
        : state === "verifying"
          ? "VERIFYING VOICE"
          : state === "speaking"
            ? "SPEAKING"
            : state === "armed"
              ? "READY"
              : label;

  return (
    <section
      className={`agent-visualization ${reducedMotion ? "visual-motion-reduced" : ""}`}
      data-mode={mode}
      data-state={state}
      aria-label="ADIX visualization"
    >
      <div className="avatar-viewport">
        <div
          className="avatar-core-layer"
          ref={coreRef}
          aria-hidden={mode !== "core" && ready && !renderError}
        >
          <VoiceRing
            label={label}
            reduced={reducedMotion}
            level={level}
            state={state}
            spectrumData={spectrumData}
          />
        </div>
        {/* Photorealistic Cyber Hologram Presentation Layer (Picture 2 Likeness) */}
        {mode !== "core" && (
          <div
            className={`avatar-hologram-stage ${ready && !renderError ? "visible" : "loading"} mode-${mode}`}
          >
            <div className="hologram-halo-ring" aria-hidden="true" />
            <div className="avatar-portrait-frame">
              <img
                src={
                  mode === "female"
                    ? "/avatars/female-avatar-body.png"
                    : "/avatars/male-avatar-body.png"
                }
                alt={`ADIX ${mode.toUpperCase()} Hologram`}
                className={`avatar-portrait-img ${state === "speaking" ? "speaking-active" : ""}`}
                style={{
                  filter: `drop-shadow(0 0 ${16 + (level || 0) * 36}px rgba(0, 229, 255, ${0.5 + (level || 0) * 0.45})) brightness(${1 + (level || 0) * 0.25})`,
                  transform: `scale(${1 + (level || 0) * 0.025})`,
                }}
              />
              <div className="avatar-stardust-glow" aria-hidden="true" />
              <div className="avatar-scanline-beam" aria-hidden="true" />
            </div>
            <div className="hologram-floor-ring" aria-hidden="true" />
          </div>
        )}

        {/* Real 3D GPU Particle Constellation Overlay (Thousands of Live Moving Dots) */}
        <div
          className="avatar-particle-host"
          ref={hostRef}
          aria-hidden="true"
        />

        {mode !== "core" && ready && !renderError && (
          <div className="avatar-state-caption">
            <span className="avatar-identity">
              ADIX <span>HOLOGRAM</span>
            </span>
            <span className="avatar-state">
              <i aria-hidden="true" />
              {status}
            </span>
          </div>
        )}
        {mode !== "core" && !ready && !renderError && (
          <span className="avatar-loading" role="status">
            Preparing hologram…
          </span>
        )}
      </div>
      <div
        className="visual-mode-selector"
        role="radiogroup"
        aria-label="Visualization mode"
        onKeyDown={navigateModes}
      >
        <span
          className="visual-mode-indicator"
          aria-hidden="true"
          style={{ transform: `translateX(${MODES.indexOf(mode) * 100}%)` }}
        />
        {MODES.map((item, index) => (
          <button
            type="button"
            role="radio"
            key={item}
            aria-checked={mode === item}
            tabIndex={mode === item ? 0 : -1}
            ref={(node) => {
              buttonRefs.current[index] = node;
            }}
            onClick={() => choose(item)}
          >
            {item === "core" ? (
              <svg className="mode-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="3" />
                <ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(30 12 12)" />
                <ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(-30 12 12)" />
              </svg>
            ) : item === "female" ? (
              <svg className="mode-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" />
                <path d="M6 21v-2a6 6 0 0 1 12 0v2" />
                <path d="M8 9c0 4 1.5 6 4 6s4-2 4-6" />
              </svg>
            ) : (
              <svg className="mode-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
                <circle cx="12" cy="7" r="4" />
              </svg>
            )}
            <span>{item.toUpperCase()}</span>
          </button>
        ))}
      </div>
      {renderError && mode !== "core" && (
        <div className="avatar-render-notice">
          <p role="status">
            3D visualization unavailable. CORE remains available.
          </p>
          <button
            className="button ghost compact"
            type="button"
            onClick={retryRenderer}
          >
            Retry 3D
          </button>
        </div>
      )}
      {storageError && (
        <p className="avatar-render-notice" role="status">
          Visual mode works, but this browser could not remember it.
        </p>
      )}
    </section>
  );
}
