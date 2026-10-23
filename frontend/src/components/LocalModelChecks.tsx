import { FlaskConical, LockKeyhole } from "lucide-react";
import type { AIState } from "../types";

export function LocalModelChecks({
  ai,
  connected,
  busy,
  run,
}: {
  ai?: AIState;
  connected: boolean;
  busy: boolean;
  run: () => Promise<unknown>;
}) {
  const check = ai?.check;
  const availability = ai?.availability;
  const running = check?.state === "running";
  return (
    <section className="local-ai-checks" aria-label="Local model checks">
      <div className="local-ai-heading">
        <div>
          <h3>Local AI brain</h3>
          <p>
            {availability?.model ?? "qwen3.5:4b"} ·{" "}
            {availability?.context_tokens ?? 4096} context tokens · one
            generation at a time
          </p>
        </div>
        <span
          className={
            availability?.state === "ready" ? "ready-text" : "attention-text"
          }
        >
          {availability?.state === "ready"
            ? "Local weights ready"
            : (availability?.state?.replaceAll("_", " ") ?? "Unchecked")}
        </span>
      </div>
      <p className="muted small">
        {availability?.message ?? "Refresh to check the local model."}
      </p>
      <button
        className="button quiet"
        disabled={
          !connected || busy || availability?.state !== "ready" || running
        }
        onClick={() => void run()}
      >
        <FlaskConical size={16} />
        {running ? "Checks running" : "Run fixed language checks"}
      </button>
      <p className="small muted check-boundary">
        Fixed বাংলা / English / Python samples only. This does not accept a
        command, record your voice or run generated code. Use Stop to cancel.
      </p>
      <div className="check-stage" role="status">
        <span className="status-label">
          {check?.state?.replaceAll("_", " ") ?? "Not run"}
        </span>
        <span>{check?.stage ?? "No local model evaluation has run."}</span>
      </div>
      {check?.completed_at && (
        <p className="small muted">
          Last run: {new Date(check.completed_at).toLocaleString()}
        </p>
      )}
      {check?.results?.map((result) => (
        <details className="model-check-result" key={result.id} open>
          <summary>
            <strong>{result.language}</strong>
            <span>
              {result.elapsed_seconds}s · {result.tokens_per_second ?? "—"}{" "}
              tokens/s
            </span>
          </summary>
          <pre>{result.text}</pre>
          {result.truncated && (
            <p className="attention-text small">
              Output limit reached · sample truncated
            </p>
          )}
          <div className="check-review">
            <LockKeyhole size={12} />
            {result.review}
          </div>
          {Object.entries(result.signals).map(([key, value]) => (
            <span className="check-signal" key={key}>
              {key.replaceAll("_", " ")}: {value ? "yes" : "no"}
            </span>
          ))}
        </details>
      ))}
      {check?.storage_error && (
        <p className="inline-error" role="alert">
          {check.storage_error}
        </p>
      )}
      <p className="small muted">
        Model readiness is separate from owner verification, speech recognition
        and tool execution.
      </p>
    </section>
  );
}
