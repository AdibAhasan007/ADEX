import {
  Activity,
  Bot,
  BriefcaseBusiness,
  Clapperboard,
  Code2,
  Cpu,
  FileText,
  Home,
  LockKeyhole,
  Mic,
  Settings2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { ReactNode } from "react";
import type { Diagnostics, View } from "../types";
import { Brand } from "./Brand";

const navigation = [
  { name: "Assistant", icon: Home },
  { name: "Projects", icon: Code2 },
  { name: "Career", icon: BriefcaseBusiness },
  { name: "Documents", icon: FileText },
  { name: "Media", icon: Clapperboard },
  { name: "Activity", icon: Activity },
  { name: "Settings", icon: Settings2 },
] as const;
export function Shell({
  view,
  navigate,
  connected,
  diagnostics,
  onToggleOverlay,
  overlayActive,
  children,
}: {
  view: View;
  navigate: (v: View) => void;
  connected: boolean;
  diagnostics: Diagnostics | null;
  onToggleOverlay?: () => void;
  overlayActive?: boolean;
  children: ReactNode;
}) {
  return (
    <div
      className={`app-frame ${view !== "Assistant" ? "workspace-active" : ""}`}
    >
      <header className="topbar">
        <div className="identity">
          <Brand />
          <span className="mono brand-subtitle">PERSONAL AI</span>
        </div>
        <div className="local-indicator">
          <i className={`dot ${connected ? "green" : ""}`} />
          <span className="mono">LOCAL MODE</span>
        </div>
        <div className="topbar-right-rail">
          {onToggleOverlay && (
            <button
              className={`topbar-overlay-btn ${overlayActive ? "active" : ""}`}
              onClick={onToggleOverlay}
              title="Toggle Desktop Floating HUD (Win+Alt+A)"
              aria-label="Toggle Desktop Floating HUD"
            >
              <Sparkles size={14} />
              <span>OVERLAY HUD</span>
            </button>
          )}
          <div className="owner-policy">
            <Mic size={17} />
            <span>OWNER VOICE ONLY</span>
            <span className="avatar">AC</span>
            <span className="profile-name">ADIB</span>
          </div>
        </div>
      </header>
      <aside className="sidebar">
        <nav aria-label="Main navigation">
          {navigation.map(({ name, icon: Icon }) => (
            <button
              key={name}
              aria-current={view === name ? "page" : undefined}
              onClick={() => navigate(name)}
            >
              <Icon size={22} strokeWidth={1.5} />
              <span>{name}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="hardware">
            <Cpu size={18} />
            <span>
              {diagnostics?.gpu?.name.replace("NVIDIA GeForce ", "") ??
                "Local hardware"}
            </span>
          </div>
          <span className="sidebar-local">
            <i className={`dot ${connected ? "green" : ""}`} />
            {connected ? "LOCAL SERVICE ONLINE" : "SERVICE DISCONNECTED"}
          </span>
          <span className="version">
            <Bot size={13} /> ADIX 0.3 · OFFLINE SPEECH
          </span>
        </div>
      </aside>
      <main className="main">{children}</main>
      <footer className="app-footer">
        <ShieldCheck size={13} />
        <span>Owner-verified requests only</span>
        <span className="footer-divider" />
        <LockKeyhole size={12} />
        <span>On-device processing</span>
      </footer>
    </div>
  );
}
