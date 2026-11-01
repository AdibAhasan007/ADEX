import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import { useAdix } from "../src/useAdix";
import type { Snapshot } from "../src/types";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});
test("a snapshot started before a preference save cannot overwrite the confirmed result", async () => {
  vi.useFakeTimers();
  const initial: Snapshot = {
    version: "0.1.0",
    mode: "local",
    settings: {
      language: "auto",
      reduced_motion: false,
      glow: 0.7,
      owner_only: true,
      typed_commands: false,
    },
    voice: {
      state: "setup_needed",
      capturing: false,
      owner_enrolled: false,
      reason: "setup",
    },
    tasks: [],
    conversation: [],
  };
  let finishOldPoll!: (value: Snapshot) => void;
  vi.spyOn(api, "snapshot")
    .mockResolvedValueOnce(initial)
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finishOldPoll = resolve;
        }),
    );
  vi.spyOn(api, "aiStatus").mockResolvedValue({
    availability: {
      state: "unchecked",
      model: "qwen3.5:4b",
      local_only: true,
      message: "test",
    },
    runtime: "not_started",
    check: { state: "not_run", stage: "No samples", results: [] },
  });
  vi.spyOn(api, "diagnostics").mockRejectedValue(
    new Error("external check unavailable"),
  );
  vi.spyOn(api, "speechStatus").mockResolvedValue({
    availability: { state: "setup_needed", message: "No assets" },
    check: { state: "not_run", stage: "No samples", results: [] },
  });
  vi.spyOn(api, "settings").mockResolvedValue({
    ...initial.settings,
    language: "bn",
  });
  const { result } = renderHook(() => useAdix());
  await act(async () => {});
  await act(async () => {
    await vi.advanceTimersByTimeAsync(5000);
  });
  await act(async () => {
    await result.current.save({ language: "bn" });
  });
  expect(result.current.snapshot?.settings.language).toBe("bn");
  await act(async () => {
    finishOldPoll(initial);
  });
  expect(result.current.snapshot?.settings.language).toBe("bn");
});

test("Stop aborts an in-flight interaction and ignores its late response", async () => {
  const initial: Snapshot = {
    version: "0.3.0", mode: "local",
    settings: { language: "en", reduced_motion: true, glow: 0.7, owner_only: true, typed_commands: false },
    voice: { state: "locked", capturing: false, owner_enrolled: true, command_authorization_ready: false, reason: "locked" },
    tasks: [], conversation: [],
  };
  vi.spyOn(api, "snapshot").mockResolvedValue(initial);
  vi.spyOn(api, "diagnostics").mockRejectedValue(new Error("isolated test"));
  vi.spyOn(api, "aiStatus").mockRejectedValue(new Error("isolated test"));
  vi.spyOn(api, "speechStatus").mockRejectedValue(new Error("isolated test"));
  vi.spyOn(api, "control").mockResolvedValue({ message: "Stopped", capturing: false });
  let finish!: (response: any) => void;
  let signal: AbortSignal | undefined;
  vi.spyOn(api, "voiceInteraction").mockImplementation((_request, suppliedSignal?: AbortSignal) => {
    signal = suppliedSignal;
    return new Promise((resolve) => { finish = resolve; });
  });
  const { result } = renderHook(() => useAdix());
  await act(async () => {});
  let pending!: Promise<unknown>;
  act(() => { pending = result.current.sendVoiceInteraction({ text: "test fixture" }); });
  await act(async () => { await result.current.control("stop_all"); });
  expect(signal?.aborted).toBe(true);
  await act(async () => {
    finish({ language: "en", owner_message: { id: "late-owner" }, assistant_message: { id: "late-assistant" } });
    await pending;
  });
  expect(result.current.snapshot?.conversation).toEqual([]);
  expect(result.current.notice).toBe("Stopped");
});

function enrollmentHook() {
  const initial: Snapshot = {
    version: "0.3.0", mode: "local",
    settings: { language: "en", reduced_motion: true, glow: 0.7, owner_only: true, typed_commands: false },
    voice: { state: "locked", capturing: false, owner_enrolled: false, command_authorization_ready: false, reason: "locked" },
    tasks: [], conversation: [],
  };
  vi.spyOn(api, "snapshot").mockResolvedValue(initial);
  vi.spyOn(api, "diagnostics").mockRejectedValue(new Error("isolated test"));
  vi.spyOn(api, "aiStatus").mockRejectedValue(new Error("isolated test"));
  vi.spyOn(api, "speechStatus").mockRejectedValue(new Error("isolated test"));
  return renderHook(() => useAdix());
}

test("explicit enrollment cancellation binds the exact attempt and ignores its late result", async () => {
  let finish!: (value: any) => void;
  const enroll = vi.spyOn(api, "enrollOwnerVoice").mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  const cancel = vi.spyOn(api, "cancelOwnerEnrollment").mockResolvedValue({ cancelled: true });
  const { result } = enrollmentHook();
  await act(async () => {});
  let pending!: Promise<unknown>;
  act(() => { pending = result.current.enrollOwnerVoice([]).catch((error) => error); });
  const [, requestId, signal] = enroll.mock.calls[0];
  expect(requestId).toMatch(/^[0-9a-f-]{36}$/);
  await act(async () => { await result.current.cancelOwnerEnrollment(); });
  expect(signal?.aborted).toBe(true);
  expect(cancel).toHaveBeenCalledWith(requestId);
  await act(async () => { finish({ enrolled: false, sample_count: 0, languages: [] }); await pending; });
  expect(result.current.notice).not.toMatch(/saved|success/i);
  expect(result.current.snapshot?.voice.owner_pinned_enrolled).not.toBe(true);
  expect(result.current.busy).toBe(false);
});

