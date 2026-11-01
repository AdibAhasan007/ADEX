import { lazy, Suspense, useEffect, useRef, useState, type MutableRefObject } from "react";
import type { AgencyBriefSession } from "../components/AgencyBriefPanel";
import {
  Code2,
  ExternalLink,
  Eye,
  FileCode2,
  FolderGit2,
  Gamepad2,
  Monitor,
  ShieldCheck,
  Smartphone,
  Tablet,
} from "lucide-react";
import {
  EmptyState,
  SectionHeading,
  SetupNote,
  Tabs,
} from "../components/Primitives";
import { api } from "../api";
import type {
  BuilderProject,
  BuilderStatus,
  BuilderTarget,
  Diagnostics,
} from "../types";

const targets = {
  Website: {
    key: "website" as BuilderTarget,
    route: "Web workspace",
    icon: Monitor,
    requirements: ["node", "git"],
    description: "Responsive websites, local previews and build evidence.",
  },
  Games: {
    key: "game" as BuilderTarget,
    route: "2D Canvas & Web Audio",
    icon: Gamepad2,
    requirements: ["html5_canvas", "web_audio", "touch_controls"],
    description: "Interactive 2D retro arcade games (Snake, Space Shooter, Breakout) with procedural sound synthesis.",
  },
  Android: {
    key: "android" as BuilderTarget,
    route: "Flutter + Android SDK",
    icon: Smartphone,
    requirements: ["flutter", "adb", "java", "android_sdk"],
    description: "Android source, APK builds and physical-device verification.",
  },
  iOS: {
    key: "ios" as BuilderTarget,
    route: "SwiftPM + xtool",
    icon: Smartphone,
    requirements: ["wsl", "swift", "xtool", "apple_developer_team"],
    description:
      "Native iOS builds through WSL. Apple SDK, signing and a physical device are required.",
  },
};
const AgencyBriefPanel = lazy(() => import("../components/AgencyBriefPanel").then(module => ({ default: module.AgencyBriefPanel })));
type Target = keyof typeof targets;

type Viewport = "desktop" | "tablet" | "mobile";

