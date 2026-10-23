import { useEffect, useState } from "react";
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
type Target = keyof typeof targets;

type Viewport = "desktop" | "tablet" | "mobile";

export function Projects({
  diagnostics,
  onSetup,
}: {
  diagnostics: Diagnostics | null;
  onSetup?: () => void;
}) {
  const [target, setTarget] = useState<Target>("Website");
  const [projects, setProjects] = useState<BuilderProject[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [builderStatus, setBuilderStatus] = useState<BuilderStatus | null>(null);
  const [activeFile, setActiveFile] = useState<string | null>(null);
  const [fileContent, setFileContent] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"preview" | "code">("preview");
  const [viewport, setViewport] = useState<Viewport>("desktop");
  const [creatingGame, setCreatingGame] = useState<string | null>(null);
  const [androidDevices, setAndroidDevices] = useState<any[]>([]);
  const [installingApk, setInstallingApk] = useState(false);
  const [installResult, setInstallResult] = useState<string | null>(null);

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

  return (
    <>
      <SectionHeading
        title="Projects"
        subtitle="Your ideas. From source to something real."
      />
      <Tabs
        items={Object.keys(targets)}
        selected={target}
        onSelect={(v) => {
          setTarget(v as Target);
          setSelectedProjectId(null);
          setActiveFile(null);
          setViewMode("preview");
        }}
        label="Project target"
      />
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
                    sandbox="allow-scripts allow-same-origin"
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
              {activeProject?.build_record?.status === "completed"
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
                ? "Verified"
                : "Not verified"}
            </small>
          </div>

          <h3>Tool readiness</h3>
          {current.requirements.map((name) => {
            const isReady =
              targetStatus?.tools[name] ?? diagnostics?.tools[name] ?? false;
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

