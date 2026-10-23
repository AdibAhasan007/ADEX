import { BrainCircuit, Mic, PanelsTopLeft } from "lucide-react";

// Futuristic Sci-Fi AI Reactor Ring (inspired by the ADIX holographic reticle architecture)
export function VoiceRing({
  label,
  reduced,
  level = 0,
  state = "mic_off",
  spectrumData,
}: {
  label: string;
  reduced: boolean;
  level?: number;
  state?: string;
  spectrumData?: number[];
}) {
  const clamped = Math.min(1, Math.max(0, level));
  // Scale responds smoothly to audio activity
  const scale = reduced
    ? 1
    : 1 + clamped * (state === "listening" || state === "speaking" ? 0.08 : 0.03);

  const activeLabel =
    state === "listening"
      ? "LISTENING"
      : state === "verifying"
        ? "VERIFYING VOICE"
        : state === "thinking"
          ? "PROCESSING"
          : state === "speaking"
            ? "SPEAKING"
            : state === "armed"
              ? "READY"
              : label;

  const barCount = Math.max(1, Math.round(clamped * 5));
  const bars = "▎".repeat(barCount) + "▏".repeat(Math.max(0, 5 - barCount));

  // Dynamic audio-reactive glow drop-shadow
  const glowDrop = reduced
    ? "drop-shadow(0 0 10px rgba(68, 220, 226, 0.35))"
    : state === "thinking"
      ? "drop-shadow(0 0 22px rgba(0, 229, 255, 0.75)) drop-shadow(0 0 8px rgba(245, 158, 11, 0.4))"
      : state === "listening" || state === "speaking"
        ? `drop-shadow(0 0 ${12 + clamped * 22}px rgba(0, 229, 255, ${0.5 + clamped * 0.45}))`
        : state === "failed" || state === "error"
          ? "drop-shadow(0 0 16px rgba(255, 77, 79, 0.65))"
          : "drop-shadow(0 0 12px rgba(68, 220, 226, 0.35))";

  return (
    <div
      className={`voice-universe ${reduced ? "motion-reduced" : ""} ring-state-${state}`}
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
          <radialGradient id="coreAura" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#00e5ff" stopOpacity="0.32" />
            <stop offset="60%" stopColor="#08333c" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#031015" stopOpacity="0.02" />
          </radialGradient>

          <radialGradient id="reactorChamber" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#0d3640" stopOpacity="0.4" />
            <stop offset="85%" stopColor="#041217" stopOpacity="0.1" />
            <stop offset="100%" stopColor="#02090c" stopOpacity="0" />
          </radialGradient>

          {/* Curved path for "CORE ALGORITHM" along upper-left quadrant */}
          <path
            id="coreAlgoPath"
            d="M 188 300 A 112 112 0 0 1 300 188"
          />

          {/* High-fidelity Neon Glow Filter */}
          <filter id="neonGlow" x="-25%" y="-25%" width="150%" height="150%">
            <feGaussianBlur stdDeviation="3.2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          <filter id="coreFlare" x="-30%" y="-30%" width="160%" height="160%">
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
          <path d="M 36 60 H 58 M 36 60 V 38" stroke="#1d4c57" strokeWidth="1.6" />
          <path d="M 564 60 H 542 M 564 60 V 38" stroke="#1d4c57" strokeWidth="1.6" />
          <path d="M 36 540 H 58 M 36 540 V 562" stroke="#1d4c57" strokeWidth="1.6" />
          <path d="M 564 540 H 542 M 564 540 V 562" stroke="#1d4c57" strokeWidth="1.6" />

          {/* Corner tick dots */}
          <circle cx="36" cy="36" r="1.8" fill="#44dce2" opacity="0.6" />
          <circle cx="564" cy="36" r="1.8" fill="#44dce2" opacity="0.6" />
          <circle cx="36" cy="564" r="1.8" fill="#44dce2" opacity="0.6" />
          <circle cx="564" cy="564" r="1.8" fill="#44dce2" opacity="0.6" />

          {/* Cardinal direction chevrons in glowing amber matching reference video */}
          <path d="M 292 68 L 300 58 L 308 68" stroke="#f59e0b" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 292 532 L 300 542 L 308 532" stroke="#f59e0b" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 68 292 L 58 300 L 68 308" stroke="#f59e0b" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 532 292 L 542 300 L 532 308" stroke="#f59e0b" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />

          {/* Cardinal tick cluster along outer rim */}
          <circle cx="300" cy="78" r="2" fill="#44dce2" opacity="0.8" />
          <circle cx="300" cy="522" r="2" fill="#44dce2" opacity="0.8" />
          <circle cx="78" cy="300" r="2" fill="#44dce2" opacity="0.8" />
          <circle cx="522" cy="300" r="2" fill="#44dce2" opacity="0.8" />

          {/* Outer chassis perimeter bracket tracks */}
          <circle cx="300" cy="300" r="286" stroke="#102e37" strokeWidth="1.2" strokeDasharray="4 8" />
          <circle cx="300" cy="300" r="278" stroke="#174450" strokeWidth="1" strokeDasharray="32 14 8 14" opacity="0.6" />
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
                stroke={isMajor ? "#44dce2" : "#1a4a55"}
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
            stroke="#00e5ff"
            strokeWidth="9"
            strokeDasharray="95 1540"
            strokeLinecap="round"
            filter="url(#neonGlow)"
          />

          {/* Secondary bright segmented neon arcs */}
          <circle
            cx="300"
            cy="300"
            r="260"
            stroke="#44dce2"
            strokeWidth="3.2"
            strokeDasharray="160 35 45 35 90 1269"
            strokeLinecap="round"
            strokeOpacity="0.85"
          />

          {/* Subtle guide ring */}
          <circle cx="300" cy="300" r="260" stroke="#174450" strokeWidth="1" strokeDasharray="2 12" />

          {/* Orbital node satellites at 45° and 225° */}
          <g transform="rotate(45 300 300)">
            <circle cx="300" cy="40" r="4.5" stroke="#00e5ff" strokeWidth="1.5" fill="#061a20" />
            <circle cx="300" cy="40" r="2" fill="#00e5ff" />
          </g>
          <g transform="rotate(225 300 300)">
            <circle cx="300" cy="40" r="4.5" stroke="#00e5ff" strokeWidth="1.5" fill="#061a20" />
            <circle cx="300" cy="40" r="2" fill="#00e5ff" />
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
                stroke="#00e5ff"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeOpacity={0.75 + (i % 3) * 0.12}
                filter="url(#neonGlow)"
              />
            );
          })}

          {/* Opposing counter-arc segment with dot clusters (bottom-left quadrant) */}
          <circle
            cx="300"
            cy="300"
            r="240"
            stroke="#27707e"
            strokeWidth="3"
            strokeDasharray="140 1370"
            strokeDashoffset="-320"
            strokeLinecap="round"
          />
          <circle
            cx="300"
            cy="300"
            r="240"
            stroke="#44dce2"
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
          <circle cx="300" cy="300" r="222" stroke="#133d47" strokeWidth="1" strokeDasharray="3 6" />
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
                fill={isFilled ? "#00e5ff" : "none"}
                stroke="#00e5ff"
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
          <circle cx="300" cy="300" r="204" stroke="#15444f" strokeWidth="1" />
          {Array.from({ length: 60 }, (_, i) => {
            const isMajor = i % 5 === 0;
            return (
              <line
                key={i}
                x1="300"
                y1={isMajor ? "198" : "202"}
                x2="300"
                y2="208"
                stroke={isMajor ? "#00e5ff" : "#205d6a"}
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
            stroke="#44dce2"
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
            stroke="#00e5ff"
            strokeWidth="4.5"
            strokeDasharray="145 974"
            strokeLinecap="round"
            filter="url(#neonGlow)"
          />

          {/* Opposing inner bracket */}
          <circle
            cx="300"
            cy="300"
            r="178"
            stroke="#38bdf8"
            strokeWidth="2"
            strokeDasharray="70 20 20 20 100 889"
            strokeDashoffset="-260"
            strokeLinecap="round"
            strokeOpacity="0.8"
          />

          {/* High-tech curved text "CORE ALGORITHM" curved along arc */}
          <text
            fill="#00e5ff"
            fillOpacity="0.85"
            fontSize="7.5"
            fontFamily="Consolas, monospace"
            letterSpacing="3"
            fontWeight="bold"
          >
            <textPath href="#coreAlgoPath" startOffset="14%">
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
            stroke="#00e5ff"
            strokeWidth="2.6"
            strokeLinecap="round"
            filter="url(#neonGlow)"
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
            fill="url(#coreAura)"
            stroke="#247281"
            strokeWidth="1.4"
            strokeOpacity="0.85"
          />

          {/* Inner concentric target ring */}
          <circle
            cx="300"
            cy="300"
            r="118"
            stroke="#00e5ff"
            strokeWidth="1.2"
            strokeDasharray="4 8"
            strokeOpacity="0.6"
          />

          {/* Soft inner glow ring */}
          <circle
            cx="300"
            cy="300"
            r="136"
            stroke="#00e5ff"
            strokeOpacity="0.25"
            strokeWidth="5"
            filter="url(#neonGlow)"
          />

          {/* Precision Crosshair Lines with central clearing for ADIX logo */}
          <line x1="240" y1="300" x2="272" y2="300" stroke="#00e5ff" strokeWidth="1.5" strokeOpacity="0.8" />
          <line x1="328" y1="300" x2="360" y2="300" stroke="#00e5ff" strokeWidth="1.5" strokeOpacity="0.8" />
          <line x1="300" y1="240" x2="300" y2="272" stroke="#00e5ff" strokeWidth="1.5" strokeOpacity="0.8" />
          <line x1="300" y1="328" x2="300" y2="360" stroke="#00e5ff" strokeWidth="1.5" strokeOpacity="0.8" />

          {/* Center Target Center-Cross micro ticks */}
          <line x1="294" y1="300" x2="306" y2="300" stroke="#44dce2" strokeWidth="0.8" strokeOpacity="0.4" />
          <line x1="300" y1="294" x2="300" y2="306" stroke="#44dce2" strokeWidth="0.8" strokeOpacity="0.4" />

          {/* Corner reticle target ticks around inner ring */}
          <path d="M 226 238 H 234 V 246" stroke="#44dce2" strokeWidth="1.2" fill="none" opacity="0.6" />
          <path d="M 374 238 H 366 V 246" stroke="#44dce2" strokeWidth="1.2" fill="none" opacity="0.6" />
          <path d="M 226 362 H 234 V 354" stroke="#44dce2" strokeWidth="1.2" fill="none" opacity="0.6" />
          <path d="M 374 362 H 366 V 354" stroke="#44dce2" strokeWidth="1.2" fill="none" opacity="0.6" />

          {/* Subtle orbital diamond markers */}
          <g fill="#00e5ff" opacity="0.9" filter="url(#neonGlow)">
            <circle cx="300" cy="162" r="2.5" />
            <circle cx="438" cy="300" r="2.5" />
            <circle cx="162" cy="300" r="2.5" />
            <circle cx="300" cy="438" r="2.5" />
          </g>
        </g>

        {/* ==============================================================
            LAYER 9: HOLOGRAPHIC HUD TELEMETRY TEXT ACCENTS
            ============================================================== */}
        <g className="hud-telemetry" fontFamily="Consolas, monospace" fontSize="9" letterSpacing="1">
          {/* EAX .26 label in amber matching the reference image */}
          <text x="162" y="226" fill="#f59e0b" fontWeight="bold" opacity="0.95">
            EAX .26
          </text>

          {/* Top-right telemetry callouts */}
          <text x="444" y="96" fill="#44dce2" opacity="0.85">
            KLX : SET
          </text>
          <line x1="444" y1="102" x2="495" y2="102" stroke="#25626f" strokeWidth="1" />

          {/* Right telemetry readout chips */}
          <text x="472" y="278" fill="#22d3ee" opacity="0.75" fontSize="8.5">
            SYS: 67.19%
          </text>
          <text x="472" y="324" fill="#22d3ee" opacity="0.75" fontSize="8.5">
            VRAM: 24.98%
          </text>

          {/* Bottom telemetry */}
          <text x="450" y="512" fill="#38bdf8" opacity="0.7">
            BGR : CLR
          </text>

          {/* Tech dot matrix grid (lower left) */}
          <g fill="#256b78" opacity="0.6">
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
        </g>
      </svg>

      {/* Central Identity Wordmark & State Badge */}
      <div className="ring-center">
        <span className="core-wordmark">ADIX</span>
        <span className="core-status">
          <span className="tiny-bars" aria-hidden="true">
            {bars}
          </span>
          {activeLabel}
        </span>
      </div>

      {/* Triad Orbiting Satellite Nodes */}
      <div
        className={`ring-satellite satellite-voice ${
          state === "listening" || state === "speaking" ? "active" : ""
        }`}
        aria-hidden="true"
      >
        <Mic size={22} />
        <span>VOICE</span>
      </div>
      <div className="ring-satellite satellite-memory" aria-hidden="true">
        <BrainCircuit size={22} />
        <span>MEMORY</span>
      </div>
      <div className="ring-satellite satellite-tools" aria-hidden="true">
        <PanelsTopLeft size={21} />
        <span>TOOLS</span>
      </div>
    </div>
  );
}
