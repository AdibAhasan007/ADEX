type PlaybackRoute = {
  context: AudioContext;
  source: MediaElementAudioSourceNode;
  analyser?: AnalyserNode;
  stopMeter?: () => void;
  removeListeners: () => void;
};

const routes = new WeakMap<HTMLMediaElement, PlaybackRoute>();
const disposed = new WeakSet<HTMLMediaElement>();
const sampleInterval = 1000 / 30;

function routePlayback(audio: HTMLMediaElement): PlaybackRoute | undefined {
  const existing = routes.get(audio);
  if (existing) return existing;
  const Context = globalThis.AudioContext;
  if (!Context || disposed.has(audio)) return;
  let context: AudioContext | undefined;
  let source: MediaElementAudioSourceNode;
  try {
    context = new Context();
    source = context.createMediaElementSource(audio);
  } catch {
    // A context with no media source owns no playback route and can be closed.
    void context?.close().catch(() => {});
    return;
  }

  // Keep the audible path independent of the detachable analysis sidebranch.
  source.connect(context.destination);
  const resume = () => {
    if (context.state !== "closed") void context.resume().catch(() => {});
  };
  const suspend = () => {
    if (context.state === "running") void context.suspend().catch(() => {});
  };
  const stopEvents = ["pause", "ended", "emptied", "error"];
  audio.addEventListener("play", resume);
  stopEvents.forEach((event) => audio.addEventListener(event, suspend));
  const route: PlaybackRoute = {
    context,
    source,
    removeListeners() {
      audio.removeEventListener("play", resume);
      stopEvents.forEach((event) => audio.removeEventListener(event, suspend));
    },
  };
  routes.set(audio, route);
  if (!audio.paused && !audio.ended) resume();
  return route;
}

/**
 * Meter actual playback PCM at at most 30 Hz. No microphone is requested.
 * The returned cleanup stops analysis and emits zero, preserving audible playback
 * and allowing this element to be metered again. End/error/empty also stop analysis.
 * Call disposePlaybackMeter when the element is permanently retired to release its
 * retained output route and owned AudioContext.
 */
export function startPlaybackMeter(
  audio: HTMLMediaElement,
  onLevel: (level: number) => void,
): () => void {
  const route = routePlayback(audio);
  route?.stopMeter?.();
  onLevel(0);
  if (
    !route ||
    typeof requestAnimationFrame !== "function" ||
    typeof cancelAnimationFrame !== "function"
  )
    return () => {};

  let analyser: AnalyserNode;
  try {
    analyser = route.analyser ??= route.context.createAnalyser();
    analyser.fftSize = 256;
    route.source.connect(analyser);
  } catch {
    // Failure to meter must leave the source-to-destination output intact.
    return () => {};
  }
  const samples = new Float32Array(analyser.fftSize);
  let active = true;
  let frame = 0;
  let previous = -Infinity;
  let smoothed = 0;

  const reset = () => {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    previous = -Infinity;
    smoothed = 0;
    onLevel(0);
  };
  const measure = (time: number) => {
    frame = 0;
    if (!active) return;
    if (audio.paused || audio.ended) {
      reset();
      return;
    }
    if (time - previous >= sampleInterval) {
      try {
        analyser.getFloatTimeDomainData(samples);
      } catch {
        stop();
        return;
      }
      let squares = 0;
      for (const sample of samples) squares += sample * sample;
      const rms = Math.sqrt(squares / samples.length);
      const target = Number.isFinite(rms) ? Math.min(1, rms * 4) : 0;
      smoothed += (target - smoothed) * (target > smoothed ? 0.55 : 0.2);
      onLevel(smoothed);
      previous = time;
    }
    if (active) frame = requestAnimationFrame(measure);
  };
  const play = () => {
    if (active && !frame) frame = requestAnimationFrame(measure);
  };
  const stop = () => {
    if (!active) return;
    active = false;
    reset();
    audio.removeEventListener("play", play);
    audio.removeEventListener("pause", reset);
    ["ended", "emptied", "error"].forEach((event) =>
      audio.removeEventListener(event, stop),
    );
    route.source.disconnect(analyser);
    analyser.disconnect();
    if (route.stopMeter === stop) route.stopMeter = undefined;
  };
  route.stopMeter = stop;
  audio.addEventListener("play", play);
  audio.addEventListener("pause", reset);
  ["ended", "emptied", "error"].forEach((event) =>
    audio.addEventListener(event, stop),
  );
  if (!audio.paused && !audio.ended) play();
  return stop;
}

/**
 * Permanently release an element's owned graph after pausing/discarding it.
 * A media source remains associated with its element after context.close(), so
 * this retired element must never be played or attached to a meter again.
 */
export function disposePlaybackMeter(audio: HTMLMediaElement): void {
  const route = routes.get(audio);
  if (!route) return;
  disposed.add(audio);
  route.stopMeter?.();
  route.removeListeners();
  route.source.disconnect();
  route.analyser?.disconnect();
  routes.delete(audio);
  void route.context.close().catch(() => {});
}