export function Projects({
  diagnostics,
  onSetup,
  connected = true,
  identityVerified = false,
  briefSession,
}: {
  diagnostics: Diagnostics | null;
  onSetup?: () => void;
  connected?: boolean;
  identityVerified?: boolean;
  briefSession?: MutableRefObject<AgencyBriefSession | null>;
}) {
  const [showBriefs, setShowBriefs] = useState(false);
  const localBriefSession = useRef<AgencyBriefSession | null>(null);
  const [target, setTarget] = useState<Target>("Website");
  const [projects, setProjects] = useState<BuilderProject[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [builderStatus, setBuilderStatus] = useState<BuilderStatus | null>(null);
  const [activeFile, setActiveFile] = useState<string | null>(null);
  const [fileContent, setFileContent] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"preview" | "code">("preview");
  const [viewport, setViewport] = useState<Viewport>("desktop");
  const [creatingGame, setCreatingGame] = useState<string | null>(null);
  const [creatingWeb, setCreatingWeb] = useState<string | null>(null);
  const [customWebTitle, setCustomWebTitle] = useState("");
  const [customWebPrompt, setCustomWebPrompt] = useState("");
  const [buildError, setBuildError] = useState<string | null>(null);

  const [activeB2BLead, setActiveB2BLead] = useState<{
    job_title: string;
    company_name: string;
    quote: string;
    timeline: string;
    proposal_markdown?: string;
  } | null>(() => {
    try {
      const saved = localStorage.getItem("adex_active_b2b_lead");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    const sync = () => {
      try {
        const saved = localStorage.getItem("adex_active_b2b_lead");
        setActiveB2BLead(saved ? JSON.parse(saved) : null);
      } catch {
        setActiveB2BLead(null);
      }
    };
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, []);
  const [androidDevices, setAndroidDevices] = useState<any[]>([]);
  const [installingApk, setInstallingApk] = useState(false);
  const [installResult, setInstallResult] = useState<string | null>(null);
  const [creatingAndroid, setCreatingAndroid] = useState<string | null>(null);
  const [customAndroidTitle, setCustomAndroidTitle] = useState("");
  const [customAndroidPrompt, setCustomAndroidPrompt] = useState("");
  const [compilingApk, setCompilingApk] = useState(false);
  const [apkCompileResult, setApkCompileResult] = useState<string | null>(null);

  const current = targets[target];
  const Icon = current.icon;

  useEffect(() => {
    let active = true;
    api
      .getBuilderStatus()
      .then((res) => {
        if (active) setBuilderStatus(res);
      })
      .catch(() => {});

    api
      .getBuilderProjects()
      .then((res) => {
        if (active) {
          setProjects(Array.isArray(res) ? res : []);
        }
      })
      .catch(() => {
        if (active) setProjects([]);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (target === "Android") {
      api.getAndroidDevices().then((res) => setAndroidDevices(res.devices || [])).catch(() => {});
    }
  }, [target]);

  const handleCreateGame = async (gameType: "snake" | "space_shooter" | "breakout") => {
    setCreatingGame(gameType);
    const names = {
      snake: "Cyberpunk Snake",
      space_shooter: "Neon Space Shooter",
      breakout: "Neon Breakout",
    };
    try {
      const res = await api.buildProject("game", names[gameType], `Interactive 2D ${gameType} game`, gameType);
      const list = await api.getBuilderProjects();
      setProjects(Array.isArray(list) ? list : []);
      if (res.project_id) {
        setSelectedProjectId(res.project_id);
        setActiveFile("index.html");
        setViewMode("preview");
      }
    } catch {
      // ignore
    } finally {
      setCreatingGame(null);
    }
  };

  const handleCreateWeb = async (title: string, prompt: string) => {
    setCreatingWeb(title);
    setBuildError(null);
    try {
      const res = await api.buildProject("web", title, prompt);
      const list = await api.getBuilderProjects();
      setProjects(Array.isArray(list) ? list : []);
      if (res?.project_id) {
        setSelectedProjectId(res.project_id);
        setActiveFile("index.html");
        setViewMode("preview");
      }
    } catch (err: any) {
      setBuildError(err?.message || "Failed to build web project");
    } finally {
      setCreatingWeb(null);
    }
  };

  const handleCreateAndroid = async (title: string, prompt: string) => {
    setCreatingAndroid(title);
    setBuildError(null);
    try {
      const res = await api.buildProject("android", title, prompt);
      const list = await api.getBuilderProjects();
      setProjects(Array.isArray(list) ? list : []);
      if (res?.project_id) {
        setSelectedProjectId(res.project_id);
        setActiveFile("lib/main.dart");
        setViewMode("code");
      }
    } catch (err: any) {
      setBuildError(err?.message || "Failed to scaffold Android project");
    } finally {
      setCreatingAndroid(null);
    }
  };

  const handleBuildApk = async () => {
    if (!activeProject?.project_id) return;
    setCompilingApk(true);
    setApkCompileResult(null);
    setBuildError(null);
    try {
      const res = await api.buildAndroidProject(activeProject.project_id);
      const list = await api.getBuilderProjects();
      setProjects(Array.isArray(list) ? list : []);
      if (res?.status === "completed" && res?.apk_path) {
        setApkCompileResult("APK compiled successfully!");
      } else {
        setApkCompileResult(`APK status: ${res?.summary || res?.status || "Build finished"}`);
      }
    } catch (err: any) {
      setBuildError(err?.message || "Failed to compile APK");
    } finally {
      setCompilingApk(false);
    }
  };

  const handleInstallApk = async () => {
    if (!activeProject?.build_record?.apk_path) return;
    setInstallingApk(true);
    setInstallResult(null);
    try {
      const res = await api.installAndroidApk(activeProject.build_record.apk_path);
      if (res.success) {
        setInstallResult("Installed successfully to device!");
      } else {
        setInstallResult(`Install failed: ${res.error || res.stderr || "Unknown error"}`);
      }
    } catch (e: any) {
      setInstallResult(`Install error: ${e.message}`);
    } finally {
      setInstallingApk(false);
    }
  };

  const matchingProjects = (Array.isArray(projects) ? projects : []).filter(
    (p) => p && typeof p.target === "string" && p.target.toLowerCase() === current.key,
  );

  const activeProject =
    matchingProjects.find((p) => p.project_id === selectedProjectId) ||
    matchingProjects[0] ||
    null;


  useEffect(() => {
    if (activeProject && !activeFile && activeProject.files.length > 0) {
      const defaultFile =
        activeProject.files.find((f) => f.endsWith(".html") || f.endsWith(".dart") || f.endsWith(".swift")) ||
        activeProject.files[0];
      setActiveFile(defaultFile);
    }
  }, [activeProject?.project_id]);

  useEffect(() => {
    if (!activeProject || !activeFile) {
      setFileContent(null);
      return;
    }
    let active = true;
    api
      .getArtifactContent(activeProject.project_id, activeFile)
      .then((res) => {
        if (active) setFileContent(res.content);
      })
      .catch(() => {
        if (active) setFileContent("// Could not load file content.");
      });

    return () => {
      active = false;
    };
  }, [activeProject?.project_id, activeFile]);

  const targetStatus = builderStatus ? builderStatus[current.key] : null;

  const navigation = <Tabs items={[...Object.keys(targets), "Client briefs"]} selected={showBriefs ? "Client briefs" : target}
    onSelect={value => {
      setShowBriefs(value === "Client briefs");
      if (value !== "Client briefs") { setTarget(value as Target); setSelectedProjectId(null); setActiveFile(null); setViewMode("preview"); }
    }} label="Project target" />;
  if (showBriefs) return <>
    <SectionHeading title="Projects" subtitle="Supplied scope, version history and proposal drafts." />
    {navigation}
    <Suspense fallback={<p className="muted">Loading client brief workspace…</p>}>
      <AgencyBriefPanel connected={connected} identityVerified={identityVerified} onSetup={onSetup} draftSession={briefSession ?? localBriefSession} />
    </Suspense>
  </>;

  return (
    <>
      <SectionHeading
        title="Projects"
        subtitle="Your ideas. From source to something real."
      />
      {navigation}
      <div className="workspace-grid">
        <aside className="file-rail">
          <h2 className="mono">PROJECT FILES</h2>
          {activeProject && activeProject.files.length > 0 ? (
            <div className="project-files-list">
              {matchingProjects.length > 1 && (
                <select
                  className="project-select"
                  value={activeProject.project_id}
                  onChange={(e) => {
                    setSelectedProjectId(e.target.value);
                    setActiveFile(null);
                  }}
                  aria-label="Select project"
                >
                  {matchingProjects.map((p) => (
                    <option key={p.project_id} value={p.project_id}>
                      {p.title}
                    </option>
                  ))}
                </select>
              )}
              <div className="project-badge">
                <FolderGit2 size={13} />
                <span className="mono">{activeProject.project_id}</span>
              </div>
              {activeProject.files.map((file) => (
                <button
                  key={file}
                  className={`project-file-item ${activeFile === file ? "active" : ""}`}
                  onClick={() => {
                    setActiveFile(file);
                    if (target !== "Website") setViewMode("code");
                  }}
                >
                  <FileCode2 size={13} />
                  <span>{file}</span>
                </button>
              ))}
            </div>
          ) : (
            <div className="rail-empty">
              <FileCode2 size={23} />
              <p>No source files yet</p>
            </div>
          )}
        </aside>

        <section className="workspace-canvas">
          {target === "Games" && (
            <div className="game-template-bar">
              <span className="game-template-label">Launch Game:</span>
              <button
                className="game-launch-btn"
                disabled={creatingGame !== null}
                onClick={() => void handleCreateGame("snake")}
              >
                🐍 Cyberpunk Snake
              </button>
              <button
                className="game-launch-btn"
                disabled={creatingGame !== null}
                onClick={() => void handleCreateGame("space_shooter")}
              >
                🚀 Neon Space Shooter
              </button>
              <button
                className="game-launch-btn"
                disabled={creatingGame !== null}
                onClick={() => void handleCreateGame("breakout")}
              >
                🧱 Neon Breakout
              </button>
              {creatingGame && (
                <span className="game-template-label" style={{ color: "#4ade80" }}>
                  Scaffolding {creatingGame}…
                </span>
              )}
            </div>
          )}

          {target === "Android" && (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px", margin: "10px 0" }}>
              <div className="game-template-bar">
                <span className="game-template-label">Create Android App:</span>
                <button
                  className="game-launch-btn"
                  disabled={creatingAndroid !== null}
                  onClick={() => void handleCreateAndroid("Mobile Dashboard", "Executive mobile metrics dashboard with responsive KPI cards")}
                >
                  📱 Mobile Dashboard
                </button>
                <button
                  className="game-launch-btn"
                  disabled={creatingAndroid !== null}
                  onClick={() => void handleCreateAndroid("Mobile Storefront", "Flutter mobile ecommerce product browser with cart drawer")}
                >
                  🛍️ Mobile Storefront
                </button>
                <button
                  className="game-launch-btn"
                  disabled={creatingAndroid !== null}
                  onClick={() => void handleCreateAndroid("Smart IoT Controller", "Bluetooth / Smart home control UI with quick toggle chips")}
                >
                  ⚡ Smart IoT Controller
                </button>
                {creatingAndroid && (
                  <span className="game-template-label" style={{ color: "var(--accent)" }}>
                    Scaffolding {creatingAndroid}…
                  </span>
                )}
              </div>

              {/* CUSTOM ANDROID APP INPUT BAR */}
              <div style={{ display: "flex", gap: "8px", alignItems: "center", background: "#081620", padding: "8px 12px", borderRadius: "6px", border: "1px solid #16323e" }}>
                <input
                  type="text"
                  placeholder="Android App Title (e.g. HealthTracker Mobile)"
                  value={customAndroidTitle}
                  onChange={(e) => setCustomAndroidTitle(e.target.value)}
                  style={{ flex: 1, background: "#040b10", border: "1px solid #1a3844", borderRadius: "4px", padding: "6px 10px", color: "#dcf2f8", fontSize: "11px" }}
                />
                <input
                  type="text"
                  placeholder="Features / Prompt (e.g. Flutter Material 3, dark theme, local SQLite sync, charts)"
                  value={customAndroidPrompt}
                  onChange={(e) => setCustomAndroidPrompt(e.target.value)}
                  style={{ flex: 1.5, background: "#040b10", border: "1px solid #1a3844", borderRadius: "4px", padding: "6px 10px", color: "#dcf2f8", fontSize: "11px" }}
                />
                <button
                  type="button"
                  className="game-launch-btn"
                  disabled={creatingAndroid !== null || !customAndroidTitle.trim()}
                  onClick={() => {
                    if (!customAndroidTitle.trim()) return;
                    void handleCreateAndroid(customAndroidTitle.trim(), customAndroidPrompt.trim());
                    setCustomAndroidTitle("");
                    setCustomAndroidPrompt("");
                  }}
                  style={{ background: "#4ade80", color: "#041018", fontWeight: 700, padding: "6px 14px", borderRadius: "4px", border: "none", cursor: "pointer", fontSize: "11px", whiteSpace: "nowrap" }}
                >
                  🚀 Build Android App
                </button>
              </div>

              {/* APK COMPILATION & ACTION CONTROLS */}
              {activeProject && (
                <div style={{ display: "flex", gap: "10px", alignItems: "center", background: "rgba(16, 185, 129, 0.08)", border: "1px solid rgba(16, 185, 129, 0.25)", padding: "8px 12px", borderRadius: "6px", flexWrap: "wrap" }}>
                  <span style={{ fontSize: "11px", color: "#6ee7b7", fontWeight: 600 }}>
                    📦 Project: <strong>{activeProject.title}</strong>
                  </span>
                  <button
                    type="button"
                    className="button primary compact"
                    disabled={compilingApk}
                    onClick={() => void handleBuildApk()}
                    style={{ padding: "4px 10px", fontSize: "11px" }}
                  >
                    {compilingApk ? "⚡ Compiling APK…" : "⚡ Compile Debug APK"}
                  </button>
                  {activeProject.build_record?.apk_path && (
                    <a
                      href={`/api/builders/download/${activeProject.project_id}/${activeProject.build_record.apk_path}`}
                      download
                      className="button secondary compact"
                      style={{ padding: "4px 10px", fontSize: "11px", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: "4px" }}
                    >
                      📲 Download APK
                    </a>
                  )}
                  {apkCompileResult && (
                    <span style={{ fontSize: "11px", color: "#a7f3d0" }}>{apkCompileResult}</span>
                  )}
                </div>
              )}
            </div>
          )}

          {target === "Website" && (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px", margin: "10px 0" }}>
              {activeB2BLead && (
                <div style={{ background: "rgba(68, 220, 226, 0.08)", border: "1px solid rgba(68, 220, 226, 0.3)", borderRadius: "6px", padding: "8px 12px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                    <span style={{ fontSize: "10px", color: "#44dce2", fontWeight: 700 }}>🎯 ACTIVE B2B DEAL READY TO SCAFFOLD:</span>
                    <strong style={{ fontSize: "12px", color: "#f8fafc" }}>{activeB2BLead.job_title}</strong>
                    <span style={{ fontSize: "11px", color: "#34d399", fontWeight: 700 }}>({activeB2BLead.quote})</span>
                  </div>
                  <button
                    type="button"
                    className="game-launch-btn"
                    disabled={creatingWeb !== null}
                    onClick={() => {
                      const fullPrompt = activeB2BLead.proposal_markdown
                        ? `Client: ${activeB2BLead.company_name} (${activeB2BLead.quote})\nScope & Requirements:\n${activeB2BLead.proposal_markdown.slice(0, 4000)}`
                        : `Client prototype for ${activeB2BLead.company_name} (${activeB2BLead.quote})`;
                      void handleCreateWeb(activeB2BLead.job_title, fullPrompt);
                    }}
                    style={{ background: "#44dce2", color: "#041018", fontWeight: 700, padding: "5px 12px", borderRadius: "4px", border: "none", cursor: "pointer" }}
                  >
                    ⚡ Auto-Build Client Prototype
                  </button>
                </div>
              )}

              <div className="game-template-bar">
                <span className="game-template-label">Create Web App:</span>
                <button
                  className="game-launch-btn"
                  disabled={creatingWeb !== null}
                  onClick={() => void handleCreateWeb("Personal Portfolio", "Modern responsive personal showcase portfolio")}
                >
                  🌐 Personal Portfolio
                </button>
                <button
                  className="game-launch-btn"
                  disabled={creatingWeb !== null}
                  onClick={() => void handleCreateWeb("Cyber Calculator", "Interactive glassmorphic calculation utility")}
                >
                  🧮 Cyber Calculator
                </button>
                <button
                  className="game-launch-btn"
                  disabled={creatingWeb !== null}
                  onClick={() => void handleCreateWeb("TaskFlow Kanban", "Responsive productivity task management board")}
                >
                  📝 TaskFlow Kanban
                </button>
                {creatingWeb && (
                  <span className="game-template-label" style={{ color: "var(--accent)" }}>
                    Building {creatingWeb}…
                  </span>
                )}
              </div>

              {/* CUSTOM WEB APP BUILDER INPUT BAR */}
              <div style={{ display: "flex", gap: "8px", alignItems: "center", background: "#081620", padding: "8px 12px", borderRadius: "6px", border: "1px solid #16323e" }}>
                <input
                  type="text"
                  placeholder="Custom App Title (e.g. AI SaaS Analytics Portal)"
                  value={customWebTitle}
                  onChange={(e) => setCustomWebTitle(e.target.value)}
                  style={{ flex: 1, background: "#040b10", border: "1px solid #1a3844", borderRadius: "4px", padding: "6px 10px", color: "#dcf2f8", fontSize: "11px" }}
                />
                <input
                  type="text"
                  placeholder="Features / Prompt (e.g. dark glassmorphism, responsive live charts, pricing cards)"
                  value={customWebPrompt}
                  onChange={(e) => setCustomWebPrompt(e.target.value)}
                  style={{ flex: 1.5, background: "#040b10", border: "1px solid #1a3844", borderRadius: "4px", padding: "6px 10px", color: "#dcf2f8", fontSize: "11px" }}
                />
                <button
                  type="button"
                  className="game-launch-btn"
                  disabled={creatingWeb !== null || !customWebTitle.trim()}
                  onClick={() => {
                    if (!customWebTitle.trim()) return;
                    void handleCreateWeb(customWebTitle.trim(), customWebPrompt.trim());
                    setCustomWebTitle("");
                    setCustomWebPrompt("");
                  }}
                  style={{ background: "#44dce2", color: "#041018", fontWeight: 700, padding: "6px 14px", borderRadius: "4px", border: "none", cursor: "pointer", fontSize: "11px", whiteSpace: "nowrap" }}
                >
                  🚀 Build Custom App
                </button>
              </div>
              {buildError && (
                <div style={{ color: "#f87171", background: "rgba(239, 68, 68, 0.12)", border: "1px solid rgba(239, 68, 68, 0.3)", borderRadius: "4px", padding: "6px 10px", fontSize: "11px", marginTop: "8px" }}>
                  ⚠️ {buildError}
                </div>
              )}
            </div>
          )}

          <div className="canvas-toolbar">
            <Icon size={17} />
            <span>{current.route}</span>

            {activeProject && (target === "Website" || target === "Games") && (
              <div className="viewport-switcher">
                <button
                  className={`icon-button ${viewport === "desktop" ? "active" : ""}`}
                  onClick={() => setViewport("desktop")}
                  title="Desktop View"
                  aria-label="Desktop viewport"
                >
                  <Monitor size={14} />
                </button>
                <button
                  className={`icon-button ${viewport === "tablet" ? "active" : ""}`}
                  onClick={() => setViewport("tablet")}
                  title="Tablet View (768px)"
                  aria-label="Tablet viewport"
                >
                  <Tablet size={14} />
                </button>
                <button
                  className={`icon-button ${viewport === "mobile" ? "active" : ""}`}
                  onClick={() => setViewport("mobile")}
                  title="Mobile View (375px)"
                  aria-label="Mobile viewport"
                >
                  <Smartphone size={14} />
                </button>
              </div>
            )}

            {activeProject && (
              <div className="canvas-actions">
                {(target === "Website" || target === "Games") && (
                  <button
                    className="button quiet compact"
                    onClick={() => setViewMode(viewMode === "preview" ? "code" : "preview")}
                    aria-label={viewMode === "preview" ? "View source code" : "View live preview"}
                  >
                    {viewMode === "preview" ? <Code2 size={13} /> : <Eye size={13} />}
                    {viewMode === "preview" ? "View Code" : "Live Preview"}
                  </button>
                )}
                {(target === "Website" || target === "Games") && viewMode === "preview" && (
                  <a
                    href={api.getPreviewUrl(activeProject.project_id)}
                    target="_blank"
                    rel="noreferrer"
                    className="button quiet compact"
                    title="Open in new window"
                    aria-label="Open preview in new tab"
                  >
                    <ExternalLink size={13} />
                  </a>
                )}
              </div>
            )}

            <span className="subtle-tag">
              {target === "iOS"
                ? "DEVICE TEST PENDING"
                : activeProject
                ? "READY"
                : "NO BUILD YET"}
            </span>
          </div>

          {activeProject ? (
            viewMode === "preview" && (target === "Website" || target === "Games") ? (
              <div className="preview-canvas-wrap">
                <div className={`preview-viewport ${viewport}`}>
                  <iframe
                    src={api.getPreviewUrl(activeProject.project_id)}
                    title={`Live preview of ${activeProject.title}`}
                    className="preview-iframe"
                    sandbox="allow-scripts"
                  />
                </div>
              </div>
            ) : (

              <div className="code-canvas-wrap">
                <div className="code-canvas-header">
                  <span className="mono">{activeFile}</span>
                </div>
                <pre className="code-canvas-content">
                  <code>{fileContent ?? "Loading file content..."}</code>
                </pre>
              </div>
            )
          ) : (
            <EmptyState
              title="No projects yet"
              icon={<Code2 size={36} strokeWidth={1} />}
            >
              <p>Describe what you want to build using voice or activity.</p>
              <p className="muted">{current.description}</p>
            </EmptyState>
          )}
        </section>

        <aside className="evidence-panel">
          <h2 className="mono">BUILD EVIDENCE</h2>
          <div className="evidence-row">
            <ShieldCheck size={16} />
            <span>Source</span>
            <small className={activeProject ? "ready-text" : ""}>
              {activeProject ? "Generated" : "Not scaffolded"}
            </small>
          </div>
          <div className="evidence-row">
            <ShieldCheck size={16} />
            <span>Preflight</span>
            <small className={targetStatus?.ready ? "ready-text" : "attention-text"}>
              {targetStatus?.ready ? "Passed" : "Incomplete"}
            </small>
          </div>
          <div className="evidence-row">
            <ShieldCheck size={16} />
            <span>Build</span>
            <small className={activeProject?.build_record?.status === "completed" ? "ready-text" : ""}>
              {target === "Website" || target === "Games" ? activeProject ? "Source draft" : "Pending" : activeProject?.build_record?.status === "completed"
                ? "Compiled"
                : activeProject?.build_record?.status === "tools_missing"
                ? "Tools missing"
                : activeProject
                ? "Ready"
                : "Pending"}
            </small>
          </div>
          <div className="evidence-row">
            <ShieldCheck size={16} />
            <span>Runtime test</span>
            <small className="attention-text">
              {target === "iOS"
                ? "Physical device required"
                : target === "Android"
                ? activeProject?.runtime_verification || "Pending device/emulator"
                : activeProject
                ? "Not exercised"
                : "Not verified"}
            </small>
          </div>

          <h3>Tool readiness</h3>
          {current.requirements.map((name) => {
            const isReady =
              name === "touch_controls"
                ? targetStatus?.tools?.touch_controls ?? targetStatus?.tools?.touch_input ?? true
                : name === "html5_canvas"
                ? targetStatus?.tools?.html5_canvas ?? (typeof window !== "undefined" && Boolean(document.createElement("canvas").getContext("2d")))
                : name === "web_audio"
                ? targetStatus?.tools?.web_audio ?? (typeof window !== "undefined" && Boolean(window.AudioContext || (window as any).webkitAudioContext))
                : targetStatus?.tools?.[name] ?? diagnostics?.tools?.[name] ?? false;
            return (
              <div className="tool-row" key={name}>
                <span>{name}</span>
                <span className={isReady ? "ready-text" : "attention-text"}>
                  {isReady ? "Detected" : "Not found"}
                </span>
              </div>
            );
          })}

          {target === "Android" && (
            <div className="tool-row" style={{ marginTop: "14px", flexDirection: "column", alignItems: "flex-start", gap: "6px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", width: "100%" }}>
                <span>Physical / ADB Devices</span>
                <span className={androidDevices.length > 0 ? "ready-text" : "attention-text"}>
                  {androidDevices.length > 0 ? `${androidDevices.length} Connected` : "0 Connected"}
                </span>
              </div>
              {androidDevices.map((d, i) => (
                <small key={i} className="mono" style={{ color: "#5eead4", fontSize: "10px" }}>
                  {d.model ? `${d.model} (${d.serial})` : d.serial}
                </small>
              ))}
              {activeProject?.build_record?.apk_path && androidDevices.length > 0 && (
                <button
                  className="button quiet compact"
                  style={{ marginTop: "6px", width: "100%" }}
                  disabled={installingApk}
                  onClick={handleInstallApk}
                >
                  {installingApk ? "Installing APK…" : "📲 Install APK to Device"}
                </button>
              )}
              {installResult && (
                <small style={{ color: installResult.includes("success") ? "#4ade80" : "#f87171", fontSize: "10px" }}>
                  {installResult}
                </small>
              )}
            </div>
          )}

          {target === "iOS" && (
            <p className="muted small" style={{ marginTop: "14px" }}>
              {targetStatus?.truthful_boundary ??
                "WSL presence alone does not verify xtool, Swift, the Apple SDK or signing. No Windows iOS simulator is provided."}
            </p>
          )}
        </aside>
      </div>

      <SetupNote onSetup={onSetup ?? (() => {})}>
        Project generation starts with a verified voice request or autonomous task runner.
      </SetupNote>
    </>
  );
}

