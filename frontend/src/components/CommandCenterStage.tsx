import { Activity, ArrowRight, BookOpen, Brain, Camera, ChevronRight, Folder, LayoutGrid, MessageSquare, Mic, MicOff, Monitor, Settings2, Square, Volume2, X } from "lucide-react";
import { useEffect, useRef, useState, type PointerEventHandler, type MouseEventHandler } from "react";
import { EnergyCore } from "./EnergyCore";
import type { View } from "../types";

type Props = {
  persona: "adex" | "mimi";
  label: string;
  state: string;
  level: number;
  spectrumData: number[];
  reduced: boolean;
  connected: boolean;
  enrolled: boolean;
  commandsReady: boolean;
  busy: boolean;
  personaBusy: boolean;
  capturing: boolean;
  liveMode: boolean;
  taskCount: number;
  turnCount: number;
  language: "bn" | "en";
  screenAnalyzing: boolean;
  setupMessage?: string;
  ownerNickname?: string;
  onMemory: () => void;
  onSkills: () => void;
  onCamera: () => void;
  onScreen: () => void;
  onSystem: () => void;
  onMission: () => void;
  onConversation: () => void;
  onSetup: () => void;
  onNavigate: (view: View) => void;
  onPointerDown: PointerEventHandler<HTMLButtonElement>;
  onPointerUp: PointerEventHandler<HTMLButtonElement>;
  onClickSpeak: MouseEventHandler<HTMLButtonElement>;
  onLiveMode: MouseEventHandler<HTMLButtonElement>;
  onToggleMic: () => void;
  onStop: () => void;
  onSwitchPersona: (persona: "adex" | "mimi") => void;
};

