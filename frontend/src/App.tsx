import { useState, type CSSProperties } from "react";
import { X } from "lucide-react";
import { Shell } from "./components/Shell";
import { VoiceDock } from "./components/VoiceDock";
import { FloatingOverlay } from "./components/FloatingOverlay";
import { Dashboard } from "./views/Dashboard";
import { Projects } from "./views/Projects";
import { Career, Documents, Media } from "./views/LocalFiles";
import { Activity } from "./views/Activity";
import { Settings } from "./views/Settings";
import { useAdix } from "./useAdix";
import type { View } from "./types";

export default function App() {
  const [view, setView] = useState<View>("Assistant");
  const [overlayVisible, setOverlayVisible] = useState(false);
  const state = useAdix();
  const onSetup = () => setView("Settings");

  return (
    <div
      className={state.snapshot?.settings.reduced_motion ? "reduce-motion" : ""}
      style={
        { "--glow": state.snapshot?.settings.glow ?? 0.7 } as CSSProperties
      }
    >
      <Shell
        view={view}
        navigate={setView}
        connected={state.connected}
        diagnostics={state.diagnostics}
        onToggleOverlay={() => setOverlayVisible((prev) => !prev)}
        overlayActive={overlayVisible}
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
            <Dashboard state={state} navigate={setView} />
          )}
          {view === "Projects" && (
            <Projects diagnostics={state.diagnostics} onSetup={onSetup} />
          )}
          {view === "Career" && <Career onSetup={onSetup} />}
          {view === "Documents" && <Documents />}
          {view === "Media" && <Media />}
          {view === "Activity" && <Activity state={state} />}
          {view === "Settings" && <Settings state={state} />}
        </div>
        {state.notice && (
          <div className="notice" role="status">
            {state.notice}
          </div>
        )}
        <VoiceDock state={state} onSetup={onSetup} view={view} />
      </Shell>

      <FloatingOverlay
        state={state}
        visible={overlayVisible}
        onClose={() => setOverlayVisible(false)}
      />
    </div>
  );
}
