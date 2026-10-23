import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import type { OwnerIdentity, Snapshot } from "../src/types";

const identityUnchecked: OwnerIdentity = {
  available: true,
  state: "not_checked",
  message: "Windows identity has not been checked.",
};

const identityVerified: OwnerIdentity = {
  available: true,
  state: "verified",
  message: "Windows identity verified.",
  checked_at: "2026-10-19T09:00:00Z",
};

const baseSnapshot: Snapshot = {
  version: "0.3.0",
  mode: "local",
  settings: {
    language: "auto",
    reduced_motion: false,
    glow: 0.7,
    owner_only: true,
    typed_commands: false,
  },
  voice: {
    state: "setup_needed",
    capturing: false,
    owner_enrolled: false,
    reason: "Owner verification is not configured.",
  },
  tasks: [],
  conversation: [],
  speech: {
    availability: { state: "setup_needed", message: "Run speech setup" },
    check: { state: "not_run", stage: "No samples", results: [] },
  },
  owner_profile: {
    enrolled: false,
    enrolled_at: null,
    sample_count: 0,
    languages: [],
    version: 1,
  },
};

function setupMockServer(snapshot: Snapshot, identity: OwnerIdentity) {
  let currentSnapshot = { ...snapshot };
  let currentIdentity = { ...identity };

  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    if (url === "/api/snapshot") return Response.json(currentSnapshot);
    if (url === "/api/owner/identity") return Response.json(currentIdentity);
    if (url === "/api/owner/profile/status") {
      return Response.json(currentSnapshot.owner_profile ?? { enrolled: false });
    }
    if (url === "/api/owner/enroll" && init?.method === "POST") {
      expect(new Headers(init?.headers).get("X-Adix-Token")).toBe("test-token");
      const body = JSON.parse(init?.body as string);
      currentSnapshot = {
        ...currentSnapshot,
        voice: { ...currentSnapshot.voice, owner_enrolled: true, state: "ready" },
        owner_profile: {
          enrolled: true,
          enrolled_at: "2026-10-19T10:00:00Z",
          sample_count: body.samples.length,
          languages: ["bn", "en"],
          version: 1,
        },
      };
      return Response.json({
        enrolled: true,
        sample_count: body.samples.length,
        languages: ["bn", "en"],
        enrolled_at: "2026-10-19T10:00:00Z",
        version: 1,
      });
    }
    if (url === "/api/owner/profile" && init?.method === "DELETE") {

      expect(new Headers(init?.headers).get("X-Adix-Token")).toBe("test-token");
      currentSnapshot = {
        ...currentSnapshot,
        voice: { ...currentSnapshot.voice, owner_enrolled: false },
        owner_profile: {
          enrolled: false,
          enrolled_at: null,
          sample_count: 0,
          languages: [],
          version: 1,
        },
      };
      return Response.json({ status: "reset", enrolled: false });
    }
    if (url === "/api/speech/status") {
      return Response.json(currentSnapshot.speech);
    }
    if (url === "/api/diagnostics") {
      return Response.json({
        ollama: { state: "no_models", models: [] },
        whisper: { state: "missing" },
        piper: { state: "missing" },
        kokoro: { state: "missing" },
      });
    }
    if (url === "/api/audio/devices") {
      return Response.json({
        devices: [
          {
            id: "win32-realtek-1",
            name: "Realtek High Definition Audio",
            manufacturer: "Realtek",
            status: "OK",
            is_default: true,
          },
        ],
        total: 1,
        capture_available: true,
        platform: "win32",
        source: "cim_win32_sounddevice",
      });
    }
    if (url === "/api/owner/trials/latest") {
      return Response.json(null);
    }
    if (url === "/api/owner/trials/run" && init?.method === "POST") {
      return Response.json({
        timestamp: "2026-10-19T14:30:00Z",
        enrolled: true,
        total_cases: 8,
        passed_cases: 8,
        failed_cases: 0,
        far_percent: 0.0,
        frr_percent: 0.0,
        separation_margin: 0.65,
        security_status: "PASSED · HIGH SECURITY",
        cases: [
          {
            cohort: "Owner English Clean",
            description: "Clean owner English command",
            f0_hz: 125.0,
            expected_verdict: "allow",
            actual_verdict: "allow",
            similarity_score: 0.94,
            audio_duration_s: 1.5,
            passed: true,
            latency_ms: 12.5,
          },
          {
            cohort: "Owner Bengali Clean",
            description: "Clean owner Bengali command",
            f0_hz: 125.0,
            expected_verdict: "allow",
            actual_verdict: "allow",
            similarity_score: 0.95,
            audio_duration_s: 1.5,
            passed: true,
            latency_ms: 11.8,
          },
          {
            cohort: "Consenting Impostor Male (95 Hz)",
            description: "Low-pitch male non-owner",
            f0_hz: 95.0,
            expected_verdict: "reject",
            actual_verdict: "reject",
            similarity_score: 0.28,
            audio_duration_s: 1.5,
            passed: true,
            latency_ms: 10.2,
          },
        ],
      });
    }
    if (url === "/api/desktop/status") {
      return Response.json({
        service_running: true,
        dashboard_url: "http://127.0.0.1:8765",
        tray_supported: true,
        autostart: {
          available: true,
          enabled: false,
          command: null,
          target_command: 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "start.ps1" -NoBrowser',
          registry_key: "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run",
        },
        actions: [
          { id: "open_dashboard", label: "Open Dashboard", enabled: true },
          { id: "toggle_arm", label: "Toggle Voice Arming", enabled: true },
          { id: "emergency_stop", label: "Emergency Physical Stop", enabled: true },
          { id: "toggle_autostart", label: "Toggle Start with Windows", enabled: true },
        ],
      });
    }
    if (url === "/api/desktop/autostart" && init?.method === "POST") {
      const body = JSON.parse(init?.body as string);
      return Response.json({
        success: true,
        status: {
          available: true,
          enabled: body.enabled,
          command: body.enabled ? 'powershell.exe -File "start.ps1"' : null,
          target_command: 'powershell.exe -File "start.ps1"',
          registry_key: "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run",
        },
      });
    }
    if (url === "/api/desktop/notify" && init?.method === "POST") {
      const body = JSON.parse(init?.body as string);
      return Response.json({
        sent: true,
        title: body.title,
        message: body.message,
      });
    }
    return Response.json({});
  });

  vi.stubGlobal("fetch", fetcher);
  return { fetcher };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test("renders not enrolled state in settings when owner is not enrolled", async () => {
  setupMockServer(baseSnapshot, identityUnchecked);
  render(<App />);

  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  const ownerCategory = await screen.findByRole("button", {
    name: "Owner profile",
  });
  await user.click(ownerCategory);

  expect(await screen.findByText("Voice profile not enrolled")).toBeInTheDocument();
  expect(screen.getByText("SETUP NEEDED")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Reset voice profile" })).not.toBeInTheDocument();
});

test("renders enrolled badge and reset button when owner profile is enrolled", async () => {
  const enrolledSnapshot: Snapshot = {
    ...baseSnapshot,
    voice: {
      ...baseSnapshot.voice,
      owner_enrolled: true,
      state: "ready",
      reason: "Owner profile enrolled.",
    },
    owner_profile: {
      enrolled: true,
      enrolled_at: "2026-10-19T09:30:00Z",
      sample_count: 3,
      languages: ["en", "bn"],
      version: 1,
    },
    owner_identity: identityVerified,
  };

  const { fetcher } = setupMockServer(enrolledSnapshot, identityVerified);
  render(<App />);

  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  const ownerCategory = await screen.findByRole("button", {
    name: "Owner profile",
  });
  await user.click(ownerCategory);

  expect(await screen.findByText("Voice profile enrolled")).toBeInTheDocument();
  expect(screen.getByText("ENROLLED")).toBeInTheDocument();

  const resetBtn = screen.getByRole("button", { name: "Reset voice profile" });
  expect(resetBtn).toBeInTheDocument();
  expect(resetBtn).not.toBeDisabled();

  await user.click(resetBtn);

  await waitFor(() => {
    expect(
      fetcher.mock.calls.some(
        ([url, init]) =>
          url === "/api/owner/profile" && (init as RequestInit)?.method === "DELETE"
      )
    ).toBe(true);
  });
});

test("renders Calibrate voice profile button disabled when Windows identity is not verified", async () => {
  setupMockServer(baseSnapshot, identityUnchecked);
  render(<App />);

  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  const ownerCategory = await screen.findByRole("button", {
    name: "Owner profile",
  });
  await user.click(ownerCategory);

  const calibrateBtn = await screen.findByRole("button", { name: "Calibrate voice profile" });
  expect(calibrateBtn).toBeInTheDocument();
  expect(calibrateBtn).toBeDisabled();
});

test("opens calibration modal when Windows identity is verified and submits enrollment", async () => {
  const verifiedSnapshot: Snapshot = {
    ...baseSnapshot,
    owner_identity: identityVerified,
  };
  const { fetcher } = setupMockServer(verifiedSnapshot, identityVerified);
  render(<App />);


  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  const ownerCategory = await screen.findByRole("button", {
    name: "Owner profile",
  });
  await user.click(ownerCategory);

  const calibrateBtn = await screen.findByRole("button", { name: "Calibrate voice profile" });
  expect(calibrateBtn).toBeInTheDocument();
  expect(calibrateBtn).not.toBeDisabled();

  // Open modal
  await user.click(calibrateBtn);

  expect(await screen.findByRole("dialog")).toBeInTheDocument();
  expect(screen.getByText("Bilingual Voice Calibration")).toBeInTheDocument();

  // Record/simulate samples using "Use test sample" buttons
  const testSampleButtons = screen.getAllByRole("button", { name: "Use test sample" });
  expect(testSampleButtons.length).toBe(4);

  // Click test sample buttons
  for (const btn of testSampleButtons) {
    await user.click(btn);
  }

  // Complete Enrollment button is now enabled
  const completeBtn = screen.getByRole("button", { name: "Complete Enrollment" });
  expect(completeBtn).not.toBeDisabled();

  await user.click(completeBtn);

  await waitFor(() => {
    expect(
      fetcher.mock.calls.some(
        ([url, init]) =>
          url === "/api/owner/enroll" && (init as RequestInit)?.method === "POST"
      )
    ).toBe(true);
  });

  // Modal closes and enrolled badge appears
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByText("ENROLLED")).toBeInTheDocument();
  });
});

