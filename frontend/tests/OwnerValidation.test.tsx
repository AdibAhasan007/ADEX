import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import { OwnerVoiceValidationModal } from "../src/components/OwnerVoiceValidationModal";
import type { VoiceValidationSummary } from "../src/types";
const { Blob: NodeBlob } = await import("node:" + "buffer") as { Blob: typeof Blob };

const summary = { state: "collecting" as const, running: false, counts: { owner: { bn: 0, en: 1 }, non_owner: { bn: 0, en: 0 }, replay: { bn: 0, en: 0 } }, candidate_threshold: null, owner_min: 0.7, non_owner_max: null, replay_max: null, authorization_ready: false as const, liveness: "not_validated" as const, message: "Independent validation still required." };
const challenge = { challenge_id: "2e4da39b-07f7-45a6-8e7e-7ff8f9df2835", kind: "owner" as const, language: "en" as const, prompt: "Hey ADIX, garden paper river", expires_in_seconds: 120, authorization_ready: false as const };
const result = { trial: { kind: "owner" as const, language: "en" as const, score: 0.7, transcript: "Hey ADIX garden purple river", prompt: challenge.prompt, word_error_rate: 0.2, phrase_match: false, wake_phrase_match: true }, summary };
const props = { isOpen: true, onClose: vi.fn(), modelReady: true, identityVerified: true, enrolled: true };

beforeEach(() => {
  vi.spyOn(api, "ownerValidationStatus").mockResolvedValue(summary);
  vi.spyOn(api, "ownerValidationChallenge").mockResolvedValue(challenge);
  vi.spyOn(api, "submitOwnerValidation").mockResolvedValue(result);
  vi.spyOn(api, "cancelOwnerValidation").mockResolvedValue({ cancelled: true });
  vi.spyOn(api, "resetOwnerValidation").mockResolvedValue(summary);
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); vi.useRealTimers(); });