export function CommandCenterStage(props: Props) {
  const [menu, setMenu] = useState<"tools" | "persona" | null>(null);
  const menuHost = useRef<HTMLDivElement>(null);
  const toolsButton = useRef<HTMLButtonElement>(null);
  const personaButton = useRef<HTMLButtonElement>(null);
  const closeMenu = () => {
    (menu === "tools" ? toolsButton : personaButton).current?.focus();
    setMenu(null);
  };
  const selectedName = props.persona === "mimi" ? "MIMI" : "ADEX";
  const blocked = !props.connected || !props.commandsReady || props.busy || props.personaBusy;
  const speakLabel = !props.connected ? "Push to talk offline" : !props.commandsReady ? "Push to talk unavailable" : "Push to talk";
  useEffect(() => {
    if (!menu) return;
    menuHost.current?.querySelector<HTMLButtonElement>(".cc-dock-menu button")?.focus();
    const close = (event: globalThis.PointerEvent) => {
      if (!menuHost.current?.contains(event.target as Node)) setMenu(null);
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [menu]);

  const modules = [
    { id: "memory", title: "Memory", description: "Personal knowledge and context", Icon: Brain, action: props.onMemory, disabled: false },
    { id: "skills", title: "Skills", description: "Specialized abilities and tools", Icon: BookOpen, action: props.onSkills, disabled: false },
    { id: "camera", title: "Camera", description: "See and understand your world", Icon: Camera, action: props.onCamera, disabled: !props.connected || !props.commandsReady },
    { id: "screen", title: "Screen Vision", description: props.screenAnalyzing ? "Analyzing your screen…" : "Understand what's on your screen", Icon: Monitor, action: props.onScreen, disabled: props.screenAnalyzing || !props.connected || !props.commandsReady },
    { id: "system", title: "System", description: "Your workstation at a glance", Icon: Settings2, action: props.onSystem, disabled: false },
    { id: "projects", title: "Projects", description: "Your work, organized with AI", Icon: Folder, action: () => props.onNavigate("Projects"), disabled: false },
  ];

  return <>
    <header className="cc-greeting">
      <p className="cc-eyebrow">YOUR PERSONAL INTELLIGENCE</p>
      <h1>Welcome back, <span>{props.ownerNickname || "Adib"}.</span></h1>
      <p className="cc-subtitle">YOUR VOICE. YOUR WORKSPACE. {props.persona === "mimi" ? "MORE POSSIBILITIES." : "LIMITLESS POSSIBILITIES."}</p>
    </header>
    <section className="cc-stage" aria-label={`${selectedName} command center`}>
      <svg className="cc-connections" viewBox="0 0 1200 540" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="cc-wire" gradientUnits="userSpaceOnUse" x1="250" y1="270" x2="950" y2="270">
            <stop stopColor="var(--cc-accent, #44dce2)" />
            <stop offset=".5" stopColor="var(--cc-accent-secondary, #259fff)" />
            <stop offset="1" stopColor="var(--cc-warm, #44dce2)" />
          </linearGradient>
          <filter id="cc-glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        <g fill="none" stroke="url(#cc-wire)" strokeWidth="1.8" filter="url(#cc-glow)">
          <path d="M 260 100 C 340 100 365 135 435 178" />
          <path d="M 260 270 L 435 270" />
          <path d="M 260 440 C 340 440 365 405 435 362" />
          <path d="M 940 100 C 860 100 835 135 765 178" />
          <path d="M 940 270 L 765 270" />
          <path d="M 940 440 C 860 440 835 405 765 362" />
        </g>
        <g className="cc-connection-nodes" fill="var(--cc-accent, #44dce2)">
          <circle cx="260" cy="100" r="4.5" /><circle cx="260" cy="270" r="4.5" /><circle cx="260" cy="440" r="4.5" />
          <circle cx="940" cy="100" r="4.5" /><circle cx="940" cy="270" r="4.5" /><circle cx="940" cy="440" r="4.5" />
          <circle cx="435" cy="178" r="3.5" /><circle cx="435" cy="270" r="3.5" /><circle cx="435" cy="362" r="3.5" />
          <circle cx="765" cy="178" r="3.5" /><circle cx="765" cy="270" r="3.5" /><circle cx="765" cy="362" r="3.5" />
        </g>
      </svg>
      <div className="cc-module-stack cc-module-left">
        {modules.slice(0, 3).map(({ id, title, description, Icon, action, disabled }, index) => <button key={id} type="button" className="cc-module" onClick={action} disabled={disabled} aria-label={title} title={disabled ? "Voice and local-service authorization are required for this action" : description}>
          <span className="cc-module-index" aria-hidden="true">0{index + 1}</span><span className="cc-module-icon"><Icon size={24} strokeWidth={1.35} /></span><span className="cc-module-copy"><strong>{title}</strong><small>{description}</small></span><span className="cc-module-arrow"><ChevronRight size={16} /></span>
        </button>)}
      </div>
      <div className="cc-core-region">
        <EnergyCore persona={props.persona} label={props.label} state={props.state} level={props.level} spectrumData={props.spectrumData} reduced={props.reduced} />
        <span className="cc-core-annotation">{props.persona === "mimi" ? "EMPATHETIC · INTELLIGENT · CREATIVE" : "LOCAL INTELLIGENCE · SHARED WORKSPACE"}</span>
      </div>
      <div className="cc-module-stack cc-module-right">
        {modules.slice(3).map(({ id, title, description, Icon, action, disabled }, index) => <button key={id} type="button" className="cc-module" onClick={action} disabled={disabled} aria-label={title} title={disabled ? "Voice and local-service authorization are required for this action" : description}>
          <span className="cc-module-index" aria-hidden="true">0{index + 4}</span><span className="cc-module-icon"><Icon size={24} strokeWidth={1.35} /></span><span className="cc-module-copy"><strong>{title}</strong><small>{description}</small></span><span className="cc-module-arrow"><ChevronRight size={16} /></span>
        </button>)}
      </div>
    </section>
    <div className="cc-context-actions" aria-label="Workspace panels">
      <button type="button" onClick={props.onMission}><Activity size={14} /><span>Mission Control</span><small>{props.taskCount}</small></button>
      <button type="button" onClick={props.onConversation}><MessageSquare size={14} /><span>Conversation</span><small>{props.turnCount}</small></button>
      <button type="button" onClick={props.onSetup}><Settings2 size={14} /><span>Voice & settings</span><ArrowRight size={12} /></button>
    </div>
    <div className="cc-dock-host" ref={menuHost} onKeyDown={event => { if (event.key === "Escape") { event.preventDefault(); closeMenu(); } }}>
      {menu && <div className={`cc-dock-menu cc-menu-${menu}`} role="group" aria-label={menu === "tools" ? "Workspace tools" : "Choose persona"}>
        <div className="cc-menu-header"><strong>{menu === "tools" ? "YOUR WORKSPACE" : "AI PERSONA"}</strong><button type="button" aria-label="Close dock menu" onClick={closeMenu}><X size={15} /></button></div>
        {menu === "tools" ? <>
          {(["Projects", "Career", "Documents", "Media", "Activity", "Settings"] as View[]).map(view => <button type="button" key={view} onClick={() => { setMenu(null); props.onNavigate(view); }}>{view}<ChevronRight size={14} /></button>)}
          <button type="button" onClick={() => { setMenu(null); props.onConversation(); }}>Conversation history<ChevronRight size={14} /></button>
        </> : <>
          <p>Shared memory and tools. Each persona uses a unified bilingual voice model.</p>
          {(["adex", "mimi"] as const).map(persona => <button type="button" key={persona} disabled={props.personaBusy || !props.connected} aria-pressed={props.persona === persona} onClick={() => { setMenu(null); props.onSwitchPersona(persona); }}><span><strong>{persona === "adex" ? "ADEX" : "MIMI"}</strong><small>{persona === "adex" ? "Male · Bilingual (EN/BN)" : "Female · Bilingual (EN/BN)"}</small></span>{props.persona === persona ? <span className="cc-selected-label">Active</span> : <ChevronRight size={14} />}</button>)}
        </>}
      </div>}
      <div className="cc-dock" role="toolbar" aria-label="Voice and workspace controls">
        <button type="button" className={`cc-speak ${props.state === "listening" ? "is-listening" : ""}`} disabled={blocked} aria-label={speakLabel} onPointerDown={props.onPointerDown} onPointerUp={props.onPointerUp} onClick={props.onClickSpeak} onDoubleClick={props.onLiveMode}>
          <span className="cc-dock-icon"><Mic size={23} /></span><span><strong>{props.state === "listening" ? "LISTENING" : "VOICE"}</strong><small>{props.liveMode ? "Live conversation" : "Hold or click to speak"}</small></span>
        </button>
        <button type="button" className={`cc-live-toggle ${props.liveMode ? "is-live" : ""}`} disabled={blocked} onClick={props.onLiveMode} aria-label={props.liveMode ? "Disable live voice mode" : "Enable continuous live voice conversation"} title={props.liveMode ? "Live conversation active · Click to turn OFF" : "Turn ON live continuous voice conversation"}>
          <span className="cc-live-dot" aria-hidden="true" />
          <span><strong>LIVE VOICE</strong><small>{props.liveMode ? "ON · Continuous" : "OFF · Arm"}</small></span>
        </button>
        <button type="button" className="cc-mic-state" disabled={!props.connected || (!props.capturing && blocked)} onClick={props.onToggleMic} aria-label={!props.connected ? "Microphone unavailable" : props.capturing ? "Mute microphone" : "Enable microphone"} title={props.capturing ? "Mute microphone" : "Arm microphone without starting a recording"}>
          <span className="cc-dock-icon">{props.capturing ? <Mic size={19} /> : <MicOff size={19} />}</span><small>{props.capturing ? "Mic armed" : "Mic off"}</small>
        </button>
        <button type="button" className="cc-tools" aria-label="Open toolkit" ref={toolsButton} aria-expanded={menu === "tools"} onClick={() => setMenu(menu === "tools" ? null : "tools")}><span className="cc-dock-icon"><LayoutGrid size={22} /></span><span><strong>TOOLS</strong><small>Open toolkit</small></span></button>
        <button type="button" className="cc-persona" aria-label="Choose AI persona" ref={personaButton} aria-expanded={menu === "persona"} disabled={props.personaBusy} onClick={() => setMenu(menu === "persona" ? null : "persona")}><span className="cc-dock-icon"><Volume2 size={22} /></span><span><strong>{props.personaBusy ? "SWITCHING…" : selectedName}</strong><small>{props.persona === "mimi" ? "Female (MIMI) · EN/BN" : "Male (ADEX) · EN/BN"}</small></span><ChevronRight size={15} /></button>
        <button type="button" className="cc-stop" aria-label="Terminate" title="Stop speech and tasks; mute microphone" onClick={props.onStop}><span className="cc-dock-icon cc-stop-icon"><Square size={13} fill="currentColor" /></span><span><strong>STOP</strong><small>Terminate</small></span></button>
      </div>
      <p className="cc-dock-caption">{props.connected ? props.commandsReady ? `${selectedName} · ${props.language === "bn" ? "বাংলা" : "English"} · ${props.label.toLowerCase()}` : "Voice setup required · microphone stays off until you enable it" : "Local service disconnected"}</p>
      {props.setupMessage && <p className="cc-dock-caption">{props.setupMessage}</p>}
    </div>
  </>;
}