test("renders physical microphone hardware devices in Voice & language settings", async () => {
  setupMockServer(baseSnapshot, identityUnchecked);
  render(<App />);

  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  expect(await screen.findByText("Microphone hardware")).toBeInTheDocument();
  expect(await screen.findByText("1 device(s) detected")).toBeInTheDocument();
  expect(screen.getByText("Realtek High Definition Audio")).toBeInTheDocument();
  expect(screen.getByText("DEFAULT")).toBeInTheDocument();
});

test("runs consenting adversarial trials and displays high-security scorecard with cohorts", async () => {
  const enrolledSnapshot: Snapshot = {
    ...baseSnapshot,
    voice: {
      ...baseSnapshot.voice,
      owner_enrolled: true,
      state: "ready",
      reason: "Owner profile enrolled.",
    },
    owner_profile: {
      enrolled: true,
      enrolled_at: "2026-10-19T09:30:00Z",
      sample_count: 3,
      languages: ["en", "bn"],
      version: 1,
    },
    owner_identity: identityVerified,
  };

  const { fetcher } = setupMockServer(enrolledSnapshot, identityVerified);
  render(<App />);

  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  const ownerCategory = await screen.findByRole("button", {
    name: "Owner profile",
  });
  await user.click(ownerCategory);

  expect(await screen.findByText("Adversarial Impostor & Robustness Trials")).toBeInTheDocument();

  const runTrialsBtn = screen.getByRole("button", { name: "Run Adversarial Trials" });
  expect(runTrialsBtn).toBeInTheDocument();
  expect(runTrialsBtn).not.toBeDisabled();

  await user.click(runTrialsBtn);

  await waitFor(() => {
    expect(
      fetcher.mock.calls.some(
        ([url, init]) =>
          url === "/api/owner/trials/run" && (init as RequestInit)?.method === "POST"
      )
    ).toBe(true);
  });

  expect(await screen.findByText("PASSED · HIGH SECURITY")).toBeInTheDocument();
  expect(screen.getByText("0.0% fail-closed")).toBeInTheDocument();
  expect(screen.getByText("+0.65")).toBeInTheDocument();

  // Toggle cohort breakdown table
  const viewBreakdownBtn = screen.getByRole("button", { name: /View Cohort Breakdown/i });
  await user.click(viewBreakdownBtn);

  expect(await screen.findByText("Owner English Clean")).toBeInTheDocument();
  expect(screen.getByText("Owner Bengali Clean")).toBeInTheDocument();
  expect(screen.getByText("Consenting Impostor Male (95 Hz)")).toBeInTheDocument();
});

