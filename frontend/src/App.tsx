import { lazy, Suspense, useRef, useState, type CSSProperties } from "react";
import type { AgencyBriefSession } from "./components/AgencyBriefPanel";
import { X } from "lucide-react";
import { Shell } from "./components/Shell";
import { VoiceDock } from "./components/VoiceDock";
import { FloatingOverlay } from "./components/FloatingOverlay";
import { Dashboard } from "./views/Dashboard";
import { Projects } from "./views/Projects";
import { Settings } from "./views/Settings";
import { useAdix } from "./useAdix";
import type { View } from "./types";
import { personaTokens } from "./personaTheme";
import "./personaTheme.css";

const VirtualOffice = lazy(() => import("./views/VirtualOffice").then(module => ({ default: module.VirtualOffice })));
const Career = lazy(() => import("./views/LocalFiles").then(module => ({ default: module.Career })));
const Documents = lazy(() => import("./views/LocalFiles").then(module => ({ default: module.Documents })));
const Media = lazy(() => import("./views/LocalFiles").then(module => ({ default: module.Media })));
const Activity = lazy(() => import("./views/Activity").then(module => ({ default: module.Activity })));

export default function App() {
  const briefSession = useRef<AgencyBriefSession | null>(null);
  const [view, setView] = useState<View>("Assistant");
  const [overlayVisible, setOverlayVisible] = useState(false);
  const [pendingPanel, setPendingPanel] = useState<"memory" | "skills" | "camera" | "screen" | "system" | undefined>();
  const state = useAdix();
  const onSetup = () => setView("Settings");
  const persona = state.snapshot?.persona?.active ?? "adex";

  return (
    <div
      className={`adix-experience ${state.snapshot?.settings.reduced_motion ? "reduce-motion" : ""}`}
      data-persona={persona}
      style={
        { ...personaTokens(persona), "--glow": state.snapshot?.settings.glow ?? 0.7 } as CSSProperties
      }
    >
      <Shell
        view={view}
        navigate={setView}
        connected={state.connected}
        diagnostics={state.diagnostics}
        onToggleOverlay={() => setOverlayVisible((prev) => !prev)}
        overlayActive={overlayVisible}
        persona={state.snapshot?.persona}
        voice={state.snapshot?.voice}
        engineMode={state.snapshot?.engine_mode}
        onStop={() => void state.control("stop_all")}
        ownerProfile={state.snapshot?.settings?.owner_profile}
        onActivatePersona={() => void state.switchPersona(persona)}
      >
        {state.error && (
          <div className="error-banner" role="alert">
            <span>{state.error}</span>
            <button
              className="icon-button"
              aria-label="Dismiss error"
              onClick={state.clearError}
            >
              <X size={16} />
            </button>
          </div>
        )}
        {!state.connected && !state.loading && view !== "Assistant" && (
          <div className="offline-banner">
            Backend offline · Showing last known state. Start the local service
            to save changes.
          </div>
        )}
        <div
          className={`view-content ${view === "Assistant" ? "dashboard-content" : ""}`}
        >
          {view === "Assistant" && (
            <Dashboard state={state} navigate={setView} initialPanel={pendingPanel} onPanelHandled={() => setPendingPanel(undefined)} />
          )}
          <Suspense fallback={<div className="offline-banner">Loading workspace…</div>}>
            {view === "Virtual Office" && (
              <VirtualOffice state={state} navigate={setView} />
            )}
            {view === "Projects" && (
              <Projects diagnostics={state.diagnostics} onSetup={onSetup} connected={state.connected}
                identityVerified={state.snapshot?.owner_identity?.state === "verified"} briefSession={briefSession} />
            )}
            {view === "Career" && <Career onSetup={onSetup} navigate={setView} />}
            {view === "Documents" && <Documents />}
            {view === "Media" && <Media />}
            {view === "Activity" && <Activity state={state} />}
            {view === "Settings" && <Settings state={state} onOpenPanel={panel => { setPendingPanel(panel); setView("Assistant"); }} />}
          </Suspense>
        </div>
        {state.notice && (
          <div className="notice" role="status">
            {state.notice}
          </div>
        )}
        {view !== "Assistant" && (
          <div className="sr-only">
            <VoiceDock state={state} onSetup={onSetup} view={view} />
          </div>
        )}
      </Shell>

      <FloatingOverlay
        state={state}
        visible={overlayVisible}
        onClose={() => setOverlayVisible(false)}
      />
    </div>
  );
}
