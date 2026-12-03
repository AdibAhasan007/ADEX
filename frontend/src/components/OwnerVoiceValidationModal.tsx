import { useEffect, useRef, useState } from "react";
import { Mic, Square, X } from "lucide-react";
import { api } from "../api";
import { arrayBufferToBase64, encodeWav } from "../audioUtils";
import type { VoiceTrialKind, VoiceValidationChallenge, VoiceValidationResult, VoiceValidationSummary } from "../types";
import "./ownerValidation.css";

type Phase = "idle" | "preparing" | "ready" | "permission" | "recording" | "decoding" | "submitting";
type Props = { isOpen: boolean; onClose: () => void; modelReady: boolean; identityVerified: boolean; enrolled: boolean; commandAuthorizationReady?: boolean };

export function OwnerVoiceValidationModal({ isOpen, onClose, modelReady, identityVerified, enrolled, commandAuthorizationReady }: Props) {
  const [kind, setKind] = useState<VoiceTrialKind>("owner");
  const [language, setLanguage] = useState<"bn" | "en">("en");
  const [consent, setConsent] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [challenge, setChallenge] = useState<VoiceValidationChallenge | null>(null);
  const [summary, setSummary] = useState<VoiceValidationSummary | null>(null);
  const [statusFailed, setStatusFailed] = useState(false);
  const [statusAttempt, setStatusAttempt] = useState(0);
  const [result, setResult] = useState<VoiceValidationResult | null>(null);
  const comparisonCount = summary ? Object.values(summary.counts).reduce((total, counts) => total + counts.bn + counts.en, 0) : 0;
  const needsNewRound = summary?.state === "stale" || comparisonCount >= 40;
  const [error, setError] = useState("");
  const generation = useRef(0);
  const alive = useRef(true);
  const ready = isOpen && modelReady && identityVerified && enrolled;
  const readyRef = useRef(ready);
  readyRef.current = ready;
  const phaseRef = useRef<Phase>("idle");
  const challengeRef = useRef<VoiceValidationChallenge | null>(null);
  const pendingCancels = useRef(new Set<string>());
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const contextRef = useRef<AudioContext | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const expiryRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  function stage(value: Phase) { phaseRef.current = value; if (alive.current) setPhase(value); }
  function clearTimers() {
    if (timerRef.current) clearTimeout(timerRef.current);
    if (expiryRef.current) clearTimeout(expiryRef.current);
    timerRef.current = expiryRef.current = null;
  }
  function releaseCapture() {
    clearTimers();
    const recorder = recorderRef.current;
    recorderRef.current = null;
    if (recorder) {
      recorder.onstop = recorder.ondataavailable = recorder.onerror = null;
      try { if (recorder.state !== "inactive") recorder.stop(); } catch {}
    }
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
    void contextRef.current?.close().catch(() => {});
    contextRef.current = null;
    chunksRef.current = [];
  }
  async function cancelId(id: string) {
    pendingCancels.current.add(id);
    try {
      await api.cancelOwnerValidation(id);
      pendingCancels.current.delete(id);
      return true;
    } catch {
      if (alive.current) setError("Cancellation could not be confirmed. Use physical Stop, then retry Close.");
      return false;
    }
  }
  async function cancelAttempt() {
    generation.current++;
    controllerRef.current?.abort();
    controllerRef.current = null;
    releaseCapture();
    const current = challengeRef.current;
    challengeRef.current = null;
    if (current) pendingCancels.current.add(current.challenge_id);
    if (alive.current) setChallenge(null);
    stage("idle");
    const outcomes = await Promise.all([...pendingCancels.current].map(cancelId));
    return outcomes.every(Boolean);
  }
  const cancelRef = useRef(cancelAttempt);
  cancelRef.current = cancelAttempt;

  useEffect(() => {
    alive.current = true;
    const stop = () => { void cancelRef.current(); };
    window.addEventListener("adix-stop-speech-preview", stop);
    return () => {
      alive.current = false;
      window.removeEventListener("adix-stop-speech-preview", stop);
      void cancelRef.current();
    };
  }, []);
  useEffect(() => {
    setSummary(null);
    setStatusFailed(false);
    if (!ready) { void cancelRef.current(); return; }
    const controller = new AbortController();
    setError("");
    void api.ownerValidationStatus(controller.signal).then(value => {
      if (alive.current && !controller.signal.aborted && readyRef.current) setSummary(value);
    }).catch(err => {
      if (!controller.signal.aborted && alive.current && readyRef.current) {
        setStatusFailed(true);
        setError(err instanceof Error ? err.message : "Could not read voice checks.");
      }
    });
    return () => controller.abort();
  }, [ready, statusAttempt]);

  async function prepare() {
    if (!readyRef.current || !consent || !summary || phaseRef.current !== "idle" || needsNewRound) return;
    if (pendingCancels.current.size && !await cancelAttempt()) return;
    const epoch = ++generation.current;
    setError(""); setResult(null); stage("preparing");
    try {
      // Keep this response observable after Close/Stop so a late server challenge
      // can be cancelled by its exact ID. It never starts recording automatically.
      const value = await api.ownerValidationChallenge(kind, language, true);
      if (!alive.current || epoch !== generation.current || !readyRef.current) {
        await cancelId(value.challenge_id);
        return;
      }
      challengeRef.current = value;
      setChallenge(value); stage("ready");
      expiryRef.current = setTimeout(() => {
        void cancelRef.current();
        if (alive.current) setError("Phrase expired. Prepare a new phrase before recording.");
      }, value.expires_in_seconds * 1000);
    } catch (err) {
      if (alive.current && epoch === generation.current) {
        stage("idle"); setError(err instanceof Error ? err.message : "Could not prepare a phrase.");
      }
    }
  }

  async function record() {
    const attempt = challengeRef.current;
    if (!readyRef.current || phaseRef.current !== "ready" || !attempt) return;
    const epoch = generation.current;
    stage("permission"); setError("");
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined" || typeof AudioContext === "undefined") {
        throw new Error("Microphone recording is unavailable in this browser.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
      if (!alive.current || epoch !== generation.current || !readyRef.current) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      streamRef.current = stream;
      const recorder = recorderRef.current = new MediaRecorder(stream);
      chunksRef.current = [];
      let capturedBytes = 0;
      recorder.ondataavailable = event => {
        if (epoch !== generation.current || !event.data.size) return;
        capturedBytes += event.data.size;
        if (capturedBytes > 5_000_000) {
          void cancelRef.current(); setError("Recording exceeded its size limit. Try a shorter phrase."); return;
        }
        chunksRef.current.push(event.data);
      };
      recorder.onerror = () => { void cancelRef.current(); setError("Microphone recording failed. Prepare a new phrase."); };
      recorder.onstop = () => { void finish(attempt, epoch, recorder.mimeType); };
      recorder.start(250); stage("recording");
      timerRef.current = setTimeout(() => {
        if (recorderRef.current === recorder && recorder.state !== "inactive") recorder.stop();
      }, 19000);
    } catch (err) {
      if (alive.current && epoch === generation.current) {
        void cancelRef.current();
        setError(err instanceof Error ? err.message : "Could not record voice check.");
      }
    }
  }

  async function finish(attempt: VoiceValidationChallenge, epoch: number, mime: string) {
    if (epoch !== generation.current || !readyRef.current || !alive.current) return;
    clearTimers();
    recorderRef.current = null;
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
    const chunks = chunksRef.current;
    chunksRef.current = [];
    stage("decoding");
    try {
      const bytes = await new Blob(chunks, { type: mime }).arrayBuffer();
      if (epoch !== generation.current || !readyRef.current || !alive.current) return;
      let context: AudioContext;
      try {
        context = new AudioContext({ sampleRate: 16000 });
      } catch {
        context = new AudioContext();
      }
      contextRef.current = context;
      let decoded: AudioBuffer;
      try { decoded = await context.decodeAudioData(bytes); }
      finally {
        if (contextRef.current === context) { contextRef.current = null; await context.close().catch(() => {}); }
      }
      if (epoch !== generation.current || !readyRef.current || !alive.current) return;
      if (!Number.isFinite(decoded.duration) || decoded.duration < 1 || decoded.duration > 20 || decoded.sampleRate < 8000 || decoded.sampleRate > 48000) {
        throw new Error("Use 1–20 seconds of audio at 8–48 kHz. Prepare a new phrase and record again.");
      }
      const samples = decoded.getChannelData(0);
      if (samples.length * 2 + 44 > 2_000_000) throw new Error("Decoded recording exceeds its size limit.");
      const audio = arrayBufferToBase64(encodeWav(samples, decoded.sampleRate));
      const controller = controllerRef.current = new AbortController();
      stage("submitting");
      const value = await api.submitOwnerValidation(attempt.challenge_id, audio, controller.signal);
      if (epoch !== generation.current || !readyRef.current || !alive.current) return;
      controllerRef.current = null;
      challengeRef.current = null;
      setChallenge(null); setResult(value); setSummary(value.summary); stage("idle");
    } catch (err) {
      if (alive.current && epoch === generation.current) {
        void cancelRef.current();
        setError(err instanceof Error ? err.message : "Voice check failed; no result was confirmed.");
      }
    }
  }

  async function reset() {
    if (!readyRef.current || phaseRef.current !== "idle") return;
    const epoch = ++generation.current;
    stage("preparing"); setError("");
    try {
      const value = await api.resetOwnerValidation();
      if (alive.current && epoch === generation.current) { setSummary(value); setResult(null); stage("idle"); }
    } catch (err) {
      if (alive.current && epoch === generation.current) { stage("idle"); setError(err instanceof Error ? err.message : "Could not reset results."); }
    }
  }
  async function close() { if (await cancelAttempt()) onClose(); }

  if (!isOpen) return null;
  const busy = phase !== "idle";
  const score = (value: number | null) => value === null ? "—" : value.toFixed(3);
  return <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="voice-validation-title" onKeyDown={event => { if (event.key === "Escape") void close(); }}>
    <section className="enrollment-modal voice-validation-modal">
      <header className="enrollment-modal-header">
        <div><span className="subtle-tag">OWNER VOICE CHECK</span><h2 id="voice-validation-title">Try your voice with ADIX</h2>
          <p>Your saved enrollment stays unchanged. Compare new Bengali and English speech, a consenting other speaker, and playback.</p></div>
        <button className="icon-button" aria-label="Close voice check" onClick={() => void close()}><X size={18} /></button>
      </header>
      <div className="voice-validation-body">
        {commandAuthorizationReady ? (
          <p className="settings-callout ready">Voice authorization verified · Continuous acoustic checks evaluate speaker separation and replay resistance.</p>
        ) : (
          <p className="settings-callout">Commands remain locked. These measurements do not prove liveness or enable continuous “Hey ADIX” listening.</p>
        )}
        {!ready && <p role="status">Pinned enrollment, the installed speaker model and current Windows verification are required. Close this dialog to complete setup.</p>}
        {ready && !summary && !statusFailed && <p role="status">Loading voice-check results…</p>}
        {ready && statusFailed && <button className="button quiet" onClick={() => setStatusAttempt(value => value + 1)}>Retry voice-check status</button>}
        {needsNewRound && <section className="settings-callout" role="status">
          <strong>{summary?.state === "stale" ? "Old voice checks need a new round" : "This comparison round is full"}</strong>
          <p>Archive previous comparisons before preparing a phrase. Your enrolled voice profile stays unchanged.</p>
          <button type="button" className="button primary" disabled={!ready || busy} onClick={() => void reset()}>Archive old checks</button>
        </section>}
        {error && <p role="alert" className="settings-callout error">{error}</p>}
        <div className="voice-validation-options">
          <label>Speaker / source<select value={kind} disabled={busy} onChange={event => { setKind(event.target.value as VoiceTrialKind); setConsent(false); }}>
            <option value="owner">My own voice</option><option value="non_owner">Another consenting speaker</option><option value="replay">Playback of my voice</option>
          </select></label>
          <label>Recording language<select value={language} disabled={busy} onChange={event => setLanguage(event.target.value as "bn" | "en")}><option value="en">English</option><option value="bn">বাংলা</option></select></label>
        </div>
        <label className="voice-validation-consent"><input type="checkbox" checked={consent} disabled={busy} onChange={event => setConsent(event.target.checked)} />
          {kind === "non_owner" ? "This speaker consents to voice comparison and encrypted measurements, including sending this recording to the selected cloud recognizer when cloud transcription is configured." : "I consent to voice comparison and encrypted measurements, including sending this recording to the selected cloud recognizer when cloud transcription is configured."}
        </label>
        <p className="small muted">Speaker labels are self-reported. Raw audio stays in memory during this check; only encrypted scores and duplicate-detection metadata are saved on this PC. The transcript appears here but is not saved.</p>
        {challenge && <div className="voice-validation-prompt"><strong>{kind === "replay" ? "Playback test" : "Say the full phrase naturally"}</strong><p lang={challenge.language}>{challenge.prompt}</p><small>Start within 2 minutes. Recording ends automatically after 19 seconds.</small></div>}
        <div className="voice-validation-actions">
          {phase === "idle" && <button className="button primary" disabled={!ready || !consent || !summary || needsNewRound} onClick={() => void prepare()}>Prepare phrase</button>}
          {phase === "ready" && <button className="button primary" disabled={!ready} onClick={() => void record()}><Mic size={16} />Record voice check</button>}
          {phase === "recording" && <button className="button danger" onClick={() => recorderRef.current?.stop()}><Square size={16} />Finish recording</button>}
          {busy && <button className="button quiet" onClick={() => void cancelAttempt()}>Cancel check</button>}
          <span role="status">{phase === "permission" ? "Waiting for microphone permission…" : phase === "preparing" ? "Preparing…" : phase === "recording" ? "Recording now…" : phase === "decoding" ? "Preparing audio…" : phase === "submitting" ? "Checking speaker locally and the selected transcript…" : ""}</span>
        </div>
        {result && <section className="voice-validation-result" aria-label="Latest voice check">
          <h3>Latest measurement</h3><p>Similarity: {result.trial.score.toFixed(3)} · This is not a probability or an identity approval.</p>
          <p><strong>Recognized words</strong></p><p lang={result.trial.language}>{result.trial.transcript}</p>
          <p>Word error rate: {result.trial.word_error_rate === null ? "Not applicable to playback" : `${(result.trial.word_error_rate * 100).toFixed(1)}%`} · Phrase match: {result.trial.phrase_match === null ? "Not applicable" : result.trial.phrase_match ? "Yes" : "No"}</p>
          <p>Wake phrase in transcript: {result.trial.wake_phrase_match ? "Matched" : "Not matched"}. This does not test continuous acoustic wake detection.</p>
        </section>}
        {summary && <section aria-label="Voice comparison summary"><h3>Recorded comparisons</h3>
          <table><thead><tr><th>Source</th><th>বাংলা</th><th>English</th></tr></thead><tbody>
            {([['owner', 'My voice'], ['non_owner', 'Other speaker'], ['replay', 'Playback']] as const).map(([key, label]) => <tr key={key}><th>{label}</th><td>{summary.counts[key].bn}</td><td>{summary.counts[key].en}</td></tr>)}
          </tbody></table><p>{summary.message}</p>
          <p className="small">Lowest owner similarity: {score(summary.owner_min)} · Highest other-speaker similarity: {score(summary.non_owner_max)} · Highest playback similarity: {score(summary.replay_max)}</p>
          <p>Candidate threshold: {score(summary.candidate_threshold)}. Fitted to these observations only; not applied to commands. Liveness has not been validated.</p>
          <p className="small">Previous results stay archived locally. Your enrollment is unchanged.</p>
          {!needsNewRound && <button className="button quiet" disabled={!ready || busy} onClick={() => void reset()}>Archive check results</button>}
        </section>}
      </div>
    </section>
  </div>;
}
