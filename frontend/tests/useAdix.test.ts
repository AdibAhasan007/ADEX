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
