import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
const { Blob: NodeBlob } = await import("node:" + "buffer") as { Blob: typeof Blob };
import { OwnerVoiceEnrollmentModal } from "../src/components/OwnerVoiceEnrollmentModal";

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); vi.useRealTimers(); });

const props = { isOpen: true, onClose: vi.fn(), enrollVoice: vi.fn(), busy: false, modelReady: true, identityVerified: true };

test.each([
  { modelReady: false, identityVerified: true },
  { modelReady: true, identityVerified: false },
])("capture requires pinned model and current Windows verification: %j", (readiness) => {
  const getUserMedia = vi.fn();
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  render(<OwnerVoiceEnrollmentModal {...props} {...readiness} />);
  expect(screen.getByRole("button", { name: "Record bn-1" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Record bn-1" }));
  expect(getUserMedia).not.toHaveBeenCalled();
});

function installCapture(decodedRate = 48000, decodedDuration = 2) {
  vi.stubGlobal("Blob", NodeBlob);
  const stop = vi.fn();
  const getUserMedia = vi.fn(async () => ({ getTracks: () => [{ stop }] }));
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  let recorder!: FakeRecorder;
  class FakeRecorder {
    state = "inactive";
    mimeType = "audio/webm";
    onstop: (() => void) | null = null;
    ondataavailable: ((event: { data: Blob }) => void) | null = null;
    constructor() { recorder = this; }
    start() { this.state = "recording"; }
    stop() {
      this.state = "inactive";
      this.ondataavailable?.({ data: new Blob(["recorded audio"]) });
      this.onstop?.();
    }
  }
  vi.stubGlobal("MediaRecorder", FakeRecorder);
  class FakeContext {
    close = vi.fn(async () => {});
    createMediaStreamSource() { throw new Error("No optional meter in fixture"); }
    async decodeAudioData() {
      return {
        sampleRate: decodedRate, duration: decodedDuration,
        getChannelData: () => new Float32Array(decodedRate * decodedDuration).fill(0.2),
      };
    }
  }
  vi.stubGlobal("AudioContext", FakeContext);
  const createObjectURL = vi.fn((_blob: Blob) => "blob:enrollment-fixture");
  vi.stubGlobal("URL", class extends URL { static createObjectURL = createObjectURL; static revokeObjectURL = vi.fn(); });
  return { stop, getUserMedia, createObjectURL, recorder: () => recorder };
}

test("recording stops automatically within the backend 20 second audio limit", async () => {
  vi.useFakeTimers();
  const capture = installCapture();
  render(<OwnerVoiceEnrollmentModal {...props} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Record bn-1" })); });
  expect(capture.recorder().state).toBe("recording");
  await act(async () => { await vi.advanceTimersByTimeAsync(20000); });
  expect(capture.recorder().state).toBe("inactive");
  expect(capture.stop).toHaveBeenCalledOnce();
});

test("WAV metadata preserves the actual decoded sample rate", async () => {
  const capture = installCapture(48000);
  render(<OwnerVoiceEnrollmentModal {...props} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Record bn-1" })); });
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Stop recording bn-1" })); });
  expect(capture.createObjectURL).toHaveBeenCalledOnce();
  const wav = capture.createObjectURL.mock.calls[0][0] as Blob;
  expect(new DataView(await wav.arrayBuffer()).getUint32(24, true)).toBe(48000);
});

test("oversized decoded audio is rejected without saving a sample", async () => {
  const capture = installCapture(48000, 21);
  render(<OwnerVoiceEnrollmentModal {...props} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Record bn-1" })); });
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Stop recording bn-1" })); });
  expect(screen.getByRole("alert")).toHaveTextContent(/1.*20 seconds/);
  expect(capture.createObjectURL).not.toHaveBeenCalled();
});

test("identity expiry stops active capture and prevents new recordings", async () => {
  const capture = installCapture();
  const view = render(<OwnerVoiceEnrollmentModal {...props} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Record bn-1" })); });
  view.rerender(<OwnerVoiceEnrollmentModal {...props} identityVerified={false} />);
  expect(capture.stop).toHaveBeenCalledOnce();
  expect(screen.getByRole("button", { name: "Record bn-1" })).toBeDisabled();
  expect(screen.queryByText(/Voice captured/)).not.toBeInTheDocument();
});

test("closing while enrollment is pending cancels it and ignores a late success", async () => {
  installCapture(16000);
  let finish!: (value: any) => void;
  const enrollVoice = vi.fn(() => new Promise<any>((resolve) => { finish = resolve; }));
  const cancelEnrollment = vi.fn(async () => {});
  const onClose = vi.fn();
  const onEnrolled = vi.fn();
  render(<OwnerVoiceEnrollmentModal {...props} {...{ enrollVoice, cancelEnrollment, onClose, onEnrolled }} />);
  for (const id of ["bn-1", "bn-2", "en-1"]) {
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: `Record ${id}` })); });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: `Stop recording ${id}` })); });
  }
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Complete Enrollment" })); });
  expect(enrollVoice).toHaveBeenCalledOnce();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Cancel" })); });
  expect(cancelEnrollment).toHaveBeenCalledOnce();
  expect(onClose).toHaveBeenCalledOnce();
  await act(async () => { finish({ enrolled: false, pinned_profile: { pinned_enrolled: true } }); });
  expect(onEnrolled).not.toHaveBeenCalled();
  expect(onClose).toHaveBeenCalledOnce();
});

test("missing microphone support reports an error without creating enrollment samples", async () => {
  vi.stubGlobal("navigator", {});
  render(<OwnerVoiceEnrollmentModal {...props} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Record bn-1" })); });
  expect(screen.getByRole("alert")).toHaveTextContent(/microphone.*unavailable/i);
  expect(screen.getByRole("button", { name: "Complete Enrollment" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "Use test sample" })).not.toBeInTheDocument();
});

test("closing enrollment while microphone permission is pending releases a late stream", async () => {
  let finish!: (stream: MediaStream) => void;
  const stop = vi.fn();
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: vi.fn(() => new Promise<MediaStream>((resolve) => { finish = resolve; })) } });
  const view = render(<OwnerVoiceEnrollmentModal {...props} />);
  fireEvent.click(screen.getByRole("button", { name: "Record bn-1" }));
  view.rerender(<OwnerVoiceEnrollmentModal {...props} isOpen={false} />);
  await act(async () => { finish({ getTracks: () => [{ stop }] } as unknown as MediaStream); });
  expect(stop).toHaveBeenCalledOnce();
});
