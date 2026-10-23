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
} from "./types";

export function useAdix() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [ringLevel, setRingLevel] = useState<number>(0);
  const [ringState, setRingState] = useState<RingState>("mic_off");
  const mutationRevision = useRef(0);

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
          timer = setTimeout(poll, 5000);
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
  async function control(action: "mute" | "unmute" | "stop" | "stop_all") {
    stopSpeechPreviews();
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.control(action);
      setNotice(result.message);
      setSnapshot(await api.snapshot());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Control failed");
    } finally {
      mutationRevision.current++;
      setBusy(false);
    }
  }
  async function enrollOwnerVoice(samples: EnrollmentSample[]) {
    mutationRevision.current++;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.enrollOwnerVoice(samples);
      setNotice("Owner voice profile enrolled successfully");
      setSnapshot(await api.snapshot());
      return res;
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not enroll owner voice profile",
      );
      throw e;
    } finally {
      mutationRevision.current++;
      setBusy(false);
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
    mutationRevision.current++;
    setBusy(true);
    setRingState("thinking");
    setError("");
    setNotice("");
    try {
      const response = await api.voiceInteraction(req);
      setNotice(
        response.language === "bn"
          ? "ভয়েস কমান্ড সম্পন্ন হয়েছে"
          : "Voice interaction processed",
      );
      setSnapshot((old) =>
        old
          ? {
              ...old,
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
      setError(
        e instanceof Error ? e.message : "Voice interaction request failed",
      );
      throw e;
    } finally {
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

  return {
    snapshot,
    diagnostics,
    connected,
    loading,
    busy,
    checking,
    error,
    notice,
    ringLevel,
    setRingLevel,
    ringState,
    setRingState,
    sendVoiceInteraction,
    clearConversation,
    cancelTask,
    save,
    control,
    runModelChecks,
    runSpeechChecks,
    checkOwnerIdentity,
    resetOwnerProfile,
    enrollOwnerVoice,
    refreshDiagnostics,
    setNotice,
    setError,
    clearError: () => setError(""),
  };
}
export type AdixState = ReturnType<typeof useAdix>;
