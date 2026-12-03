import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Settings } from "../src/views/Settings";
import { api } from "../src/api";
import type { AdixState } from "../src/useAdix";

vi.mock("../src/components/SpeechChecks", () => ({ SpeechChecks: () => null }));
vi.mock("../src/components/LocalModelChecks", () => ({ LocalModelChecks: () => null }));

const preferences = {
  start_on_boot: false, start_minimized: true, start_listening: false,
  show_notification: true, is_registered_in_windows: false,
};
const state = { connected: true, busy: false, snapshot: null } as unknown as AdixState;

beforeEach(() => {
  vi.spyOn(api, "getAudioDevices").mockResolvedValue({ devices: [] } as any);
  vi.spyOn(api, "getTranscriptReview").mockRejectedValue(new Error("Not measured"));
  vi.spyOn(api, "getStartupPreferences").mockResolvedValue({ ...preferences });
  vi.spyOn(api, "getDesktopStatus").mockResolvedValue({
    service_running: true, tray_supported: true, dashboard_url: "http://127.0.0.1:8765",
    autostart: { enabled: false, available: true, registry_key: "HKCU\\Run" }, actions: [],
  } as any);
  vi.spyOn(api, "getDesktopHotkeys").mockResolvedValue({ listening: false, shortcuts: [] } as any);
});

afterEach(() => vi.restoreAllMocks());

async function startup() {
  const user = userEvent.setup();
  render(<Settings state={state} />);
  await user.click(screen.getByRole("button", { name: "System & Diagnostics" }));
  await screen.findByText("Registry:", { exact: false });
  return user;
}

test("Windows startup uses one mutation and locks the toggle while saving", async () => {
  let finish!: (value: any) => void;
  const save = vi.spyOn(api, "saveStartupPreferences").mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  const alternate = vi.spyOn(api, "setDesktopAutostart").mockResolvedValue({ success: true } as any);
  const user = await startup();
  const toggle = screen.getByRole("switch", { name: "Start with Windows" });
  await user.click(toggle);
  expect(toggle).toBeDisabled();
  await act(async () => finish({ ...preferences, start_on_boot: true, is_registered_in_windows: true }));
  expect(save).toHaveBeenCalledExactlyOnceWith({ start_on_boot: true });
  expect(alternate).not.toHaveBeenCalled();
  expect(toggle).toBeChecked();
});

test("startup failure is visible and never retries through a second registry writer", async () => {
  vi.spyOn(api, "saveStartupPreferences").mockRejectedValue(new Error("Registry access denied"));
  const alternate = vi.spyOn(api, "setDesktopAutostart").mockResolvedValue({ success: true } as any);
  const user = await startup();
  const toggle = screen.getByRole("switch", { name: "Start with Windows" });
  await user.click(toggle);
  expect(await screen.findByText("Registry access denied")).toBeInTheDocument();
  expect(toggle).not.toBeChecked();
  expect(toggle).toBeEnabled();
  expect(alternate).not.toHaveBeenCalled();
});

test("startup notification remains disabled while microphone listening is configurable", async () => {
  await startup();
  expect(screen.getByRole("switch", { name: "Auto-arm microphone" })).toBeEnabled();
  expect(screen.getByRole("switch", { name: "Show startup notification" })).toBeDisabled();
  expect(screen.queryByText("Start minimized to system tray")).not.toBeInTheDocument();
  expect(screen.getByRole("switch", { name: "Open dashboard at startup" })).not.toBeChecked();
});

test("startup reflects actual registry state rather than a stale saved preference", async () => {
  vi.mocked(api.getStartupPreferences).mockResolvedValue({ ...preferences, start_on_boot: true });
  await startup();
  expect(screen.getByRole("switch", { name: "Start with Windows" })).not.toBeChecked();
});

test("notification failure never reports a successful dispatch", async () => {
  vi.spyOn(api, "sendDesktopNotification").mockResolvedValue({ sent: false, error: "Toast unavailable" } as any);
  const user = await startup();
  await user.click(screen.getByRole("button", { name: "Test Toast" }));
  expect(await screen.findByText("Toast unavailable")).toBeInTheDocument();
  expect(screen.queryByText("Test notification dispatched.")).not.toBeInTheDocument();
});
