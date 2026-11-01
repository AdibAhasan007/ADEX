import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { VoiceAuditionClarity, VoiceAuditionMatch, VoiceAuditionState } from "../types";

type Review = { clarity: VoiceAuditionClarity; voice_match: VoiceAuditionMatch };
const setupMessages: Record<string, string> = {
  speech_route_required: "Configure speech output in AI Engine & Providers, then refresh this plan.",
  cloud_consent_required: "Enable your selected cloud provider and cloud access before this check.",
  speech_provider_disabled: "Enable the configured speech provider, then refresh this plan.",
  unsupported_speech_provider: "Choose a supported speech engine and model in AI Engine & Providers.",
  speech_busy_or_closed: "Wait for the current voice operation to finish, or use physical Stop before retrying.",
  speech_budget_exhausted: "The audio allowance or configured budget is exhausted. Review provider usage before retrying.",
  audition_storage_full: "Audition storage is full. Review saved diagnostic rounds before creating another round.",
  audition_storage_invalid: "Saved audition data needs review. Existing files are preserved and new generation is blocked.",
  audition_storage_failed: "Audition evidence could not be saved. Check available storage before retrying.",
};
const runMessages = {
  running: "Generating public voice clips. No voice quality approval has been recorded.",
  completed: "Clips generated. Listen to each sample and record your own review.",
  failed: "Audition failed. Review the reported case and speech configuration before retrying.",
  cancelled: "Audition cancelled. Remaining clips were not approved for publication.",
  interrupted: "Audition interrupted by restart. Review saved results; no generation was resumed.",
};
const safeRequestError = "Voice audition request could not complete. Refresh status and review speech setup.";

const caseIds = ["adex_en", "adex_bn", "mimi_en", "mimi_bn"];
const record = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const boundedText = (value: unknown, size: number) => typeof value === "string" && value.length <= size;
const safeCode = (value: unknown) => value == null || typeof value === "string" && /^[a-z_]{1,100}$/.test(value);
function checkedSnapshot(value: unknown): VoiceAuditionState {
  const selection = (item: unknown) => item === null || record(item)
    && boundedText(item.provider_id, 100) && boundedText(item.model_id, 256) && boundedText(item.voice_id, 128)
    && boundedText(item.policy_sha256, 128) && ["en", "bn"].includes(String(item.language)) && ["male", "female"].includes(String(item.gender));
  if (!record(value) || !record(value.plan)) throw new Error(safeRequestError);
  const plan = value.plan;
  if (typeof plan.ready !== "boolean" || !(plan.digest === null || typeof plan.digest === "string" && /^[a-f0-9]{64}$/.test(plan.digest))
      || !boundedText(plan.mode, 32) || !safeCode(plan.error_code) || !Array.isArray(plan.cases) || plan.cases.length !== 4
      || !plan.cases.every((item, index) => record(item) && item.id === caseIds[index] && ["adex", "mimi"].includes(String(item.persona))
        && ["en", "bn"].includes(String(item.language)) && boundedText(item.text, 280) && selection(item.selection))) throw new Error(safeRequestError);
  if (value.run !== null) {
    const run = value.run;
    if (!record(run) || !boundedText(run.run_id, 36) || !boundedText(run.plan_digest, 64) || !boundedText(run.started_at, 64)
        || !Object.hasOwn(runMessages, String(run.state)) || !safeCode(run.error_code) || run.stale !== undefined && typeof run.stale !== "boolean"
        || !Array.isArray(run.cases) || run.cases.length !== 4 || !run.cases.every((item, index) => record(item) && item.id === caseIds[index]
          && ["pending", "running", "generated", "failed", "cancelled", "not_run"].includes(String(item.state)) && selection(item.selection)
          && safeCode(item.error_code) && (item.audio_url === undefined || boundedText(item.audio_url, 256))
          && (item.elapsed_ms === undefined || typeof item.elapsed_ms === "number" && Number.isFinite(item.elapsed_ms) && item.elapsed_ms >= 0)
          && record(item.review) && ["not_reviewed", "clear", "unclear"].includes(String(item.review.clarity))
          && ["not_reviewed", "matches", "does_not_match"].includes(String(item.review.voice_match)))) throw new Error(safeRequestError);
  }
  return value as VoiceAuditionState;
}

