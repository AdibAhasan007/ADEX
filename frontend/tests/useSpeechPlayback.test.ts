import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import {
  useSpeechPlayback,
  stopSpeechPreviews,
} from "../src/useSpeechPlayback";

afterEach(() => vi.unstubAllGlobals());

it("stops real playback handles on physical Stop and unmount", async () => {
  const audio: { paused: boolean; src: string }[] = [];
  class LocalAudio extends EventTarget {
    paused = true;
    src = "";
    onended = null;
    onerror = null;
    onpause = null;
    constructor(source: string) {
      super();
      this.src = source;
      audio.push(this);
    }
    async play() {
      this.paused = false;
    }
    pause() {
      this.paused = true;
    }
    removeAttribute() {
      this.src = "";
    }
    load() {}
  }
  vi.stubGlobal("Audio", LocalAudio);
  vi.stubGlobal("AudioContext", undefined);
  const { result, unmount } = renderHook(() => useSpeechPlayback(true, "run"));
  await act(async () => {
    await result.current.play("bn");
  });
  expect(audio[0].src).toBe("/api/speech/audio/run/bn");
  expect(result.current.playing).toBe("bn");
  act(() => stopSpeechPreviews());
  expect(audio[0].paused).toBe(true);
  expect(result.current.playing).toBe("");
  await act(async () => {
    await result.current.play("en");
  });
  unmount();
  expect(audio[1].paused).toBe(true);
  expect(audio[1].src).toBe("");
});

it("a late play promise cannot restart a stopped preview", async () => {
  let finish!: () => void;
  let paused = true;
  class LateAudio {
    src = "";
    play() {
      return new Promise<void>((resolve) => {
        finish = () => {
          paused = false;
          resolve();
        };
      });
    }
    pause() {
      paused = true;
    }
    removeAttribute() {}
    load() {}
  }
  vi.stubGlobal("Audio", LateAudio);
  vi.stubGlobal("AudioContext", undefined);
  const { result } = renderHook(() => useSpeechPlayback(true, "run"));
  let pending!: Promise<void>;
  act(() => {
    pending = result.current.play("en");
  });
  act(() => stopSpeechPreviews());
  await act(async () => {
    finish();
    await pending;
  });
  expect(paused).toBe(true);
  expect(result.current.playing).toBe("");
});

it("derives the meter from playback PCM and resets it on offline transition", async () => {
  let frame!: FrameRequestCallback;
  let closed = false;
  let paused = true;
  class LocalAudio {
    src = "";
    onended = null;
    onerror = null;
    async play() {
      paused = false;
    }
    pause() {
      paused = true;
    }
    removeAttribute() {}
    load() {}
  }
  class Context {
    destination = {};
    createMediaElementSource() {
      return { connect() {} };
    }
    createAnalyser() {
      return {
        fftSize: 256,
        connect() {},
        getByteTimeDomainData(data: Uint8Array) {
          for (let i = 0; i < data.length; i++)
            data[i] = i % 2 === 0 ? 160 : 96;
        },
      };
    }
    async resume() {}
    async close() {
      closed = true;
    }
  }
  vi.stubGlobal("Audio", LocalAudio);
  vi.stubGlobal("AudioContext", Context);
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
    frame = callback;
    return 1;
  });
  vi.stubGlobal("cancelAnimationFrame", () => {});
  const { result, rerender } = renderHook(
    ({ connected }) => useSpeechPlayback(connected, "run"),
    { initialProps: { connected: true } },
  );
  await act(async () => {
    await result.current.play("en");
  });
  act(() => frame(100));
  expect(result.current.level).toBe(1);
  expect(paused).toBe(false);
  rerender({ connected: false });
  expect(result.current.level).toBe(0);
  expect(paused).toBe(true);
  expect(closed).toBe(true);
});
