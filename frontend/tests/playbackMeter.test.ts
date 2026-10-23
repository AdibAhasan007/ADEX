import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  disposePlaybackMeter,
  startPlaybackMeter,
} from "../src/audio/playbackMeter";

class Playback extends EventTarget {
  paused = false;
  ended = false;
}

const contexts: TestContext[] = [];
const audioElements: HTMLMediaElement[] = [];
let frames: Map<number, FrameRequestCallback>;
let nextFrame: number;
let pcm: number[];

class TestNode {
  connections = new Set<unknown>();
  connect(target: unknown) {
    this.connections.add(target);
  }
  disconnect(target?: unknown) {
    if (target) this.connections.delete(target);
    else this.connections.clear();
  }
}

class TestContext {
  destination = {};
  state: AudioContextState = "running";
  source = new TestNode();
  analyser = Object.assign(new TestNode(), {
    fftSize: 0,
    getFloatTimeDomainData(data: Float32Array) {
      for (let i = 0; i < data.length; i++) data[i] = pcm[i % pcm.length];
    },
  });
  createMediaElementSource = vi.fn(() => this.source);
  createAnalyser = vi.fn(() => this.analyser);
  resume = vi.fn(async () => {
    this.state = "running";
  });
  suspend = vi.fn(async () => {
    this.state = "suspended";
  });
  close = vi.fn(async () => {
    this.state = "closed";
  });
  constructor() {
    contexts.push(this);
  }
}

function playback() {
  const audio = new Playback() as unknown as HTMLMediaElement;
  audioElements.push(audio);
  return audio;
}

function frame(time: number) {
  const pending = [...frames.values()];
  frames.clear();
  pending.forEach((callback) => callback(time));
}

beforeEach(() => {
  contexts.length = 0;
  frames = new Map();
  nextFrame = 0;
  pcm = [0, 0.25, 0, -0.25];
  vi.stubGlobal("AudioContext", TestContext);
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
    frames.set(++nextFrame, callback);
    return nextFrame;
  });
  vi.stubGlobal("cancelAnimationFrame", (id: number) => frames.delete(id));
});

afterEach(() => {
  audioElements.splice(0).forEach(disposePlaybackMeter);
  vi.unstubAllGlobals();
});

it("reports smoothed PCM RMS and keeps an audible direct output route", () => {
  const onLevel = vi.fn();
  startPlaybackMeter(playback(), onLevel);
  const { source, analyser, destination } = contexts[0];
  expect(source.connections.has(destination)).toBe(true);
  expect(source.connections.has(analyser)).toBe(true);
  expect(analyser.connections.has(destination)).toBe(false);

  for (let time = 0; time < 800; time += 40) frame(time);
  // RMS of [0, .25, 0, -.25] is .1768; speech normalization scales by 4.
  expect(onLevel.mock.lastCall?.[0]).toBeCloseTo(0.7071, 2);
  pcm = [0];
  for (let time = 800; time < 2000; time += 40) frame(time);
  expect(onLevel.mock.lastCall?.[0]).toBeLessThan(0.01);
});

it("caps measured updates at 30 Hz and clamps loud samples to the unit range", () => {
  pcm = [-1, 1];
  const onLevel = vi.fn();
  startPlaybackMeter(playback(), onLevel);
  onLevel.mockClear();
  for (let time = 0; time <= 1000; time += 5) frame(time);
  expect(onLevel.mock.calls.length).toBeLessThanOrEqual(31);
  expect(onLevel.mock.calls.length).toBeGreaterThan(20);
  expect(onLevel.mock.calls.every(([level]) => level >= 0 && level <= 1)).toBe(
    true,
  );
  expect(onLevel.mock.lastCall?.[0]).toBeGreaterThan(0.99);
});

