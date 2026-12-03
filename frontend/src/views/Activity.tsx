import { useEffect, useState } from "react";
import { Activity as ActivityIcon, Code, FileText, Play, Square, XCircle } from "lucide-react";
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
        ? ["interrupted", "failed", "blocked"].includes(t.status)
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
    task && ["queued", "running", "verifying", "paused"].includes(task.status);
  const isResumable =
    task && ["interrupted", "failed", "paused"].includes(task.status);
  const ownerReady = state.snapshot?.voice?.command_authorization_ready === true;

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
            <div className="header-actions-group">
              {isResumable && (
                <button
                  className="button primary compact resume-task-btn"
                  onClick={() => void state.resumeTask?.(task.id)}
                  disabled={!ownerReady || !state.connected || state.busy}
                  title="Review saved outcomes and obtain fresh owner authorization before resuming"
                  aria-label="Resume task"
                >
                  <Play size={13} />
                  Resume
                </button>
              )}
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
              {task.error_code && <p className="small" role="status"><strong>{task.error_stage ?? "execution"}:</strong> <code>{task.error_code}</code></p>}
              {task.recovery_action && <p className="small muted">{task.recovery_action}</p>}
              {isResumable && !ownerReady && <p className="small muted">Fresh owner authorization is required before this task can resume. Review saved outcomes first.</p>}
              {task.verification_records?.length ? <section aria-label="Acceptance checks">
                <h4>ACCEPTANCE CHECKS</h4>
                {task.verification_records.map(record => <p key={record.criterion_id} className="small">
                  <strong>{record.criterion_id}: {record.passed ? "Passed" : "Unavailable or failed"}</strong> · {record.summary}
                </p>)}
              </section> : null}

              {task.steps && task.steps.length > 0 && (
                <div className="task-steps-section">
                  <h4 className="mono">EXECUTION TIMELINE ({task.steps.length} STEPS)</h4>
                  <div className="task-steps-timeline" role="list" aria-label="Task execution steps">
                    {task.steps.map((s) => (
                      <div key={s.step_index} className="task-step-card">
                        <div className="task-step-header">
                          <span className="task-step-badge">Step {s.step_index}</span>
                          {s.tool_call && (
                            <span className="task-step-tool mono">{s.tool_call.tool_name}</span>
                          )}
                          {s.tool_result && (
                            <span className={`task-step-status ${s.tool_result.success ? "success" : "failed"}`}>
                              {s.tool_result.success ? "✓ OK" : "✗ FAILED"}
                            </span>
                          )}
                        </div>
                        {s.thought && <p className="task-step-thought">{s.thought}</p>}
                        {s.verdict && (
                          <p className="task-step-verdict">
                            <strong>Verdict:</strong> {s.verdict}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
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
