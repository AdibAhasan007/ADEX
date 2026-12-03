import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import type { BuildWorkerStatus } from "../src/types";
import { BuildWorkerReadinessPanel } from "../src/components/BuildWorkerReadinessPanel";

vi.mock("../src/api", () => ({ api: { getBuildWorkerStatus: vi.fn(), checkBuildWorker: vi.fn() } }));

const missing: BuildWorkerStatus = {
  schema_version: 1, backend: "docker_desktop_linux", state: "runtime_missing",
  runtime_detected: false, image_pinned: false, inspection: "not_run",
  execution_allowed: false, acceptance: "not_run", checked_at: null,
  reason_code: "runtime_missing", required_checks: ["filesystem", "host_secrets", "network", "resources", "timeout", "cleanup"],
};
const metadata: BuildWorkerStatus = { ...missing, state: "isolation_unaccepted", reason_code: "isolation_unaccepted",
  runtime_detected: true, image_pinned: true, inspection: "passed", checked_at: "2026-10-29T08:00:00+00:00" };

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.getBuildWorkerStatus).mockResolvedValue(missing);
  vi.mocked(api.checkBuildWorker).mockResolvedValue(metadata);
});
afterEach(() => vi.restoreAllMocks());

test.each([{ connected: false, identityVerified: true }, { connected: true, identityVerified: false }])(
  "unavailable setup performs no private status or native check: %j", props => {
    render(<BuildWorkerReadinessPanel {...props} />);
    expect(api.getBuildWorkerStatus).not.toHaveBeenCalled();
    expect(api.checkBuildWorker).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Check worker prerequisites" })).toBeDisabled();
    expect(screen.getAllByText("Not run")).toHaveLength(6);
  },
);

test("mount reads passive status without starting a native inspection or offering execution", async () => {
  render(<BuildWorkerReadinessPanel connected identityVerified />);
  expect(await screen.findByText(/Docker Desktop is not detected/)).toBeInTheDocument();
  expect(api.getBuildWorkerStatus).toHaveBeenCalledExactlyOnceWith(expect.any(AbortSignal));
  expect(api.checkBuildWorker).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: /Run|Install|Unlock|Accept/ })).not.toBeInTheDocument();
  expect(screen.getByText("Build execution blocked")).toBeInTheDocument();
});

test("only an explicit check inspects metadata and success remains isolation unaccepted", async () => {
  render(<BuildWorkerReadinessPanel connected identityVerified />);
  await screen.findByText(/Docker Desktop is not detected/);
  fireEvent.click(screen.getByRole("button", { name: "Check worker prerequisites" }));
  expect(await screen.findByText(/Metadata inspection passed/)).toBeInTheDocument();
  expect(api.checkBuildWorker).toHaveBeenCalledExactlyOnceWith(expect.any(AbortSignal));
  expect(screen.getAllByText("Not run")).toHaveLength(6);
  expect(screen.getByText("Build execution blocked")).toBeInTheDocument();
  expect(screen.queryByText("Isolation verified")).not.toBeInTheDocument();
});

test.each([
  {},
  { ...metadata, execution_allowed: true },
  { ...metadata, acceptance: "accepted" },
  { ...metadata, inspection: ["passed"] },
  { ...metadata, reason_code: "runtime_missing" },
  { ...metadata, required_checks: ["filesystem"] },
  { ...metadata, checked_at: "PRIVATE-DATE" },
  { ...metadata, stdout: "PRIVATE-OUTPUT" },
])("malformed status is safely rejected and can be retried: %j", async malformed => {
  vi.mocked(api.getBuildWorkerStatus).mockResolvedValueOnce(malformed as never).mockResolvedValueOnce(missing);
  render(<BuildWorkerReadinessPanel connected identityVerified />);
  expect(await screen.findByRole("status")).toHaveTextContent(/Could not read worker readiness/);
  expect(screen.queryByText(/PRIVATE/)).not.toBeInTheDocument();
  expect(screen.getByText("Build execution blocked")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Refresh worker status" }));
  expect(await screen.findByText(/Docker Desktop is not detected/)).toBeInTheDocument();
  expect(api.checkBuildWorker).not.toHaveBeenCalled();
});

test("failed explicit inspection never renders raw exception details or stale passed metadata", async () => {
  vi.mocked(api.getBuildWorkerStatus).mockResolvedValue(metadata);
  vi.mocked(api.checkBuildWorker).mockRejectedValue(new Error("PRIVATE-PATH AND CREDENTIAL"));
  render(<BuildWorkerReadinessPanel connected identityVerified />);
  await screen.findByText(/Metadata inspection passed/);
  fireEvent.click(screen.getByRole("button", { name: "Check worker prerequisites" }));
  expect(await screen.findByRole("status")).toHaveTextContent(/Worker check could not complete/);
  expect(screen.queryByText(/PRIVATE/)).not.toBeInTheDocument();
  expect(screen.queryByText(/Metadata inspection passed/)).not.toBeInTheDocument();
});

test("identity loss aborts an active check and ignores its late response after reconnect", async () => {
  let resolve!: (value: BuildWorkerStatus) => void;
  vi.mocked(api.checkBuildWorker).mockImplementation(() => new Promise(finish => { resolve = finish; }));
  const view = render(<BuildWorkerReadinessPanel connected identityVerified />);
  await screen.findByText(/Docker Desktop is not detected/);
  fireEvent.click(screen.getByRole("button", { name: "Check worker prerequisites" }));
  const signal = vi.mocked(api.checkBuildWorker).mock.calls[0][0];
  view.rerender(<BuildWorkerReadinessPanel connected identityVerified={false} />);
  expect(signal?.aborted).toBe(true);
  expect(screen.getByRole("button", { name: "Check worker prerequisites" })).toBeDisabled();
  view.rerender(<BuildWorkerReadinessPanel connected identityVerified />);
  await screen.findByText(/Docker Desktop is not detected/);
  await act(async () => resolve(metadata));
  expect(screen.queryByText(/Metadata inspection passed/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Check worker prerequisites" })).toBeEnabled();
});

test("unmount aborts status and ignores malformed late content", async () => {
  let resolve!: (value: unknown) => void;
  vi.mocked(api.getBuildWorkerStatus).mockImplementation(() => new Promise(finish => { resolve = finish; }) as never);
  const view = render(<BuildWorkerReadinessPanel connected identityVerified />);
  const signal = vi.mocked(api.getBuildWorkerStatus).mock.calls[0][0];
  view.unmount();
  expect(signal?.aborted).toBe(true);
  await act(async () => resolve({ private_data: "PRIVATE" }));
  expect(api.checkBuildWorker).not.toHaveBeenCalled();
  await waitFor(() => expect(screen.queryByText(/PRIVATE/)).not.toBeInTheDocument());
});
