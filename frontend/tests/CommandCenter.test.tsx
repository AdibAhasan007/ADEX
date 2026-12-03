import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { CommandCenterStage } from "../src/components/CommandCenterStage";

function props() {
  return {
    persona: "adex" as const, label: "VOICE READY", state: "mic_off", level: 0, spectrumData: [], reduced: false,
    connected: true, enrolled: true, commandsReady: true, busy: false, personaBusy: false, capturing: false,
    liveMode: false, taskCount: 2, turnCount: 4, language: "en" as const, screenAnalyzing: false,
    onMemory: vi.fn(), onSkills: vi.fn(), onCamera: vi.fn(), onScreen: vi.fn(), onSystem: vi.fn(),
    onMission: vi.fn(), onConversation: vi.fn(), onSetup: vi.fn(), onNavigate: vi.fn(), onPointerDown: vi.fn(),
    onPointerUp: vi.fn(), onClickSpeak: vi.fn(), onLiveMode: vi.fn(), onToggleMic: vi.fn(), onStop: vi.fn(), onSwitchPersona: vi.fn(),
  };
}

test("six modules dispatch actual callbacks and navigation without fake actions", () => {
  const p = props();
  render(<CommandCenterStage {...p} />);
  for (const name of ["Memory", "Skills", "Camera", "Screen Vision", "System", "Projects"]) fireEvent.click(screen.getByRole("button", { name }));
  expect(p.onMemory).toHaveBeenCalledOnce(); expect(p.onSkills).toHaveBeenCalledOnce();
  expect(p.onCamera).toHaveBeenCalledOnce(); expect(p.onScreen).toHaveBeenCalledOnce(); expect(p.onSystem).toHaveBeenCalledOnce();
  expect(p.onNavigate).toHaveBeenCalledWith("Projects");
});

test("locked input cannot start microphone or camera while physical Stop remains available", () => {
  const p = props();
  render(<CommandCenterStage {...p} commandsReady={false} />);
  expect(screen.getByRole("button", { name: /Push to talk unavailable/ })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Enable microphone" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Camera" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Terminate" }));
  expect(p.onStop).toHaveBeenCalledOnce(); expect(p.onPointerDown).not.toHaveBeenCalled();
});

test("persona selection requests a backend change but rendered identity stays controlled", async () => {
  const p = props();
  const user = userEvent.setup();
  const view = render(<CommandCenterStage {...p} />);
  await user.click(screen.getByRole("button", { name: "Choose AI persona" }));
  await user.click(within(screen.getByRole("group", { name: "Choose persona" })).getByRole("button", { name: /MIMI/ }));
  expect(p.onSwitchPersona).toHaveBeenCalledWith("mimi");
  expect(screen.getByRole("region", { name: "ADEX command center" })).toBeInTheDocument();
  view.rerender(<CommandCenterStage {...p} persona="mimi" />);
  expect(screen.getByRole("region", { name: "MIMI command center" })).toBeInTheDocument();
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
});

test("switching does not allow a second persona request or new recording", () => {
  render(<CommandCenterStage {...props()} personaBusy />);
  expect(screen.getByRole("button", { name: "Choose AI persona" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Push to talk" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Terminate" })).toBeEnabled();
});

test("Tools preserves all routes and Escape returns focus to its trigger", async () => {
  const p = props(); const user = userEvent.setup();
  render(<CommandCenterStage {...p} />);
  const trigger = screen.getByRole("button", { name: "Open toolkit" });
  await user.click(trigger);
  const group = screen.getByRole("group", { name: "Workspace tools" });
  for (const name of ["Projects", "Career", "Documents", "Media", "Activity", "Settings"]) expect(within(group).getByRole("button", { name })).toBeEnabled();
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("group", { name: "Workspace tools" })).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
  await user.click(trigger); await user.click(within(screen.getByRole("group", { name: "Workspace tools" })).getByRole("button", { name: "Media" }));
  expect(p.onNavigate).toHaveBeenCalledWith("Media");
});
