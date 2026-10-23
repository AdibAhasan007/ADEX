import { useEffect, useState } from "react";
import { Activity as ActivityIcon, Code, FileText, Square, XCircle } from "lucide-react";
import { EmptyState, SectionHeading, Tabs } from "../components/Primitives";
import { api } from "../api";
import type { AdixState } from "../useAdix";
import type { ArtifactItem } from "../types";

export function Activity({ state }: { state: AdixState }) {
  const [filter, setFilter] = useState("All");
  const [selected, setSelected] = useState<string | null>(null);
  const [artifacts, setArtifacts] = useState<ArtifactItem[]>([]);
  const [loadingArtifacts, setLoadingArtifacts] = useState(false);
  const [selectedArtifact, setSelectedArtifact] = useState<string | null>(null);
  const [artifactContent, setArtifactContent] = useState<string | null>(null);
  const [contentLoading, setContentLoading] = useState(false);

  const tasks = state.snapshot?.tasks ?? [];
  const visible = tasks.filter(
    (t) =>
      filter === "All" ||
      (filter === "Needs attention"
        ? ["interrupted", "failed"].includes(t.status)
        : t.status === filter.toLowerCase()),
  );
  const task = tasks.find((t) => t.id === selected);

  useEffect(() => {
    setSelectedArtifact(null);
    setArtifactContent(null);
    if (!task) {
      setArtifacts([]);
      return;
    }

    let active = true;
    setLoadingArtifacts(true);
    api
      .getTaskArtifacts(task.id)
      .then((res) => {
        if (active) {
          setArtifacts(res.artifacts || []);
        }
      })
      .catch(() => {
        if (active) setArtifacts([]);
      })
      .finally(() => {
        if (active) setLoadingArtifacts(false);
      });

    return () => {
      active = false;
    };
  }, [task?.id, task?.status]);

  const handleSelectArtifact = async (path: string) => {
    if (!task) return;
    setSelectedArtifact(path);
    setContentLoading(true);
    try {
      const res = await api.getArtifactContent(task.id, path);
      setArtifactContent(res.content);
    } catch {
      setArtifactContent("Could not load artifact content.");
    } finally {
      setContentLoading(false);
    }
  };

  const isCancellable =
    task && ["queued", "running", "paused"].includes(task.status);

  return (
    <>
      <SectionHeading
        title="Activity"
        subtitle="Every task, every step, every result."
        action={
          <button
            className="button danger"
            disabled={!state.connected || state.busy}
            onClick={() => void state.control("stop_all")}
          >
            <Square size={14} />
            Stop all
          </button>
        }
      />
      <Tabs
        items={["All", "Running", "Queued", "Completed", "Needs attention"]}
        selected={filter}
        onSelect={setFilter}
        label="Task filter"
      />
      <div className="activity-workspace">
        <section className="task-list">
          {visible.length ? (
            visible.map((t) => (
              <button
                className={`task-row ${selected === t.id ? "selected" : ""}`}
                key={t.id}
                onClick={() => setSelected(t.id)}
              >
                <ActivityIcon size={18} />
                <span>
                  {t.title}
                  <small>{t.stage}</small>
                </span>
                <span className={`status-label status-${t.status}`}>
                  {t.status}
                </span>
              </button>
            ))
          ) : (
            <EmptyState
              title={
                filter === "All" ? "No task history yet" : "No matching tasks"
              }
              icon={<ActivityIcon size={32} strokeWidth={1} />}
            >
              Verified voice tasks and their evidence will appear here.
            </EmptyState>
          )}
        </section>
        <aside className="evidence-panel">
          <div className="evidence-panel-header">
            <h2 className="mono">TASK DETAILS</h2>
            {isCancellable && (
              <button
                className="button danger compact cancel-task-btn"
                onClick={() => void state.cancelTask(task.id)}
                title="Cancel this task"
                aria-label="Cancel task"
              >
                <XCircle size={13} />
                Cancel
              </button>
            )}
          </div>
          {task ? (
            <div className="task-detail-content">
              <h3>{task.title}</h3>
              <div className="task-meta-row">
                <span className={`status-label status-${task.status}`}>
                  {task.status}
                </span>
                <span className="task-stage-badge">{task.stage}</span>
              </div>
              <p className="muted small">
                Created: {new Date(task.created_at).toLocaleString()}
              </p>
              {task.project_id && (
                <p className="muted small mono">Workspace: {task.project_id}</p>
              )}

              <div className="artifacts-section">
                <h4 className="mono">ARTIFACT EVIDENCE</h4>
                {loadingArtifacts ? (
                  <p className="muted small">Loading artifacts...</p>
                ) : artifacts.length > 0 ? (
                  <div
                    className="artifacts-list"
                    role="list"
                    aria-label="Task artifacts"
                  >
                    {artifacts.map((a) => (
                      <button
                        key={a.path}
                        className={`artifact-item-btn ${
                          selectedArtifact === a.path ? "active" : ""
                        }`}
                        onClick={() => void handleSelectArtifact(a.path)}
                      >
                        {a.path.endsWith(".py") ||
                        a.path.endsWith(".js") ||
                        a.path.endsWith(".html") ? (
                          <Code size={13} />
                        ) : (
                          <FileText size={13} />
                        )}
                        <span className="artifact-path">{a.path}</span>
                        <span className="artifact-size">{a.size_bytes} B</span>
                      </button>
                    ))}
                  </div>
                ) : (
                  <p className="muted small">No artifact evidence recorded.</p>
                )}

                {selectedArtifact && (
                  <div className="artifact-preview">
                    <div className="artifact-preview-header">
                      <span className="mono">{selectedArtifact}</span>
                    </div>
                    {contentLoading ? (
                      <p className="muted small">Loading...</p>
                    ) : (
                      <pre className="artifact-code-view">
                        <code>{artifactContent}</code>
                      </pre>
                    )}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <p className="muted">
              Select a task to inspect its state and evidence.
            </p>
          )}
        </aside>
      </div>
    </>
  );
}
