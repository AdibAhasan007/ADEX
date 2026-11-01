import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { BuildWorkerState, BuildWorkerStatus } from "../types";

const checks = ["filesystem", "host_secrets", "network", "resources", "timeout", "cleanup"] as const;
const checkNames: Record<typeof checks[number], string> = {
  filesystem: "Filesystem isolation", host_secrets: "Host secret isolation", network: "Network restrictions",
  resources: "Resource enforcement", timeout: "Timeout enforcement", cleanup: "Disposable cleanup",
};
const messages: Record<BuildWorkerState, string> = {
  runtime_missing: "Docker Desktop is not detected at the supported Windows location.",
  inspection_required: "Local runtime detected. An explicit metadata inspection is required.",
  runtime_unavailable: "The local Docker Linux engine could not be reached. Review its setup before checking again.",
  runtime_invalid: "The detected runtime does not match the required local Docker Desktop Linux engine.",
  image_not_configured: "No exact worker image is configured. A reviewed image pin is required.",
  image_missing: "The configured worker image is unavailable locally. No image was pulled.",
  image_invalid: "The configured worker image metadata did not satisfy the pinned contract.",
  isolation_unaccepted: "Metadata inspection passed. Live isolation acceptance has not been performed.",
  check_failed: "Worker prerequisite inspection did not complete. Review local setup and try again.",
};
const fields = ["schema_version", "backend", "state", "runtime_detected", "image_pinned", "inspection",
  "execution_allowed", "acceptance", "checked_at", "reason_code", "required_checks"].sort().join();
const record = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
function checkedStatus(value: unknown): BuildWorkerStatus {
  if (!record(value) || Object.keys(value).sort().join() !== fields || value.schema_version !== 1
      || value.backend !== "docker_desktop_linux" || typeof value.state !== "string" || !Object.hasOwn(messages, value.state)
      || value.reason_code !== value.state || typeof value.runtime_detected !== "boolean" || typeof value.image_pinned !== "boolean"
      || typeof value.inspection !== "string" || !["not_run", "passed", "failed"].includes(value.inspection) || value.execution_allowed !== false || value.acceptance !== "not_run"
      || !(value.checked_at === null || typeof value.checked_at === "string" && value.checked_at.length <= 40
        && /T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value.checked_at) && Number.isFinite(Date.parse(value.checked_at)))
      || !Array.isArray(value.required_checks) || value.required_checks.length !== checks.length
      || !value.required_checks.every((check, index) => check === checks[index])) throw new Error("Invalid worker readiness response");
  return value as BuildWorkerStatus;
}

export function BuildWorkerReadinessPanel({ connected, identityVerified }: { connected: boolean; identityVerified: boolean }) {
  const [status, setStatus] = useState<BuildWorkerStatus | null>(null);
  const [busy, setBusy] = useState<"status" | "check" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const available = connected && identityVerified;
  const mounted = useRef(false);
  const sequence = useRef(0);
  const request = useRef<AbortController | null>(null);

  const load = useCallback(async (inspect: boolean) => {
    if (!available) return;
    request.current?.abort();
    const controller = request.current = new AbortController();
    const current = ++sequence.current;
    const valid = () => mounted.current && !controller.signal.aborted && current === sequence.current;
    setBusy(inspect ? "check" : "status"); setError(null);
    try {
      const result: unknown = inspect ? await api.checkBuildWorker(controller.signal) : await api.getBuildWorkerStatus(controller.signal);
      if (valid()) setStatus(checkedStatus(result));
    } catch {
      if (valid()) {
        setStatus(null);
        setError(inspect ? "Worker check could not complete. Verify Windows identity and review local setup before retrying."
          : "Could not read worker readiness. Verify Windows identity and refresh status.");
      }
    } finally {
      if (valid()) setBusy(null);
      if (request.current === controller) request.current = null;
    }
  }, [available]);

  useEffect(() => {
    mounted.current = true; setStatus(null); setBusy(null); setError(null);
    if (available) void load(false);
    return () => {
      mounted.current = false; sequence.current++; request.current?.abort(); request.current = null;
    };
  }, [available, load]);

  return <section className="settings-card" aria-label="Isolated build worker prerequisites">
    <h3>Isolated build worker prerequisites</h3>
    <p className="small muted">Inspect the configured local engine and pinned worker image metadata. This check does not run builds or prove isolation.</p>
    <p className="attention-text"><strong>Build execution blocked</strong> · Live isolation acceptance has not been recorded.</p>
    {!available && <p className="muted">{connected ? "Verify Windows identity in Settings to inspect worker prerequisites."
      : "Connect to ADIX to inspect worker prerequisites."}</p>}
    {error && <p role="status" className="attention-text">{error}</p>}
    {available && busy && <p className="small muted">{busy === "check" ? "Inspecting local metadata…" : "Reading worker status…"}</p>}
    {available && status && <>
      <p>{messages[status.state]}</p>
      <p className="small muted">Runtime detected: {status.runtime_detected ? "Yes" : "No"} · Exact image pin: {status.image_pinned ? "Configured" : "Not configured"}</p>
      {status.checked_at && <p className="small muted">Last metadata check: <time dateTime={status.checked_at}>{status.checked_at}</time></p>}
    </>}
    <div className="button-group">
      <button className="button quiet" disabled={!available || busy !== null} onClick={() => void load(false)}>Refresh worker status</button>
      <button className="button quiet" disabled={!available || busy !== null} onClick={() => void load(true)}>Check worker prerequisites</button>
    </div>
    <table aria-label="Required live isolation acceptance">
      <thead><tr><th scope="col">Required live check</th><th scope="col">Evidence</th></tr></thead>
      <tbody>{checks.map(check => <tr key={check}><th scope="row">{checkNames[check]}</th><td>Not run</td></tr>)}</tbody>
    </table>
    <p className="small muted">Runtime detection and image metadata are prerequisites. Filesystem, secret, network, resource, timeout and cleanup tests require separate live acceptance before generated or client code can execute.</p>
  </section>;
}
