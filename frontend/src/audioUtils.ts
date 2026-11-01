/**
 * Utility functions for recording, encoding, and synthesizing PCM16 WAV audio
 * for owner voice enrollment and utterance submission.
 */

export function encodeWav(samples: Float32Array, sampleRate: number = 16000): ArrayBuffer {
  // Ensure at least 1.0 second of audio frames (padded with trailing silence)
  // so short phrases like "Hey Wassup?" or quick utterances pass all downstream PCM validators.
  const targetLen = Math.max(samples.length, sampleRate);
  const buffer = new ArrayBuffer(44 + targetLen * 2);
  const view = new DataView(buffer);

  function writeString(offset: number, str: string) {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  }

  writeString(0, "RIFF");
  view.setUint32(4, 36 + targetLen * 2, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true); // PCM format chunk size
  view.setUint16(20, 1, true); // Linear PCM
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, sampleRate, true); // Sample rate
  view.setUint32(28, sampleRate * 2, true); // Byte rate (16000 * 2)
  view.setUint16(32, 2, true); // Block align
  view.setUint16(34, 16, true); // 16 bits per sample
  writeString(36, "data");
  view.setUint32(40, targetLen * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  for (let i = samples.length; i < targetLen; i++, offset += 2) {
    view.setInt16(offset, 0, true);
  }
  return buffer;
}


export function arrayBufferToBase64(buffer: ArrayBuffer): string {
  let binary = "";
  const bytes = new Uint8Array(buffer);
  const len = bytes.byteLength;
  for (let i = 0; i < len; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export function generateSyntheticWavB64(
  f0: number = 130,
  durationS: number = 1.5,
  sampleRate: number = 16000,
): string {
  const numSamples = Math.floor(sampleRate * durationS);
  const samples = new Float32Array(numSamples);
  for (let i = 0; i < numSamples; i++) {
    const t = i / sampleRate;
    // Harmonic voice model with syllabic envelope
    const harmonic1 = Math.sin(2 * Math.PI * f0 * t) * 0.4;
    const harmonic2 = Math.sin(2 * Math.PI * f0 * 2 * t) * 0.2;
    const harmonic3 = Math.sin(2 * Math.PI * f0 * 3 * t) * 0.1;
    const envelope = Math.pow(0.5 + 0.5 * Math.sin(2 * Math.PI * 3.0 * t), 2);
    samples[i] = (harmonic1 + harmonic2 + harmonic3) * envelope;
  }
  const wavBuffer = encodeWav(samples, sampleRate);
  return arrayBufferToBase64(wavBuffer);
}

export const createSampleWavBase64 = generateSyntheticWavB64;