export function VoiceAuditionPanel({ connected }: { connected: boolean; identityVerified?: boolean }) {
  const [snapshot, setSnapshot] = useState<VoiceAuditionState | null>(null);
  const [consentFor, setConsentFor] = useState<string | null>(null);
  const [heard, setHeard] = useState<Set<string>>(() => new Set());
  const [drafts, setDrafts] = useState<Record<string, Review>>({});
  const [busy, setBusy] = useState<"start" | "stop" | "review" | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusError, setStatusError] = useState(false);
  const mounted = useRef(false);
  const sequence = useRef(0);
  const actionSequence = useRef(0);
  const statusRequest = useRef<AbortController | null>(null);
  const startRequest = useRef<AbortController | null>(null);
  const pendingStartId = useRef<string | null>(null);
  const loadedContext = useRef<string | null>(null);
  const players = useRef(new Map<string, HTMLAudioElement>());
  const playerRefs = useRef(new Map<string, (node: HTMLAudioElement | null) => void>());
  const playing = useRef<{ id: string; context: string } | null>(null);
  const physicalStop = useRef<() => void>(() => undefined);
  const run = snapshot?.run;
  const stale = Boolean(run && (run.stale ?? run.plan_digest !== snapshot?.plan.digest));
  const running = run?.state === "running";
  const context = `${snapshot?.plan.digest ?? "unavailable"}:${run?.run_id ?? "none"}:${stale}`;
  const consent = consentFor === context;

  const pausePlayers = useCallback(() => {
    playing.current = null;
    for (const player of players.current.values()) {
      try { player.pause(); player.currentTime = 0; } catch { /* A detached preview cannot keep playing. */ }
    }
  }, []);

  const refresh = useCallback(async () => {
    if (!connected) return undefined;
    statusRequest.current?.abort();
    const controller = statusRequest.current = new AbortController();
    const request = ++sequence.current;
    setLoading(true);
    try {
      const result = await api.voiceAuditions(controller.signal);
      if (!mounted.current || controller.signal.aborted || request !== sequence.current) return undefined;
      setSnapshot(checkedSnapshot(result));
      setError(null);
      return result;
    } catch {
      if (mounted.current && !controller.signal.aborted && request === sequence.current) {
        setSnapshot(null);
        setConsentFor(null);
        setStatusError(true);
        setError(safeRequestError);
      }
      return undefined;
    } finally {
      if (mounted.current && request === sequence.current) setLoading(false);
    }
  }, [connected]);

  useEffect(() => {
    mounted.current = true;
    setBusy(null);
    if (connected) void refresh();
    else { setSnapshot(null); setConsentFor(null); }
    return () => {
      mounted.current = false;
      sequence.current += 1;
      actionSequence.current += 1;
      statusRequest.current?.abort();
      startRequest.current?.abort();
      pausePlayers();
    };
  }, [connected, pausePlayers, refresh]);

  useEffect(() => {
    if (!snapshot) return;
    if (loadedContext.current !== null && loadedContext.current !== context) {
      setConsentFor(null);
      setHeard(new Set());
      setDrafts({});
      pausePlayers();
    }
    loadedContext.current = context;
  }, [context, pausePlayers, snapshot]);

  useEffect(() => {
    const stopPreview = () => physicalStop.current();
    const hide = () => { if (document.hidden) pausePlayers(); };
    window.addEventListener("adix-stop-speech-preview", stopPreview);
    document.addEventListener("visibilitychange", hide);
    return () => {
      window.removeEventListener("adix-stop-speech-preview", stopPreview);
      document.removeEventListener("visibilitychange", hide);
    };
  }, [pausePlayers]);

  useEffect(() => {
    if (!running || !connected || busy) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      const result = await refresh();
      if (active && result?.run?.state === "running") timer = setTimeout(() => void poll(), 1000);
    };
    timer = setTimeout(() => void poll(), 1000);
    return () => { active = false; clearTimeout(timer); };
  }, [running, connected, busy, refresh]);

  function beginAction(kind: "start" | "stop" | "review") {
    statusRequest.current?.abort();
    const request = ++sequence.current;
    const action = ++actionSequence.current;
    setLoading(false);
    setBusy(kind);
    setStatusError(false);
    setError(null);
    return { request, action };
  }
  function isCurrent(request: number, action: number) {
    return mounted.current && sequence.current === request && actionSequence.current === action;
  }

  async function start() {
    if (!snapshot?.plan.ready || !snapshot.plan.digest || !consent || !connected || running || busy) return;
    const { request, action } = beginAction("start");
    pausePlayers();
    setConsentFor(null);
    const id = pendingStartId.current = crypto.randomUUID();
    const controller = startRequest.current = new AbortController();
    try {
      const result = await api.startVoiceAuditions(id, snapshot.plan.digest, true, controller.signal);
      if (isCurrent(request, action) && !controller.signal.aborted) setSnapshot(checkedSnapshot(result));
    } catch {
      if (isCurrent(request, action) && !controller.signal.aborted) setError(safeRequestError);
    } finally {
      if (pendingStartId.current === id) pendingStartId.current = null;
      if (mounted.current && actionSequence.current === action) setBusy(null);
    }
  }

  async function stop() {
    const id = pendingStartId.current ?? (running ? run?.run_id : undefined);
    if (!connected || !id || busy === "stop") return;
    const { request, action } = beginAction("stop");
    startRequest.current?.abort();
    pendingStartId.current = null;
    pausePlayers();
    setConsentFor(null);
    setHeard(new Set());
    setDrafts({});
    try {
      await api.cancelVoiceAuditions(id);
      if (isCurrent(request, action)) await refresh();
    } catch {
      if (isCurrent(request, action)) setError("The Stop request could not be confirmed. Use physical Stop and refresh status.");
    } finally {
      if (mounted.current && actionSequence.current === action) setBusy(null);
    }
  }

  physicalStop.current = () => {
    if (connected && (pendingStartId.current || running)) { void stop(); return; }
    sequence.current += 1;
    actionSequence.current += 1;
    statusRequest.current?.abort();
    startRequest.current?.abort();
    pausePlayers();
    setBusy(null);
    setLoading(false);
    setConsentFor(null);
    setHeard(new Set());
    setDrafts({});
  };

  function registerPlayer(id: string) {
    let callback = playerRefs.current.get(id);
    if (!callback) {
      callback = node => {
        const previous = players.current.get(id);
        if (previous && previous !== node) previous.pause();
        if (node) players.current.set(id, node);
        else players.current.delete(id);
      };
      playerRefs.current.set(id, callback);
    }
    return callback;
  }

  async function saveReview(caseId: string) {
    if (!run || stale || running || !heard.has(`${context}:${caseId}`) || !connected || busy) return;
    const row = run.cases.find(item => item.id === caseId);
    const reviewKey = `${context}:${caseId}`;
    const review = drafts[reviewKey] ?? row?.review;
    if (!row || !review) return;
    const { request, action } = beginAction("review");
    try {
      const result = await api.reviewVoiceAudition(run.run_id, caseId, review.clarity, review.voice_match);
      if (isCurrent(request, action)) {
        setSnapshot(checkedSnapshot(result));
        setDrafts(previous => { const next = { ...previous }; delete next[reviewKey]; return next; });
      }
    } catch {
      if (isCurrent(request, action)) setError("Your review was not saved. Refresh the current selection and audition before retrying.");
    } finally {
      if (mounted.current && actionSequence.current === action) setBusy(null);
    }
  }

  return <section className="setting-card" aria-labelledby="voice-audition-title">
    <div className="speech-heading">
      <h3 id="voice-audition-title">ADEX & MIMI voice audition</h3>
      <button className="button quiet small" disabled={!connected || Boolean(busy)} onClick={() => void refresh()} aria-label="Refresh voice audition status">
        {loading ? "Refreshing…" : "Refresh"}
      </button>
    </div>
    <p className="small muted">Listen to four fixed public phrases: ADEX and MIMI in বাংলা and English. This check does not unlock microphone or commands.</p>
    <p className="small muted">Your clarity and voice-match reviews are user opinions, not owner verification. Generated audio alone does not approve pronunciation, gender or identity.</p>
    {!connected && <p className="attention-text small">Connect to the local ADIX service to load this voice plan.</p>}
    {snapshot?.plan.error_code && <p className="attention-text small">
      <code>{snapshot.plan.error_code}</code> · {setupMessages[snapshot.plan.error_code] ?? "Review the selected speech engine and setup, then refresh this plan."}
    </p>}
    {run && <p className="small muted" role="status">{runMessages[run.state]}</p>}
    {run?.error_code && <p className="attention-text small">Reported blocker: <code>{run.error_code}</code>{setupMessages[run.error_code] ? ` · ${setupMessages[run.error_code]}` : ""}</p>}
    {stale && <p className="attention-text small">The voice selection changed. Previous samples and reviews need a new audition before they can be used.</p>}
    {error && <p className="attention-text small" role={statusError ? "status" : "alert"}>{error}</p>}
    <div className="speech-results">
      {snapshot?.plan.cases.map(item => {
        const row = run?.cases.find(result => result.id === item.id);
        const label = `${item.persona.toUpperCase()} ${item.language === "bn" ? "বাংলা" : "English"}`;
        const expectedUrl = run ? `/api/speech/auditions/audio/${run.run_id}/${item.id}` : "";
        const playable = connected && !stale && row?.state === "generated" && row.audio_url === expectedUrl;
        const reviewKey = `${context}:${item.id}`;
        const review = drafts[reviewKey] ?? row?.review ?? { clarity: "not_reviewed", voice_match: "not_reviewed" };
        const reviewEnabled = Boolean(playable && heard.has(reviewKey) && !busy && !running);
        return <article className="speech-result" role="group" aria-label={`${label} voice check`} key={item.id}>
          <h4>{label}</h4>
          <p lang={item.language}>{item.text}</p>
          <p className="small mono">{item.selection ? `${item.selection.provider_id} · ${item.selection.model_id} · ${item.selection.voice_id} · requested ${item.selection.gender} voice` : "Selected voice unavailable"}</p>
          {row && <p className="small muted">Clip: {row.state}{typeof row.elapsed_ms === "number" ? ` · synthesis ${Math.round(row.elapsed_ms)} ms` : ""}{row.error_code ? ` · ${row.error_code}` : ""}</p>}
          {playable && <audio key={`${context}:${row.audio_url}`} controls preload="none" src={row.audio_url} style={{ maxWidth: "100%", width: "100%" }}
            aria-label={`Listen to ${label} public phrase`}
            ref={registerPlayer(item.id)}
            onPlay={event => {
              for (const player of players.current.values()) if (player !== event.currentTarget) player.pause();
              playing.current = { id: item.id, context };
            }}
            onEnded={() => {
              if (playing.current?.id !== item.id || playing.current.context !== context) return;
              playing.current = null;
              setHeard(previous => new Set(previous).add(reviewKey));
            }}
            onError={() => { playing.current = null; setError("Audio preview could not play. Check the output device and refresh the audition."); }}
          />}
          {row && <>
            <p className="small muted">{row.review.clarity === "not_reviewed" && row.review.voice_match === "not_reviewed"
              ? "Not reviewed. Listen to the whole clip before recording your opinion."
              : `Your saved review: clarity ${row.review.clarity}; voice match ${row.review.voice_match}.`}</p>
            <div className="field-grid">
              <label>Clarity<select value={review.clarity} disabled={!reviewEnabled} onChange={event => setDrafts(previous => ({ ...previous,
                [reviewKey]: { ...review, clarity: event.target.value as VoiceAuditionClarity },
              }))}>
                <option value="not_reviewed">Not reviewed</option><option value="clear">Clear</option><option value="unclear">Unclear</option>
              </select></label>
              <label>Voice match<select value={review.voice_match} disabled={!reviewEnabled} onChange={event => setDrafts(previous => ({ ...previous,
                [reviewKey]: { ...review, voice_match: event.target.value as VoiceAuditionMatch },
              }))}>
                <option value="not_reviewed">Not reviewed</option><option value="matches">Matches the intended persona</option><option value="does_not_match">Does not match</option>
              </select></label>
            </div>
            <button className="button quiet small" disabled={!reviewEnabled} onClick={() => void saveReview(item.id)}>Save your review</button>
          </>}
        </article>;
      })}
    </div>
    <p className="small muted">Mode: {snapshot?.plan.mode ?? "Not loaded"}. At most four synthesis requests use the displayed selection; there is no retry or fallback. Cloud audio uses the daily allowance. Audio billing is not included in token cost estimates.</p>
    <label className="checkbox-row"><input type="checkbox" checked={consent} onChange={event => setConsentFor(event.target.checked ? context : null)}
      disabled={!connected || !snapshot?.plan.ready || !snapshot.plan.digest || running || Boolean(busy)} />
      I allow these four public phrases to be synthesized by the displayed speech engine. No microphone recording is included.
    </label>
    <div className="button-group">
      <button className="button quiet" onClick={() => void start()} disabled={!consent || !connected || !snapshot?.plan.ready || !snapshot.plan.digest || running || Boolean(busy)}>Generate four public voice clips</button>
      {(running || busy === "start" || busy === "stop") && <button className="button danger" onClick={() => void stop()} disabled={!connected || busy === "stop"}>Stop voice audition</button>}
    </div>
  </section>;
}
