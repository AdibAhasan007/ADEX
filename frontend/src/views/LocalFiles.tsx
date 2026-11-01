import { useEffect, useRef, useState } from "react";
import {
  Code2,
  Building2,
  Check,
  Copy,
  ExternalLink,
  FileText,
  Film,
  FileUp,
  Mail,
  Search,
  Send,
  Sparkles,
  Wrench,
  X,
  ArrowUp,
  Folder,
  FolderOpen,
  HardDrive,
  Target,
  Zap,
  Briefcase,
} from "lucide-react";
import { PdfPreview } from "../components/PdfPreview";
import {
  EmptyState,
  SectionHeading,
  SetupNote,
  Tabs,
} from "../components/Primitives";
import { api } from "../api";
import { arrayBufferToBase64 } from "../audioUtils";
import { extractPdfText } from "../utils/documentText";
import type {
  View,
  CareerRoleMatch,
  JobLeadAnalysis,
  CareerProposal,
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
  const summaryGeneration = useRef(0);
  useEffect(() => {
    summaryGeneration.current++;
    setSummary(null);
    setSummaryError("");
    setSummarizing(false);
    return () => { summaryGeneration.current++; };
  }, [local.selected]);

  // Email drafting state
  const [emailIntent, setEmailIntent] = useState("");
  const [emailRecipient, setEmailRecipient] = useState("");
  const [emailTone, setEmailTone] = useState<"professional" | "casual" | "formal" | "urgent">("professional");
  const [emailContext, setEmailContext] = useState("");
  const [emailDraft, setEmailDraft] = useState<EmailDraft | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [draftError, setDraftError] = useState("");
  const [copied, setCopied] = useState(false);
  const [dispatchStatus, setDispatchStatus] = useState("");

  // Research state
  const [researchTopic, setResearchTopic] = useState("");
  const [researchNotes, setResearchNotes] = useState("");
  const [researchBrief, setResearchBrief] = useState<ResearchBrief | null>(null);
  const [researching, setResearching] = useState(false);
  const [researchError, setResearchError] = useState("");

  // OCR state
  const [ocrLang, setOcrLang] = useState("eng+ben");
  const [ocrRunning, setOcrRunning] = useState(false);
  const [ocrResult, setOcrResult] = useState<{
    success: boolean;
    filename: string;
    total_pages: number;
    total_words: number;
    combined_text: string;
    engine: string;
  } | null>(null);
  const [ocrError, setOcrError] = useState("");
  const [ocrCopied, setOcrCopied] = useState(false);
  const [smtpConfirmed, setSmtpConfirmed] = useState(false);
  const [smtpSending, setSmtpSending] = useState(false);
  const [clipboardError, setClipboardError] = useState("");
  const ocrGeneration = useRef(0);
  const emailGeneration = useRef(0);
  const mounted = useRef(true);
  const emailCopyTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const ocrCopyTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // PC Folder Explorer state
  const [quickFolders, setQuickFolders] = useState<Array<{ name: string; path: string; category: string; icon: string }>>([]);
  const [pcDrives, setPcDrives] = useState<Array<{ name: string; path: string; category: string; icon: string }>>([]);
  const [pcCurrentPath, setPcCurrentPath] = useState<string>("");
  const [pcBrowseData, setPcBrowseData] = useState<{
    path: string;
    parent: string | null;
    name: string;
    entries: Array<{ name: string; path: string; is_dir: boolean; size: number | null; modified: string; ext: string }>;
    total: number;
  } | null>(null);
  const [pcLoading, setPcLoading] = useState(false);
  const [pcError, setPcError] = useState("");
  const [pcNotice, setPcNotice] = useState("");

  const loadPcFolder = async (path?: string) => {
    setPcLoading(true);
    setPcError("");
    setPcNotice("");
    try {
      const data = await api.browsePcFolder(path);
      setPcBrowseData(data);
      setPcCurrentPath(data.path);
    } catch (err: unknown) {
      setPcError(err instanceof Error ? err.message : "Failed to load directory.");
    } finally {
      setPcLoading(false);
    }
  };

  useEffect(() => {
    if (tab === "PC Folders") {
      api.getQuickFolders().then((res) => {
        setQuickFolders(res.quick || []);
        setPcDrives(res.drives || []);
        if (!pcCurrentPath && res.quick.length > 0) {
          void loadPcFolder(res.quick[0].path);
        }
      }).catch(() => {});
      if (!pcBrowseData && !pcCurrentPath) {
        void loadPcFolder();
      }
    }
  }, [tab]);

  const handleOpenInExplorer = async (path: string) => {
    try {
      await api.openInExplorer(path);
      setPcNotice(`Opened in File Explorer: ${path}`);
      setTimeout(() => setPcNotice(""), 3500);
    } catch (err: unknown) {
      setPcError(err instanceof Error ? err.message : "Could not open in Windows Explorer.");
    }
  };

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      ocrGeneration.current++;
      emailGeneration.current++;
      if (emailCopyTimer.current) clearTimeout(emailCopyTimer.current);
      if (ocrCopyTimer.current) clearTimeout(ocrCopyTimer.current);
    };
  }, []);

  const handleSummarize = async () => {
    if (!local.selected) return;
    const turn = ++summaryGeneration.current;
    setSummarizing(true);
    setSummaryError("");
    try {
      const textToSummarize = local.selected.text ?? await extractPdfText(local.selected.file);
      if (turn !== summaryGeneration.current) return;
      if (!textToSummarize.trim()) throw new Error("This document contains no readable text.");
      const res = await api.summarizeDocument(textToSummarize);
      if (turn === summaryGeneration.current) setSummary(res);
    } catch (e) {
      if (turn === summaryGeneration.current)
        setSummaryError(e instanceof Error ? e.message : "Failed to summarize document with local engine.");
    } finally {
      if (turn === summaryGeneration.current) setSummarizing(false);
    }
  };

  const handleDraftEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailIntent.trim()) return;
    const turn = ++emailGeneration.current;
    setDrafting(true);
    setDraftError("");
    setClipboardError("");
    setCopied(false);
    if (emailCopyTimer.current) clearTimeout(emailCopyTimer.current);
    setSmtpConfirmed(false);
    setDispatchStatus("");
    try {
      const res = await api.draftEmail(emailIntent, emailRecipient, emailTone, emailContext);
      if (turn !== emailGeneration.current) return;
      setEmailDraft(res);
    } catch (e) {
      if (turn === emailGeneration.current)
        setDraftError(e instanceof Error ? e.message : "Could not generate an email draft.");
    } finally {
      if (turn === emailGeneration.current) setDrafting(false);
    }
  };

  const handleCopyEmail = async () => {
    if (!emailDraft) return;
    const turn = emailGeneration.current;
    setClipboardError("");
    try {
      await navigator.clipboard.writeText(
        `To: ${emailDraft.to}\nSubject: ${emailDraft.subject}\n\n${emailDraft.body}`,
      );
      if (turn !== emailGeneration.current) return;
      setCopied(true);
      if (emailCopyTimer.current) clearTimeout(emailCopyTimer.current);
      emailCopyTimer.current = setTimeout(() => setCopied(false), 2000);
    } catch {
      if (turn === emailGeneration.current) {
        setCopied(false);
        setClipboardError("Could not copy the email to the clipboard. Select the text and copy it manually.");
      }
    }
  };

  const handleLaunchMailClient = async () => {
    if (!emailDraft) return;
    const turn = emailGeneration.current;
    setDispatchStatus("Opening Windows Mail client...");
    try {
      const res = await api.dispatchEmail({
        to: emailDraft.to,
        subject: emailDraft.subject,
        body: emailDraft.body,
        method: "mailto",
      });
      if (turn !== emailGeneration.current) return;
      if (res.success) {
        setDispatchStatus("Mail client opened with draft!");
      } else {
        setDispatchStatus(res.error || "Failed to launch mail client.");
      }
    } catch {
      if (turn === emailGeneration.current) setDispatchStatus("Mail dispatch failed.");
    }
  };

  const handleOpenGmail = async () => {
    if (!emailDraft) return;
    const turn = emailGeneration.current;
    const popup = window.open("about:blank", "_blank");
    if (!popup) {
      setDispatchStatus("The browser blocked the Gmail window. Allow pop-ups for ADIX and try again.");
      return;
    }
    setDispatchStatus("Preparing Gmail compose window...");
    try {
      const res = await api.dispatchEmail({
        to: emailDraft.to,
        subject: emailDraft.subject,
        body: emailDraft.body,
        method: "gmail_web",
      });
      if (turn !== emailGeneration.current) {
        popup.close();
        return;
      }
      if (res.success && res.gmail_url) {
        popup.opener = null;
        popup.location.href = res.gmail_url;
        setDispatchStatus("Gmail opened in the browser with the draft ready. Review it before sending.");
      } else {
        popup.close();
        setDispatchStatus(res.error || "Failed to prepare Gmail.");
      }
    } catch {
      popup.close();
      if (turn === emailGeneration.current) setDispatchStatus("Could not open Gmail in the browser.");
    }
  };

  const handleGenerateResearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!researchTopic.trim()) return;
    setResearching(true);
    setResearchError("");
    try {
      const res = await api.researchBrief(researchTopic, researchNotes);
      if (mounted.current) setResearchBrief(res);
    } catch (e) {
      if (mounted.current) setResearchError(e instanceof Error ? e.message : "Could not generate a research brief.");
    } finally {
      if (mounted.current) setResearching(false);
    }
  };

  const handleRunOcr = async (fileToOcr?: File) => {
    const targetFile = fileToOcr || local.selected?.file;
    if (!targetFile) {
      setOcrError("Please select a document or image first.");
      return;
    }
    const turn = ++ocrGeneration.current;
    summaryGeneration.current++;
    setSummary(null);
    setSummaryError("");
    setSummarizing(false);
    setOcrCopied(false);
    setClipboardError("");
    setOcrResult(null);
    if (targetFile.size > 20 * 1024 * 1024) {
      setOcrError("Choose an OCR file under 20 MB.");
      setOcrRunning(false);
      return;
    }
    if (!/\.(pdf|png|jpe?g|bmp|tiff?)$/i.test(targetFile.name)) {
      setOcrError("Choose a PDF, PNG, JPEG, BMP or TIFF file for OCR.");
      setOcrRunning(false);
      return;
    }
    setOcrRunning(true);
    setOcrError("");
    setOcrResult(null);
    try {
      const buffer = await targetFile.arrayBuffer();
      if (turn !== ocrGeneration.current) return;
      const base64 = arrayBufferToBase64(buffer);
      const res = await api.extractOcr({
        file_base64: base64,
        filename: targetFile.name,
        language: ocrLang,
      });
      if (turn !== ocrGeneration.current) return;
      if (res.success) {
        setOcrResult(res);
      } else {
        setOcrError(res.error || "OCR extraction failed.");
      }
    } catch (err: unknown) {
      if (turn === ocrGeneration.current)
        setOcrError(err instanceof Error ? err.message : "Failed to process OCR request.");
    } finally {
      if (turn === ocrGeneration.current) setOcrRunning(false);
    }
  };

  const handleCopyOcr = async () => {
    if (!ocrResult?.combined_text) return;
    const turn = ocrGeneration.current;
    setClipboardError("");
    try {
      await navigator.clipboard.writeText(ocrResult.combined_text);
      if (turn !== ocrGeneration.current) return;
      setOcrCopied(true);
      if (ocrCopyTimer.current) clearTimeout(ocrCopyTimer.current);
      ocrCopyTimer.current = setTimeout(() => setOcrCopied(false), 2000);
    } catch {
      if (turn === ocrGeneration.current) {
        setOcrCopied(false);
        setClipboardError("Could not copy extracted text to the clipboard. Select the text and copy it manually.");
      }
    }
  };

  const handleSummarizeOcr = async () => {
    if (!ocrResult?.combined_text.trim()) return;
    const turn = ++summaryGeneration.current;
    setSummarizing(true);
    setSummaryError("");
    try {
      const result = await api.summarizeDocument(ocrResult.combined_text);
      if (turn !== summaryGeneration.current) return;
      setSummary(result);
      setTab("Document");
    } catch (error) {
      if (turn === summaryGeneration.current)
        setSummaryError(error instanceof Error ? error.message : "Could not summarize the extracted text.");
    } finally {
      if (turn === summaryGeneration.current) setSummarizing(false);
    }
  };

  const handleSendSmtpEmail = async () => {
    if (!emailDraft) return;
    if (!smtpConfirmed) {
      setDispatchStatus("Please check the confirmation box to authorize sending.");
      return;
    }
    setSmtpSending(true);
    setDispatchStatus("Connecting to SMTP server and transmitting...");
    try {
      const res = await api.sendEmailDirect({
        recipients: [emailDraft.to],
        subject: emailDraft.subject,
        body: emailDraft.body,
        confirmed: true,
      });
      if (res.success) {
        setDispatchStatus(`Email dispatched successfully! Message ID: ${res.message_id || "sent"}`);
      } else {
        setDispatchStatus(`Failed to send: ${res.error || "SMTP delivery error"}`);
      }
    } catch (err: any) {
      setDispatchStatus(`Delivery failed: ${err?.message || "Check SMTP settings in Settings."}`);
    } finally {
      setSmtpSending(false);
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
        items={["Document", "PC Folders", "Email drafts", "Research", "OCR Extraction"]}
        selected={tab}
        onSelect={setTab}
        label="Document mode"
      />
      {local.error && (
        <p role="alert" className="inline-error">
          {local.error}
        </p>
      )}
      {clipboardError && <p role="alert" className="inline-error">{clipboardError}</p>}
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
          ) : tab === "PC Folders" ? (
            <div className="pc-folder-explorer">
              <div className="pc-quick-bar">
                <span className="mono pc-bar-title">QUICK ACCESS:</span>
                <div className="pc-quick-pills">
                  {quickFolders.map((q) => (
                    <button
                      key={q.path}
                      type="button"
                      className={`pc-quick-pill ${pcCurrentPath === q.path ? "active" : ""}`}
                      onClick={() => void loadPcFolder(q.path)}
                    >
                      <Folder size={13} />
                      <span>{q.name}</span>
                    </button>
                  ))}
                  {pcDrives.map((d) => (
                    <button
                      key={d.path}
                      type="button"
                      className={`pc-quick-pill ${pcCurrentPath === d.path ? "active" : ""}`}
                      onClick={() => void loadPcFolder(d.path)}
                    >
                      <HardDrive size={13} />
                      <span>{d.name}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="pc-path-toolbar">
                <button
                  type="button"
                  className="button-small"
                  disabled={!pcBrowseData?.parent || pcLoading}
                  onClick={() => pcBrowseData?.parent && void loadPcFolder(pcBrowseData.parent)}
                  title="Go up to parent directory"
                >
                  <ArrowUp size={14} />
                  <span>Up</span>
                </button>
                <div className="pc-current-path-display">
                  <FolderOpen size={15} />
                  <span className="path-text" title={pcCurrentPath}>{pcCurrentPath || "Loading directory..."}</span>
                </div>
                <button
                  type="button"
                  className="button-small open-explorer-btn"
                  disabled={!pcCurrentPath}
                  onClick={() => pcCurrentPath && void handleOpenInExplorer(pcCurrentPath)}
                  title="Open this folder in Windows File Explorer"
                >
                  <ExternalLink size={14} />
                  <span>Open in Windows</span>
                </button>
              </div>

              {pcNotice && <div className="notice-banner" style={{ margin: "8px 0" }}>{pcNotice}</div>}
              {pcError && <div className="inline-error" style={{ margin: "8px 0" }}>{pcError}</div>}

              {pcLoading ? (
                <div className="pc-loading-state">
                  <p className="muted">Scanning PC directory...</p>
                </div>
              ) : pcBrowseData?.entries && pcBrowseData.entries.length > 0 ? (
                <div className="pc-entries-table-wrap">
                  <table className="pc-entries-table">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Type</th>
                        <th>Size</th>
                        <th>Modified</th>
                        <th style={{ textAlign: "right" }}>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pcBrowseData.entries.map((item) => (
                        <tr
                          key={item.path}
                          className={`pc-entry-row ${item.is_dir ? "is-folder" : "is-file"}`}
                        >
                          <td className="entry-name-cell">
                            {item.is_dir ? (
                              <button
                                type="button"
                                className="folder-nav-btn"
                                onClick={() => void loadPcFolder(item.path)}
                              >
                                <Folder size={16} className="folder-icon" />
                                <strong>{item.name}</strong>
                              </button>
                            ) : (
                              <span className="file-name-span">
                                <FileText size={15} className="file-icon" />
                                <span>{item.name}</span>
                              </span>
                            )}
                          </td>
                          <td className="entry-type-cell">
                            <span className="type-badge">{item.is_dir ? "Folder" : (item.ext.replace(".", "").toUpperCase() || "File")}</span>
                          </td>
                          <td className="entry-size-cell">
                            {item.size !== null
                              ? item.size < 1024
                                ? `${item.size} B`
                                : item.size < 1024 * 1024
                                  ? `${(item.size / 1024).toFixed(1)} KB`
                                  : `${(item.size / (1024 * 1024)).toFixed(1)} MB`
                              : "—"}
                          </td>
                          <td className="entry-mod-cell">
                            {item.modified ? item.modified.slice(0, 10) : "—"}
                          </td>
                          <td className="entry-actions-cell" style={{ textAlign: "right" }}>
                            <button
                              type="button"
                              className="button-small quiet"
                              onClick={() => void handleOpenInExplorer(item.path)}
                              title={item.is_dir ? "Open folder in Windows Explorer" : "Reveal file in Windows Explorer"}
                            >
                              <ExternalLink size={12} />
                              <span>Reveal</span>
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <footer className="pc-table-footer">
                    <span>{pcBrowseData.entries.length} items listed {pcBrowseData.total > pcBrowseData.entries.length ? `(of ${pcBrowseData.total})` : ""}</span>
                  </footer>
                </div>
              ) : (
                <EmptyState
                  title="Empty Directory"
                  icon={<FolderOpen size={34} strokeWidth={1} />}
                >
                  This folder is empty or access is restricted.
                </EmptyState>
              )}
            </div>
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
                    onClick={handleOpenGmail}
                    title="Open Gmail in your browser with the draft prefilled"
                  >
                    <ExternalLink size={14} />
                    Open Gmail
                  </button>
                  <button
                    className="button-small"
                    disabled={smtpSending}
                    onClick={() => {
                      emailGeneration.current++;
                      setEmailDraft(null);
                      setDispatchStatus("");
                      setSmtpConfirmed(false);
                      setClipboardError("");
                    }}
                  >
                    Draft Another
                  </button>
                </div>
                <div className="smtp-direct-section" style={{ marginTop: "1rem", padding: "0.75rem", borderTop: "1px solid var(--border)", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                  <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.85rem", cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={smtpConfirmed}
                      disabled={smtpSending}
                      onChange={(e) => setSmtpConfirmed(e.target.checked)}
                    />
                    <span>I explicitly authorize transmitting this email to <strong>{emailDraft.to}</strong></span>
                  </label>
                  <button
                    className="button-small"
                    onClick={handleSendSmtpEmail}
                    disabled={!smtpConfirmed || smtpSending}
                    style={{ alignSelf: "flex-start", display: "flex", alignItems: "center", gap: "0.4rem" }}
                  >
                    <Send size={13} />
                    {smtpSending ? "Sending via SMTP..." : "Send via SMTP Direct"}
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
                {draftError && <p role="alert" className="inline-error">{draftError}</p>}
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
          ) : tab === "Research" ? (
            researchBrief ? (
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
                {researchError && <p role="alert" className="inline-error">{researchError}</p>}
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
            )
          ) : (
            <div className="ocr-extraction-panel" style={{ display: "flex", flexDirection: "column", gap: "1rem", padding: "0.5rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
                <div>
                  <h3 style={{ margin: "0 0 0.25rem 0" }}>Local Tesseract OCR Engine</h3>
                  <p className="muted small" style={{ margin: 0 }}>Extract Bengali & English text from documents, PDFs, or scanned images.</p>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <label htmlFor="ocr-lang-select" style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>Language:</label>
                  <select
                    id="ocr-lang-select"
                    value={ocrLang}
                    onChange={(e) => setOcrLang(e.target.value)}
                    style={{ padding: "0.3rem 0.6rem", borderRadius: "4px", background: "var(--bg-card)", color: "var(--text)", border: "1px solid var(--border)" }}
                  >
                    <option value="eng+ben">English + Bengali (eng+ben)</option>
                    <option value="eng">English Only (eng)</option>
                    <option value="ben">Bengali Only (ben)</option>
                  </select>
                </div>
              </div>

              <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap" }}>
                <ImportButton
                  label="Select Document or Image for OCR"
                  accept=".pdf,.png,.jpg,.jpeg,.bmp,.tiff"
                  choose={(f) => {
                    if (f) void handleRunOcr(f);
                  }}
                />
                {local.selected && (
                  <button
                    className="button-small"
                    onClick={() => handleRunOcr()}
                    disabled={ocrRunning}
                    style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}
                  >
                    <Sparkles size={13} />
                    {ocrRunning ? "Running OCR..." : `OCR Current File (${local.selected.file.name})`}
                  </button>
                )}
              </div>

              {ocrError && (
                <p role="alert" className="inline-error" style={{ margin: "0.5rem 0" }}>
                  {ocrError}
                </p>
              )}

              {ocrRunning && (
                <div style={{ padding: "2rem", textAlign: "center", color: "var(--accent-glow)" }}>
                  <p>Processing document through Tesseract OCR v5.5.0 ({ocrLang})...</p>
                </div>
              )}

              {ocrResult && (
                <div className="specialist-result-card" style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid var(--border)", paddingBottom: "0.5rem" }}>
                    <div>
                      <strong>{ocrResult.filename}</strong>
                      <span className="subtle-tag" style={{ marginLeft: "0.5rem" }}>{ocrResult.engine}</span>
                    </div>
                    <div className="mono small muted">
                      {ocrResult.total_pages} page(s) · {ocrResult.total_words} words
                    </div>
                  </div>
                  <textarea
                    readOnly
                    rows={12}
                    value={ocrResult.combined_text}
                    style={{
                      width: "100%",
                      fontFamily: "monospace",
                      fontSize: "0.85rem",
                      padding: "0.75rem",
                      background: "rgba(0,0,0,0.3)",
                      border: "1px solid var(--border)",
                      borderRadius: "4px",
                      color: "var(--text)",
                      resize: "vertical",
                    }}
                  />
                  <div className="card-actions">
                    <button className="button-small" onClick={handleCopyOcr}>
                      {ocrCopied ? <Check size={14} /> : <Copy size={14} />}
                      {ocrCopied ? "Copied" : "Copy Extracted Text"}
                    </button>
                    <button
                      className="button-small"
                      disabled={summarizing}
                      onClick={handleSummarizeOcr}
                    >
                      <Sparkles size={14} />
                      Summarize Extracted Text
                    </button>
                    <button
                      className="button-small"
                      onClick={() => {
                        ocrGeneration.current++;
                        summaryGeneration.current++;
                        setSummarizing(false);
                        setOcrResult(null);
                        setOcrCopied(false);
                        setClipboardError("");
                      }}
                    >
                      Clear
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>

        <aside className="evidence-panel">
          <h2 className="mono">DOCUMENT INSIGHTS</h2>
          {summaryError && <p role="alert" className="inline-error">{summaryError}</p>}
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
  const transformGeneration = useRef(0);

  useEffect(() => {
    transformGeneration.current++;
    setIsTransforming(false);
    setTransformNotice("");
    setTransformedOutput(null);
    return () => { transformGeneration.current++; };
  }, [local.selected]);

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
    const params: Record<string, string | number> = {};
    if (transformOp === "trim") {
      const start = Number(trimStart);
      const end = trimEnd.trim() ? Number(trimEnd) : null;
      if (!Number.isFinite(start) || start < 0) {
        setTransformNotice("Start time must be a finite number at or above zero.");
        return;
      }
      if (end !== null && (!Number.isFinite(end) || end <= start)) {
        setTransformNotice("End time must be greater than start time.");
        return;
      }
      params.start_sec = start;
      if (end !== null) params.end_sec = end;
    } else if (transformOp === "extract_audio") {
      params.format = audioFormat;
    }

    const turn = ++transformGeneration.current;
    setIsTransforming(true);
    setTransformNotice(`Processing ${transformOp.toUpperCase()} with local FFmpeg...`);
    setTransformedOutput(null);

    try {
      // 1. Upload file to local media scratch space
      const uploadRes = await api.uploadMedia(media.file);
      if (turn !== transformGeneration.current) return;

      // 2. Prepare output path
      const baseName = media.file.name.replace(/\.[^/.]+$/, "");
      const ext = transformOp === "extract_audio" ? audioFormat : "mp4";
      const outFileName = `${baseName}_${transformOp}.${ext}`;
      const slashIdx = Math.max(uploadRes.file_path.lastIndexOf("\\"), uploadRes.file_path.lastIndexOf("/"));
      const outDir = slashIdx !== -1 ? uploadRes.file_path.substring(0, slashIdx) : ".";
      const outputPath = `${outDir}/${outFileName}`;

      // Execute the transform only while this source selection is current.
      const res = await api.transformMedia(uploadRes.file_path, outputPath, transformOp, params);
      if (turn !== transformGeneration.current) return;
      setTransformedOutput({ path: res.output_path, size: res.size_bytes });
      setTransformNotice(
        `✓ Transform completed: ${transformOp.toUpperCase()} generated ${outFileName} (${Math.round(res.size_bytes / 1024)} KB).`
      );
    } catch (err: unknown) {
      if (turn === transformGeneration.current)
        setTransformNotice(`FFmpeg transformation failed: ${err instanceof Error ? err.message : "Execution error"}`);
    } finally {
      if (turn === transformGeneration.current) setIsTransforming(false);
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

export function Career({ onSetup, navigate }: { onSetup: () => void; navigate?: (view: View) => void }) {
  const local = useLocalFile("cv");
  const [careerMode, setCareerMode] = useState<"roles" | "rfp_studio">("roles");
  const [matches, setMatches] = useState<CareerRoleMatch[]>([]);
  const [candidateSkills, setCandidateSkills] = useState<string[]>([]);
  const [matching, setMatching] = useState(false);
  const [searchFilter, setSearchFilter] = useState("");
  const [matchError, setMatchError] = useState("");
  const [hasSearched, setHasSearched] = useState(false);
  const matchingGeneration = useRef(0);

  // B2B Lead Hunter & Proposal Studio state
  const [clientName, setClientName] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [jobDesc, setJobDesc] = useState("");
  const [clientBudget, setClientBudget] = useState("$3,500");
  const [targetTimeline, setTargetTimeline] = useState("2 Weeks");
  const [proposalLang, setProposalLang] = useState<"en" | "bn">("en");
  const [proposalTone, setProposalTone] = useState<"executive" | "technical" | "consultative">("executive");

  const [leadAnalysis, setLeadAnalysis] = useState<JobLeadAnalysis | null>(null);
  const [analyzingLead, setAnalyzingLead] = useState(false);
  const [leadError, setLeadError] = useState("");

  const [activeProposal, setActiveProposal] = useState<CareerProposal | null>(() => {
    try {
      const saved = localStorage.getItem("adex_active_proposal");
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed && parsed.job_title && parsed.proposal_markdown) return parsed;
      }
    } catch {
      // ignore
    }
    return null;
  });
  const [proposalBuildError, setProposalBuildError] = useState<string | null>(null);
  const [generatingProposal, setGeneratingProposal] = useState(false);
  const [copiedProposal, setCopiedProposal] = useState(false);
  const [dispatchedToSwarm, setDispatchedToSwarm] = useState(false);

  const handleDispatchToSwarm = async () => {
    if (!activeProposal) return;
    const leadPayload = {
      job_title: activeProposal.job_title,
      company_name: activeProposal.company_name,
      quote: activeProposal.estimated_quote,
      timeline: activeProposal.estimated_timeline,
      status: "Proposal Active · Swarm Engaging",
      proposal_markdown: activeProposal.proposal_markdown,
      match_score: activeProposal.match_score,
      raw_proposal: activeProposal,
      timestamp: Date.now(),
    };
    try {
      localStorage.setItem("adex_active_b2b_lead", JSON.stringify(leadPayload));
      window.dispatchEvent(new Event("storage"));
      await api.dispatchCareerLead(leadPayload);
    } catch {
      // ignore
    }
    setDispatchedToSwarm(true);
    setTimeout(() => setDispatchedToSwarm(false), 3500);
  };

  const loadPreset = (preset: "ai_dash" | "mobile" | "scraper") => {
    if (preset === "ai_dash") {
      setClientName("Apex Global Solutions");
      setJobTitle("Enterprise AI Operations Dashboard");
      setJobDesc("We are seeking a senior full-stack engineer to build an enterprise AI analytics dashboard. Must have deep experience in React, TypeScript, FastAPI, and Docker with cloud model routing.");
      setClientBudget("$4,500");
      setTargetTimeline("3 Weeks");
    } else if (preset === "mobile") {
      setClientName("SoundWave Media");
      setJobTitle("Cross-Platform Mobile Audio Player");
      setJobDesc("Looking for a mobile engineer to build a high-fidelity audio player app with Flutter, Dart, and REST APIs. Experience with offline caching and background audio playback is required.");
      setClientBudget("$3,800");
      setTargetTimeline("2 Weeks");
    } else {
      setClientName("FinTech Intelligence Inc.");
      setJobTitle("High-Throughput Web Scraper & API Engine");
      setJobDesc("Need an automated data extraction pipeline built with Python, FastAPI, and Docker. Must handle rate limiting, PostgreSQL storage, and robust error recovery.");
      setClientBudget("$2,500");
      setTargetTimeline("10 Days");
    }
  };

  const handleAnalyzeLead = async () => {
    if (!jobDesc.trim()) {
      setLeadError("Please paste a client RFP or project description first.");
      return;
    }
    setAnalyzingLead(true);
    setLeadError("");
    try {
      const cvText = local.selected?.text ?? "";
      const res = await api.analyzeJobLead(jobDesc, undefined, cvText || undefined);
      setLeadAnalysis(res.analysis);
    } catch (e) {
      setLeadError(e instanceof Error ? e.message : "Failed to analyze project lead.");
    } finally {
      setAnalyzingLead(false);
    }
  };

  const handleGenerateProposal = async () => {
    if (!jobTitle.trim() || !jobDesc.trim()) {
      setLeadError("Please provide both a Job Title and Scope description.");
      return;
    }
    setGeneratingProposal(true);
    setLeadError("");
    try {
      const cvText = local.selected?.text ?? "";
      const res = await api.generateCareerProposal({
        job_title: jobTitle,
        job_description: jobDesc,
        company_name: clientName || undefined,
        client_budget: clientBudget || undefined,
        target_timeline: targetTimeline || undefined,
        cv_text: cvText || undefined,
        language: proposalLang,
        tone: proposalTone,
      });
      setActiveProposal(res.proposal);
      try {
        localStorage.setItem("adex_active_proposal", JSON.stringify(res.proposal));
      } catch {
        // ignore
      }
    } catch (e) {
      setLeadError(e instanceof Error ? e.message : "Failed to generate proposal.");
    } finally {
      setGeneratingProposal(false);
    }
  };

  const handleCopyProposal = () => {
    if (!activeProposal) return;
    void navigator.clipboard.writeText(activeProposal.proposal_markdown);
    setCopiedProposal(true);
    setTimeout(() => setCopiedProposal(false), 2500);
  };

  useEffect(() => {
    matchingGeneration.current++;
    setMatches([]);
    setCandidateSkills([]);
    setHasSearched(false);
    setMatchError("");
    setMatching(false);
    return () => { matchingGeneration.current++; };
  }, [local.selected]);

  const handleMatch = async (filterTerm: string = searchFilter) => {
    if (!local.selected) return;
    const turn = ++matchingGeneration.current;
    setMatching(true);
    setMatchError("");
    try {
      const cvText = local.selected.text ?? await extractPdfText(local.selected.file);
      if (turn !== matchingGeneration.current) return;
      if (!cvText.trim()) throw new Error("This CV contains no readable text.");
      const res = await api.matchCareer(cvText, filterTerm);
      if (turn !== matchingGeneration.current) return;
      setMatches(res.matches || []);
      setCandidateSkills(res.candidate_skills || []);
      setHasSearched(true);
    } catch (e) {
      if (turn === matchingGeneration.current)
        setMatchError(e instanceof Error ? e.message : "Could not analyze CV with local career engine.");
    } finally {
      if (turn === matchingGeneration.current) setMatching(false);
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

      {/* MODE SELECTOR TABS */}
      <div style={{ display: "flex", gap: "8px", margin: "14px 0" }}>
        <button
          type="button"
          onClick={() => setCareerMode("roles")}
          style={{
            background: careerMode === "roles" ? "rgba(68, 220, 226, 0.2)" : "rgba(255, 255, 255, 0.05)",
            color: careerMode === "roles" ? "#44dce2" : "#94a3b8",
            border: careerMode === "roles" ? "1px solid #44dce2" : "1px solid rgba(255, 255, 255, 0.1)",
            padding: "7px 15px",
            borderRadius: "6px",
            cursor: "pointer",
            fontWeight: 700,
            display: "flex",
            alignItems: "center",
            gap: "6px",
            fontSize: "12px",
          }}
        >
          <Briefcase size={14} />
          <span>💼 CV Role Matching & Search</span>
        </button>
        <button
          type="button"
          onClick={() => setCareerMode("rfp_studio")}
          style={{
            background: careerMode === "rfp_studio" ? "rgba(68, 220, 226, 0.2)" : "rgba(255, 255, 255, 0.05)",
            color: careerMode === "rfp_studio" ? "#44dce2" : "#94a3b8",
            border: careerMode === "rfp_studio" ? "1px solid #44dce2" : "1px solid rgba(255, 255, 255, 0.1)",
            padding: "7px 15px",
            borderRadius: "6px",
            cursor: "pointer",
            fontWeight: 700,
            display: "flex",
            alignItems: "center",
            gap: "6px",
            fontSize: "12px",
          }}
        >
          <Target size={14} />
          <span>🎯 B2B Lead Hunter & Winning Proposal Studio</span>
        </button>
      </div>

      {careerMode === "roles" ? (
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
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1.25fr", gap: "16px", marginTop: "8px" }}>
          {/* LEFT: RFP & LEAD INPUT WORKBENCH */}
          <div style={{ background: "#09171f", border: "1px solid #1a3844", borderRadius: "8px", padding: "16px", display: "flex", flexDirection: "column", gap: "14px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <Zap size={18} style={{ color: "#44dce2" }} />
                <h3 style={{ margin: 0, fontSize: "14px", color: "#e5f4f8", fontWeight: 700 }}>Client RFP & Job Intake</h3>
              </div>
              <span style={{ fontSize: "10px", color: "#6fe7d2", background: "rgba(111,231,210,0.1)", padding: "2px 8px", borderRadius: "4px", border: "1px solid rgba(111,231,210,0.2)" }}>
                CEO DOSSIER SYNCED
              </span>
            </div>

            {/* QUICK PRESETS */}
            <div>
              <span style={{ fontSize: "11px", color: "#799ba6", fontWeight: 600, display: "block", marginBottom: "6px" }}>
                💡 Quick Example Templates:
              </span>
              <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                <button
                  type="button"
                  onClick={() => loadPreset("ai_dash")}
                  style={{ background: "#0c2532", color: "#a5e9ec", border: "1px solid #23586b", borderRadius: "4px", padding: "3px 8px", fontSize: "11px", cursor: "pointer" }}
                >
                  🚀 AI Dashboard ($4,500)
                </button>
                <button
                  type="button"
                  onClick={() => loadPreset("mobile")}
                  style={{ background: "#0c2532", color: "#a5e9ec", border: "1px solid #23586b", borderRadius: "4px", padding: "3px 8px", fontSize: "11px", cursor: "pointer" }}
                >
                  📱 Mobile Player ($3,800)
                </button>
                <button
                  type="button"
                  onClick={() => loadPreset("scraper")}
                  style={{ background: "#0c2532", color: "#a5e9ec", border: "1px solid #23586b", borderRadius: "4px", padding: "3px 8px", fontSize: "11px", cursor: "pointer" }}
                >
                  🌐 Scraper & API ($2,500)
                </button>
              </div>
            </div>

            {/* FORM FIELDS */}
            <div style={{ display: "flex", gap: "10px" }}>
              <div style={{ flex: 1 }}>
                <label style={{ display: "block", fontSize: "11px", color: "#799ba6", marginBottom: "4px", fontWeight: 600 }}>Client / Company Name</label>
                <input
                  type="text"
                  placeholder="e.g. Apex Global Solutions"
                  value={clientName}
                  onChange={(e) => setClientName(e.target.value)}
                  style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "6px 10px", color: "#dcf2f8", fontSize: "12px", boxSizing: "border-box" }}
                />
              </div>
              <div style={{ flex: 1 }}>
                <label style={{ display: "block", fontSize: "11px", color: "#799ba6", marginBottom: "4px", fontWeight: 600 }}>Job / RFP Title *</label>
                <input
                  type="text"
                  placeholder="e.g. Senior Full-Stack AI Engineer"
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                  style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "6px 10px", color: "#dcf2f8", fontSize: "12px", boxSizing: "border-box" }}
                />
              </div>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "11px", color: "#799ba6", marginBottom: "4px", fontWeight: 600 }}>
                Job Description / Client Scope / Upwork RFP *
              </label>
              <textarea
                rows={5}
                placeholder="Paste client requirements, RFP text, or Upwork job post here..."
                value={jobDesc}
                onChange={(e) => setJobDesc(e.target.value)}
                style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "8px 10px", color: "#dcf2f8", fontSize: "12px", lineHeight: "1.4", resize: "vertical", boxSizing: "border-box" }}
              />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: "8px" }}>
              <div>
                <label style={{ display: "block", fontSize: "10px", color: "#799ba6", marginBottom: "3px", fontWeight: 600 }}>Budget</label>
                <input
                  type="text"
                  value={clientBudget}
                  onChange={(e) => setClientBudget(e.target.value)}
                  style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "5px 8px", color: "#dcf2f8", fontSize: "11px", boxSizing: "border-box" }}
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: "10px", color: "#799ba6", marginBottom: "3px", fontWeight: 600 }}>Timeline</label>
                <input
                  type="text"
                  value={targetTimeline}
                  onChange={(e) => setTargetTimeline(e.target.value)}
                  style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "5px 8px", color: "#dcf2f8", fontSize: "11px", boxSizing: "border-box" }}
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: "10px", color: "#799ba6", marginBottom: "3px", fontWeight: 600 }}>Language</label>
                <select
                  value={proposalLang}
                  onChange={(e) => setProposalLang(e.target.value as "en" | "bn")}
                  style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "5px 8px", color: "#dcf2f8", fontSize: "11px", boxSizing: "border-box" }}
                >
                  <option value="en">English (Global)</option>
                  <option value="bn">বাংলা (Bengali)</option>
                </select>
              </div>
              <div>
                <label style={{ display: "block", fontSize: "10px", color: "#799ba6", marginBottom: "3px", fontWeight: 600 }}>Tone</label>
                <select
                  value={proposalTone}
                  onChange={(e) => setProposalTone(e.target.value as any)}
                  style={{ width: "100%", background: "#050d13", border: "1px solid #1a3844", borderRadius: "4px", padding: "5px 8px", color: "#dcf2f8", fontSize: "11px", boxSizing: "border-box" }}
                >
                  <option value="executive">Executive</option>
                  <option value="technical">Technical</option>
                  <option value="consultative">Consultative</option>
                </select>
              </div>
            </div>

            {leadError && (
              <p style={{ color: "#ef4444", fontSize: "11px", margin: 0 }}>{leadError}</p>
            )}

            {/* ACTION BUTTONS */}
            <div style={{ display: "flex", gap: "8px", marginTop: "4px" }}>
              <button
                type="button"
                onClick={handleAnalyzeLead}
                disabled={analyzingLead}
                style={{
                  flex: 1,
                  background: "rgba(255, 255, 255, 0.08)",
                  color: "#dcf2f8",
                  border: "1px solid rgba(255, 255, 255, 0.15)",
                  borderRadius: "5px",
                  padding: "8px 12px",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "6px",
                }}
              >
                <Search size={14} />
                <span>{analyzingLead ? "Analyzing Fit..." : "🔍 Analyze Fit & Skills"}</span>
              </button>
              <button
                type="button"
                onClick={handleGenerateProposal}
                disabled={generatingProposal}
                style={{
                  flex: 1.3,
                  background: "#44dce2",
                  color: "#031017",
                  border: "1px solid #44dce2",
                  borderRadius: "5px",
                  padding: "8px 12px",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "6px",
                }}
              >
                <Sparkles size={14} />
                <span>{generatingProposal ? "Drafting Proposal..." : "⚡ Generate Winning Proposal"}</span>
              </button>
            </div>
          </div>

          {/* RIGHT: INTELLIGENCE & WINNING PROPOSAL OUTPUT */}
          <div style={{ background: "#07131b", border: "1px solid #1a3844", borderRadius: "8px", padding: "16px", display: "flex", flexDirection: "column", gap: "12px", maxHeight: "680px", overflowY: "auto" }}>
            {/* LIVE FIT SCORE IF ANALYZED */}
            {leadAnalysis && (
              <div style={{ background: "#0b202c", border: "1px solid #275668", borderRadius: "6px", padding: "12px", display: "flex", flexDirection: "column", gap: "8px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                    <span className={`match-score-badge ${leadAnalysis.score >= 75 ? "high" : leadAnalysis.score >= 50 ? "medium" : "growth"}`}>
                      {leadAnalysis.score}% MATCH
                    </span>
                    <span style={{ fontSize: "12px", color: "#6fe7d2", fontWeight: 700 }}>{leadAnalysis.readiness}</span>
                  </div>
                  <span style={{ fontSize: "10px", color: "#799ba6" }}>Matched vs CEO Dossier</span>
                </div>
                <p style={{ margin: 0, fontSize: "11px", color: "#cbd5e1", lineHeight: "1.4" }}>{leadAnalysis.fit_rationale}</p>
                <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap", marginTop: "4px" }}>
                  <span style={{ fontSize: "10px", color: "#6fe7d2", fontWeight: 700 }}>MATCHED:</span>
                  {leadAnalysis.matched_skills.map((s) => (
                    <span key={s} className="tag-matched">✓ {s}</span>
                  ))}
                  {leadAnalysis.gap_skills.length > 0 && (
                    <>
                      <span style={{ fontSize: "10px", color: "#e5b974", fontWeight: 700, marginLeft: "4px" }}>GAPS:</span>
                      {leadAnalysis.gap_skills.map((s) => (
                        <span key={s} className="tag-gap">! {s}</span>
                      ))}
                    </>
                  )}
                </div>
              </div>
            )}

            {/* GENERATED PROPOSAL */}
            {activeProposal ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid rgba(255,255,255,0.08)", paddingBottom: "8px" }}>
                  <div>
                    <span style={{ fontSize: "10px", color: "#44dce2", fontWeight: 700, letterSpacing: "0.5px" }}>
                      WINNING PROPOSAL DRAFT · {activeProposal.generated_by === "gemini_cloud_router" ? "GOOGLE GEMINI CLOUD" : "EXECUTIVE ENGINE"}
                    </span>
                    <h4 style={{ margin: "2px 0 0 0", color: "#f8fafc", fontSize: "13px" }}>{activeProposal.job_title}</h4>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                    <button
                      type="button"
                      onClick={handleDispatchToSwarm}
                      style={{
                        background: dispatchedToSwarm ? "#10b981" : "rgba(111,231,210,0.15)",
                        color: dispatchedToSwarm ? "#ffffff" : "#6fe7d2",
                        border: dispatchedToSwarm ? "1px solid #10b981" : "1px solid #6fe7d2",
                        borderRadius: "5px",
                        padding: "5px 11px",
                        fontSize: "11px",
                        fontWeight: 700,
                        cursor: "pointer",
                        display: "flex",
                        alignItems: "center",
                        gap: "5px",
                      }}
                    >
                      <Zap size={13} />
                      <span>{dispatchedToSwarm ? "Dispatched to Swarm!" : "🚀 Dispatch to Sales Swarm"}</span>
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        if (!activeProposal) return;
                        setProposalBuildError(null);
                        try {
                          const buildPrompt = [
                            `Client: ${activeProposal.company_name}`,
                            `Target Deliverable: ${activeProposal.job_title}`,
                            `Estimated Quote: ${activeProposal.estimated_quote}`,
                            `Estimated Timeline: ${activeProposal.estimated_timeline}`,
                            `Scope & Requirements:\n${activeProposal.proposal_markdown.slice(0, 4000)}`,
                          ].join("\n");
                          await api.buildProject("web", activeProposal.job_title, buildPrompt);
                          if (navigate) navigate("Projects");
                        } catch (err: any) {
                          setProposalBuildError(err?.message || "Failed to auto-build prototype");
                        }
                      }}
                      style={{
                        background: "rgba(168, 85, 247, 0.15)",
                        color: "#c084fc",
                        border: "1px solid #c084fc",
                        borderRadius: "5px",
                        padding: "5px 11px",
                        fontSize: "11px",
                        fontWeight: 700,
                        cursor: "pointer",
                        display: "flex",
                        alignItems: "center",
                        gap: "5px",
                      }}
                    >
                      <Code2 size={13} />
                      <span>🛠️ Auto-Build Prototype</span>
                    </button>
                    {proposalBuildError && (
                      <div style={{
                        width: "100%",
                        color: "#f87171",
                        background: "rgba(239, 68, 68, 0.12)",
                        border: "1px solid rgba(239, 68, 68, 0.3)",
                        borderRadius: "5px",
                        padding: "6px 10px",
                        fontSize: "11px",
                        marginTop: "8px"
                      }}>
                        ⚠️ {proposalBuildError}
                      </div>
                    )}
                    {navigate && (
                      <button
                        type="button"
                        onClick={() => navigate("Virtual Office")}
                        style={{
                          background: "rgba(56, 189, 248, 0.15)",
                          color: "#38bdf8",
                          border: "1px solid #38bdf8",
                          borderRadius: "5px",
                          padding: "5px 11px",
                          fontSize: "11px",
                          fontWeight: 700,
                          cursor: "pointer",
                          display: "flex",
                          alignItems: "center",
                          gap: "5px",
                        }}
                      >
                        <Building2 size={13} />
                        <span>🏢 Watch Swarm</span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={handleCopyProposal}
                    style={{
                      background: copiedProposal ? "#10b981" : "rgba(68,220,226,0.15)",
                      color: copiedProposal ? "#ffffff" : "#44dce2",
                      border: copiedProposal ? "1px solid #10b981" : "1px solid #44dce2",
                      borderRadius: "5px",
                      padding: "5px 12px",
                      fontSize: "11px",
                      fontWeight: 700,
                      cursor: "pointer",
                      display: "flex",
                      alignItems: "center",
                      gap: "5px",
                    }}
                  >
                    {copiedProposal ? <Check size={13} /> : <Copy size={13} />}
                    <span>{copiedProposal ? "Copied to Clipboard!" : "Copy Proposal"}</span>
                    </button>
                  </div>
                </div>

                <div style={{ display: "flex", gap: "12px", background: "rgba(0,0,0,0.3)", padding: "8px 12px", borderRadius: "5px", fontSize: "11px" }}>
                  <div>
                    <span style={{ color: "#799ba6" }}>Client: </span>
                    <strong style={{ color: "#f1f5f9" }}>{activeProposal.company_name}</strong>
                  </div>
                  <div>
                    <span style={{ color: "#799ba6" }}>Budget: </span>
                    <strong style={{ color: "#34d399" }}>{activeProposal.estimated_quote}</strong>
                  </div>
                  <div>
                    <span style={{ color: "#799ba6" }}>Timeline: </span>
                    <strong style={{ color: "#38bdf8" }}>{activeProposal.estimated_timeline}</strong>
                  </div>
                </div>

                {/* PREVIEW MARKDOWN BOX */}
                <div style={{ background: "#030a0f", border: "1px solid #142a36", borderRadius: "6px", padding: "14px", color: "#e2e8f0", fontSize: "11.5px", lineHeight: "1.6", whiteSpace: "pre-wrap", fontFamily: "inherit", maxHeight: "420px", overflowY: "auto" }}>
                  {activeProposal.proposal_markdown}
                </div>
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "40px 20px", textAlign: "center", color: "#64748b" }}>
                <Sparkles size={40} strokeWidth={1.5} style={{ color: "#44dce2", opacity: 0.6, marginBottom: "12px" }} />
                <h4 style={{ margin: "0 0 6px 0", color: "#cbd5e1", fontSize: "14px" }}>Ready to Generate Winning Proposals</h4>
                <p style={{ margin: 0, fontSize: "12px", maxWidth: "340px", lineHeight: "1.4" }}>
                  Paste a client RFP or select an example template on the left. ADEX will calculate exact skill fit and generate an executive-ready proposal in seconds.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      <SetupNote onSetup={onSetup}>
        Job search runs when you ask by voice. No automatic applications or
        recurring searches.
      </SetupNote>
    </>
  );
}