it("stops measuring without silencing playback, and reuses the media source", () => {
  const audio = playback();
  const onLevel = vi.fn();
  const stop = startPlaybackMeter(audio, onLevel);
  const { source, analyser, destination, close } = contexts[0];
  frame(0);
  const staleFrame = [...frames.values()][0];
  stop();
  stop();
  expect(frames.size).toBe(0);
  expect(onLevel.mock.lastCall?.[0]).toBe(0);
  expect(source.connections.has(analyser)).toBe(false);
  expect(source.connections.has(destination)).toBe(true);
  expect(close).not.toHaveBeenCalled();
  const callsAfterStop = onLevel.mock.calls.length;
  staleFrame(1000);
  expect(onLevel).toHaveBeenCalledTimes(callsAfterStop);
  expect(frames.size).toBe(0);

  startPlaybackMeter(audio, onLevel);
  expect(contexts).toHaveLength(1);
  expect(contexts[0].createMediaElementSource).toHaveBeenCalledTimes(1);
  expect(source.connections.has(analyser)).toBe(true);
});

it("resets and cancels on pause, resumes on play, and stops on ended", () => {
  const audio = playback();
  const onLevel = vi.fn();
  startPlaybackMeter(audio, onLevel);
  frame(0);
  Object.assign(audio, { paused: true });
  audio.dispatchEvent(new Event("pause"));
  expect(frames.size).toBe(0);
  expect(onLevel.mock.lastCall?.[0]).toBe(0);
  expect(contexts[0].suspend).toHaveBeenCalled();
  Object.assign(audio, { paused: false });
  audio.dispatchEvent(new Event("play"));
  expect(frames.size).toBe(1);
  frame(100);
  expect(onLevel.mock.lastCall?.[0]).toBeGreaterThan(0);
  Object.assign(audio, { paused: true, ended: true });
  audio.dispatchEvent(new Event("ended"));
  expect(frames.size).toBe(0);
  expect(onLevel.mock.lastCall?.[0]).toBe(0);
  expect(contexts[0].close).not.toHaveBeenCalled();
});

it("permanently disposes only its owned context and removes playback listeners", () => {
  const audio = playback();
  const onLevel = vi.fn();
  startPlaybackMeter(audio, onLevel);
  const context = contexts[0];
  disposePlaybackMeter(audio);
  disposePlaybackMeter(audio);
  expect(frames.size).toBe(0);
  expect(onLevel.mock.lastCall?.[0]).toBe(0);
  expect(context.source.connections.size).toBe(0);
  expect(context.analyser.connections.size).toBe(0);
  expect(context.close).toHaveBeenCalledTimes(1);
  const resumes = context.resume.mock.calls.length;
  audio.dispatchEvent(new Event("play"));
  expect(context.resume).toHaveBeenCalledTimes(resumes);
  startPlaybackMeter(audio, vi.fn());
  expect(contexts).toHaveLength(1);
});

it("emits zero without touching audio when Web Audio is unavailable", () => {
  vi.stubGlobal("AudioContext", undefined);
  const audio = playback();
  const onLevel = vi.fn();
  const stop = startPlaybackMeter(audio, onLevel);
  expect(onLevel).toHaveBeenCalledWith(0);
  expect(audio.paused).toBe(false);
  expect(contexts).toHaveLength(0);
  expect(frames.size).toBe(0);
  stop();
});

it("handles unavailable analysis while preserving the audible output route", () => {
  class UnsupportedAnalysis extends TestContext {
    createAnalyser = vi.fn((): never => {
      throw new Error("Analysis unavailable");
    });
  }
  vi.stubGlobal("AudioContext", UnsupportedAnalysis);
  const onLevel = vi.fn();
  const audio = playback();
  expect(() => startPlaybackMeter(audio, onLevel)).not.toThrow();
  expect(onLevel.mock.lastCall?.[0]).toBe(0);
  expect(contexts[0].source.connections.has(contexts[0].destination)).toBe(
    true,
  );
  expect(contexts[0].close).not.toHaveBeenCalled();
  expect(frames.size).toBe(0);
});

it("stops and resets analysis when the element is emptied", () => {
  const audio = playback();
  const onLevel = vi.fn();
  startPlaybackMeter(audio, onLevel);
  frame(0);
  audio.dispatchEvent(new Event("emptied"));
  expect(frames.size).toBe(0);
  expect(onLevel.mock.lastCall?.[0]).toBe(0);
  expect(contexts[0].source.connections.has(contexts[0].analyser)).toBe(false);
});

it("cannot queue another frame when a level callback disposes playback", () => {
  const audio = playback();
  startPlaybackMeter(audio, (level) => {
    if (level > 0) disposePlaybackMeter(audio);
  });
  frame(0);
  expect(frames.size).toBe(0);
});
