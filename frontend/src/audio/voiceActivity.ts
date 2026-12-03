export const SPEECH_MIN_VOICED_MS = 220;
export const SPEECH_CALIBRATION_MS = 450;
export const SPEECH_END_SILENCE_MS = 1300;

export type SpeechGate = {
  startedAt: number;
  lastFrameAt: number;
  calibrationSamples: number[];
  calibrationDone: boolean;
  noiseFloor: number;
  threshold: number;
  onsetFrames: number;
  voicedMs: number;
  hasSpeech: boolean;
  lastSpeechAt: number;
};

export function createSpeechGate(startedAt: number): SpeechGate {
  return {
    startedAt,
    lastFrameAt: startedAt,
    calibrationSamples: [],
    calibrationDone: false,
    noiseFloor: 0.012,
    threshold: 0.03,
    onsetFrames: 0,
    voicedMs: 0,
    hasSpeech: false,
    lastSpeechAt: startedAt,
  };
}

function calibrate(gate: SpeechGate) {
  const samples = [...gate.calibrationSamples].sort((a, b) => a - b);
  const middle = samples.slice(0, Math.max(1, Math.ceil(samples.length * 0.7)));
  gate.noiseFloor = middle.reduce((sum, value) => sum + value, 0) / middle.length;
  gate.threshold = Math.max(0.028, gate.noiseFloor * 2, gate.noiseFloor + 0.014);
  gate.calibrationDone = true;
}

export function updateSpeechGate(
  gate: SpeechGate,
  rms: number,
  now: number,
): { speechStarted: boolean; shouldEnd: boolean } {
  const deltaMs = Math.max(0, Math.min(100, now - gate.lastFrameAt));
  gate.lastFrameAt = now;

  if (!gate.calibrationDone) {
    gate.calibrationSamples.push(rms);
    if (now - gate.startedAt < SPEECH_CALIBRATION_MS) {
      return { speechStarted: false, shouldEnd: false };
    }
    calibrate(gate);
  }

  const aboveThreshold = rms >= gate.threshold;
  if (aboveThreshold) {
    gate.onsetFrames += 1;
    if (gate.onsetFrames >= 4) {
      gate.voicedMs += deltaMs;
    }
    gate.lastSpeechAt = now;
  } else if (!gate.hasSpeech) {
    gate.onsetFrames = 0;
  }

  const speechStarted = !gate.hasSpeech && gate.voicedMs >= SPEECH_MIN_VOICED_MS;
  if (speechStarted) {
    gate.hasSpeech = true;
  }

  const shouldEnd =
    gate.hasSpeech &&
    now - gate.lastSpeechAt >= SPEECH_END_SILENCE_MS &&
    now - gate.startedAt >= SPEECH_CALIBRATION_MS + SPEECH_MIN_VOICED_MS;

  return { speechStarted, shouldEnd };
}
