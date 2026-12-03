import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Dashboard } from "../src/views/Dashboard";
import { VoiceDock } from "../src/components/VoiceDock";
import type { AdixState } from "../src/useAdix";
import type { Snapshot } from "../src/types";

function makeState(ready = false, busy = false, enrolled = true): AdixState {
  return {
    connected: true, busy, ringState: "mic_off", ringLevel: 0,
    snapshot: {
      version: "0.3.0", mode: "local",
      settings: { language: "en", reduced_motion: true, glow: 0.7, owner_only: true, typed_commands: false },
      voice: { state: "locked", owner_enrolled: enrolled, capturing: false, command_authorization_ready: ready, reason: "Owner command authorization pending" },
      tasks: [], conversation: [],
    } as Snapshot,
    save: vi.fn(), control: vi.fn().mockResolvedValue(undefined),
    setRingState: vi.fn(), setRingLevel: vi.fn(), setNotice: vi.fn(),
    sendVoiceInteraction: vi.fn().mockResolvedValue(null),
  } as unknown as AdixState;
}

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function stubDiagnostics() {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ active: false })));
}

test("voice access does not require owner enrollment", () => {
  stubDiagnostics();
  const getUserMedia = vi.fn();
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  const state = makeState(true);
  render(<><Dashboard state={state} navigate={vi.fn()} /><VoiceDock state={state} onSetup={vi.fn()} /></>);
  const ptt = screen.getByRole("button", { name: /push to talk/i });
  expect(ptt).toBeEnabled();
  fireEvent.pointerDown(ptt);
  expect(getUserMedia).toHaveBeenCalledWith({
    audio: {
      autoGainControl: true,
      echoCancellation: true,
      noiseSuppression: true,
    },
  });
  expect(screen.queryByRole("textbox", { name: "Ask ADIX anything" })).not.toBeInTheDocument();
});

test("physical Stop remains available while another request is busy", () => {
  const state = makeState(false, true);
  render(<VoiceDock state={state} onSetup={vi.fn()} />);
  const stop = screen.getByRole("button", { name: "Stop" });
  expect(stop).toBeEnabled();
  fireEvent.click(stop);
  expect(state.control).toHaveBeenCalledWith("stop");
});

test("an unenrolled user can use voice while typed intake remains disabled", () => {
  render(<VoiceDock state={makeState(true, false, false)} onSetup={vi.fn()} />);
  expect(screen.getAllByRole("button", { name: "Arm microphone" })).toHaveLength(2);
  expect(screen.getAllByRole("button", { name: "Arm microphone" }).every((button) => !button.hasAttribute("disabled"))).toBe(true);
  expect(screen.queryByRole("textbox", { name: "Ask ADIX anything" })).not.toBeInTheDocument();
});

test("a backend snapshot without the command capability stays locked", () => {
  stubDiagnostics();
  const state = makeState(true);
  delete state.snapshot!.voice.command_authorization_ready;
  render(<Dashboard state={state} navigate={vi.fn()} />);
  expect(screen.getByRole("button", { name: /push to talk/i })).toBeDisabled();
});

test("voice readiness is not derived from a legacy owner profile", () => {
  stubDiagnostics();
  render(<Dashboard state={makeState(true)} navigate={vi.fn()} />);
  expect(screen.getByText("VOICE READY")).toBeInTheDocument();
  expect(screen.queryByText("Voice Profile Active ✓")).not.toBeInTheDocument();
  expect(screen.queryByText("Legacy diagnostic profile · pinned enrollment needed")).not.toBeInTheDocument();
});

test("pinned enrollment does not change open voice access", () => {
  stubDiagnostics();
  const state = makeState(true, false, false);
  state.snapshot!.voice.owner_pinned_enrolled = true;
  render(<Dashboard state={state} navigate={vi.fn()} />);
  expect(screen.queryByText("Pinned profile saved · acceptance pending")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: /push to talk/i })).toBeEnabled();
  expect(screen.getByText("VOICE READY")).toBeInTheDocument();
});

test("Terminate discards a pending utterance instead of submitting synthetic audio", async () => {
  stubDiagnostics();
  vi.stubGlobal("navigator", {});
  const state = makeState(true);
  render(<Dashboard state={state} navigate={vi.fn()} />);
  fireEvent.pointerDown(screen.getByRole("button", { name: "Push to talk" }));
  fireEvent.click(screen.getByRole("button", { name: "Terminate" }));
  await waitFor(() => expect(state.control).toHaveBeenCalledWith("stop_all"));
  expect(state.sendVoiceInteraction).not.toHaveBeenCalled();
});

test("Stop releases a microphone acquired after a pending permission request", async () => {
  stubDiagnostics();
  let finishCapture!: (stream: MediaStream) => void;
  const stopTrack = vi.fn();
  const stream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: vi.fn(() => new Promise<MediaStream>((resolve) => { finishCapture = resolve; })) } });
  const state = makeState(true);
  const rendered = render(<Dashboard state={state} navigate={vi.fn()} />);
  fireEvent.pointerDown(screen.getByRole("button", { name: "Push to talk" }));
  fireEvent.click(screen.getByRole("button", { name: "Terminate" }));
  await act(async () => { finishCapture(stream); });
  expect(stopTrack).toHaveBeenCalledOnce();
  expect(state.sendVoiceInteraction).not.toHaveBeenCalled();
  rendered.unmount();
});

test("PTT never starts browser speech recognition as a local transcription fallback", async () => {
  stubDiagnostics();
  let now = 100;
  vi.spyOn(Date, "now").mockImplementation(() => now);
  const startRecognition = vi.fn();
  class Recognition {
    start = startRecognition;
    stop() {}
  }
  vi.stubGlobal("SpeechRecognition", Recognition);
  const stream = { getTracks: () => [{ stop: vi.fn() }] } as unknown as MediaStream;
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: vi.fn().mockResolvedValue(stream) } });
  const state = makeState(true);
  state.ringState = "listening";
  render(<Dashboard state={state} navigate={vi.fn()} />);
  const ptt = screen.getByRole("button", { name: "Push to talk" });
  await act(async () => { fireEvent.pointerDown(ptt); });
  now = 1000;
  await act(async () => { fireEvent.pointerUp(ptt); });
  fireEvent.click(screen.getByRole("button", { name: "Terminate" }));
  expect(startRecognition).not.toHaveBeenCalled();
});

test("typed intake requires explicit backend capability and preference", () => {
  const state = makeState(true);
  render(<VoiceDock state={state} onSetup={vi.fn()} />);
  expect(screen.queryByRole("textbox", { name: "Ask ADIX anything" })).not.toBeInTheDocument();
});

test("browser voice typing stays disabled even with typed intake enabled", () => {
  const state = makeState(true);
  state.snapshot!.settings.typed_commands = true;
  render(<VoiceDock state={state} onSetup={vi.fn()} />);
  expect(screen.getByRole("textbox", { name: "Ask ADIX anything" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Voice typing" })).toBeDisabled();
});
