import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import { useAdix } from "../src/useAdix";
import type { PersonaStatus, PersonaSwitchResult, Snapshot } from "../src/types";

const adex: PersonaStatus = { active: "adex", name: "ADEX", gender: "male", voice: { en: "am_puck", bn: "Tapan" }, state: "unverified", message: "Selected" };
const mimi: PersonaStatus = { active: "mimi", name: "MIMI", gender: "female", voice: { en: "af_heart", bn: "Rashmi" }, state: "ready", message: "Activated" };
const initial: Snapshot = { version: "0.3.0", mode: "local", persona: adex,
  settings: { language: "en", voice_gender: "female", reduced_motion: false, glow: 0.7, owner_only: true, typed_commands: false },
  voice: { state: "locked", capturing: false, owner_enrolled: false, command_authorization_ready: false, reason: "Setup" }, tasks: [], conversation: [] };
function setup() {
  vi.spyOn(api, "snapshot").mockResolvedValue(initial);
  vi.spyOn(api, "diagnostics").mockRejectedValue(new Error("fixture"));
  vi.spyOn(api, "aiStatus").mockRejectedValue(new Error("fixture"));
  vi.spyOn(api, "speechStatus").mockRejectedValue(new Error("fixture"));
  vi.spyOn(api, "cancelPersonaSwitch").mockResolvedValue({ cancelled: true });
  vi.spyOn(api, "control").mockResolvedValue({ message: "Stopped", capturing: false });
}
afterEach(() => vi.restoreAllMocks());
test("voice failure preserves ADEX and all saved preferences", async () => {
  setup(); const settings = vi.spyOn(api, "settings");
  vi.spyOn(api, "switchPersona").mockRejectedValue(new Error("Heart unavailable"));
  const { result } = renderHook(useAdix); await act(async () => {});
  await act(async () => { await result.current.switchPersona("mimi"); });
  expect(result.current.snapshot?.persona?.active).toBe("adex");
  expect(result.current.snapshot?.settings.voice_gender).toBe("female");
  expect(result.current.error).toContain("Heart unavailable");
  expect(settings).not.toHaveBeenCalled();
});
test("theme identity follows committed response without interrupting playback or enabling capture", async () => {
  setup(); const control = vi.mocked(api.control); const playback = vi.spyOn(api, "setPlaybackState");
  vi.spyOn(api, "switchPersona").mockResolvedValue({ persona: mimi, response_text: "MIMI is here", audio_url: "/api/conversation/audio/fixture.wav" });
  const { result } = renderHook(useAdix); await act(async () => {});
  await act(async () => { await result.current.switchPersona("mimi"); });
  expect(result.current.snapshot?.persona?.active).toBe("mimi");
  expect(result.current.snapshot?.voice.capturing).toBe(false);
  expect(control).not.toHaveBeenCalled(); expect(playback).not.toHaveBeenCalled();
});
test("Stop independently cancels exact switch and ignores late activation", async () => {
  setup(); let finish!: (value: PersonaSwitchResult) => void;
  vi.spyOn(api, "switchPersona").mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  const { result } = renderHook(useAdix); await act(async () => {});
  let pending!: Promise<unknown>;
  await act(async () => { pending = result.current.switchPersona("mimi"); });
  const call = vi.mocked(api.switchPersona).mock.calls[0];
  await act(async () => { await result.current.control("stop_all"); });
  expect(api.cancelPersonaSwitch).toHaveBeenCalledWith(call[2]);
  expect(call[3]?.aborted).toBe(true);
  await act(async () => { finish({ persona: mimi, audio_url: "/fixture.wav", response_text: "Late" }); await pending; });
  expect(result.current.snapshot?.persona?.active).toBe("adex");
  expect(result.current.personaBusy).toBe(false);
});

test.each(["stop_all", "mute"] as const)("%s preserves an unconfirmed persona cancellation for an exact retry", async action => {
  setup(); let finish!: (value: PersonaSwitchResult) => void;
  const switchRequest = vi.spyOn(api, "switchPersona").mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const cancel = vi.mocked(api.cancelPersonaSwitch).mockRejectedValueOnce(new Error("Cancellation temporarily unavailable"));
  const { result } = renderHook(useAdix); await act(async () => {});
  let pending!: Promise<unknown>;
  await act(async () => { pending = result.current.switchPersona("mimi"); });
  const requestId = switchRequest.mock.calls[0][2];
  await act(async () => { await result.current.control(action); });
  expect(result.current.error).toContain("Retry Stop");
  expect(result.current.personaBusy).toBe(true);
  await act(async () => { await result.current.switchPersona("adex"); });
  expect(switchRequest).toHaveBeenCalledOnce();
  await act(async () => { finish({ persona: mimi, audio_url: "/late.wav", response_text: "Late" }); await pending; });
  expect(result.current.snapshot?.persona?.active).toBe("adex");
  expect(result.current.personaBusy).toBe(true);
  await act(async () => { await result.current.control("stop_all"); });
  expect(cancel.mock.calls).toEqual([[requestId], [requestId]]);
  expect(result.current.personaBusy).toBe(false);
  switchRequest.mockResolvedValueOnce({ persona: mimi, audio_url: "/new.wav", response_text: "New" });
  await act(async () => { await result.current.switchPersona("mimi"); });
  expect(switchRequest).toHaveBeenCalledTimes(2);
  expect(switchRequest.mock.calls[1][2]).not.toBe(requestId);
  expect(result.current.snapshot?.persona?.active).toBe("mimi");
});

test("an uncertain switch failure retains its cancellation UUID until Stop confirms it", async () => {
  setup();
  const switchRequest = vi.spyOn(api, "switchPersona").mockRejectedValueOnce(new Error("Persona request timed out"));
  const cancel = vi.mocked(api.cancelPersonaSwitch).mockRejectedValueOnce(new Error("Cancellation temporarily unavailable"));
  const { result } = renderHook(useAdix); await act(async () => {});
  await act(async () => { await result.current.switchPersona("mimi"); });
  const requestId = switchRequest.mock.calls[0][2];
  expect(result.current.error).toContain("Persona request timed out");
  expect(result.current.error).toContain("Retry Stop");
  expect(result.current.snapshot?.persona?.active).toBe("adex");
  expect(result.current.personaBusy).toBe(true);
  expect(switchRequest.mock.calls[0][3]?.aborted).toBe(true);
  await act(async () => { await result.current.switchPersona("adex"); });
  expect(switchRequest).toHaveBeenCalledOnce();
  await act(async () => { await result.current.control("stop_all"); });
  expect(cancel.mock.calls).toEqual([[requestId], [requestId]]);
  expect(result.current.personaBusy).toBe(false);
  switchRequest.mockResolvedValueOnce({ persona: mimi, audio_url: "/new.wav", response_text: "New" });
  await act(async () => { await result.current.switchPersona("mimi"); });
  expect(switchRequest).toHaveBeenCalledTimes(2);
  expect(result.current.snapshot?.persona?.active).toBe("mimi");
});
