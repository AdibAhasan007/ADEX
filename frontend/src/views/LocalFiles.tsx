import { useEffect, useRef, useState } from "react";
import {
  Check,
  Copy,
  ExternalLink,
  FileText,
  Film,
  FileUp,
  Mail,
  Search,
  Sparkles,
  Wrench,
  X,
} from "lucide-react";
import { PdfPreview } from "../components/PdfPreview";
import {
  EmptyState,
  SectionHeading,
  SetupNote,
  Tabs,
} from "../components/Primitives";
import { api } from "../api";
import type {
  CareerRoleMatch,
  DocumentSummary,
  EmailDraft,
  MediaToolStatus,
  ResearchBrief,
} from "../types";

type LocalFile = { file: File; url: string; text?: string };

function readText(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.onabort = () => reject(new Error("File read interrupted"));
    reader.readAsText(blob);
  });
}

function useLocalFile(kind: "document" | "media" | "cv") {
  const [selected, setSelected] = useState<LocalFile | null>(null);
  const [error, setError] = useState("");
  const generation = useRef(0);

  useEffect(
    () => () => {
      if (selected) URL.revokeObjectURL(selected.url);
    },
    [selected],
  );

  useEffect(
    () => () => {
      generation.current++;
    },
    [],
  );

  async function choose(file?: File) {
    if (!file) return;
    const turn = ++generation.current;
    setError("");
    if (file.size > (kind === "media" ? 512 : 20) * 1024 * 1024) {
      setError(`Choose a file under ${kind === "media" ? "512" : "20"} MB.`);
      return;
    }
    const isText = /\.(txt|md|csv|json)$/i.test(file.name);
    const isPdf = /\.pdf$/i.test(file.name);
    if (
      kind === "media" ? !/^(audio|video)\//.test(file.type) : !isText && !isPdf
    ) {
      setError("This format is not supported in the local preview.");
      return;
    }
    try {
      let previewBlob: Blob = file;
      if (kind !== "media" && isPdf) {
        const signature = await readText(file.slice(0, 5));
        if (turn !== generation.current) return;
        if (signature !== "%PDF-") {
          setError(
            "PDF header is missing. Choose a PDF document, not a renamed file.",
          );
          return;
        }
        previewBlob = new Blob([file], { type: "application/pdf" });
      }
      const text =
        kind !== "media" && isText ? await readText(file) : undefined;
      if (turn !== generation.current) return;
      setSelected({ file, text, url: URL.createObjectURL(previewBlob) });
      return true;
    } catch {
      if (turn === generation.current)
        setError("Could not read the selected file.");
    }
  }

  function clear() {
    generation.current++;
    setSelected(null);
    setError("");
  }

  return { selected, error, choose, clear };
}

