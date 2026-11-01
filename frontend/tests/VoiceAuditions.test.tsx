import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { VoiceAuditionPanel } from "../src/components/VoiceAuditionPanel";
import { api } from "../src/api";

vi.mock("../src/api", () => ({ api: {
  voiceAuditions: vi.fn(), startVoiceAuditions: vi.fn(), reviewVoiceAudition: vi.fn(), cancelVoiceAuditions: vi.fn(),
} }));

const runId = "0a4c9c49-df58-4d18-8888-0158917fb23c";
const definitions = [
  ["adex_en", "adex", "en", "Puck", "Public ADEX English phrase."],
  ["adex_bn", "adex", "bn", "Puck", "এটি অ্যাডেক্সের বাংলা বাক্য।"],
  ["mimi_en", "mimi", "en", "Aoede", "Public MIMI English phrase."],
  ["mimi_bn", "mimi", "bn", "Aoede", "এটি মিমির বাংলা বাক্য।"],
] as const;
function snapshot(state?: string) {
  const cases = definitions.map(([id, persona, language, voice_id, text]) => ({ id, persona, language, text,
    selection: { provider_id: "gemini", model_id: "configured-tts", voice_id, language,
      gender: persona === "adex" ? "male" : "female", policy_sha256: "public-policy" },
  }));
  return { plan: { digest: "a".repeat(64), ready: true, mode: "cloud_only", error_code: null, cases },
    run: state ? { run_id: runId, plan_digest: "a".repeat(64), state, started_at: "2026-10-29T00:00:00Z", error_code: null,
      cases: cases.map(item => ({ id: item.id, state: state === "completed" ? "generated" : "pending", selection: item.selection,
        ...(state === "completed" ? { audio_url: `/api/speech/auditions/audio/${runId}/${item.id}`, elapsed_ms: 1400 } : {}),
        review: { clarity: "not_reviewed", voice_match: "not_reviewed" },
      })),
    } : null,
  };
}
const statusApi = vi.mocked(api.voiceAuditions);
const startApi = vi.mocked(api.startVoiceAuditions);
const reviewApi = vi.mocked(api.reviewVoiceAudition);
const stopApi = vi.mocked(api.cancelVoiceAuditions);

beforeEach(() => {
  vi.clearAllMocks();
  statusApi.mockResolvedValue(snapshot() as never);
  stopApi.mockResolvedValue({ cancelled: true });
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => undefined);
});
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); });

