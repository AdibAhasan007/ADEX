import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { FloatingOverlay } from "../src/components/FloatingOverlay";
import type { AdixState } from "../src/useAdix";

function makeMockState(overrides?: Partial<AdixState>): AdixState {
  return {
    snapshot: {
      owner_enrolled: true,
      owner_profile: {
        enrolled: true,
        sample_count: 4,
        enrolled_at: 1729000000,
        languages: ["bn", "en"],
        version: 1,
      },
      voice: {
        capturing: true,
        owner_enrolled: true,
        armed: true,
      },
      settings: {
        language: "auto",
        voice_profile: "female",
        glow: 0.8,
        reduced_motion: false,
      },
      owner_identity: {
        available: true,
        state: "verified",
        last_checked: Date.now(),
        ttl_seconds: 120,
      },
      ai: {
        installed: true,
        running: true,
        selected_model: "qwen3.5:4b",
      },
      conversation: [],
    } as any,
    diagnostics: null,
    connected: true,
    loading: false,
    busy: false,
    checking: false,
    personaBusy: false,
    switchPersona: vi.fn(async () => null),
    error: "",
    notice: "",
    ringLevel: 0.3,
    setRingLevel: vi.fn(),
    ringState: "armed",
    setRingState: vi.fn(),
    sendVoiceInteraction: vi.fn().mockResolvedValue({
      decision: "allow",
      owner_message: { text: "Hello ADIX" },
      assistant_message: { text: "Yes Adib" },
    }),
    clearConversation: vi.fn(),
    cancelTask: vi.fn(),
    resumeTask: vi.fn(),
    save: vi.fn(),
    patchSettings: vi.fn().mockResolvedValue(true),
    control: vi.fn(),
    runModelChecks: vi.fn(),
    runSpeechChecks: vi.fn(),
    checkOwnerIdentity: vi.fn(),
    resetOwnerProfile: vi.fn(),
    enrollOwnerVoice: vi.fn(),
    refreshDiagnostics: vi.fn(),
    setNotice: vi.fn(),
    setError: vi.fn(),
    clearError: vi.fn(),
    cancelOwnerEnrollment: vi.fn(async () => {}),
    ...overrides,
  };
}

describe("FloatingOverlay Component", () => {
  it("renders compact orb mode by default with expand button", () => {
    const mockState = makeMockState();
    const handleClose = vi.fn();

    render(<FloatingOverlay state={mockState} visible={true} onClose={handleClose} />);

    expect(screen.getByRole("region", { name: /ADIX Floating Assistant Overlay/i })).toBeDefined();
    expect(screen.getByLabelText(/Expand ADIX Voice HUD/i)).toBeDefined();

    // Click close
    fireEvent.click(screen.getByLabelText(/Close Floating Overlay/i));
    expect(handleClose).toHaveBeenCalled();
  });

  it("expands to voice HUD on click and renders controls", () => {
    const mockState = makeMockState();
    const handleClose = vi.fn();

    render(<FloatingOverlay state={mockState} visible={true} onClose={handleClose} />);

    // Click to expand
    fireEvent.click(screen.getByLabelText(/Expand ADIX Voice HUD/i));

    // Verify HUD elements
    expect(screen.getByText("ADIX FLOATING HUD")).toBeDefined();
    expect(screen.getByText(/Dictation: STANDBY/i)).toBeDefined();
    expect(screen.getByLabelText(/Push to Talk Voice Intake/i)).toBeDefined();
    expect(screen.getByLabelText(/Emergency Stop/i)).toBeDefined();

    // Enrollment cannot enable this unfinished voice/dictation path.
    expect(screen.getByText(/Dictation: STANDBY/i).closest("button")).toBeDisabled();
    const intake = screen.getByLabelText(/Push to Talk Voice Intake/i);
    expect(intake).toBeDisabled();
    fireEvent.mouseDown(intake);
    fireEvent.mouseUp(intake);
    expect(mockState.sendVoiceInteraction).not.toHaveBeenCalled();

    // Trigger Emergency Stop
    fireEvent.click(screen.getByLabelText(/Emergency Stop/i));
    expect(mockState.control).toHaveBeenCalledWith("stop");

    // Minimize back to orb
    fireEvent.click(screen.getByLabelText(/Minimize to Orb/i));
    expect(screen.getByLabelText(/Expand ADIX Voice HUD/i)).toBeDefined();
  });
});
