import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Activity } from "../src/views/Activity";
import { api } from "../src/api";
import type { AdixState } from "../src/useAdix";
import type { Task } from "../src/types";

const mockTasks: Task[] = [
  {
    id: "task-1",
    title: "Build portfolio web page",
    status: "running",
    stage: "Generating code",
    created_at: "2026-10-19T10:00:00Z",
    updated_at: "2026-10-19T10:01:00Z",
    project_id: "build-portfolio-web-page",
    artifacts: ["index.html", "manifest.json"],
  },
  {
    id: "task-2",
    title: "Scaffold python automation",
    status: "queued",
    stage: "Queued for execution",
    created_at: "2026-10-19T10:05:00Z",
    updated_at: "2026-10-19T10:05:00Z",
    project_id: "scaffold-python-automation",
    artifacts: [],
  },
  {
    id: "task-3",
    title: "Completed data tool",
    status: "completed",
    stage: "Completed successfully",
    created_at: "2026-10-19T09:30:00Z",
    updated_at: "2026-10-19T09:35:00Z",
    project_id: "completed-data-tool",
    artifacts: ["script.py", "manifest.json"],
  },
  {
    id: "task-4",
    title: "Failed mobile build",
    status: "failed",
    stage: "Execution failed",
    created_at: "2026-10-19T09:00:00Z",
    updated_at: "2026-10-19T09:02:00Z",
    project_id: "failed-mobile-build",
    artifacts: [],
  },
];

function createMockState(tasks: Task[] = mockTasks): AdixState {
  return {
    snapshot: {
      version: "0.1.0",
      mode: "local",
      settings: {
        language: "auto",
        reduced_motion: false,
        glow: 0.7,
        owner_only: true,
        typed_commands: false,
      },
      voice: {
        state: "ready",
        capturing: false,
        owner_enrolled: true,
        reason: "",
      },
      tasks,
      conversation: [],
    },
    diagnostics: null,
    connected: true,
    loading: false,
    busy: false,
    checking: false,
    personaBusy: false,
    switchPersona: vi.fn(async () => null),
    error: "",
    notice: "",
    ringLevel: 0,
    setRingLevel: vi.fn(),
    ringState: "mic_off",
    setRingState: vi.fn(),
    sendVoiceInteraction: vi.fn(),
    clearConversation: vi.fn(),
    cancelTask: vi.fn().mockResolvedValue(mockTasks[0]),
    resumeTask: vi.fn().mockResolvedValue(mockTasks[0]),
    save: vi.fn(),
    patchSettings: vi.fn().mockResolvedValue(true),
    control: vi.fn().mockResolvedValue({ message: "stopped" }),
    runModelChecks: vi.fn(),
    runSpeechChecks: vi.fn(),
    checkOwnerIdentity: vi.fn(),
    resetOwnerProfile: vi.fn(),
    enrollOwnerVoice: vi.fn(),
    cancelOwnerEnrollment: vi.fn(async () => {}),
    refreshDiagnostics: vi.fn(),
    setNotice: vi.fn(),
    setError: vi.fn(),
    clearError: vi.fn(),
  };
}

afterEach(() => {
  vi.restoreAllMocks();
});

test("renders empty state when no tasks exist", () => {
  const state = createMockState([]);
  render(<Activity state={state} />);
  expect(screen.getByText("No task history yet")).toBeInTheDocument();
  expect(
    screen.getByText("Select a task to inspect its state and evidence."),
  ).toBeInTheDocument();
});

test("filters tasks by tab selection", async () => {
  const state = createMockState();
  const user = userEvent.setup();
  render(<Activity state={state} />);

  // Default is 'All'
  expect(screen.getByText("Build portfolio web page")).toBeInTheDocument();
  expect(screen.getByText("Scaffold python automation")).toBeInTheDocument();
  expect(screen.getByText("Completed data tool")).toBeInTheDocument();
  expect(screen.getByText("Failed mobile build")).toBeInTheDocument();

  // Filter 'Running'
  await user.click(screen.getByRole("tab", { name: "Running" }));
  expect(screen.getByText("Build portfolio web page")).toBeInTheDocument();
  expect(screen.queryByText("Scaffold python automation")).not.toBeInTheDocument();
  expect(screen.queryByText("Completed data tool")).not.toBeInTheDocument();

  // Filter 'Queued'
  await user.click(screen.getByRole("tab", { name: "Queued" }));
  expect(screen.getByText("Scaffold python automation")).toBeInTheDocument();
  expect(screen.queryByText("Build portfolio web page")).not.toBeInTheDocument();

  // Filter 'Completed'
  await user.click(screen.getByRole("tab", { name: "Completed" }));
  expect(screen.getByText("Completed data tool")).toBeInTheDocument();

  // Filter 'Needs attention' (interrupted, failed)
  await user.click(screen.getByRole("tab", { name: "Needs attention" }));
  expect(screen.getByText("Failed mobile build")).toBeInTheDocument();
  expect(screen.queryByText("Completed data tool")).not.toBeInTheDocument();
});

