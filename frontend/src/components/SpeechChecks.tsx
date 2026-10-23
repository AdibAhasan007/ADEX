import { AudioLines, FlaskConical, Play, Square } from "lucide-react";
import type { CSSProperties } from "react";
import type { SpeechState } from "../types";
import { useSpeechPlayback } from "../useSpeechPlayback";

export function SpeechChecks({
  speech,
  connected,
  busy,
  run,
}: {
  speech?: SpeechState;
  connected: boolean;
  busy: boolean;
  run: () => void;
}) {
  const playback = useSpeechPlayback(connected, speech?.check?.id);
  const running = speech?.check?.state === "running";
  return (
    <section className="speech-checks" aria-label="Offline speech diagnostics">
      <div className="speech-heading">
        <div>
          <h3>Offline voice lab</h3>
          <p>বাংলা · English</p>
        </div>
        <span
          className={
            speech?.availability?.state === "ready"
              ? "ready-text"
              : "attention-text"
          }
        >
          {speech?.availability?.state === "ready"
            ? "Speech assets ready"
            : "Setup needed"}
        </span>
      </div>
      <p className="small muted">
        {speech?.availability?.message ??
          "Refresh to check local speech assets."}
      </p>
      <p className="small muted">
        Available recognizer:{" "}
        {speech?.availability?.model ?? "Recognizer not checked"} · Bengali
        neural synthesis on GPU
      </p>
      <p className="small muted">
        English: Puck / Heart · বাংলা: Tapan / Rashmi.
      </p>
      {speech?.check?.id && (
        <p className="small muted">
          Check recognizer:{" "}
          {speech.check?.recognition_model ??
            "Previous recognizer revision · run checks to update"}
        </p>
      )}
      {speech?.check?.voice_gender && (
        <p className="small muted">
          {speech.check?.state === "completed"
            ? "Completed check"
            : "Check profile"}
          : {speech.check.voice_gender === "female" ? "Female" : "Male"}
          {speech.check.state === "completed" ? " profile" : ""} · saved results
          keep their original voice labels.
        </p>
      )}
      <button
        className="button quiet"
        disabled={
          !connected ||
          busy ||
          running ||
          speech?.availability?.state !== "ready"
        }
        onClick={() => {
          playback.stop();
          run();
        }}
      >
        <FlaskConical size={15} />
        {running ? "Speech checks running" : "Run speech checks"}
      </button>
      <p className="speech-boundary small muted">
        Generates and transcribes two fixed public phrases. No microphone
        recording or voice enrollment. Synthetic audio only; real microphone
        quality is untested.
      </p>
      <div
        className="speech-playback"
        style={{ "--speech-level": playback.level } as CSSProperties}
      >
        <div className="speech-orb" aria-hidden="true">
          <AudioLines size={22} />
        </div>
        <div>
          <span className="mono">
            {playback.playing ? "PLAYBACK AUDIO" : "PREVIEW IDLE"}
          </span>
          <p>
            {playback.playing
              ? "Meter follows this sample’s actual audio."
              : "Press Play on a completed sample to listen."}
          </p>
        </div>
        {playback.playing && (
          <button className="button quiet" onClick={playback.stop}>
            <Square size={14} />
            Stop preview
          </button>
        )}
      </div>
      {playback.error && (
        <p role="alert" className="attention-text">
          {playback.error}
        </p>
      )}
      {speech?.check?.storage_error && (
        <p role="alert" className="attention-text">
          {speech.check.storage_error}
        </p>
      )}
      {speech?.check?.stage && (
        <p className="small muted" role="status">
          {speech.check.stage}
        </p>
      )}
      <div className="speech-results">
        {speech?.check?.results?.map((result) => (
          <article className="speech-result" key={result.id}>
            <div className="speech-heading">
              <h4>{result.language}</h4>
              <button
                className="button quiet"
                aria-label={`Play ${result.language} sample`}
                disabled={
                  !connected ||
                  busy ||
                  running ||
                  speech?.check?.state !== "completed"
                }
                onClick={() => void playback.play(result.id)}
              >
                <Play size={14} />
                Play
              </button>
            </div>
            <span className="mono">FIXED SOURCE</span>
            <p className="small muted">
              {result.voice_profile ??
                "Previous voice revision · run checks to update"}
            </p>
            <p lang={result.id}>{result.source_text}</p>
            <span className="mono">RECOGNIZED TEXT</span>
            {result.quality && (
              <p
                className={
                  result.quality.state === "source_matched"
                    ? "ready-text small"
                    : "attention-text small"
                }
              >
                {result.quality.state === "source_matched"
                  ? "Fixed source matched · broader accuracy untested"
                  : "Recognition needs review · fixed source did not match"}
              </p>
            )}
            <p lang={result.id}>
              {result.recognized_text || result.error || "No speech recognized"}
            </p>
            <small className="muted">
              Audio {result.duration_seconds}s · synthesis {result.tts_seconds}s
              · transcription {result.stt_seconds ?? "—"}s
            </small>
            <p className="small attention-text">{result.review}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
