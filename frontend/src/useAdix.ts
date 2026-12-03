import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { stopSpeechPreviews } from "./useSpeechPlayback";
import type {
  Diagnostics,
  EnrollmentSample,
  Preferences,
  RingState,
  Snapshot,
  VoiceInteractionRequest,
  PersonaId,
} from "./types";

export function useAdix() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [personaBusy, setPersonaBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [ringLevel, setRingLevel] = useState<number>(0);
  const [ringState, setRingState] = useState<RingState>("mic_off");
  const mutationRevision = useRef(0);
  const interactionController = useRef<AbortController | null>(null);
  const personaAttempt = useRef<{ requestId: string; controller: AbortController; cancelRequested: boolean } | null>(null);
  const enrollmentAttempt = useRef<{ controller: AbortController; requestId: string; cancelRequested: boolean } | null>(null);
  useEffect(() => () => {
    interactionController.current?.abort();
    interactionController.current = null;
    const persona = personaAttempt.current;
    personaAttempt.current = null;
    persona?.controller.abort();
    if (persona) void api.cancelPersonaSwitch(persona.requestId).catch(() => {});
    const attempt = enrollmentAttempt.current;
    enrollmentAttempt.current = null;
    attempt?.controller.abort();
    if (attempt) void api.cancelOwnerEnrollment(attempt.requestId).catch(() => {});
  }, []);

  useEffect(() => {
    setRingState((current) => {
      if (
        current === "listening" ||
        current === "verifying" ||
        current === "thinking" ||
        current === "speaking"
      ) {
        return current;
      }
      return snapshot?.voice?.capturing ? "armed" : "mic_off";
    });
  }, [snapshot?.voice?.capturing]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      const revision = mutationRevision.current;
      try {
        const value = await api.snapshot(controller.signal);
        if (
          !controller.signal.aborted &&
          revision === mutationRevision.current
        ) {
          setSnapshot(value);
          setConnected(true);
        }
      } catch {
        if (!controller.signal.aborted && revision === mutationRevision.current)
          setConnected(false);
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
          timer = setTimeout(poll, 1800);
        }
      }
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, []);

  const refreshDiagnostics = useCallback(async () => {
    setChecking(true);
    try {
      const [hardware, ai, speech] = await Promise.allSettled([
        api.diagnostics(),
        api.aiStatus(),
        api.speechStatus(),
      ]);
      if (hardware.status === "fulfilled") setDiagnostics(hardware.value);
      if (ai.status === "fulfilled")
        setSnapshot((old) => (old ? { ...old, ai: ai.value } : old));
      if (speech.status === "fulfilled")
        setSnapshot((old) => (old ? { ...old, speech: speech.value } : old));
      if (
        hardware.status === "rejected" ||
        ai.status === "rejected" ||
        speech.status === "rejected"
      )
        setError(
          "Some local readiness checks failed. Refresh after confirming the backend is running.",
        );
    } catch {
      setError("Could not check local tools. Confirm the backend is running.");
    } finally {
      setChecking(false);
    }
  }, []);
  useEffect(() => {
    void refreshDiagnostics();
  }, [refreshDiagnostics]);

  async function save(patch: Preferences) {
    if (patch.voice_gender) stopSpeechPreviews();
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const settings = await api.settings(patch);
      setSnapshot((old) => (old ? { ...old, settings } : old));
      setNotice("Preference saved on this PC");
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save preference");
      return false;
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }

  async function switchPersona(persona: PersonaId) {
    if (personaAttempt.current || !connected) return null;
    const attempt = { requestId: crypto.randomUUID(), controller: new AbortController(), cancelRequested: false };
    personaAttempt.current = attempt;
    mutationRevision.current++;
    setPersonaBusy(true); setError("");
    try {
      const language = snapshot?.settings.language === "bn" ? "bn" : "en";
      const response = await api.switchPersona(persona, language, attempt.requestId, attempt.controller.signal);
      if (attempt.controller.signal.aborted || personaAttempt.current !== attempt) return null;
      // Theme follows only committed server state. Existing playback is untouched.
      setSnapshot(old => old ? { ...old, persona: response.persona } : old);
      setNotice(response.persona.message);
      return response;
    } catch (e) {
      if (attempt.controller.signal.aborted || personaAttempt.current !== attempt) return null;
      const message = e instanceof Error ? e.message : "Persona voice could not activate.";
      // A lost response does not prove the server stopped. Preserve the exact
      // attempt on cancellation failure so Stop can retry before another switch.
      attempt.cancelRequested = true;
      attempt.controller.abort();
      let cancellationConfirmed = false;
      try {
        await api.cancelPersonaSwitch(attempt.requestId);
        cancellationConfirmed = true;
        attempt.cancelRequested = false;
      } catch {
        // Keep the UUID and busy state until an exact cancellation succeeds.
      }
      if (personaAttempt.current === attempt) setError(cancellationConfirmed ? message : `${message} Persona cancellation could not be confirmed. Retry Stop.`);
      return null;
    } finally {
      if (personaAttempt.current === attempt && !attempt.cancelRequested) {
        personaAttempt.current = null;
        mutationRevision.current++;
        setPersonaBusy(false);
      }
    }
  }
  async function control(action: "mute" | "unmute" | "stop" | "stop_all") {
    const stoppedEnrollment = action === "unmute" ? null : enrollmentAttempt.current;
    const stoppedPersona = action === "unmute" ? null : personaAttempt.current;
    if (stoppedPersona) {
      // Keep the UUID until its tombstone is confirmed, including after the
      // aborted switch settles, so another Stop can retry a failed cancellation.
      stoppedPersona.cancelRequested = true;
      stoppedPersona.controller.abort();
    }
    if (action !== "unmute") {
      interactionController.current?.abort();
      interactionController.current = null;
      setRingLevel(0);
      setRingState("mic_off");
      if (stoppedEnrollment) {
        stoppedEnrollment.cancelRequested = true;
        stoppedEnrollment.controller.abort();
      }
    }
    stopSpeechPreviews();
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      // Stop the active workers and tombstone this UUID independently. An aborted
      // enrollment HTTP request may still reach the server after the global Stop.
      const [physical, exactEnrollment, exactPersona] = await Promise.allSettled([
        api.control(action),
        stoppedEnrollment ? api.cancelOwnerEnrollment(stoppedEnrollment.requestId) : Promise.resolve(null),
        stoppedPersona ? api.cancelPersonaSwitch(stoppedPersona.requestId) : Promise.resolve(null),
      ]);
      if (stoppedEnrollment && exactEnrollment.status === "fulfilled" && enrollmentAttempt.current === stoppedEnrollment) {
        enrollmentAttempt.current = null;
      }
      if (stoppedPersona && exactPersona.status === "fulfilled" && personaAttempt.current === stoppedPersona) {
        personaAttempt.current = null;
        setPersonaBusy(false);
      }
      if (physical.status === "rejected") throw physical.reason;
      setNotice(physical.value.message);
      if (exactEnrollment.status === "rejected") {
        setError("Enrollment cancellation could not be confirmed. Retry Stop or Cancel enrollment.");
      }
      if (exactPersona.status === "rejected") setError("Persona cancellation could not be confirmed. Retry Stop.");
      setSnapshot(await api.snapshot());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Control failed");
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }
  async function enrollOwnerVoice(samples: EnrollmentSample[]) {
    if (enrollmentAttempt.current) throw new Error("Owner enrollment is already running.");
    const attempt = { controller: new AbortController(), requestId: crypto.randomUUID(), cancelRequested: false };
    enrollmentAttempt.current = attempt;
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.enrollOwnerVoice(samples, attempt.requestId, attempt.controller.signal);
      if (attempt.controller.signal.aborted || enrollmentAttempt.current !== attempt) {
        throw new DOMException("Enrollment cancelled", "AbortError");
      }
      const updated = await api.snapshot();
      if (attempt.controller.signal.aborted || enrollmentAttempt.current !== attempt) {
        throw new DOMException("Enrollment cancelled", "AbortError");
      }
      setNotice(
        updated.voice?.command_authorization_ready
          ? "Pinned voice profile saved. Owner voice commands and Push-to-Talk are active."
          : "Pinned voice profile saved. Voice commands remain locked pending real acceptance."
      );
      setSnapshot(updated);
      return res;
    } catch (e) {
      if (enrollmentAttempt.current === attempt && !attempt.controller.signal.aborted) {
        setError(e instanceof Error ? e.message : "Could not enroll owner voice profile");
        // A timed-out HTTP request must not leave the owned worker running.
        attempt.cancelRequested = true;
        try {
          await api.cancelOwnerEnrollment(attempt.requestId);
          if (enrollmentAttempt.current === attempt) enrollmentAttempt.current = null;
        } catch { /* Keep this exact attempt available for a cancellation retry. */ }
        setBusy(false);
      }
      throw e;
    } finally {
      mutationRevision.current++;
      if (enrollmentAttempt.current === attempt && !attempt.cancelRequested) {
        enrollmentAttempt.current = null;
        setBusy(false);
      }
    }
  }

  async function cancelOwnerEnrollment() {
    const attempt = enrollmentAttempt.current;
    if (!attempt) return;
    attempt.cancelRequested = true;
    attempt.controller.abort();
    try {
      await api.cancelOwnerEnrollment(attempt.requestId);
      if (enrollmentAttempt.current === attempt) enrollmentAttempt.current = null;
    } finally {
      mutationRevision.current++;
      if (!enrollmentAttempt.current || enrollmentAttempt.current === attempt) setBusy(false);
    }
  }

  async function runModelChecks() {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const ai = await api.runModelChecks();
      setSnapshot((old) => (old ? { ...old, ai } : old));
      setNotice("Fixed local model checks started");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start local checks");
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }
  async function runSpeechChecks() {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const speech = await api.runSpeechChecks();
      setSnapshot((old) => (old ? { ...old, speech } : old));
      setNotice("Fixed offline speech checks started");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not start speech checks",
      );
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }
  async function checkOwnerIdentity() {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const ownerIdentity = await api.checkOwnerIdentity();
      setSnapshot((old) =>
        old ? { ...old, owner_identity: ownerIdentity } : old,
      );
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Could not start Windows identity check",
      );
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }
  async function resetOwnerProfile() {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.resetOwnerProfile();
      setNotice("Owner profile reset");
      setSnapshot(await api.snapshot());
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not reset owner profile",
      );
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }

  async function sendVoiceInteraction(req: VoiceInteractionRequest) {
    interactionController.current?.abort();
    const controller = new AbortController();
    interactionController.current = controller;
    mutationRevision.current++;
    setBusy(true);
    setRingState("thinking");
    setError("");
    setNotice("");
    try {
      const response = await api.voiceInteraction(req, controller.signal);
      if (controller.signal.aborted || interactionController.current !== controller) return null;
      setNotice(
        response.language === "bn"
          ? "ভয়েস কমান্ড সম্পন্ন হয়েছে"
          : "Voice interaction processed",
      );
      setSnapshot((old) =>
        old
          ? {
              ...old,
              ...(response.persona ? { persona: response.persona } : {}),
              conversation: [
                ...old.conversation.filter(
                  (m) =>
                    m.id !== response.owner_message.id &&
                    m.id !== response.assistant_message.id,
                ),
                response.owner_message,
                response.assistant_message,
              ],
            }
          : old,
      );
      return response;
    } catch (e) {
      if (controller.signal.aborted || interactionController.current !== controller) return null;
      setError(
        e instanceof Error ? e.message : "Voice interaction request failed",
      );
      throw e;
    } finally {
      if (interactionController.current === controller) {
        interactionController.current = null;
        mutationRevision.current++;
        setBusy(false);
        setRingState((prev) =>
          prev === "thinking"
            ? snapshot?.voice?.capturing
              ? "armed"
              : "mic_off"
            : prev,
        );
      }
    }
  }

  async function clearConversation() {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.clearConversation();
      setSnapshot((old) => (old ? { ...old, conversation: [] } : old));
      setNotice("Conversation cleared");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not clear conversation",
      );
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }

  async function cancelTask(taskId: string) {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await api.cancelTask(taskId);
      setSnapshot((old) =>
        old
          ? {
              ...old,
              tasks: old.tasks.map((t) => (t.id === taskId ? updated : t)),
            }
          : old,
      );
      setNotice("Task cancelled");
      return updated;
    } catch (e) {
      setError(
        e instanceof Error ? e.message : `Could not cancel task ${taskId}`,
      );
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }

  async function resumeTask(taskId: string) {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await api.resumeTask(taskId);
      setSnapshot((old) =>
        old
          ? {
              ...old,
              tasks: old.tasks.map((t) => (t.id === taskId ? updated : t)),
            }
          : old,
      );
      setNotice(updated.status === "queued" ? "Task queued for fresh scoped authorization." : `Task is ${updated.status}. ${updated.stage}`);
      return updated;
    } catch (e) {
      setError(
        e instanceof Error ? e.message : `Could not resume task ${taskId}`,
      );
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }

  return {
    snapshot,
    diagnostics,
    connected,
    loading,
    busy,
    checking,
    personaBusy,
    switchPersona,
    error,
    notice,
    ringLevel,
    setRingLevel,
    ringState,
    setRingState,
    sendVoiceInteraction,
    clearConversation,
    cancelTask,
    resumeTask,
    save,
    patchSettings: save,
    control,
    runModelChecks,
    runSpeechChecks,
    checkOwnerIdentity,
    resetOwnerProfile,
    enrollOwnerVoice,
    cancelOwnerEnrollment,
    refreshDiagnostics,
    setNotice,
    setError,
    clearError: () => setError(""),
  };
}
export type AdixState = ReturnType<typeof useAdix>;
