import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Activity } from "../src/views/Activity";
import { api } from "../src/api";
import type { AdixState } from "../src/useAdix";

describe("persisted task outcomes", () => {
  it("keeps blocked/interrupted visible with actionable errors and locked resume", async () => {
    vi.spyOn(api, "getTaskArtifacts").mockResolvedValue({ project_id: null, artifacts: [] });
    const resume = vi.fn();
    const state = { connected: true, busy: false, control: vi.fn(), resumeTask: resume, cancelTask: vi.fn(),
      snapshot: { voice: { command_authorization_ready: false }, tasks: [
        { id: "blocked", title: "Public draft blocked", status: "blocked", stage: "Preview unavailable", created_at: "2026-10-29T00:00:00Z",
          error_code: "acceptance_unverified", error_stage: "verification", recovery_action: "Review the failed acceptance criterion." },
        { id: "restart", title: "Public draft interrupted", status: "interrupted", stage: "Service restarted", created_at: "2026-10-29T00:00:00Z" },
      ] } } as unknown as AdixState;
    render(<Activity state={state} />);
    fireEvent.click(screen.getByRole("tab", { name: "Needs attention" }));
    expect(screen.getByText("Public draft blocked")).toBeInTheDocument();
    expect(screen.getByText("Public draft interrupted")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Public draft blocked"));
    expect(screen.getByText("acceptance_unverified")).toBeInTheDocument();
    expect(screen.getByText("Review the failed acceptance criterion.")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Public draft interrupted"));
    expect(screen.getByRole("button", { name: "Resume task" })).toBeDisabled();
    expect(resume).not.toHaveBeenCalled();
    expect(screen.getByText(/Fresh owner authorization is required/)).toBeInTheDocument();
  });
});
