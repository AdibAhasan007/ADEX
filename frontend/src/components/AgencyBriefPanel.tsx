import { useCallback, useEffect, useRef, useState, type MutableRefObject } from "react";
import { api } from "../api";
import type { AgencyBriefDocument, AgencyBriefHistory, AgencyBriefList, AgencyBriefProposal, AgencyBriefVersion } from "../types";

type Form = { title: string; language: "auto" | "en" | "bn"; client_brief: string; included: string; excluded: string; criteria: string; assumptions: string };
type Pending = { key: string; id: string; kind: "save" | "review" };
export type AgencyBriefSession = { form: Form; saved: AgencyBriefVersion | null; historical: boolean; pending: Pending | null; uncertain: boolean };
const empty = (): Form => ({ title: "", language: "auto", client_brief: "", included: "", excluded: "", criteria: "", assumptions: "" });
const object = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const text = (value: unknown, max: number) => typeof value === "string" && value.length <= max;
const suppliedText = (value: unknown, max: number, multiline = false) => typeof value === "string" && value.trim().length > 0
  && value.length <= max && !/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/u.test(multiline ? value.replace(/[\n\r\t]/g, "") : value);
const digest = (value: unknown) => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const uuid = (value: unknown) => typeof value === "string" && /^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(value);
const revision = (value: unknown) => typeof value === "number" && Number.isInteger(value) && value >= 1 && value <= 1000;
const cursor = (value: unknown) => value === null || typeof value === "number" && Number.isSafeInteger(value) && value > 0;
const lines = (value: string) => value.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
const asDocument = (form: Form): AgencyBriefDocument => ({ title: form.title.trim(), language: form.language, client_brief: form.client_brief.trim(),
  included_scope: lines(form.included), excluded_scope: lines(form.excluded), acceptance_criteria: lines(form.criteria), assumptions: lines(form.assumptions) });
const asForm = (document: AgencyBriefDocument): Form => ({ title: document.title, language: document.language, client_brief: document.client_brief,
  included: document.included_scope.join("\n"), excluded: document.excluded_scope.join("\n"), criteria: document.acceptance_criteria.join("\n"), assumptions: document.assumptions.join("\n") });
function validDocument(value: unknown): value is AgencyBriefDocument {
  if (!object(value) || Object.keys(value).sort().join() !== ["title", "language", "client_brief", "included_scope", "excluded_scope", "acceptance_criteria", "assumptions"].sort().join()
      || !suppliedText(value.title, 160) || !suppliedText(value.client_brief, 12000, true)
      || !["auto", "en", "bn"].includes(String(value.language))) return false;
  return new TextEncoder().encode(JSON.stringify(value)).length <= 65536 && ["included_scope", "excluded_scope", "acceptance_criteria", "assumptions"].every(key => Array.isArray(value[key])
    && value[key].length <= 12 && (!(["included_scope", "acceptance_criteria"].includes(key)) || value[key].length > 0)
    && value[key].every(line => suppliedText(line, 240)));
}
function versionValue(value: unknown, id?: string, expected?: number): AgencyBriefVersion {
  if (!object(value) || !uuid(value.brief_id) || !revision(value.revision) || !digest(value.digest) || !text(value.created_at, 40)
      || !validDocument(value.document) || id !== undefined && value.brief_id !== id || expected !== undefined && value.revision !== expected
      || !(value.review === null || object(value.review) && value.review.revision === value.revision && value.review.digest === value.digest && text(value.review.reviewed_at, 40))) throw new Error("Invalid document response");
  return value as AgencyBriefVersion;
}
function listValue(value: unknown): AgencyBriefList {
  if (!object(value) || !Array.isArray(value.items) || value.items.length > 50 || !cursor(value.next_cursor)
      || !value.items.every(row => object(row) && uuid(row.brief_id) && revision(row.revision) && digest(row.digest)
        && text(row.title, 160) && ["auto", "en", "bn"].includes(String(row.language)) && text(row.created_at, 40) && typeof row.reviewed === "boolean")) throw new Error("Invalid brief list");
  return value as AgencyBriefList;
}
function historyValue(value: unknown): AgencyBriefHistory {
  if (!object(value) || !Array.isArray(value.items) || value.items.length > 50 || !cursor(value.next_cursor)
      || !value.items.every(row => object(row) && revision(row.revision) && digest(row.digest) && text(row.created_at, 40) && typeof row.reviewed === "boolean")) throw new Error("Invalid revision list");
  return value as AgencyBriefHistory;
}

