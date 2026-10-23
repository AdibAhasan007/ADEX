import { fireEvent, render, screen, cleanup } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SpeechChecks } from "../src/components/SpeechChecks";
import type { SpeechState } from "../src/types";

afterEach(cleanup);
const speech: SpeechState = {
  availability: { state: "ready", message: "Offline assets verified." },
  check: {
    state: "completed",
    stage: "Review samples",
    id: "sample-run",
    results: [
      {
        id: "bn",
        language: "বাংলা",
        source_text: "আমি আপনার সহকারী।",
        recognized_text: "আমি আপনার সহকারী",
        duration_seconds: 3,
        tts_seconds: 0.02,
        stt_seconds: 2,
        recognition_state: "completed",
        review: "Synthetic audio only.",
      },
    ],
  },
};

it("shows actual transcript and playback controls without a command or microphone input", () => {
  render(<SpeechChecks speech={speech} connected busy={false} run={vi.fn()} />);
  expect(screen.getByText("আমি আপনার সহকারী")).toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: "Play বাংলা sample" }),
  ).toBeEnabled();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(
    screen.getByText(/real microphone quality is untested/i),
  ).toBeInTheDocument();
});

it("locks starting and playing while unavailable or offline", () => {
  const { rerender } = render(
    <SpeechChecks speech={undefined} connected busy={false} run={vi.fn()} />,
  );
  expect(
    screen.getByRole("button", { name: "Run speech checks" }),
  ).toBeDisabled();
  rerender(
    <SpeechChecks
      speech={speech}
      connected={false}
      busy={false}
      run={vi.fn()}
    />,
  );
  expect(
    screen.getByRole("button", { name: "Play বাংলা sample" }),
  ).toBeDisabled();
});

it("starts the fixed diagnostic through the visible action", () => {
  const run = vi.fn();
  render(<SpeechChecks speech={speech} connected busy={false} run={run} />);
  fireEvent.click(screen.getByRole("button", { name: "Run speech checks" }));
  expect(run).toHaveBeenCalledOnce();
});

it("does not imply successful recognition when a fixed source mismatches", () => {
  const mismatch: SpeechState = {
    ...speech,
    check: {
      ...speech.check,
      results: [
        {
          ...speech.check.results[0],
          quality: {
            state: "needs_review",
            expected_script_present: false,
            repetitive: true,
            normalized_source_match: false,
          },
        },
      ],
    },
  };
  render(
    <SpeechChecks speech={mismatch} connected busy={false} run={vi.fn()} />,
  );
  expect(
    screen.getByText("Recognition needs review · fixed source did not match"),
  ).toBeInTheDocument();
});

it("identifies the profile used by the completed run", () => {
  render(
    <SpeechChecks
      speech={{ ...speech, check: { ...speech.check, voice_gender: "female" } }}
      connected
      busy={false}
      run={vi.fn()}
    />,
  );
  expect(
    screen.getByText(/Completed check: Female profile/),
  ).toBeInTheDocument();
});

it("does not label a failed run as completed", () => {
  render(
    <SpeechChecks
      speech={{
        ...speech,
        check: { ...speech.check, state: "failed", voice_gender: "female" },
      }}
      connected
      busy={false}
      run={vi.fn()}
    />,
  );
  expect(screen.queryByText(/Completed check:/)).not.toBeInTheDocument();
  expect(screen.getByText(/Check profile: Female/)).toBeInTheDocument();
});

it("updates the available recognizer without relabeling a completed check", () => {
  const recordedCheck = {
    ...speech.check,
    recognition_model: "Whisper small · CPU int8",
    recognition_revision: "saved-small-revision",
  };
  const { rerender } = render(
    <SpeechChecks
      speech={{
        ...speech,
        availability: {
          ...speech.availability,
          model: "Whisper small · CPU int8",
        },
        check: recordedCheck,
      }}
      connected
      busy={false}
      run={vi.fn()}
    />,
  );
  expect(
    screen.getByText(
      "Available recognizer: Whisper small · CPU int8 · Bengali neural synthesis on GPU",
    ),
  ).toBeInTheDocument();
  expect(
    screen.getByText("Check recognizer: Whisper small · CPU int8"),
  ).toBeInTheDocument();

  rerender(
    <SpeechChecks
      speech={{
        ...speech,
        availability: {
          ...speech.availability,
          model: "Whisper large-v3 turbo · CPU int8",
        },
        check: recordedCheck,
      }}
      connected
      busy={false}
      run={vi.fn()}
    />,
  );
  expect(
    screen.getByText(
      "Available recognizer: Whisper large-v3 turbo · CPU int8 · Bengali neural synthesis on GPU",
    ),
  ).toBeInTheDocument();
  expect(
    screen.getByText("Check recognizer: Whisper small · CPU int8"),
  ).toBeInTheDocument();
  expect(
    screen.queryByText("Check recognizer: Whisper large-v3 turbo · CPU int8"),
  ).not.toBeInTheDocument();
});

it("marks a legacy report as unknown instead of borrowing the available recognizer", () => {
  render(
    <SpeechChecks
      speech={{
        ...speech,
        availability: {
          ...speech.availability,
          model: "Whisper large-v3 turbo · CPU int8",
        },
      }}
      connected
      busy={false}
      run={vi.fn()}
    />,
  );
  expect(
    screen.getByText(
      "Check recognizer: Previous recognizer revision · run checks to update",
    ),
  ).toBeInTheDocument();
  expect(
    screen.queryByText("Check recognizer: Whisper large-v3 turbo · CPU int8"),
  ).not.toBeInTheDocument();
});

it("keeps recognizer availability unknown before it has been checked", () => {
  render(<SpeechChecks connected={false} busy={false} run={vi.fn()} />);
  expect(
    screen.getByText(
      "Available recognizer: Recognizer not checked · Bengali neural synthesis on GPU",
    ),
  ).toBeInTheDocument();
  expect(screen.queryByText(/Check recognizer:/)).not.toBeInTheDocument();
});
