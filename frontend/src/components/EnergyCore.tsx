import { useEffect, useState, type CSSProperties } from "react";
import { VoiceRing } from "./VoiceRing";
import "./energyCore.css";

type EnergyCoreProps = {
  persona: "adex" | "mimi";
  label: string;
  state: string;
  level: number;
  spectrumData?: number[];
  reduced: boolean;
};

function visualState(state: string): string {
  const normalized = state.toLowerCase();
  if (normalized === "understanding") return "verifying";
  if (normalized === "idle") return "mic_off";
  return normalized;
}

/** Portrait-free presentation of the existing live SVG Core; it owns no audio. */
export function EnergyCore({ persona, label, state, level, spectrumData, reduced }: EnergyCoreProps) {
  const [systemReduced, setSystemReduced] = useState(() =>
    typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [hidden, setHidden] = useState(() => document.hidden);
  useEffect(() => {
    const onVisibility = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", onVisibility);
    const query = typeof matchMedia === "function" ? matchMedia("(prefers-reduced-motion: reduce)") : null;
    const onMotion = () => setSystemReduced(query?.matches ?? false);
    query?.addEventListener("change", onMotion);
    onMotion();
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      query?.removeEventListener("change", onMotion);
    };
  }, []);
  const motionReduced = reduced || systemReduced;
  const activity = visualState(state);
  const measured = activity === "speaking" || activity === "listening";
  const safeLevel = measured && Number.isFinite(level) ? Math.min(1, Math.max(0, level)) : 0;
  const spectrum = measured ? spectrumData?.slice(0, 24).map(value => Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : 0) : undefined;
  return <section
    className="energy-core"
    data-persona={persona}
    data-state={activity}
    data-motion={motionReduced ? "reduced" : "full"}
    data-paused={hidden ? "true" : "false"}
    aria-label={`${persona.toUpperCase()} live energy Core`}
    style={{ "--core-level": String(safeLevel) } as CSSProperties}
  >
    <div className="energy-aura" aria-hidden="true" />
    <div className="energy-orbit energy-orbit-one" aria-hidden="true" />
    <div className="energy-orbit energy-orbit-gold" aria-hidden="true" />
    <div className="energy-particle-field" aria-hidden="true">
      {Array.from({ length: 18 }, (_, index) => <i key={index} style={{ "--particle-angle": `${index * 137.508}deg`, "--particle-delay": `${index * -0.73}s` } as CSSProperties} />)}
    </div>
    <VoiceRing persona={persona} compact label={label} reduced={motionReduced} state={activity} level={safeLevel} spectrumData={spectrum} />
    <div className="energy-horizon" aria-hidden="true" />
  </section>;
}