function capture(rate = 48000, duration = 2, rejectRequestedRate = false) {
  vi.stubGlobal("Blob", NodeBlob);
  const stop = vi.fn();
  const getUserMedia = vi.fn(async () => ({ getTracks: () => [{ stop }] }));
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  let recorder!: Recorder;
  class Recorder {
    state = "inactive";
    mimeType = "audio/webm";
    onstop: (() => void) | null = null;
    ondataavailable: ((event: { data: Blob }) => void) | null = null;
    onerror: (() => void) | null = null;
    constructor() { recorder = this; }
    start() { this.state = "recording"; }
    stop() { this.state = "inactive"; this.ondataavailable?.({ data: new Blob(["audio fixture"]) }); this.onstop?.(); }
  }
  vi.stubGlobal("MediaRecorder", Recorder);
  const closed = vi.fn(async () => {});
  const constructed = vi.fn((options?: AudioContextOptions) => {
    if (rejectRequestedRate && options?.sampleRate) throw new Error("Requested rate is unsupported");
  });
  const decode = vi.fn(async () => ({ sampleRate: rate, duration, getChannelData: () => new Float32Array(rate * duration).fill(0.2) }));
  vi.stubGlobal("AudioContext", class {
    constructor(options?: AudioContextOptions) { constructed(options); }
    close = closed;
    decodeAudioData = decode;
  });
  return { stop, getUserMedia, closed, constructed, decode, recorder: () => recorder };
}
async function prepare() {
  await act(async () => {});
  expect(screen.getByRole("region", { name: "Voice comparison summary" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox", { name: /consent/i }));
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Prepare phrase" })); });
}
async function record() {
  await prepare();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Record voice check" })); });
}

test("requires enrollment, model and Windows verification without opening microphone", async () => {
  const mic = capture();
  const view = render(<OwnerVoiceValidationModal {...props} identityVerified={false} />);
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeDisabled();
  view.rerender(<OwnerVoiceValidationModal {...props} enrolled={false} />);
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeDisabled();
  expect(mic.getUserMedia).not.toHaveBeenCalled();
});
test("prepares only after explicit consent and does not auto-record", async () => {
  const mic = capture();
  render(<OwnerVoiceValidationModal {...props} />);
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeDisabled();
  await prepare();
  expect(api.ownerValidationChallenge).toHaveBeenCalledWith("owner", "en", true);
  expect(screen.getByText(challenge.prompt)).toBeInTheDocument();
  expect(mic.getUserMedia).not.toHaveBeenCalled();
});

test("stale comparisons explain recovery, block preparation and allow an archived fresh round", async () => {
  const mic = capture();
  vi.mocked(api.ownerValidationStatus).mockResolvedValue({ ...summary, state: "stale", message: "Previous comparisons no longer match." });
  vi.mocked(api.resetOwnerValidation).mockResolvedValue({ ...summary, state: "not_run", message: "Ready for a new round." });
  render(<OwnerVoiceValidationModal {...props} />);
  await screen.findByText(/Old voice checks need a new round/);
  fireEvent.click(screen.getByRole("checkbox", { name: /consent/i }));
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeDisabled();
  expect(api.ownerValidationChallenge).not.toHaveBeenCalled();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Archive old checks" })); });
  expect(api.resetOwnerValidation).toHaveBeenCalledOnce();
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeEnabled();
  expect(screen.getByText(/Previous results stay archived locally/)).toBeInTheDocument();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Prepare phrase" })); });
  expect(screen.getByText(challenge.prompt)).toBeInTheDocument();
  expect(mic.getUserMedia).not.toHaveBeenCalled();
});

test("preparation waits for delayed status so stale recovery cannot be skipped", async () => {
  const mic = capture();
  let finish!: (value: VoiceValidationSummary) => void;
  vi.mocked(api.ownerValidationStatus).mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<OwnerVoiceValidationModal {...props} />);
  fireEvent.click(screen.getByRole("checkbox", { name: /consent/i }));
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeDisabled();
  expect(screen.getByText("Loading voice-check results…")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Prepare phrase" }));
  await act(async () => { finish({ ...summary, state: "stale" }); });
  expect(screen.getByRole("button", { name: "Archive old checks" })).toBeEnabled();
  expect(api.ownerValidationChallenge).not.toHaveBeenCalled();
  expect(mic.getUserMedia).not.toHaveBeenCalled();
});

test("status failure offers retry and keeps Prepare locked until results load", async () => {
  const mic = capture();
  vi.mocked(api.ownerValidationStatus).mockRejectedValueOnce(new Error("Voice-check status unavailable"));
  render(<OwnerVoiceValidationModal {...props} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Voice-check status unavailable");
  fireEvent.click(screen.getByRole("checkbox", { name: /consent/i }));
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeDisabled();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Retry voice-check status" })); });
  expect(api.ownerValidationStatus).toHaveBeenCalledTimes(2);
  expect(screen.getByRole("button", { name: "Prepare phrase" })).toBeEnabled();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(mic.getUserMedia).not.toHaveBeenCalled();
});
test("submits actual decoded WAV rate and displays uncorrected backend transcript", async () => {
  const mic = capture();
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Finish recording" })); });
  expect(mic.stop).toHaveBeenCalledOnce();
  expect(mic.closed).toHaveBeenCalled();
  expect(api.submitOwnerValidation).toHaveBeenCalledOnce();
  const encoded = vi.mocked(api.submitOwnerValidation).mock.calls[0][1];
  const raw = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
  expect(new DataView(raw.buffer).getUint32(24, true)).toBe(48000);
  expect(screen.getByText(result.trial.transcript)).toBeInTheDocument();
  expect(screen.getByText(/Similarity: 0.700/)).toBeInTheDocument();
  expect(screen.getByText(/Commands remain locked/)).toBeInTheDocument();
});

test("requests browser decoding at 16 kHz before submitting the actual 16 kHz WAV", async () => {
  const mic = capture(16000);
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Finish recording" })); });
  expect(mic.constructed).toHaveBeenCalledExactlyOnceWith({ sampleRate: 16000 });
  expect(mic.closed).toHaveBeenCalledOnce();
  const raw = Uint8Array.from(atob(vi.mocked(api.submitOwnerValidation).mock.calls[0][1]), c => c.charCodeAt(0));
  expect(new DataView(raw.buffer).getUint32(24, true)).toBe(16000);
  expect(new DataView(raw.buffer).getUint32(40, true)).toBe(16000 * 2 * 2);
});

test("unsupported 16 kHz AudioContext falls back and labels the actual decoded rate", async () => {
  const mic = capture(44100, 2, true);
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Finish recording" })); });
  expect(mic.constructed.mock.calls).toEqual([[{ sampleRate: 16000 }], [undefined]]);
  expect(mic.closed).toHaveBeenCalledOnce();
  expect(mic.decode).toHaveBeenCalledOnce();
  const raw = Uint8Array.from(atob(vi.mocked(api.submitOwnerValidation).mock.calls[0][1]), c => c.charCodeAt(0));
  expect(new DataView(raw.buffer).getUint32(24, true)).toBe(44100);
  expect(new DataView(raw.buffer).getUint32(40, true)).toBe(44100 * 2 * 2);
});

test("Stop closes an active decoder and discards its late decoded audio", async () => {
  const mic = capture(16000);
  let finish!: (value: Awaited<ReturnType<typeof mic.decode>>) => void;
  mic.decode.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Finish recording" })); });
  expect(mic.decode).toHaveBeenCalledOnce();
  await act(async () => { window.dispatchEvent(new Event("adix-stop-speech-preview")); });
  expect(mic.closed).toHaveBeenCalledOnce();
  await act(async () => { finish({ sampleRate: 16000, duration: 2, getChannelData: () => new Float32Array(32000).fill(0.2) }); });
  expect(mic.closed).toHaveBeenCalledOnce();
  expect(api.submitOwnerValidation).not.toHaveBeenCalled();
  expect(api.cancelOwnerValidation).toHaveBeenCalledWith(challenge.challenge_id);
});
test.each(["stop", "expiry", "close"])("%s closes active tracks and cancels the exact attempt without submitting", async (action) => {
  const mic = capture();
  const view = render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => {
    if (action === "stop") window.dispatchEvent(new Event("adix-stop-speech-preview"));
    else if (action === "expiry") view.rerender(<OwnerVoiceValidationModal {...props} identityVerified={false} />);
    else fireEvent.click(screen.getByRole("button", { name: "Close voice check" }));
  });
  expect(mic.stop).toHaveBeenCalledOnce();
  expect(api.cancelOwnerValidation).toHaveBeenCalledWith(challenge.challenge_id);
  expect(api.submitOwnerValidation).not.toHaveBeenCalled();
});
test("late microphone permission is released after close", async () => {
  const mic = capture();
  let finish!: (value: any) => void;
  mic.getUserMedia.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<OwnerVoiceValidationModal {...props} />);
  await prepare();
  fireEvent.click(screen.getByRole("button", { name: "Record voice check" }));
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Close voice check" })); });
  await act(async () => { finish({ getTracks: () => [{ stop: mic.stop }] }); });
  expect(mic.stop).toHaveBeenCalledOnce();
  expect(api.submitOwnerValidation).not.toHaveBeenCalled();
});
test("late challenge response after Stop is cancelled without microphone capture", async () => {
  const mic = capture();
  let finish!: (value: typeof challenge) => void;
  vi.mocked(api.ownerValidationChallenge).mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<OwnerVoiceValidationModal {...props} />);
  await prepare();
  await act(async () => { window.dispatchEvent(new Event("adix-stop-speech-preview")); });
  await act(async () => { finish(challenge); });
  expect(api.cancelOwnerValidation).toHaveBeenCalledWith(challenge.challenge_id);
  expect(mic.getUserMedia).not.toHaveBeenCalled();
});
test("Stop aborts pending submission and ignores a late result", async () => {
  capture();
  let finish!: (value: typeof result) => void;
  vi.mocked(api.submitOwnerValidation).mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Finish recording" })); });
  const signal = vi.mocked(api.submitOwnerValidation).mock.calls[0][2];
  await act(async () => { window.dispatchEvent(new Event("adix-stop-speech-preview")); });
  expect(signal?.aborted).toBe(true);
  await act(async () => { finish(result); });
  expect(screen.queryByText(result.trial.transcript)).not.toBeInTheDocument();
});
test("oversized decoded duration never reaches server", async () => {
  capture(48000, 21);
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Finish recording" })); });
  expect(screen.getByRole("alert")).toHaveTextContent(/1.*20 seconds/);
  expect(api.submitOwnerValidation).not.toHaveBeenCalled();
});
test("recording automatically ends before the backend duration bound", async () => {
  vi.useFakeTimers();
  const mic = capture();
  render(<OwnerVoiceValidationModal {...props} />);
  await record();
  await act(async () => { await vi.advanceTimersByTimeAsync(19000); });
  expect(mic.recorder().state).toBe("inactive");
  expect(api.submitOwnerValidation).toHaveBeenCalledOnce();
});
