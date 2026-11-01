import { Activity, BriefcaseBusiness, Building2, ChevronDown, Clapperboard, Code2, FileText, Home, LayoutGrid, Mic, Settings2, ShieldCheck, Sparkles, Square, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Diagnostics, PersonaStatus, Snapshot, View } from "../types";
import { Brand } from "./Brand";

const navigation = [
  { name: "Assistant", icon: Home }, { name: "Virtual Office", icon: Building2 }, { name: "Projects", icon: Code2 },
  { name: "Career", icon: BriefcaseBusiness }, { name: "Documents", icon: FileText },
  { name: "Media", icon: Clapperboard }, { name: "Activity", icon: Activity },
  { name: "Settings", icon: Settings2 },
] as const;

export function Shell({ view, navigate, connected, diagnostics, onToggleOverlay, overlayActive, children, persona, voice, engineMode, onStop, ownerProfile, onActivatePersona }: {
  view: View; navigate: (view: View) => void; connected: boolean; diagnostics: Diagnostics | null;
  onToggleOverlay?: () => void; overlayActive?: boolean; children: ReactNode;
  persona?: PersonaStatus; voice?: Snapshot["voice"]; engineMode?: Snapshot["engine_mode"]; onStop?: () => void;
  ownerProfile?: Snapshot["settings"]["owner_profile"];
  onActivatePersona?: () => void;
}) {
  const [menu, setMenu] = useState(false);
  const navRef = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!menu) return;
    const outside = (event: PointerEvent) => { if (!navRef.current?.contains(event.target as Node)) setMenu(false); };
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") { setMenu(false); menuButton.current?.focus(); } };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("keydown", escape); };
  }, [menu]);
  const go = (next: View) => { setMenu(false); navigate(next); };
  const voiceLabel = !connected ? "VOICE OFFLINE" : voice?.command_authorization_ready ? "VOICE READY" : "VOICE UNAVAILABLE";
  const mode = !connected ? "Backend offline" : engineMode === "cloud_only" ? "CLOUD MODE" : engineMode === "hybrid" ? "HYBRID MODE" : "LOCAL MODE";
  const nickname = (ownerProfile?.nickname || "ADIB").toUpperCase();
  const initials = (ownerProfile?.full_name || "Adib Chowdhury")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((w: string) => w[0].toUpperCase())
    .join("") || "AC";

  return <div className={`app-frame cinematic-shell ${view !== "Assistant" ? "workspace-active" : ""} ${view === "Settings" ? "view-settings-active" : ""}`}>
    <header className="topbar cinematic-topbar">
      <button className="identity brand-home" aria-label="Assistant" onClick={() => go("Assistant")}><Brand /><span className="mono brand-subtitle">PERSONAL AI</span></button>
      <button className="engine-status" onClick={() => go("Settings")} aria-label="AI engine settings"><i className={`dot ${connected ? "green" : ""}`} /><span>{mode}</span><ChevronDown size={12} /></button>
      <div className="command-top-actions">
        <button
          type="button"
          className="persona-status-chip"
          aria-label="Current persona"
          title={persona?.state === "ready" ? "Voice is active. Click to view voice settings." : "Voice not tested. Click to test and activate voice."}
          onClick={() => {
            if (persona?.state !== "ready" && onActivatePersona) {
              onActivatePersona();
            } else {
              go("Settings");
            }
          }}
        >
          {persona?.name ?? "ADEX"}
          <small>{persona?.state === "ready" ? "VOICE ACTIVE" : "VOICE NOT TESTED"}</small>
        </button>
        <button className="voice-policy-chip" onClick={() => go("Settings")} title={voice?.reason ?? "Voice setup status"}><ShieldCheck size={14} /><span>{voiceLabel}</span></button>
        <button className="profile-pill" onClick={() => go("Settings")} title="User Settings" aria-label="User profile settings">
          {ownerProfile?.avatar_data ? (
            <img src={ownerProfile.avatar_data} alt={ownerProfile.full_name || "User"} className="avatar-img-small" />
          ) : (
            <span className="avatar">{initials}</span>
          )}
          <span className="profile-name">{nickname}</span>
          <ChevronDown size={12} />
        </button>
        <button className="sr-only" aria-label="Settings" onClick={() => go("Settings")}>Settings</button>
        <div className="workspace-menu-wrap" ref={navRef}>
          <button className="icon-button" ref={menuButton} aria-label="Open workspace navigation" aria-expanded={menu} aria-controls="workspace-navigation" onClick={() => setMenu(value => !value)}>{menu ? <X size={19} /> : <LayoutGrid size={19} />}</button>
          {menu && <nav id="workspace-navigation" className="workspace-navigation" aria-label="Main navigation">
            <span className="subtle-tag">YOUR WORKSPACE</span>
            {navigation.map(({ name, icon: Icon }) => <button key={name} aria-current={view === name ? "page" : undefined} onClick={() => go(name)}><Icon size={17} /><span>{name}</span></button>)}
            {onToggleOverlay && <button onClick={() => { onToggleOverlay(); setMenu(false); }} aria-pressed={overlayActive}><Sparkles size={17} /><span>Desktop Floating HUD</span></button>}
          </nav>}
        </div>
        {view !== "Assistant" && (
          <button className="header-stop" onClick={onStop} disabled={!connected} aria-label="Stop all work" title="Stop active tasks and voice output"><Square size={13} fill="currentColor" /><span>STOP</span></button>
        )}
      </div>
    </header>
    <main className="main cinematic-main">{children}</main>
    {view !== "Assistant" && <footer className="app-footer"><Mic size={12} /><span>Voice enabled</span><span className="footer-divider" /><span>{diagnostics?.gpu?.name ?? "Local workstation"}</span></footer>}
  </div>;
}
