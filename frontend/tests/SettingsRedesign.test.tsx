import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, afterEach, expect, test, vi } from "vitest";
import { Settings } from "../src/views/Settings";
import { api } from "../src/api";
import type { AdixState } from "../src/useAdix";

vi.mock("../src/components/AIProvidersSettings", () => ({ AIProvidersSettings: () => <div>Provider configuration</div> }));
vi.mock("../src/components/SpeechChecks", () => ({ SpeechChecks: () => <div>Offline speech checks</div> }));
vi.mock("../src/components/LocalModelChecks", () => ({ LocalModelChecks: () => null }));
const switchPersona = vi.fn();
const save = vi.fn();
const state = { connected: true, busy: false, personaBusy: false, switchPersona, save,
  snapshot: { settings: { language: "auto", voice_gender: "female", reduced_motion: false, glow: .7 }, voice: { capturing: false, owner_enrolled: false },
    persona: { active: "adex", name: "ADEX", gender: "male", voice: { en: "am_puck", bn: "Tapan" }, state: "unverified", message: "Voice assets have not been activated." },
    owner_profile: { enrolled: false, sample_count: 0 }, speech: { availability: { state: "setup_needed", message: "Not installed" }, check: { state: "not_run", results: [] } } },
  diagnostics: { tools: {}, ollama: { state: "unavailable", models: [] } },
} as unknown as AdixState;

beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(api, "getAudioDevices").mockResolvedValue({ devices: [] } as any);
  vi.spyOn(api, "getTranscriptReview").mockRejectedValue(new Error("Not measured"));
  vi.spyOn(api, "getCoreMemory").mockResolvedValue({ items: [{ id: "fixture-memory" }] } as any);
  vi.spyOn(api, "getCustomSkills").mockResolvedValue({ skills: [{ id: "fixture-skill" }] } as any);
  vi.spyOn(api, "getEmailConfig").mockResolvedValue({
    smtp_host: "smtp.office365.com",
    smtp_port: 587,
    username: "adix@example.com",
    from_address: "adix@example.com",
    from_name: "ADIX Personal Assistant",
    use_tls: true,
    password: "••••••••",
  } as any);
});
afterEach(() => vi.restoreAllMocks());

test("organizes all seven settings groups without writing saved preferences on mount", async () => {
  render(<Settings state={state} />);
  for (const name of ["AI Engine & Providers", "Voice & Personas", "Memory Management", "Skills & Integrations", "Camera & Screen Vision", "Appearance & Animations", "System & Diagnostics"]) {
    expect(screen.getByRole("button", { name })).toBeInTheDocument();
  }
  expect(save).not.toHaveBeenCalled();
  expect(switchPersona).not.toHaveBeenCalled();
  expect(screen.getByLabelText("Voice profile")).toHaveValue("female");
});

test("persona selection uses the verified switch operation and does not report an unverified voice ready", async () => {
  render(<Settings state={state} />);
  expect(screen.getByText(/Voice assets have not been activated/)).toBeInTheDocument();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Activate MIMI" })); });
  expect(switchPersona).toHaveBeenCalledExactlyOnceWith("mimi");
  expect(save).not.toHaveBeenCalled();
  expect(screen.queryByText("MIMI voice active")).not.toBeInTheDocument();
});

test("persona switch controls wait for existing work and never fake an unavailable callback", () => {
  render(<Settings state={{ ...state, personaBusy: true }} />);
  expect(screen.getByRole("button", { name: "Activate MIMI" })).toBeDisabled();
});

test("appearance offers energy-core presentation without overwriting legacy avatar choice", async () => {
  localStorage.setItem("adix.visual-mode.v1", "female");
  render(<Settings state={state} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Appearance & Animations" })); });
  expect(screen.getByRole("switch", { name: "Reduced motion" })).toBeInTheDocument();
  expect(screen.queryByText("Female 3D Hologram")).not.toBeInTheDocument();
  expect(screen.queryByText("Male 3D Hologram")).not.toBeInTheDocument();
  expect(localStorage.getItem("adix.visual-mode.v1")).toBe("female");
});

test("memory and camera links route to the real assistant panels", async () => {
  const onOpenPanel = vi.fn();
  render(<Settings state={state} onOpenPanel={onOpenPanel} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Memory Management" })); });
  expect(await screen.findByText("1 saved memory item")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Open memory manager" }));
  expect(onOpenPanel).toHaveBeenLastCalledWith("memory");
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Camera & Screen Vision" })); });
  fireEvent.click(screen.getByRole("button", { name: "Open camera controls" }));
  expect(onOpenPanel).toHaveBeenLastCalledWith("camera");
  fireEvent.click(screen.getByRole("button", { name: "Open Screen Vision controls" }));
  expect(onOpenPanel).toHaveBeenLastCalledWith("screen");
  expect(save).not.toHaveBeenCalled();
});

test("replaces untouched placeholder SMTP settings with Gmail guidance", async () => {
  render(<Settings state={state} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Skills & Integrations" })); });
  expect(await screen.findByDisplayValue("smtp.gmail.com")).toBeInTheDocument();
  expect(screen.getByDisplayValue("pranto7@gmail.com")).toBeInTheDocument();
  expect(screen.getByText(/Gmail requires 2-Step Verification with an App Password/)).toBeInTheDocument();
});