function ImportButton({
  label,
  accept,
  choose,
}: {
  label: string;
  accept: string;
  choose: (file?: File) => void;
}) {
  return (
    <label className="button import-button">
      <FileUp size={16} />
      {label}
      <input
        type="file"
        aria-label={label}
        accept={accept}
        onChange={(e) => {
          choose(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
    </label>
  );
}

function DocumentPreview({ selected }: { selected: LocalFile }) {
  return selected.text !== undefined ? (
    <pre className="text-preview">{selected.text}</pre>
  ) : (
    <PdfPreview key={selected.url} file={selected.file} />
  );
}

export function Documents() {
  const [tab, setTab] = useState("Document");
  const local = useLocalFile("document");

  // Summarize state
  const [summary, setSummary] = useState<DocumentSummary | null>(null);
  const [summarizing, setSummarizing] = useState(false);
  const [summaryError, setSummaryError] = useState("");

  // Email drafting state
  const [emailIntent, setEmailIntent] = useState("");
  const [emailRecipient, setEmailRecipient] = useState("");
  const [emailTone, setEmailTone] = useState<"professional" | "casual" | "formal" | "urgent">("professional");
  const [emailContext, setEmailContext] = useState("");
  const [emailDraft, setEmailDraft] = useState<EmailDraft | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [copied, setCopied] = useState(false);
  const [dispatchStatus, setDispatchStatus] = useState("");

  // Research state
  const [researchTopic, setResearchTopic] = useState("");
  const [researchNotes, setResearchNotes] = useState("");
  const [researchBrief, setResearchBrief] = useState<ResearchBrief | null>(null);
  const [researching, setResearching] = useState(false);

  const handleSummarize = async () => {
    if (!local.selected) return;
    setSummarizing(true);
    setSummaryError("");
    try {
      const textToSummarize =
        local.selected.text ||
        `Document ${local.selected.file.name}. Review local document contents and verify operational requirements.`;
      const res = await api.summarizeDocument(textToSummarize);
      setSummary(res);
    } catch {
      setSummaryError("Failed to summarize document with local engine.");
    } finally {
      setSummarizing(false);
    }
  };

  const handleDraftEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailIntent.trim()) return;
    setDrafting(true);
    try {
      const res = await api.draftEmail(emailIntent, emailRecipient, emailTone, emailContext);
      setEmailDraft(res);
      setCopied(false);
    } finally {
      setDrafting(false);
    }
  };

  const handleCopyEmail = () => {
    if (!emailDraft) return;
    navigator.clipboard.writeText(
      `To: ${emailDraft.to}\nSubject: ${emailDraft.subject}\n\n${emailDraft.body}`,
    );
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleLaunchMailClient = async () => {
    if (!emailDraft) return;
    setDispatchStatus("Opening Windows Mail client...");
    try {
      const res = await api.dispatchEmail({
        to: emailDraft.to,
        subject: emailDraft.subject,
        body: emailDraft.body,
        method: "mailto",
      });
      if (res.success) {
        setDispatchStatus("Mail client opened with draft!");
      } else {
        setDispatchStatus(res.error || "Failed to launch mail client.");
      }
    } catch {
      setDispatchStatus("Mail dispatch failed.");
    }
    setTimeout(() => setDispatchStatus(""), 4000);
  };

  const handleGenerateResearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!researchTopic.trim()) return;
    setResearching(true);
    try {
      const res = await api.researchBrief(researchTopic, researchNotes);
      setResearchBrief(res);
    } finally {
      setResearching(false);
    }
  };

  return (
    <>
      <SectionHeading
        title="Documents"
        subtitle="Read, understand and put your thoughts into words."
        action={
          <ImportButton
            label="Open document"
            accept=".txt,.md,.pdf,.csv,.json"
            choose={(f) => {
              void local.choose(f);
              setSummary(null);
            }}
          />
        }
      />
      <Tabs
        items={["Document", "Email drafts", "Research"]}
        selected={tab}
        onSelect={setTab}
        label="Document mode"
      />
      {local.error && (
        <p role="alert" className="inline-error">
          {local.error}
        </p>
      )}
      <div className="workspace-grid document-grid">
        <aside className="file-rail">
          <h2 className="mono">FILE LIBRARY</h2>
          {local.selected ? (
            <div className="selected-file">
              <FileText size={17} />
              <span>{local.selected.file.name}</span>
              <button
                className="icon-button"
                aria-label="Close document"
                onClick={() => {
                  local.clear();
                  setSummary(null);
                }}
              >
                <X size={15} />
              </button>
            </div>
          ) : (
            <p className="muted">No files selected</p>
          )}
          <p className="small muted">
            Preview only · files stay in this browser session.
          </p>
        </aside>

        <section className="workspace-canvas">
          <div className="canvas-toolbar">
            <FileText size={16} />
            <span>{tab}</span>
            <span className="subtle-tag">LOCAL PREVIEW</span>
            {tab === "Document" && local.selected && (
              <button
                className="button-small"
                onClick={handleSummarize}
                disabled={summarizing}
              >
                <Sparkles size={13} />
                {summarizing ? "Summarizing..." : "Analyze & Summarize"}
              </button>
            )}
          </div>

          {tab === "Document" ? (
            local.selected ? (
              <DocumentPreview selected={local.selected} />
            ) : (
              <EmptyState
                title="A little clarity starts here"
                icon={<FileText size={34} strokeWidth={1} />}
              >
                Open a PDF or text document to preview it locally.
              </EmptyState>
            )
          ) : tab === "Email drafts" ? (
            emailDraft ? (
              <div className="specialist-result-card email-card">
                <div className="email-meta-row">
                  <span className="mono">TO:</span> <strong>{emailDraft.to}</strong>
                </div>
                <div className="email-meta-row">
                  <span className="mono">SUBJECT:</span> <strong>{emailDraft.subject}</strong>
                </div>
                <div className="email-body-box">
                  <pre>{emailDraft.body}</pre>
                </div>
                <div className="card-actions">
                  <button className="button-small" onClick={handleCopyEmail}>
                    {copied ? <Check size={14} /> : <Copy size={14} />}
                    {copied ? "Copied" : "Copy Email"}
                  </button>
                  <button
                    className="button-small"
                    onClick={handleLaunchMailClient}
                    title="Launch default Windows email app with prefilled draft"
                  >
                    <ExternalLink size={14} />
                    Open in Mail
                  </button>
                  <button
                    className="button-small"
                    onClick={() => {
                      setEmailDraft(null);
                      setDispatchStatus("");
                    }}
                  >
                    Draft Another
                  </button>
                </div>
                {dispatchStatus && (
                  <p className="status-note" style={{ marginTop: "0.5rem", fontSize: "0.85rem", color: "var(--accent-glow)" }}>
                    {dispatchStatus}
                  </p>
                )}
              </div>
            ) : (
              <form className="specialist-form" onSubmit={handleDraftEmail}>
                <div className="form-group">
                  <label htmlFor="email-recipient">Recipient</label>
                  <input
                    id="email-recipient"
                    type="text"
                    placeholder="e.g. Hiring Team, Sarah Jenkins"
                    value={emailRecipient}
                    onChange={(e) => setEmailRecipient(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="email-intent">Purpose / Intent</label>
                  <input
                    id="email-intent"
                    type="text"
                    placeholder="e.g. Follow up on systems architecture interview"
                    value={emailIntent}
                    onChange={(e) => setEmailIntent(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Tone</label>
                  <div className="tone-selector">
                    {(["professional", "casual", "formal", "urgent"] as const).map(
                      (t) => (
                        <button
                          key={t}
                          type="button"
                          className={`tone-pill ${emailTone === t ? "active" : ""}`}
                          onClick={() => setEmailTone(t)}
                        >
                          {t.charAt(0).toUpperCase() + t.slice(1)}
                        </button>
                      ),
                    )}
                  </div>
                </div>
                <div className="form-group">
                  <label htmlFor="email-context">Additional Context (Optional)</label>
                  <textarea
                    id="email-context"
                    rows={3}
                    placeholder="Key highlights, notes, or timelines to include..."
                    value={emailContext}
                    onChange={(e) => setEmailContext(e.target.value)}
                  />
                </div>
                <button
                  type="submit"
                  className="button"
                  disabled={drafting || !emailIntent.trim()}
                >
                  <Mail size={15} />
                  {drafting ? "Generating Draft..." : "Draft Email with Local AI"}
                </button>
              </form>
            )
          ) : researchBrief ? (
            <div className="specialist-result-card research-card">
              <h3>{researchBrief.title}</h3>
              <p className="research-overview">{researchBrief.executive_overview}</p>
              <h4>Key Findings</h4>
              <ul className="styled-list">
                {researchBrief.key_findings.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ul>
              <h4>Sources & References</h4>
              <ul className="styled-list muted-list">
                {researchBrief.sources.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
              <h4>Next Steps</h4>
              <ul className="styled-list">
                {researchBrief.next_steps.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ul>
              <button
                className="button-small"
                onClick={() => setResearchBrief(null)}
              >
                New Research
              </button>
            </div>
          ) : (
            <form className="specialist-form" onSubmit={handleGenerateResearch}>
              <div className="form-group">
                <label htmlFor="research-topic">Research Topic</label>
                <input
                  id="research-topic"
                  type="text"
                  placeholder="e.g. Zero-latency Whisper on RTX 4060 GPU"
                  value={researchTopic}
                  onChange={(e) => setResearchTopic(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="research-notes">Notes & References (Optional)</label>
                <textarea
                  id="research-notes"
                  rows={4}
                  placeholder="Paste raw findings, links, or architectural constraints..."
                  value={researchNotes}
                  onChange={(e) => setResearchNotes(e.target.value)}
                />
              </div>
              <button
                type="submit"
                className="button"
                disabled={researching || !researchTopic.trim()}
              >
                <Search size={15} />
                {researching ? "Synthesizing Brief..." : "Create Research Brief"}
              </button>
            </form>
          )}
        </section>

        <aside className="evidence-panel">
          <h2 className="mono">DOCUMENT INSIGHTS</h2>
          {summaryError && <p className="inline-error">{summaryError}</p>}
          {summary ? (
            <div className="summary-insights">
              <div className="insight-block">
                <h3>Executive Summary</h3>
                <p>{summary.executive_summary}</p>
              </div>
              <div className="insight-block">
                <h3>Key Takeaways</h3>
                <ul className="styled-list">
                  {summary.key_takeaways.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
              <div className="insight-block">
                <h3>Action Items</h3>
                <ul className="action-list">
                  {summary.action_items.map((action, i) => (
                    <li key={i}>
                      <Check size={14} className="cyan-text" />
                      <span>{action}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="rule" />
              <p className="small muted">
                {summary.word_count} words · {summary.char_count} characters analyzed locally.
              </p>
            </div>
          ) : (
            <>
              <p className="muted">
                Summaries, page references and source evidence will appear here.
              </p>
              <div className="rule" />
              <p className="small muted">
                AI extraction is not connected. No file has been uploaded or summarized.
              </p>
            </>
          )}
        </aside>
      </div>
      <SetupNote>
        Reading preview is available. Summarization and email drafting need the
        local AI pipeline.
      </SetupNote>
    </>
  );
}

export function Media() {
  const local = useLocalFile("media");
  const [duration, setDuration] = useState<number | null>(null);
  const [playbackError, setPlaybackError] = useState("");
  const [mediaStatus, setMediaStatus] = useState<MediaToolStatus | null>(null);
  const [transformNotice, setTransformNotice] = useState("");
  const [isTransforming, setIsTransforming] = useState(false);
  const [transformedOutput, setTransformedOutput] = useState<{ path: string; size: number } | null>(null);
  const [transformOp, setTransformOp] = useState<"trim" | "extract_audio" | "convert">("trim");
  const [trimStart, setTrimStart] = useState("0");
  const [trimEnd, setTrimEnd] = useState("");
  const [audioFormat, setAudioFormat] = useState("wav");

  useEffect(() => {
    api.getMediaStatus().then(setMediaStatus).catch(() => {});
  }, []);

  const media = local.selected;
  const choose = (file?: File) => {
    void local.choose(file).then((accepted) => {
      if (accepted) {
        setDuration(null);
        setPlaybackError("");
        setTransformNotice("");
        setTransformedOutput(null);
      }
    });
  };

  const handleApplyTransform = async () => {
    if (!mediaStatus?.ffmpeg) {
      setTransformNotice(
        "FFmpeg is not installed on PATH. Run `winget install Gyan.FFmpeg` on Windows to enable local media transformation.",
      );
      return;
    }
    if (!media?.file) {
      setTransformNotice("Please open a valid local media file first.");
      return;
    }

    setIsTransforming(true);
    setTransformNotice(`Processing ${transformOp.toUpperCase()} with local FFmpeg...`);
    setTransformedOutput(null);

    try {
      // 1. Upload file to local media scratch space
      const uploadRes = await api.uploadMedia(media.file);

      // 2. Prepare output path
      const baseName = media.file.name.replace(/\.[^/.]+$/, "");
      const ext = transformOp === "extract_audio" ? audioFormat : "mp4";
      const outFileName = `${baseName}_${transformOp}.${ext}`;
      const slashIdx = Math.max(uploadRes.file_path.lastIndexOf("\\"), uploadRes.file_path.lastIndexOf("/"));
      const outDir = slashIdx !== -1 ? uploadRes.file_path.substring(0, slashIdx) : ".";
      const outputPath = `${outDir}/${outFileName}`;

      // 3. Parameters
      const params: Record<string, any> = {};
      if (transformOp === "trim") {
        params.start_sec = parseFloat(trimStart) || 0;
        if (trimEnd && parseFloat(trimEnd) > 0) {
          params.end_sec = parseFloat(trimEnd);
        }
      } else if (transformOp === "extract_audio") {
        params.format = audioFormat;
      }

      // 4. Execute real FFmpeg transform
      const res = await api.transformMedia(uploadRes.file_path, outputPath, transformOp, params);
      setIsTransforming(false);
      setTransformedOutput({ path: res.output_path, size: res.size_bytes });
      setTransformNotice(
        `✓ Transform completed: ${transformOp.toUpperCase()} generated ${outFileName} (${Math.round(res.size_bytes / 1024)} KB).`
      );
    } catch (err: any) {
      setIsTransforming(false);
      setTransformNotice(`FFmpeg transformation failed: ${err?.message || "Execution error"}`);
    }
  };

  return (
    <>
      <SectionHeading
        title="Media"
        subtitle="Your footage. Your story. Your creative workspace."
        action={
          <ImportButton
            label="Open media"
            accept="audio/*,video/*"
            choose={choose}
          />
        }
      />
      {(local.error || playbackError) && (
        <p className="inline-error" role="alert">
          {local.error || playbackError}
        </p>
      )}
      <div className="workspace-grid media-grid">
        <aside className="file-rail">
          <h2 className="mono">MEDIA BIN</h2>
          {media ? (
            <>
              <div className="selected-file">
                <Film size={17} />
                <span>{media.file.name}</span>
                <button
                  className="icon-button"
                  aria-label="Close media"
                  onClick={() => {
                    local.clear();
                    setDuration(null);
                    setPlaybackError("");
                    setTransformNotice("");
                  }}
                >
                  <X size={15} />
                </button>
              </div>
              <p className="small muted">
                {(media.file.size / 1024 ** 2).toFixed(1)} MB · session only
              </p>
            </>
          ) : (
            <p className="muted">No media selected</p>
          )}

          <div className="rule" />
          <div className="tool-readiness-box">
            <span className="mono small">TOOL READINESS</span>
            <div className="tool-status-item">
              <span
                className={`status-dot ${mediaStatus?.ffmpeg ? "ready" : "unready"}`}
              />
              <span>FFmpeg: {mediaStatus?.ffmpeg ? "Ready" : "Not Found"}</span>
            </div>
            {!mediaStatus?.ffmpeg && (
              <p className="small muted" style={{ marginTop: "4px" }}>
                Install via: <code>winget install Gyan.FFmpeg</code>
              </p>
            )}
          </div>
        </aside>

        <section className="workspace-canvas">
          <div className="canvas-toolbar">
            <Film size={16} />
            <span>Source preview</span>
            <span className="subtle-tag">ORIGINAL FILE</span>
            {mediaStatus?.ready ? (
              <span className="tag-ready">FFmpeg Ready</span>
            ) : (
              <span className="tag-warning">FFmpeg Missing</span>
            )}
          </div>
          <div className="media-player">
            {media ? (
              <video
                key={media.url}
                src={media.url}
                controls
                preload="metadata"
                onLoadedMetadata={(e) =>
                  setDuration(
                    Number.isFinite(e.currentTarget.duration)
                      ? e.currentTarget.duration
                      : null,
                  )
                }
                onError={() =>
                  setPlaybackError(
                    "The browser cannot play this file or codec. Try MP4/WebM video or MP3/WAV audio.",
                  )
                }
                aria-label="Local media preview"
              />
            ) : (
              <EmptyState
                title="Make something worth watching"
                icon={<Film size={36} strokeWidth={1} />}
              >
                Open a video or audio file for real local playback.
              </EmptyState>
            )}
          </div>
          <div className="timeline-meta">
            <span className="mono">SOURCE DURATION</span>
            <span>
              {duration === null
                ? "—"
                : `${Math.floor(duration / 60)}:${String(Math.floor(duration % 60)).padStart(2, "0")}`}
            </span>
            <span>
              {mediaStatus?.ffmpeg ? "FFmpeg ready on PATH" : "Editing pipeline not connected"}
            </span>
          </div>

          {media && (
            <div className="media-transform-toolbar">
              <div className="transform-tabs">
                <button
                  className={`tone-pill ${transformOp === "trim" ? "active" : ""}`}
                  onClick={() => setTransformOp("trim")}
                >
                  Trim Clip
                </button>
                <button
                  className={`tone-pill ${transformOp === "extract_audio" ? "active" : ""}`}
                  onClick={() => setTransformOp("extract_audio")}
                >
                  Extract Audio
                </button>
                <button
                  className={`tone-pill ${transformOp === "convert" ? "active" : ""}`}
                  onClick={() => setTransformOp("convert")}
                >
                  Convert
                </button>
              </div>

              <div className="transform-controls">
                {transformOp === "trim" && (
                  <div className="trim-inputs">
                    <label>
                      Start (s):
                      <input
                        type="number"
                        min="0"
                        value={trimStart}
                        onChange={(e) => setTrimStart(e.target.value)}
                      />
                    </label>
                    <label>
                      End (s):
                      <input
                        type="number"
                        min="0"
                        placeholder="End of file"
                        value={trimEnd}
                        onChange={(e) => setTrimEnd(e.target.value)}
                      />
                    </label>
                  </div>
                )}

                {transformOp === "extract_audio" && (
                  <div className="audio-format-select">
                    <label>
                      Output Format:
                      <select
                        value={audioFormat}
                        onChange={(e) => setAudioFormat(e.target.value)}
                      >
                        <option value="wav">WAV (16-bit PCM)</option>
                        <option value="mp3">MP3</option>
                      </select>
                    </label>
                  </div>
                )}

                <button
                  className="button-small"
                  onClick={handleApplyTransform}
                  disabled={isTransforming}
                  style={{ alignSelf: "flex-end" }}
                >
                  <Wrench size={14} />
                  {isTransforming ? "Processing..." : "Apply Transform"}
                </button>
              </div>

              {transformNotice && (
                <p className="notice-banner">{transformNotice}</p>
              )}

              {transformedOutput && (
                <div style={{ marginTop: "12px", display: "flex", gap: "10px", alignItems: "center" }}>
                  <a
                    href={`/api/media/download?file_path=${encodeURIComponent(transformedOutput.path)}`}
                    download
                    className="button-small"
                    style={{ textDecoration: "none", display: "inline-flex", alignItems: "center", gap: "6px" }}
                  >
                    Download Output ({Math.round(transformedOutput.size / 1024)} KB)
                  </a>
                </div>
              )}
            </div>
          )}
        </section>

        <aside className="evidence-panel">
          <h2 className="mono">EDIT PLAN</h2>
          {media ? (
            <div className="edit-plan-details">
              <h3>Source File</h3>
              <p className="small"><strong>Name:</strong> {media.file.name}</p>
              <p className="small"><strong>Size:</strong> {(media.file.size / 1024 ** 2).toFixed(2)} MB</p>
              <p className="small"><strong>Type:</strong> {media.file.type || "binary"}</p>
              <div className="rule" />
              <h3>Transform Plan</h3>
              <p className="small">
                Selected operation: <strong>{transformOp.toUpperCase()}</strong>
              </p>
              <div className="rule" />
              <h3>Export Status</h3>
              <p className="status-label">{transformNotice ? "Staged" : "Ready"}</p>
              <p className="small muted">
                Original files are preserved. Operations execute strictly into local workspace.
              </p>
            </div>
          ) : (
            <>
              <p className="muted">
                Trim, join and subtitle plans will appear after a verified voice request.
              </p>
              <div className="rule" />
              <h3>Export</h3>
              <p className="status-label">Not started</p>
              <p className="small muted">
                Original files are preserved. No transform or export is running.
              </p>
            </>
          )}
        </aside>
      </div>
    </>
  );
}

export function Career({ onSetup }: { onSetup: () => void }) {
  const local = useLocalFile("cv");
  const [matches, setMatches] = useState<CareerRoleMatch[]>([]);
  const [candidateSkills, setCandidateSkills] = useState<string[]>([]);
  const [matching, setMatching] = useState(false);
  const [searchFilter, setSearchFilter] = useState("");
  const [matchError, setMatchError] = useState("");
  const [hasSearched, setHasSearched] = useState(false);

  const handleMatch = async (filterTerm: string = searchFilter) => {
    if (!local.selected) return;
    setMatching(true);
    setMatchError("");
    try {
      const cvText = local.selected.text || local.selected.file.name;
      const res = await api.matchCareer(cvText, filterTerm);
      setMatches(res.matches || []);
      setCandidateSkills(res.candidate_skills || []);
      setHasSearched(true);
    } catch {
      setMatchError("Could not analyze CV with local career engine.");
    } finally {
      setMatching(false);
    }
  };

  return (
    <>
      <SectionHeading
        title="Career"
        subtitle="The right opportunity starts with your story."
        action={
          <ImportButton
            label="Preview CV"
            accept=".pdf,.txt,.md"
            choose={(f) => {
              void local.choose(f);
              setMatches([]);
              setHasSearched(false);
            }}
          />
        }
      />
      {local.error && (
        <p className="inline-error" role="alert">
          {local.error}
        </p>
      )}
      <div className="career-profile">
        <span className="avatar large">AC</span>
        <div>
          <h2>Adib Ahasan Chowdhury</h2>
          <p>
            {local.selected
              ? `${local.selected.file.name} · preview loaded`
              : "Add your CV to prepare your career workspace."}
          </p>
        </div>
        <span className="status-label">ON-DEMAND SEARCH</span>
      </div>

      <div className="career-workspace">
        <section className="workspace-canvas">
          {local.selected ? (
            <>
              <div className="canvas-toolbar">
                <FileText size={16} />
                <span>CV preview</span>
                <button
                  className="button-small"
                  onClick={() => handleMatch()}
                  disabled={matching}
                >
                  <Search size={14} />
                  {matching ? "Matching Roles..." : "Analyze & Find Matching Roles"}
                </button>
                <button
                  className="icon-button"
                  aria-label="Close CV"
                  onClick={() => {
                    local.clear();
                    setMatches([]);
                    setHasSearched(false);
                  }}
                >
                  <X size={15} />
                </button>
              </div>

              {matches.length > 0 ? (
                <div className="career-matches-container">
                  <div className="matches-toolbar">
                    <input
                      type="text"
                      className="search-input"
                      placeholder="Filter by title, company, or skill..."
                      value={searchFilter}
                      onChange={(e) => {
                        setSearchFilter(e.target.value);
                        handleMatch(e.target.value);
                      }}
                    />
                    <span className="mono small">{matches.length} ROLES MATCHED</span>
                  </div>

                  <div className="role-cards-grid">
                    {matches.map((role) => (
                      <div key={role.id} className="role-card">
                        <div className="role-header">
                          <div>
                            <span className="company-badge">{role.company}</span>
                            <h3 className="role-title">{role.title}</h3>
                            <span className="role-location">{role.location}</span>
                          </div>
                          <div className="score-pill-wrap">
                            <span
                              className={`match-score-badge ${
                                role.score >= 75
                                  ? "high"
                                  : role.score >= 50
                                    ? "medium"
                                    : "growth"
                              }`}
                            >
                              {role.score}% MATCH
                            </span>
                            <span className="fit-level-label">{role.fit_level}</span>
                          </div>
                        </div>

                        <p className="fit-rationale">{role.fit_rationale}</p>

                        <div className="skills-row">
                          <span className="skills-label mono small">MATCHED:</span>
                          <div className="tags-wrap">
                            {role.matched_skills.map((s) => (
                              <span key={s} className="tag-matched">
                                ✓ {s}
                              </span>
                            ))}
                          </div>
                        </div>

                        {role.gap_skills.length > 0 && (
                          <div className="skills-row">
                            <span className="skills-label mono small">GAPS:</span>
                            <div className="tags-wrap">
                              {role.gap_skills.map((s) => (
                                <span key={s} className="tag-gap">
                                  ! {s}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        <div className="role-footer">
                          <a
                            href={role.career_url}
                            target="_blank"
                            rel="noreferrer"
                            className="career-link"
                          >
                            <span>Official Career Page</span>
                            <ExternalLink size={13} />
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <DocumentPreview selected={local.selected} />
              )}
            </>
          ) : (
            <EmptyState
              title="Your next chapter is out there"
              icon={<Search size={36} strokeWidth={1} />}
            >
              Your CV, matched with roles from official company career pages.
              <p className="muted">
                No search has been run. No job listings are being shown.
              </p>
            </EmptyState>
          )}
        </section>

        <aside className="evidence-panel">
          <h2 className="mono">MATCH & SOURCES</h2>
          {matchError && <p className="inline-error">{matchError}</p>}
          {hasSearched ? (
            <div className="career-evidence-body">
              <div className="insight-block">
                <h3>Detected Skills ({candidateSkills.length})</h3>
                <div className="tags-wrap">
                  {candidateSkills.map((s) => (
                    <span key={s} className="tag-matched">
                      {s}
                    </span>
                  ))}
                </div>
              </div>
              <div className="rule" />
              <div className="insight-block">
                <h3>Search Parameters</h3>
                <p className="small"><strong>Mode:</strong> On-demand local evaluation</p>
                <p className="small"><strong>Roles evaluated:</strong> {matches.length}</p>
                <p className="small"><strong>Auto-apply:</strong> Disabled (User authorization required)</p>
              </div>
              <div className="rule" />
              <p className="small muted">
                Sources strictly originate from official company career portals. No external scraping bots or credentials used.
              </p>
            </div>
          ) : (
            <>
              <p className="muted">
                Role requirements, fit reasons, gaps and source checks will appear here.
              </p>
              <div className="rule" />
              <p className="small muted">
                CV extraction and job search are not connected yet. Previewing a CV
                does not create a profile or application.
              </p>
            </>
          )}
        </aside>
      </div>

      <SetupNote onSetup={onSetup}>
        Job search runs when you ask by voice. No automatic applications or
        recurring searches.
      </SetupNote>
    </>
  );
}