export function AgencyBriefPanel({ connected, identityVerified, onSetup, draftSession }: {
  connected: boolean; identityVerified: boolean; onSetup?: () => void; draftSession?: MutableRefObject<AgencyBriefSession | null>;
}) {
  const localSession = useRef<AgencyBriefSession | null>(null);
  const memory = draftSession ?? localSession;
  const [form, setForm] = useState<Form>(() => memory.current?.form ?? empty());
  const [saved, setSaved] = useState<AgencyBriefVersion | null>(() => memory.current?.saved ?? null);
  const [historical, setHistorical] = useState(() => memory.current?.historical ?? false);
  const [uncertain, setUncertain] = useState(() => memory.current?.uncertain ?? false);
  const pending = useRef<Pending | null>(memory.current?.pending ?? null);
  const [list, setList] = useState<AgencyBriefList>({ items: [], next_cursor: null });
  const [history, setHistory] = useState<AgencyBriefHistory>({ items: [], next_cursor: null });
  const [proposal, setProposal] = useState<AgencyBriefProposal | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const available = connected && identityVerified;
  const dirty = saved ? JSON.stringify(asDocument(form)) !== JSON.stringify(saved.document) : JSON.stringify(form) !== JSON.stringify(empty());
  const mounted = useRef(false);
  const generation = useRef(0);
  const requests = useRef(new Set<AbortController>());
  const listGeneration = useRef(0);
  const locked = !available || busy || historical || uncertain;
  useEffect(() => { memory.current = { form, saved, historical, pending: pending.current, uncertain: uncertain || Boolean(pending.current && busy) }; }, [form, saved, historical, uncertain, memory, busy, error, notice]);
  const loadList = useCallback(async (before?: number) => {
    if (!available) return;
    const controller = new AbortController(); requests.current.add(controller);
    const current = ++listGeneration.current;
    try {
      const result = listValue(await api.agencyBriefs(20, before, controller.signal));
      if (mounted.current && !controller.signal.aborted && current === listGeneration.current) {
        setList(previous => before === undefined ? result : { items: [...previous.items, ...result.items.filter(row => !previous.items.some(item => item.brief_id === row.brief_id))], next_cursor: result.next_cursor });
      }
    } catch {
      if (mounted.current && !controller.signal.aborted && current === listGeneration.current) setError("Could not load briefs. Verify Windows identity and retry; your editor is unchanged.");
    } finally { requests.current.delete(controller); }
  }, [available]);
  useEffect(() => {
    mounted.current = true; setBusy(false); setConfirmed(false);
    if (available) void loadList();
    return () => {
      mounted.current = false; generation.current++; listGeneration.current++;
      // Aborting the reply cannot prove that the backend rolled back its transaction.
      if (pending.current) setUncertain(true);
      for (const request of requests.current) request.abort(); requests.current.clear();
    };
  }, [available, loadList]);
  useEffect(() => {
    if (!dirty && !uncertain) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, uncertain]);

  function begin() {
    const controller = new AbortController(); requests.current.add(controller);
    const current = ++generation.current;
    setBusy(true); setError(""); setNotice("");
    return { controller, current, valid: () => mounted.current && !controller.signal.aborted && current === generation.current };
  }
  function finish(operation: ReturnType<typeof begin>) {
    requests.current.delete(operation.controller);
    if (operation.valid()) setBusy(false);
  }
  function adopt(value: AgencyBriefVersion, old = false) {
    if (saved?.brief_id !== value.brief_id) setHistory({ items: [], next_cursor: null });
    setSaved(value); setForm(asForm(value.document)); setHistorical(old); setConfirmed(false); setProposal(null);
  }
  function change(key: keyof Form, value: string) {
    if (locked) return;
    setForm(previous => ({ ...previous, [key]: value })); setConfirmed(false); setProposal(null); setNotice("");
  }
  function newDraft() {
    if (busy || uncertain || dirty && !window.confirm("Discard unsaved brief edits?")) return;
    generation.current++; pending.current = null; setForm(empty()); setSaved(null); setHistorical(false); setConfirmed(false); setProposal(null); setHistory({ items: [], next_cursor: null }); setNotice(""); setError("");
  }
  async function open(id: string, oldRevision?: number) {
    if (!available || busy || uncertain || dirty && !window.confirm("Discard unsaved edits and open this document?")) return;
    const operation = begin();
    try {
      const value = versionValue(await api.getAgencyBrief(id, oldRevision, operation.controller.signal), id, oldRevision);
      if (operation.valid()) adopt(value, oldRevision !== undefined);
    } catch { if (operation.valid()) setError("Could not open this brief. Your editor is unchanged."); }
    finally { finish(operation); }
  }
  async function mutate(kind: "save" | "review") {
    if (!available || busy || historical || uncertain && pending.current?.kind !== kind) return;
    const document = asDocument(form);
    if (kind === "save" && !validDocument(document)) { setError("Supply a title, client brief, included scope and acceptance criteria within the displayed limits."); return; }
    if (kind === "review" && (!saved || dirty || !confirmed)) return;
    const key = JSON.stringify({ kind, id: saved?.brief_id, revision: saved?.revision, digest: saved?.digest, document: kind === "save" ? document : undefined });
    if (pending.current?.key !== key) pending.current = { kind, key, id: crypto.randomUUID() };
    const token = pending.current.id;
    const operation = begin();
    // Keep the idempotency key in app-session memory even if navigation aborts the HTTP reply.
    memory.current = { form, saved, historical, pending: pending.current, uncertain: true };
    try {
      const response = kind === "review"
        ? await api.reviewAgencyBrief(saved!.brief_id, token, saved!.revision, saved!.digest, true, operation.controller.signal)
        : saved ? await api.updateAgencyBrief(saved.brief_id, token, saved.revision, document, operation.controller.signal)
          : await api.createAgencyBrief(token, document, operation.controller.signal);
      const value = versionValue(response, saved?.brief_id, kind === "review" ? saved!.revision : saved ? saved.revision + 1 : 1);
      if (operation.valid()) {
        pending.current = null; setUncertain(false); adopt(value);
        setNotice(kind === "review" ? "Scope review recorded. No work was started." : `Saved revision ${value.revision}.`);
        void loadList();
      }
    } catch (failure) {
      if (operation.valid()) {
        if (failure instanceof Error && failure.message.includes("brief_revision_conflict")) {
          pending.current = null; setUncertain(false); setError("A newer revision exists. Your edits are kept; inspect the latest saved version before trying again.");
        } else { setUncertain(true); setError("Save outcome is uncertain. Retry the same action before editing; the request ID is preserved."); }
      }
    } finally { finish(operation); }
  }
  async function revisions(before?: number) {
    if (!available || !saved || busy) return;
    const operation = begin();
    try {
      const value = historyValue(await api.agencyBriefRevisions(saved.brief_id, 20, before, operation.controller.signal));
      if (operation.valid()) setHistory(previous => before === undefined ? value : { items: [...previous.items, ...value.items], next_cursor: value.next_cursor });
    } catch { if (operation.valid()) setError("Could not load revision history. Your editor is unchanged."); }
    finally { finish(operation); }
  }
  async function exportProposal(download: boolean) {
    if (!available || !saved || busy || dirty) return;
    const operation = begin();
    try {
      const value: unknown = await api.agencyBriefProposal(saved.brief_id, saved.revision, operation.controller.signal);
      if (!object(value) || value.brief_id !== saved.brief_id || value.revision !== saved.revision || value.digest !== saved.digest
          || value.filename !== `adex-scope-${saved.brief_id}-r${saved.revision}.md` || value.media_type !== "text/markdown"
          || !text(value.content, 131072) || !digest(value.content_sha256)) throw new Error("Invalid proposal response");
      if (!operation.valid()) return;
      setProposal(value as AgencyBriefProposal);
      if (download) {
        const url = URL.createObjectURL(new Blob([value.content as string], { type: "text/markdown;charset=utf-8" }));
        const anchor = document.createElement("a"); anchor.href = url; anchor.download = value.filename as string;
        try { document.body.append(anchor); anchor.click(); } finally { anchor.remove(); setTimeout(() => URL.revokeObjectURL(url), 0); }
      }
    } catch { if (operation.valid()) setError("Could not export this proposal draft. No delivery was sent."); }
    finally { finish(operation); }
  }

  return <section className="setting-card" aria-label="Client brief workspace">
    <h2>Client briefs</h2>
    <p className="small muted">Save supplied scope and criteria locally, inspect revisions and export a proposal draft. Document review starts no task, AI call, build or sending.</p>
    {!available && <p className="attention-text">{connected ? "Verify Windows identity in Settings to read or save client briefs." : "Connect to ADIX to read or save briefs."} {onSetup && <button className="text-button" onClick={onSetup}>Open Settings</button>}</p>}
    {error && <p className="attention-text" role="status">{error}</p>}
    {uncertain && !error && <p className="attention-text" role="status">A document reply was interrupted. Retry the same save or reconfirm the pending scope review before editing.</p>}
    {notice && <p role="status">{notice}</p>}
    <div className="button-group">
      <button className="button quiet" disabled={!available || busy} onClick={() => void loadList()}>Refresh briefs</button>
      <button className="button quiet" disabled={busy || uncertain} onClick={newDraft}>New brief</button>
    </div>
    {available && <div aria-label="Saved briefs">{list.items.map(row => <button className="button quiet" key={row.brief_id} disabled={busy || uncertain}
      onClick={() => void open(row.brief_id)} aria-label={`Open ${row.title}`}>{row.title} · r{row.revision} · {row.reviewed ? "Scope reviewed" : "Draft"}</button>)}
      {list.next_cursor !== null && <button className="button quiet" disabled={busy} onClick={() => void loadList(list.next_cursor!)}>More briefs</button>}
    </div>}
    <div className="field-grid">
      <label>Brief title<input aria-label="Brief title" maxLength={160} disabled={locked} value={form.title} onChange={event => change("title", event.target.value)} /></label>
      <label>Brief language<select aria-label="Brief language" disabled={locked} value={form.language} onChange={event => change("language", event.target.value)}>
        <option value="auto">Auto / mixed Bengali and English</option><option value="bn">বাংলা</option><option value="en">English</option>
      </select></label>
    </div>
    <label>Supplied client brief<textarea aria-label="Supplied client brief" rows={5} maxLength={12000} disabled={locked} value={form.client_brief} onChange={event => change("client_brief", event.target.value)} /></label>
    <div className="field-grid">{([ ["included", "Included scope"], ["excluded", "Excluded scope"], ["criteria", "Acceptance criteria"], ["assumptions", "Assumptions and open questions"] ] as const).map(([key, label]) =>
      <label key={key}>{label} · one item per line<textarea aria-label={`${label} · one item per line`} rows={3} maxLength={2892} disabled={locked} value={form[key]} onChange={event => change(key, event.target.value)} /></label>)}
    </div>
    <p className="small muted">Up to 12 items per list, 240 characters per item. Acceptance criteria remain unverified. Commercial terms and client acceptance are not recorded separately. Save before closing the app; unsaved edits stay in this app session.</p>
    {saved && <p className="small muted">Revision {saved.revision} · {historical ? "Historical read-only version" : dirty ? "Unsaved changes; scope review must be renewed after saving" : saved.review ? "Scope reviewed for this revision" : "Scope review not recorded"}</p>}
    <div className="button-group">
      <button className="button primary" disabled={!available || busy || historical || uncertain && pending.current?.kind !== "save"} onClick={() => void mutate("save")}>Save brief</button>
      <button className="button quiet" disabled={!available || !saved || busy || dirty} onClick={() => void exportProposal(false)}>Preview proposal draft</button>
      <button className="button quiet" disabled={!available || !saved || busy || dirty} onClick={() => void exportProposal(true)}>Download proposal draft</button>
      <button className="button quiet" disabled={!available || !saved || busy} onClick={() => void revisions()}>Revision history</button>
      {historical && saved && <button className="button quiet" disabled={!available || busy} onClick={() => void open(saved.brief_id)}>Open latest version</button>}
    </div>
    <label className="checkbox-row"><input type="checkbox" disabled={!available || !saved || dirty || busy || uncertain && pending.current?.kind !== "review" || historical || Boolean(saved?.review)} checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />I reviewed this exact scope and criteria. This records document review only.</label>
    <button className="button quiet" disabled={!available || !saved || !confirmed || dirty || busy || historical || Boolean(saved?.review) || uncertain && pending.current?.kind !== "review"} onClick={() => void mutate("review")}>Record scope review</button>
    {available && history.items.length > 0 && <div aria-label="Revision history">{history.items.map(row => <button className="button quiet" disabled={busy || uncertain} key={row.revision} onClick={() => void open(saved!.brief_id, row.revision)}>Open revision {row.revision}{row.reviewed ? " · reviewed" : ""}</button>)}
      {history.next_cursor !== null && <button className="button quiet" disabled={busy} onClick={() => void revisions(history.next_cursor!)}>More revisions</button>}
    </div>}
    {available && proposal && <pre aria-label="Proposal draft" style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{proposal.content}</pre>}
  </section>;
}