test("selects a task, displays details, stage badge, workspace id, and loads artifacts", async () => {
  const state = createMockState();
  const user = userEvent.setup();

  vi.spyOn(api, "getTaskArtifacts").mockResolvedValueOnce({
    project_id: "build-portfolio-web-page",
    artifacts: [
      { path: "index.html", size_bytes: 512, modified_at: "2026-10-19T10:00:00Z" },
      { path: "manifest.json", size_bytes: 128, modified_at: "2026-10-19T10:00:10Z" },
    ],
  });

  render(<Activity state={state} />);
  await user.click(screen.getByText("Build portfolio web page"));

  // Check task details panel
  expect(screen.getByRole("heading", { name: "Build portfolio web page" })).toBeInTheDocument();
  expect(screen.getAllByText("Generating code")).toHaveLength(2);
  expect(screen.getByText("Workspace: build-portfolio-web-page")).toBeInTheDocument();

  // Artifacts loaded
  await waitFor(() => {
    expect(screen.getByText("index.html")).toBeInTheDocument();
    expect(screen.getByText("manifest.json")).toBeInTheDocument();
  });
  expect(screen.getByText("512 B")).toBeInTheDocument();
  expect(screen.getByText("128 B")).toBeInTheDocument();
});

test("inspects artifact content when an artifact item is clicked", async () => {
  const state = createMockState();
  const user = userEvent.setup();

  vi.spyOn(api, "getTaskArtifacts").mockResolvedValueOnce({
    project_id: "build-portfolio-web-page",
    artifacts: [
      { path: "index.html", size_bytes: 25, modified_at: "2026-10-19T10:00:00Z" },
    ],
  });
  vi.spyOn(api, "getArtifactContent").mockResolvedValueOnce({
    path: "index.html",
    content: "<!DOCTYPE html><html><body><h1>Adib</h1></body></html>",
  });

  render(<Activity state={state} />);
  await user.click(screen.getByText("Build portfolio web page"));

  await waitFor(() => {
    expect(screen.getByText("index.html")).toBeInTheDocument();
  });

  await user.click(screen.getByText("index.html"));

  await waitFor(() => {
    expect(
      screen.getByText("<!DOCTYPE html><html><body><h1>Adib</h1></body></html>"),
    ).toBeInTheDocument();
  });
});

test("allows cancelling a running task", async () => {
  const state = createMockState();
  const user = userEvent.setup();

  vi.spyOn(api, "getTaskArtifacts").mockResolvedValueOnce({
    project_id: "build-portfolio-web-page",
    artifacts: [],
  });

  render(<Activity state={state} />);
  await user.click(screen.getByText("Build portfolio web page"));

  const cancelBtn = screen.getByRole("button", { name: "Cancel task" });
  expect(cancelBtn).toBeInTheDocument();

  await user.click(cancelBtn);
  expect(state.cancelTask).toHaveBeenCalledWith("task-1");
});

test("does not render cancel button for completed or failed tasks", async () => {
  const state = createMockState();
  const user = userEvent.setup();

  vi.spyOn(api, "getTaskArtifacts").mockResolvedValue({
    project_id: "completed-data-tool",
    artifacts: [],
  });

  render(<Activity state={state} />);
  await user.click(screen.getByText("Completed data tool"));

  expect(screen.queryByRole("button", { name: "Cancel task" })).not.toBeInTheDocument();
});

test("triggers stop all when Stop all button is clicked", async () => {
  const state = createMockState();
  const user = userEvent.setup();

  render(<Activity state={state} />);
  const stopAllBtn = screen.getByRole("button", { name: /Stop all/i });
  await user.click(stopAllBtn);

  expect(state.control).toHaveBeenCalledWith("stop_all");
});