test("a failed cancellation keeps the original request available for a retry", async () => {
  let finish!: (value: any) => void;
  const enroll = vi.spyOn(api, "enrollOwnerVoice").mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  const cancel = vi.spyOn(api, "cancelOwnerEnrollment")
    .mockRejectedValueOnce(new Error("Local service unavailable"))
    .mockResolvedValueOnce({ cancelled: true });
  const { result } = enrollmentHook();
  await act(async () => {});
  let pending!: Promise<unknown>;
  act(() => { pending = result.current.enrollOwnerVoice([]).catch((error) => error); });
  const requestId = enroll.mock.calls[0][1];
  await act(async () => {
    await expect(result.current.cancelOwnerEnrollment()).rejects.toThrow("Local service unavailable");
    finish({ enrolled: false, sample_count: 0, languages: [] });
    await pending;
  });
  await act(async () => { await result.current.cancelOwnerEnrollment(); });
  expect(cancel.mock.calls).toEqual([[requestId], [requestId]]);
  expect(result.current.notice).not.toMatch(/saved|success/i);
});

test("Stop aborts enrollment without letting a late completion overwrite its notice", async () => {
  let finish!: (value: any) => void;
  const enroll = vi.spyOn(api, "enrollOwnerVoice").mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  const cancel = vi.spyOn(api, "cancelOwnerEnrollment").mockResolvedValue({ cancelled: true });
  vi.spyOn(api, "control").mockResolvedValue({ message: "Stopped", capturing: false });
  const { result } = enrollmentHook();
  await act(async () => {});
  let pending!: Promise<unknown>;
  act(() => { pending = result.current.enrollOwnerVoice([]).catch((error) => error); });
  await act(async () => { await result.current.control("stop_all"); });
  expect(enroll.mock.calls[0][2]?.aborted).toBe(true);
  expect(cancel).toHaveBeenCalledWith(enroll.mock.calls[0][1]);
  await act(async () => { finish({ enrolled: false, sample_count: 0, languages: [] }); await pending; });
  expect(result.current.notice).toBe("Stopped");
  expect(result.current.busy).toBe(false);
});

test("physical Stop starts even while exact enrollment cancellation is still pending", async () => {
  let finishEnrollment!: (value: any) => void;
  let finishCancel!: (value: { cancelled: boolean }) => void;
  const enroll = vi.spyOn(api, "enrollOwnerVoice").mockImplementation(() => new Promise((resolve) => { finishEnrollment = resolve; }));
  const cancel = vi.spyOn(api, "cancelOwnerEnrollment").mockImplementation(() => new Promise((resolve) => { finishCancel = resolve; }));
  const control = vi.spyOn(api, "control").mockResolvedValue({ message: "Stopped", capturing: false });
  const { result } = enrollmentHook();
  await act(async () => {});
  let pendingEnrollment!: Promise<unknown>;
  act(() => { pendingEnrollment = result.current.enrollOwnerVoice([]).catch((error) => error); });
  let pendingStop!: Promise<void>;
  await act(async () => { pendingStop = result.current.control("stop_all"); });
  expect(control).toHaveBeenCalledWith("stop_all");
  expect(cancel).toHaveBeenCalledWith(enroll.mock.calls[0][1]);
  await act(async () => {
    finishCancel({ cancelled: true });
    await pendingStop;
    finishEnrollment({ enrolled: false, sample_count: 0, languages: [] });
    await pendingEnrollment;
  });
  expect(result.current.notice).toBe("Stopped");
});

test("failed exact cancellation still performs physical Stop and retains the UUID for retry", async () => {
  let finishEnrollment!: (value: any) => void;
  const enroll = vi.spyOn(api, "enrollOwnerVoice").mockImplementation(() => new Promise((resolve) => { finishEnrollment = resolve; }));
  const cancel = vi.spyOn(api, "cancelOwnerEnrollment")
    .mockRejectedValueOnce(new Error("Exact cancel unavailable"))
    .mockResolvedValueOnce({ cancelled: true });
  const control = vi.spyOn(api, "control").mockResolvedValue({ message: "Stopped", capturing: false });
  const { result } = enrollmentHook();
  await act(async () => {});
  let pendingEnrollment!: Promise<unknown>;
  act(() => { pendingEnrollment = result.current.enrollOwnerVoice([]).catch((error) => error); });
  const requestId = enroll.mock.calls[0][1];
  await act(async () => { await result.current.control("stop_all"); });
  expect(control).toHaveBeenCalledWith("stop_all");
  expect(cancel).toHaveBeenCalledWith(requestId);
  expect(result.current.error).toMatch(/enrollment.*cancellation.*retry/i);
  await act(async () => { await result.current.cancelOwnerEnrollment(); });
  expect(cancel.mock.calls).toEqual([[requestId], [requestId]]);
  await act(async () => { finishEnrollment({ enrolled: false, sample_count: 0, languages: [] }); await pendingEnrollment; });
  expect(result.current.notice).toBe("Stopped");
});

test("a failed enrollment attempts server cancellation before allowing another attempt", async () => {
  const enroll = vi.spyOn(api, "enrollOwnerVoice").mockRejectedValue(new Error("Request timed out"));
  const cancel = vi.spyOn(api, "cancelOwnerEnrollment").mockResolvedValue({ cancelled: true });
  const { result } = enrollmentHook();
  await act(async () => {});
  await act(async () => { await expect(result.current.enrollOwnerVoice([])).rejects.toThrow("Request timed out"); });
  expect(cancel).toHaveBeenCalledWith(enroll.mock.calls[0][1]);
  expect(result.current.busy).toBe(false);
  expect(result.current.notice).not.toMatch(/saved|success/i);
});