describe("selected voice auditions", () => {
  it("previews all four exact phrases and selected engines without starting audio", async () => {
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText("Public ADEX English phrase.");
    for (const [, , , , text] of definitions) expect(screen.getByText(text)).toBeInTheDocument();
    expect(screen.getAllByText(/gemini.*configured-tts/)).toHaveLength(4);
    expect(screen.getByRole("button", { name: "Generate four public voice clips" })).toBeDisabled();
    expect(startApi).not.toHaveBeenCalled();
    expect(document.querySelector("audio")).toBeNull();
    expect(screen.getByText(/does not unlock microphone or commands/i)).toBeInTheDocument();
  });

  it("requires explicit consent before a bounded start", async () => {
    startApi.mockResolvedValue(snapshot("running") as never);
    render(<VoiceAuditionPanel identityVerified={false} connected />);
    await screen.findByText("Public ADEX English phrase.");
    expect(screen.getByLabelText(/I allow these four public phrases/)).toBeEnabled();
    expect(screen.queryByText(/Verify Windows identity/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText(/I allow these four public phrases/));
    fireEvent.click(screen.getByRole("button", { name: "Generate four public voice clips" }));
    await waitFor(() => expect(startApi).toHaveBeenCalledTimes(1));
    expect(startApi.mock.calls[0][0]).toMatch(/^[0-9a-f-]{36}$/);
    expect(startApi.mock.calls[0].slice(1, 3)).toEqual(["a".repeat(64), true]);
    expect(screen.getByRole("button", { name: "Generate four public voice clips" })).toBeDisabled();
  });

  it("shows route setup blockers without a working-looking start or playback", async () => {
    const unavailable = snapshot();
    unavailable.plan.ready = false;
    unavailable.plan.error_code = "speech_route_required" as never;
    statusApi.mockResolvedValue(unavailable as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText("speech_route_required");
    expect(screen.getByText(/Configure.*speech output/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate four public voice clips" })).toBeDisabled();
    expect(document.querySelector("audio")).toBeNull();
    expect(startApi).not.toHaveBeenCalled();
  });

  it("requires listening and an explicit manual review, separate from clip generation", async () => {
    const completed = snapshot("completed");
    statusApi.mockResolvedValue(completed as never);
    const reviewed = structuredClone(completed);
    reviewed.run!.cases[0].review = { clarity: "clear", voice_match: "matches" };
    reviewApi.mockResolvedValue(reviewed as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/Clips generated/);
    const audio = document.querySelectorAll("audio");
    expect(audio).toHaveLength(4);
    for (const player of audio) {
      expect(player).toHaveAttribute("controls");
      expect(player).toHaveAttribute("preload", "none");
      expect(player).not.toHaveAttribute("autoplay");
    }
    const casePanel = screen.getByRole("group", { name: "ADEX English voice check" });
    expect(within(casePanel).getByLabelText("Clarity")).toBeDisabled();
    expect(within(casePanel).getByRole("button", { name: "Save your review" })).toBeDisabled();
    expect(reviewApi).not.toHaveBeenCalled();
    fireEvent.play(audio[0]);
    fireEvent.ended(audio[0]);
    fireEvent.change(within(casePanel).getByLabelText("Clarity"), { target: { value: "clear" } });
    fireEvent.change(within(casePanel).getByLabelText("Voice match"), { target: { value: "matches" } });
    fireEvent.click(within(casePanel).getByRole("button", { name: "Save your review" }));
    await waitFor(() => expect(reviewApi).toHaveBeenCalledWith(runId, "adex_en", "clear", "matches"));
    expect(screen.getByText(/user opinions.*owner verification/i)).toBeInTheDocument();
  });

  it("hides stale or externally addressed audio and disables reviews", async () => {
    const stale = snapshot("completed");
    Object.assign(stale.run!, { stale: true });
    stale.run!.cases[0].audio_url = "https://outside.invalid/private.wav";
    statusApi.mockResolvedValue(stale as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/previous selection.*changed|selection.*changed.*previous/i);
    expect(document.querySelector("audio")).toBeNull();
    expect(screen.getAllByRole("button", { name: "Save your review" }).every(button => button.hasAttribute("disabled"))).toBe(true);
  });

  it("cancels its audition and refreshes the real stored outcome", async () => {
    statusApi.mockResolvedValueOnce(snapshot("running") as never).mockResolvedValue(snapshot("cancelled") as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    fireEvent.click(await screen.findByRole("button", { name: "Stop voice audition" }));
    await waitFor(() => expect(stopApi).toHaveBeenCalledTimes(1));
    await screen.findByText(/Audition cancelled/);
    expect(startApi).not.toHaveBeenCalled();
  });

  it("rejects stale refresh results after a newer action and aborts on unmount", async () => {
    let complete!: (value: unknown) => void;
    statusApi.mockReturnValueOnce(new Promise(resolve => { complete = resolve; }) as never)
      .mockResolvedValue(snapshot() as never);
    const view = render(<VoiceAuditionPanel identityVerified connected />);
    await waitFor(() => expect(statusApi).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByRole("button", { name: "Refresh voice audition status" }));
    await screen.findByText("Public ADEX English phrase.");
    await act(async () => { complete(snapshot("running")); });
    expect(screen.queryByRole("button", { name: "Stop voice audition" })).not.toBeInTheDocument();
    const signals = statusApi.mock.calls.map(call => call[0]);
    view.unmount();
    expect(signals.every(signal => signal?.aborted)).toBe(true);
  });

  it("polls only active runs and clears polling after unmount", async () => {
    vi.useFakeTimers();
    statusApi.mockResolvedValue(snapshot("running") as never);
    const view = render(<VoiceAuditionPanel identityVerified connected />);
    await act(async () => { await Promise.resolve(); });
    expect(statusApi).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1100); });
    expect(statusApi).toHaveBeenCalledTimes(2);
    view.unmount();
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(statusApi).toHaveBeenCalledTimes(2);
  });

  it("shows a safe request failure and never automatic success", async () => {
    statusApi.mockRejectedValue(new Error("PRIVATE provider body"));
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByRole("status");
    expect(screen.queryByText(/PRIVATE/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate four public voice clips" })).toBeDisabled();
    expect(startApi).not.toHaveBeenCalled();
  });

  it("fences a pending start on Stop and ignores its late running response", async () => {
    let finish!: (value: unknown) => void;
    startApi.mockReturnValue(new Promise(resolve => { finish = resolve; }) as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText("Public ADEX English phrase.");
    fireEvent.click(screen.getByLabelText(/I allow these four public phrases/));
    fireEvent.click(screen.getByRole("button", { name: "Generate four public voice clips" }));
    await waitFor(() => expect(startApi).toHaveBeenCalledTimes(1));
    const requestedId = startApi.mock.calls[0][0];
    fireEvent(window, new Event("adix-stop-speech-preview"));
    await waitFor(() => expect(stopApi).toHaveBeenCalledWith(requestedId));
    await act(async () => { finish(snapshot("running")); });
    expect(screen.queryByRole("button", { name: "Stop voice audition" })).not.toBeInTheDocument();
    expect(startApi.mock.calls[0][3]?.aborted).toBe(true);
  });

  it("physical Stop pauses owned previews, resets listening and cannot grant a late ended review", async () => {
    statusApi.mockResolvedValue(snapshot("completed") as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/Clips generated/);
    const audio = document.querySelectorAll("audio");
    fireEvent.play(audio[0]);
    fireEvent.ended(audio[0]);
    const group = screen.getByRole("group", { name: "ADEX English voice check" });
    expect(within(group).getByLabelText("Clarity")).toBeEnabled();
    vi.mocked(HTMLMediaElement.prototype.pause).mockClear();
    fireEvent(window, new Event("adix-stop-speech-preview"));
    expect(HTMLMediaElement.prototype.pause).toHaveBeenCalledTimes(4);
    fireEvent.ended(audio[0]);
    expect(within(group).getByLabelText("Clarity")).toBeDisabled();
    expect(stopApi).not.toHaveBeenCalled();
  });

  it("pauses preview playback when the document becomes hidden", async () => {
    statusApi.mockResolvedValue(snapshot("completed") as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/Clips generated/);
    vi.mocked(HTMLMediaElement.prototype.pause).mockClear();
    vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    fireEvent(document, new Event("visibilitychange"));
    expect(HTMLMediaElement.prototype.pause).toHaveBeenCalledTimes(4);
    expect(stopApi).not.toHaveBeenCalled();
  });

  it("keeps valid saved clips when only the consent nonce rotates", async () => {
    const saved = snapshot("completed");
    saved.plan.digest = "b".repeat(64);
    Object.assign(saved.run!, { stale: false });
    statusApi.mockResolvedValue(saved as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/Clips generated/);
    expect(document.querySelectorAll("audio")).toHaveLength(4);
    expect(screen.queryByText(/The voice selection changed/)).not.toBeInTheDocument();
  });

  it("resets consent and listening for a newly refreshed plan/run", async () => {
    const changed = snapshot("completed");
    changed.plan.digest = "b".repeat(64);
    changed.run!.plan_digest = "b".repeat(64);
    changed.run!.run_id = "f4df7fab-99da-443b-9e0c-41f443dfe156";
    changed.run!.cases.forEach(row => { row.audio_url = `/api/speech/auditions/audio/${changed.run!.run_id}/${row.id}`; });
    statusApi.mockResolvedValueOnce(snapshot("completed") as never).mockResolvedValue(changed as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/Clips generated/);
    const first = document.querySelector("audio")!;
    fireEvent.play(first); fireEvent.ended(first);
    fireEvent.click(screen.getByLabelText(/I allow these four public phrases/));
    expect(screen.getByLabelText(/I allow these four public phrases/)).toBeChecked();
    fireEvent.click(screen.getByRole("button", { name: "Refresh voice audition status" }));
    await waitFor(() => expect(document.querySelector("audio")?.src).toContain(changed.run!.run_id));
    expect(screen.getByLabelText(/I allow these four public phrases/)).not.toBeChecked();
    expect(within(screen.getByRole("group", { name: "ADEX English voice check" })).getByLabelText("Clarity")).toBeDisabled();
  });

  it("rejects an external audio URL even when the saved run is otherwise current", async () => {
    const saved = snapshot("completed");
    saved.run!.cases[0].audio_url = "https://outside.invalid/private.wav";
    statusApi.mockResolvedValue(saved as never);
    render(<VoiceAuditionPanel identityVerified connected />);
    await screen.findByText(/Clips generated/);
    expect(document.querySelectorAll("audio")).toHaveLength(3);
    const group = screen.getByRole("group", { name: "ADEX English voice check" });
    expect(within(group).queryByLabelText(/Listen to/)).not.toBeInTheDocument();
    expect(within(group).getByRole("button", { name: "Save your review" })).toBeDisabled();
  });
});
