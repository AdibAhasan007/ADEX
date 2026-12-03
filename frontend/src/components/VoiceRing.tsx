import { Brain, BrainCircuit, Cpu, LayoutGrid, Mic, PanelsTopLeft } from "lucide-react";
import { useId } from "react";

// Futuristic Sci-Fi AI Reactor Ring (exact HUD reticle architecture from Picture 1)
export function VoiceRing({
  label,
  reduced,
  level = 0,
  state = "mic_off",
  spectrumData,
  onActionClick,
  persona = "adex",
  compact = false,
}: {
  label: string;
  reduced: boolean;
  level?: number;
  state?: string;
  spectrumData?: number[];
  onActionClick?: (action: string) => void;
  persona?: "adex" | "mimi";
  compact?: boolean;
}) {
  const svgId = `voice-ring-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const clamped = Number.isFinite(level) ? Math.min(1, Math.max(0, level)) : 0;
  const audioActive = state === "listening" || state === "speaking";
  const measuredLevel = audioActive ? clamped : 0;
  // Scale responds smoothly to audio activity
  const scale = reduced
    ? 1
    : 1 + measuredLevel * 0.08;

  const activeLabel =
    state === "listening"
      ? "LISTENING"
      : state === "verifying"
        ? "UNDERSTANDING"
        : state === "thinking"
          ? "THINKING"
          : state === "speaking"
            ? "SPEAKING"
            : state === "failed" || state === "error"
              ? "ERROR"
              : state === "armed"
              ? "READY"
              : label;


  // Dynamic audio-reactive glow drop-shadow
  const glowDrop = reduced
    ? "drop-shadow(0 0 10px var(--persona-accent-soft, rgba(68, 220, 226, 0.35)))"
    : state === "thinking"
      ? "drop-shadow(0 0 22px var(--persona-accent, #00e5ff)) drop-shadow(0 0 8px var(--persona-gold, #f59e0b))"
      : state === "listening" || state === "speaking"
        ? `drop-shadow(0 0 ${12 + measuredLevel * 22}px var(--persona-accent, #00e5ff))`
        : state === "failed" || state === "error"
          ? "drop-shadow(0 0 16px rgba(255, 77, 79, 0.65))"
          : "drop-shadow(0 0 12px var(--persona-accent-soft, rgba(68, 220, 226, 0.35)))";

  return (
    <div
      className={`voice-universe ${reduced ? "motion-reduced" : ""} ${compact ? "voice-universe-compact" : ""} ring-state-${state}`}
    >
      <div className="star-field" aria-hidden="true" />
      <svg
        className="ring-geometry"
        viewBox="0 0 600 600"
        fill="none"
        aria-hidden="true"
        style={{
          transform: `scale(${scale})`,
          filter: glowDrop,
          transition: reduced ? "none" : "transform 0.08s ease-out, filter 0.15s ease-out",
        }}
      >
        <defs>
          {/* Radial glow for central reactor core */}
          <radialGradient id={`${svgId}-coreAura`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--persona-accent, #00e5ff)" stopOpacity="0.32" />
            <stop offset="60%" stopColor="var(--persona-bg, #08333c)" stopOpacity="0.18" />
            <stop offset="100%" stopColor="var(--persona-bg, #031015)" stopOpacity="0.02" />
          </radialGradient>

          <radialGradient id={`${svgId}-reactorChamber`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--persona-bg, #0d3640)" stopOpacity="0.4" />
            <stop offset="85%" stopColor="var(--persona-bg, #041217)" stopOpacity="0.1" />
            <stop offset="100%" stopColor="var(--persona-bg, #02090c)" stopOpacity="0" />
          </radialGradient>

          {/* Curved path for "CORE ALGORITHM" along upper-left quadrant */}
          <path
            id={`${svgId}-coreAlgoPath`}
            d="M 188 300 A 112 112 0 0 1 300 188"
          />

          {/* High-fidelity Neon Glow Filter */}
          <filter id={`${svgId}-neonGlow`} x="-25%" y="-25%" width="150%" height="150%">
            <feGaussianBlur stdDeviation="3.2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          <filter id={`${svgId}-coreFlare`} x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="6" result="blurWide" />
            <feGaussianBlur stdDeviation="2" result="blurCrisp" />
            <feMerge>
              <feMergeNode in="blurWide" />
              <feMergeNode in="blurCrisp" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* ==============================================================
            LAYER 0: HUD FRAME, CORNER RETICLES & CARDINAL CHEVRONS
            ============================================================== */}
        <g className="hud-chassis" opacity="0.88">
          {/* Corner target reticles */}
          <path d="M 36 60 H 58 M 36 60 V 38" stroke="var(--persona-accent-soft, #1d4c57)" strokeWidth="1.6" />
          <path d="M 564 60 H 542 M 564 60 V 38" stroke="var(--persona-accent-soft, #1d4c57)" strokeWidth="1.6" />
          <path d="M 36 540 H 58 M 36 540 V 562" stroke="var(--persona-accent-soft, #1d4c57)" strokeWidth="1.6" />
          <path d="M 564 540 H 542 M 564 540 V 562" stroke="var(--persona-accent-soft, #1d4c57)" strokeWidth="1.6" />

          {/* Corner tick dots */}
          <circle cx="36" cy="36" r="1.8" fill="var(--persona-accent, #44dce2)" opacity="0.6" />
          <circle cx="564" cy="36" r="1.8" fill="var(--persona-accent, #44dce2)" opacity="0.6" />
          <circle cx="36" cy="564" r="1.8" fill="var(--persona-accent, #44dce2)" opacity="0.6" />
          <circle cx="564" cy="564" r="1.8" fill="var(--persona-accent, #44dce2)" opacity="0.6" />

          {/* Cardinal direction chevrons in glowing amber matching reference video */}
          <path d="M 292 68 L 300 58 L 308 68" stroke="var(--persona-gold, #f59e0b)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 292 532 L 300 542 L 308 532" stroke="var(--persona-gold, #f59e0b)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 68 292 L 58 300 L 68 308" stroke="var(--persona-gold, #f59e0b)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 532 292 L 542 300 L 532 308" stroke="var(--persona-gold, #f59e0b)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />

          {/* Cardinal tick cluster along outer rim */}
          <circle cx="300" cy="78" r="2" fill="var(--persona-accent, #44dce2)" opacity="0.8" />
          <circle cx="300" cy="522" r="2" fill="var(--persona-accent, #44dce2)" opacity="0.8" />
          <circle cx="78" cy="300" r="2" fill="var(--persona-accent, #44dce2)" opacity="0.8" />
          <circle cx="522" cy="300" r="2" fill="var(--persona-accent, #44dce2)" opacity="0.8" />

          {/* Outer chassis perimeter bracket tracks */}
          <circle cx="300" cy="300" r="286" stroke="var(--persona-accent-soft, #102e37)" strokeWidth="1.2" strokeDasharray="4 8" />
          <circle cx="300" cy="300" r="278" stroke="var(--persona-accent-soft, #174450)" strokeWidth="1" strokeDasharray="32 14 8 14" opacity="0.6" />
        </g>

        {/* ==============================================================
            LAYER 1: OUTER GAUGE TICKS (ROTATES CLOCKWISE)
            ============================================================== */}
        <g className="hud-layer-outer-ticks">
          {Array.from({ length: 36 }, (_, i) => {
            const isMajor = i % 3 === 0;
            return (
              <line
                key={i}
                x1="300"
                y1={isMajor ? "22" : "26"}
                x2="300"
                y2="30"
                stroke={isMajor ? "var(--persona-accent, #44dce2)" : "var(--persona-accent-soft, #1a4a55)"}
                strokeWidth={isMajor ? "1.8" : "1"}
                strokeOpacity={isMajor ? 0.9 : 0.5}
                transform={`rotate(${i * 10} 300 300)`}
              />
            );
          })}
        </g>

        {/* ==============================================================
            LAYER 2: OUTER SEGMENTED CYAN ARCS & CHAMFER BLOCKS (ROTATES CW)
            ============================================================== */}
        <g className="hud-layer-outer-arcs">
          {/* Thick cyan solid curved block arc (bottom quadrant anchor) */}
          <circle
            cx="300"
            cy="300"
            r="260"
            stroke="var(--persona-accent, #00e5ff)"
            strokeWidth="9"
            strokeDasharray="95 1540"
            strokeLinecap="round"
            filter={`url(#${svgId}-neonGlow)`}
          />

          {/* Secondary bright segmented neon arcs */}
          <circle
            cx="300"
            cy="300"
            r="260"
            stroke="var(--persona-accent, #44dce2)"
            strokeWidth="3.2"
            strokeDasharray="160 35 45 35 90 1269"
            strokeLinecap="round"
            strokeOpacity="0.85"
          />

          {/* Subtle guide ring */}
          <circle cx="300" cy="300" r="260" stroke="var(--persona-accent-soft, #174450)" strokeWidth="1" strokeDasharray="2 12" />

          {/* Orbital node satellites at 45° and 225° */}
          <g transform="rotate(45 300 300)">
            <circle cx="300" cy="40" r="4.5" stroke="var(--persona-accent, #00e5ff)" strokeWidth="1.5" fill="var(--persona-bg, #061a20)" />
            <circle cx="300" cy="40" r="2" fill="var(--persona-accent, #00e5ff)" />
          </g>
          <g transform="rotate(225 300 300)">
            <circle cx="300" cy="40" r="4.5" stroke="var(--persona-accent, #00e5ff)" strokeWidth="1.5" fill="var(--persona-bg, #061a20)" />
            <circle cx="300" cy="40" r="2" fill="var(--persona-accent, #00e5ff)" />
          </g>
        </g>

        {/* ==============================================================
            LAYER 3: DIAGONAL HATCHED VENT ARCS (ROTATES COUNTER-CLOCKWISE)
            ============================================================== */}
        <g className="hud-layer-vents">
          {/* Slanted diagonal ventilation lines along the arc (top-right quadrant) */}
          {Array.from({ length: 14 }, (_, i) => {
            const angle = (25 + i * 3.8) * (Math.PI / 180);
            const r1 = 233;
            const r2 = 247;
            const x1 = 300 + Math.cos(angle) * r1;
            const y1 = 300 + Math.sin(angle) * r1;
            const x2 = 300 + Math.cos(angle + 0.045) * r2;
            const y2 = 300 + Math.sin(angle + 0.045) * r2;
            return (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="var(--persona-accent, #00e5ff)"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeOpacity={0.75 + (i % 3) * 0.12}
                filter={`url(#${svgId}-neonGlow)`}
              />
            );
          })}

          {/* Opposing counter-arc segment with dot clusters (bottom-left quadrant) */}
          <circle
            cx="300"
            cy="300"
            r="240"
            stroke="var(--persona-accent-soft, #27707e)"
            strokeWidth="3"
            strokeDasharray="140 1370"
            strokeDashoffset="-320"
            strokeLinecap="round"
          />
          <circle
            cx="300"
            cy="300"
            r="240"
            stroke="var(--persona-accent, #44dce2)"
            strokeWidth="2"
            strokeDasharray="60 1450"
            strokeDashoffset="-340"
            strokeLinecap="round"
          />
        </g>

        {/* ==============================================================
            LAYER 4: ORBITAL DOTTED BEAD TRACK (ROTATES COUNTER-CLOCKWISE)
            ============================================================== */}
        <g className="hud-layer-beads">
          <circle cx="300" cy="300" r="222" stroke="var(--persona-accent-soft, #133d47)" strokeWidth="1" strokeDasharray="3 6" />
          {Array.from({ length: 28 }, (_, i) => {
            const angle = (i * (360 / 28)) * (Math.PI / 180);
            const x = 300 + Math.cos(angle) * 222;
            const y = 300 + Math.sin(angle) * 222;
            const isFilled = i % 2 === 0;
            return (
              <circle
                key={i}
                cx={x}
                cy={y}
                r={isFilled ? 2.6 : 1.5}
                fill={isFilled ? "var(--persona-accent, #00e5ff)" : "none"}
                stroke="var(--persona-accent, #00e5ff)"
                strokeWidth="1.1"
                strokeOpacity={0.45 + (i % 4) * 0.18}
                fillOpacity={0.85}
              />
            );
          })}
        </g>

        {/* ==============================================================
            LAYER 5: PRECISION MEASUREMENT DIAL (ROTATES CLOCKWISE)
            ============================================================== */}
        <g className="hud-layer-dial-ticks">
          <circle cx="300" cy="300" r="204" stroke="var(--persona-accent-soft, #15444f)" strokeWidth="1" />
          {Array.from({ length: 60 }, (_, i) => {
            const isMajor = i % 5 === 0;
            return (
              <line
                key={i}
                x1="300"
                y1={isMajor ? "198" : "202"}
                x2="300"
                y2="208"
                stroke={isMajor ? "var(--persona-accent, #00e5ff)" : "var(--persona-accent-soft, #205d6a)"}
                strokeWidth={isMajor ? "1.9" : "1"}
                strokeOpacity={isMajor ? 0.95 : 0.6}
                transform={`rotate(${i * 6} 300 300)`}
              />
            );
          })}

          {/* Segmented caliper bracket */}
          <circle
            cx="300"
            cy="300"
            r="194"
            stroke="var(--persona-accent, #44dce2)"
            strokeWidth="2.5"
            strokeDasharray="80 30 25 30 95 959"
            strokeLinecap="round"
            strokeOpacity="0.75"
          />
        </g>

        {/* ==============================================================
            LAYER 6: INNER GLOWING CYAN ARC & CURVED "CORE ALGORITHM" (ROTATES CCW)
            ============================================================== */}
        <g className="hud-layer-inner-arc">
          {/* Main glowing cyan curved bar */}
          <circle
            cx="300"
            cy="300"
            r="178"
            stroke="var(--persona-accent, #00e5ff)"
            strokeWidth="4.5"
            strokeDasharray="145 974"
            strokeLinecap="round"
            filter={`url(#${svgId}-neonGlow)`}
          />

          {/* Opposing inner bracket */}
          <circle
            cx="300"
            cy="300"
            r="178"
            stroke="var(--persona-secondary, #38bdf8)"
            strokeWidth="2"
            strokeDasharray="70 20 20 20 100 889"
            strokeDashoffset="-260"
            strokeLinecap="round"
            strokeOpacity="0.8"
          />

          {/* High-tech curved text "CORE ALGORITHM" curved along arc */}
          <text
            fill="var(--persona-accent, #00e5ff)"
            fillOpacity="0.85"
            fontSize="7.5"
            fontFamily="Consolas, monospace"
            letterSpacing="3"
            fontWeight="bold"
          >
            <textPath href={`#${svgId}-coreAlgoPath`} startOffset="14%">
              CORE ALGORITHM
            </textPath>
          </text>
        </g>

        {/* ==============================================================
            LAYER 7: REAL-TIME AUDIO EQUALIZER SPECTRUM RAYS
            ============================================================== */}
        {spectrumData && spectrumData.length > 0 && (
          <g
            className="ring-spectrum-rays"
            stroke="var(--persona-accent, #00e5ff)"
            strokeWidth="2.6"
            strokeLinecap="round"
            filter={`url(#${svgId}-neonGlow)`}
          >
            {spectrumData.slice(0, 24).map((val, idx) => {
              const angle = idx * (360 / 24) * (Math.PI / 180);
              const rInner = 146;
              const rayLen = Math.max(3, Math.min(36, val * 36));
              const x1 = 300 + Math.cos(angle) * rInner;
              const y1 = 300 + Math.sin(angle) * rInner;
              const x2 = 300 + Math.cos(angle) * (rInner + rayLen);
              const y2 = 300 + Math.sin(angle) * (rInner + rayLen);
              return (
                <line
                  key={idx}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  strokeOpacity={0.35 + val * 0.65}
                />
              );
            })}
          </g>
        )}

        {/* ==============================================================
            LAYER 8: CENTRAL CORE REACTOR & PRECISION CROSSHAIR RETICLE
            ============================================================== */}
        <g className="hud-center-reticle">
          {/* Radial chamber gradient fill */}
          <circle
            cx="300"
            cy="300"
            r="140"
            fill={`url(#${svgId}-coreAura)`}
            stroke="var(--persona-accent-soft, #247281)"
            strokeWidth="1.4"
            strokeOpacity="0.85"
          />

          {/* Inner concentric target ring */}
          <circle
            cx="300"
            cy="300"
            r="118"
            stroke="var(--persona-accent, #00e5ff)"
            strokeWidth="1.2"
            strokeDasharray="4 8"
            strokeOpacity="0.6"
          />

          {/* Soft inner glow ring */}
          <circle
            cx="300"
            cy="300"
            r="136"
            stroke="var(--persona-accent, #00e5ff)"
            strokeOpacity="0.25"
            strokeWidth="5"
            filter={`url(#${svgId}-neonGlow)`}
          />

          {/* Precision Crosshair Lines with central clearing for ADIX logo */}
          <line x1="240" y1="300" x2="272" y2="300" stroke="var(--persona-accent, #00e5ff)" strokeWidth="1.5" strokeOpacity="0.8" />
          <line x1="328" y1="300" x2="360" y2="300" stroke="var(--persona-accent, #00e5ff)" strokeWidth="1.5" strokeOpacity="0.8" />
          <line x1="300" y1="240" x2="300" y2="272" stroke="var(--persona-accent, #00e5ff)" strokeWidth="1.5" strokeOpacity="0.8" />
          <line x1="300" y1="328" x2="300" y2="360" stroke="var(--persona-accent, #00e5ff)" strokeWidth="1.5" strokeOpacity="0.8" />

          {/* Center Target Center-Cross micro ticks */}
          <line x1="294" y1="300" x2="306" y2="300" stroke="var(--persona-accent, #44dce2)" strokeWidth="0.8" strokeOpacity="0.4" />
          <line x1="300" y1="294" x2="300" y2="306" stroke="var(--persona-accent, #44dce2)" strokeWidth="0.8" strokeOpacity="0.4" />

          {/* Corner reticle target ticks around inner ring */}
          <path d="M 226 238 H 234 V 246" stroke="var(--persona-accent, #44dce2)" strokeWidth="1.2" fill="none" opacity="0.6" />
          <path d="M 374 238 H 366 V 246" stroke="var(--persona-accent, #44dce2)" strokeWidth="1.2" fill="none" opacity="0.6" />
          <path d="M 226 362 H 234 V 354" stroke="var(--persona-accent, #44dce2)" strokeWidth="1.2" fill="none" opacity="0.6" />
          <path d="M 374 362 H 366 V 354" stroke="var(--persona-accent, #44dce2)" strokeWidth="1.2" fill="none" opacity="0.6" />

          {/* Subtle orbital diamond markers */}
          <g fill="var(--persona-accent, #00e5ff)" opacity="0.9" filter={`url(#${svgId}-neonGlow)`}>
            <circle cx="300" cy="162" r="2.5" />
            <circle cx="438" cy="300" r="2.5" />
            <circle cx="162" cy="300" r="2.5" />
            <circle cx="300" cy="438" r="2.5" />
          </g>
        </g>

        {/* ==============================================================
            LAYER 9: HOLOGRAPHIC HUD TELEMETRY TEXT ACCENTS
            ============================================================== */}
        {!compact && <g className="hud-telemetry" fontFamily="Consolas, monospace" fontSize="9" letterSpacing="1">
          {/* EAX .26 label in amber matching the reference image */}
          <text x="162" y="226" fill="var(--persona-gold, #f59e0b)" fontWeight="bold" opacity="0.95">
            EAX .26
          </text>

          {/* Top-right telemetry callouts */}
          <text x="444" y="96" fill="var(--persona-accent, #44dce2)" opacity="0.85">
            KLX : SET
          </text>
          <line x1="444" y1="102" x2="495" y2="102" stroke="var(--persona-accent-soft, #25626f)" strokeWidth="1" />

          {/* Right telemetry readout chips */}
          <text x="472" y="278" fill="var(--persona-secondary, #22d3ee)" opacity="0.75" fontSize="8.5">
            SYS: 67.19%
          </text>
          <text x="472" y="324" fill="var(--persona-secondary, #22d3ee)" opacity="0.75" fontSize="8.5">
            VRAM: 24.98%
          </text>

          {/* Bottom telemetry */}
          <text x="450" y="512" fill="var(--persona-secondary, #38bdf8)" opacity="0.7">
            BGR : CLR
          </text>

          {/* Tech dot matrix grid (lower left) */}
          <g fill="var(--persona-accent-soft, #256b78)" opacity="0.6">
            <circle cx="95" cy="460" r="1.5" />
            <circle cx="105" cy="460" r="1.5" />
            <circle cx="115" cy="460" r="1.5" />
            <circle cx="95" cy="470" r="1.5" />
            <circle cx="105" cy="470" r="1.5" />
            <circle cx="115" cy="470" r="1.5" />
            <circle cx="95" cy="480" r="1.5" />
            <circle cx="105" cy="480" r="1.5" />
            <circle cx="115" cy="480" r="1.5" />
          </g>
        </g>}
      </svg>

      {/* Central Identity Wordmark & State Badge */}
      <div className="ring-center ring-center-sci-fi">
        <span className="core-wordmark ring-adix-brand">{persona === "mimi" ? "MIMI" : "ADEX"}</span>
        <span className="core-status ring-voice-ready-label">
          {activeLabel}
        </span>
        <div className="ring-soundwave-bars" aria-hidden="true">
          {[0.35, 0.6, 0.8, 1, 0.8, 0.6, 0.35].map((weight, index) => (
            <span key={index} className="bar" style={{ height: `${3 + measuredLevel * weight * 24}px`, animation: "none", opacity: 0.35 + measuredLevel * 0.65 }} />
          ))}
        </div>
      </div>

      {/* Picture 1: Left HUD Callout Node (Voice State Stack with dynamic LED indicator) */}
      {!compact && <div className="hud-node-left-voice" aria-hidden="true">
        <div className="hud-callout-card">
          <div className="hud-callout-header">
            <Mic size={15} color="var(--persona-accent, #00f0ff)" />
            <span>VOICE</span>
          </div>
          <div className="hud-state-stack">
            <div className={`state-item ${state === "listening" ? "active" : ""}`}>
              <span className="led-dot" />
              <span>LISTENING</span>
            </div>
            <div className={`state-item ${state === "verifying" ? "active" : ""}`}>
              <span className="led-dot" />
              <span>UNDERSTANDING</span>
            </div>
            <div className={`state-item ${state === "thinking" ? "active" : ""}`}>
              <span className="led-dot" />
              <span>THINKING</span>
            </div>
            <div className={`state-item ${state !== "listening" && state !== "verifying" && state !== "thinking" ? "active" : ""}`}>
              <span className="led-dot" />
              <span>READY</span>
            </div>
          </div>
        </div>
        <div className="hud-cyber-line-left" />
      </div>}

      {/* Picture 1: Right HUD Callout Nodes (Memory, Tools, System with cyber lines) */}
      {!compact && <div className="hud-nodes-right" aria-hidden="true">
        <div
          className="hud-node-card-right"
          onClick={() => onActionClick?.("memory")}
          title="Core Memory Profile"
        >
          <div className="cyber-line-right" />
          <Brain size={16} color="var(--persona-accent, #00f0ff)" />
          <span>MEMORY</span>
        </div>
        <div
          className="hud-node-card-right"
          onClick={() => onActionClick?.("tools")}
          title="Custom Tools & Skills"
        >
          <div className="cyber-line-right" />
          <LayoutGrid size={16} color="var(--persona-accent, #00f0ff)" />
          <span>TOOLS</span>
        </div>
        <div
          className="hud-node-card-right"
          onClick={() => onActionClick?.("system")}
          title="System Diagnostics"
        >
          <div className="cyber-line-right" />
          <Cpu size={16} color="var(--persona-accent, #00f0ff)" />
          <span>SYSTEM</span>
        </div>
      </div>}

      {/* Legacy satellite nodes kept hidden for structural continuity */}
      <div className="ring-satellite satellite-voice" style={{ display: "none" }} aria-hidden="true">
        <Mic size={22} />
        <span>VOICE</span>
      </div>
      <div className="ring-satellite satellite-memory" style={{ display: "none" }} aria-hidden="true">
        <BrainCircuit size={22} />
        <span>MEMORY</span>
      </div>
      <div className="ring-satellite satellite-tools" style={{ display: "none" }} aria-hidden="true">
        <PanelsTopLeft size={21} />
        <span>TOOLS</span>
      </div>
    </div>
  );
}