test("toggles Windows autostart and sends test notification in Startup & appearance settings", async () => {
  const { fetcher } = setupMockServer(baseSnapshot, identityUnchecked);
  render(<App />);

  const user = userEvent.setup();
  await waitFor(() => {
    expect(screen.getByRole("banner")).toBeInTheDocument();
  });

  const settingsButton = screen.getByRole("button", { name: "Settings" });
  await user.click(settingsButton);

  const startupCategory = await screen.findByRole("button", {
    name: "Startup & appearance",
  });
  await user.click(startupCategory);

  expect(await screen.findByText("Start with Windows")).toBeInTheDocument();
  expect(screen.getByText("Floating assistant & tray")).toBeInTheDocument();
  expect(screen.getByText("Supervisor active")).toBeInTheDocument();
  expect(screen.getByText(/HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\\ADIX/)).toBeInTheDocument();

  // Toggle autostart switch
  const autostartSwitch = screen.getByRole("switch", { name: "Start with Windows" });
  expect(autostartSwitch).not.toBeChecked();

  await user.click(autostartSwitch);

  await waitFor(() => {
    expect(
      fetcher.mock.calls.some(
        ([url, init]) =>
          url === "/api/desktop/autostart" &&
          (init as RequestInit)?.method === "POST" &&
          JSON.parse((init as RequestInit).body as string).enabled === true
      )
    ).toBe(true);
  });

  expect(await screen.findByText("Autostart enabled in Windows registry (HKCU Run).")).toBeInTheDocument();

  // Click Test Toast button
  const toastBtn = screen.getByRole("button", { name: "Test Toast" });
  await user.click(toastBtn);

  await waitFor(() => {
    expect(
      fetcher.mock.calls.some(
        ([url, init]) =>
          url === "/api/desktop/notify" && (init as RequestInit)?.method === "POST"
      )
    ).toBe(true);
  });

  expect(await screen.findByText("Test notification dispatched.")).toBeInTheDocument();
});



