import { useCallback, useEffect, useRef, useState } from "react";

const STOP_EVENT = "adix-stop-speech-preview";
export function stopSpeechPreviews() {
  window.dispatchEvent(new Event(STOP_EVENT));
}

export function useSpeechPlayback(connected: boolean, runId?: string) {
  const [playing, setPlaying] = useState("");
  const [level, setLevel] = useState(0);
  const [error, setError] = useState("");
  const current = useRef<{
    audio: HTMLAudioElement;
    context?: AudioContext;
    frame: number;
    cancelled: boolean;
  } | null>(null);
  const stop = useCallback(() => {
    const active = current.current;
    current.current = null;
    if (active) {
      active.cancelled = true;
      cancelAnimationFrame(active.frame);
      active.audio.onended = active.audio.onerror = null;
      active.audio.pause();
      active.audio.removeAttribute("src");
      active.audio.load();
      void active.context?.close().catch(() => {});
    }
    setPlaying("");
    setLevel(0);
  }, []);

  useEffect(() => {
    if (!connected) stop();
    const hide = () => {
      if (document.hidden) stop();
    };
    window.addEventListener(STOP_EVENT, stop);
    document.addEventListener("visibilitychange", hide);
    return () => {
      window.removeEventListener(STOP_EVENT, stop);
      document.removeEventListener("visibilitychange", hide);
      stop();
    };
  }, [connected, runId, stop]);

  async function play(language: "bn" | "en") {
    stop();
    setError("");
    if (!connected || !runId) return;
    const audio = new Audio(
      `/api/speech/audio/${encodeURIComponent(runId)}/${language}`,
    );
    const active: NonNullable<typeof current.current> = {
      audio,
      frame: 0,
      cancelled: false,
    };
    current.current = active;
    audio.onended = stop;
    audio.onerror = () => {
      stop();
      setError(
        "Voice preview could not be loaded. Run the speech check again.",
      );
    };
    try {
      // Web Audio measures the actual playback; it never opens a microphone.
      if (typeof AudioContext !== "undefined") {
        const context = (active.context = new AudioContext());
        const source = context.createMediaElementSource(audio);
        const analyser = context.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        analyser.connect(context.destination);
        await context.resume();
        if (active.cancelled) return;
        const data = new Uint8Array(analyser.fftSize);
        let previous = 0;
        const measure = (time: number) => {
          if (active.cancelled) return;
          if (time - previous > 50) {
            analyser.getByteTimeDomainData(data);
            const rms = Math.sqrt(
              data.reduce((sum, v) => sum + ((v - 128) / 128) ** 2, 0) /
                data.length,
            );
            setLevel(Math.min(1, rms * 5));
            previous = time;
          }
          active.frame = requestAnimationFrame(measure);
        };
        active.frame = requestAnimationFrame(measure);
      }
      if (active.cancelled) return;
      await audio.play();
      if (active.cancelled) {
        audio.pause();
        return;
      }
      setPlaying(language);
    } catch {
      if (!active.cancelled) {
        stop();
        setError(
          "Playback could not start. Check the output device and try Play again.",
        );
      }
    }
  }
  return { play, stop, playing, level, error };
}
