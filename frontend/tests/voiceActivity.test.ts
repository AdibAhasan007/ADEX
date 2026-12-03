import { describe, expect, test } from "vitest";
import {
  createSpeechGate,
  SPEECH_END_SILENCE_MS,
  updateSpeechGate,
} from "../src/audio/voiceActivity";

function feed(
  gate: ReturnType<typeof createSpeechGate>,
  values: number[],
  start = 0,
) {
  let now = start;
  for (const value of values) {
    now += 20;
    updateSpeechGate(gate, value, now);
  }
  return now;
}

describe("adaptive voice activity gate", () => {
  test("does not promote ambient noise to speech", () => {
    const gate = createSpeechGate(0);
    const now = feed(gate, Array(80).fill(0.018));

    expect(gate.hasSpeech).toBe(false);
    expect(updateSpeechGate(gate, 0.018, now + SPEECH_END_SILENCE_MS)).toEqual({
      speechStarted: false,
      shouldEnd: false,
    });
  });

  test("rejects a short noise burst", () => {
    const gate = createSpeechGate(0);
    feed(gate, Array(30).fill(0.012));
    feed(gate, Array(5).fill(0.08), 600);
    feed(gate, Array(20).fill(0.012), 700);

    expect(gate.hasSpeech).toBe(false);
  });

  test("accepts sustained speech and ends after hangover silence", () => {
    const gate = createSpeechGate(0);
    feed(gate, Array(30).fill(0.012));
    const result = updateSpeechGate(gate, 0.08, 620);
    feed(gate, Array(20).fill(0.08), 620);

    expect(result.speechStarted).toBe(false);
    expect(gate.hasSpeech).toBe(true);

    const end = updateSpeechGate(gate, 0.012, 620 + 20 * 20 + SPEECH_END_SILENCE_MS);
    expect(end.shouldEnd).toBe(true);
  });
});
