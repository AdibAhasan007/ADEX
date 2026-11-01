import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { VirtualOffice } from "../src/views/VirtualOffice";
import type { AdixState } from "../src/useAdix";
import { api } from "../src/api";

const mockState = {
  snapshot: {
    persona: { active: "adex", name: "ADEX", gender: "male", voice: {}, state: "ready", message: "" },
    settings: { language: "auto", reduced_motion: false, glow: 0.7, owner_only: true, typed_commands: true },
    engine_mode: "cloud_only",
  },
  connected: true,
  loading: false,
} as unknown as AdixState;

describe("VirtualOffice View", () => {
  it("renders the 25 departments summary and war room header in 3D studio mode", () => {
    const navigate = vi.fn();
    render(<VirtualOffice state={mockState} navigate={navigate} />);
    expect(screen.getByText(/ADEX Autonomous Enterprise War Room/i)).toBeInTheDocument();
    expect(screen.getByText(/25 AI Departments/i)).toBeInTheDocument();
    expect(screen.getByText(/100% Zero-Trust Active/i)).toBeInTheDocument();
    expect(screen.getByText(/ON AIR/i)).toBeInTheDocument();
    expect(screen.getByText(/You \(CEO Adib\)/i)).toBeInTheDocument();
  });

  it("filters departments by category when switching to 25-Dept Matrix mode", () => {
    const navigate = vi.fn();
    render(<VirtualOffice state={mockState} navigate={navigate} />);
    const matrixBtn = screen.getByRole("button", { name: /25-Dept Matrix/i });
    fireEvent.click(matrixBtn);

    const engBtn = screen.getByRole("button", { name: "Engineering" });
    fireEvent.click(engBtn);
    expect(screen.getByText("Software Development")).toBeInTheDocument();
    expect(screen.getByText("AI & Machine Learning")).toBeInTheDocument();
    expect(screen.queryByText("Performance Marketing / Boosting")).not.toBeInTheDocument();
  });

  it("opens department drawer upon clicking an isometric agent desk in 3D studio", () => {
    const navigate = vi.fn();
    render(<VirtualOffice state={mockState} navigate={navigate} />);
    const scoutBadge = screen.getByText("Scout");
    fireEvent.click(scoutBadge);
    expect(screen.getAllByText(/Freelancing & Marketplace Acquisition/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Marketplace Acquisition Lead/i)).toBeInTheDocument();
  });

  it("displays Zero-Trust Financial Gatekeeper notice on financial desk click", () => {
    const navigate = vi.fn();
    render(<VirtualOffice state={mockState} navigate={navigate} />);
    const financeBadge = screen.getByText("Gatekeeper");
    fireEvent.click(financeBadge);
    expect(screen.getByText(/Zero-Trust Financial Gatekeeper Active/i)).toBeInTheDocument();
    expect(screen.getByText(/Every single charge requires CEO Adib's explicit/i)).toBeInTheDocument();
  });

  it("distinguishes current blocked workers from cumulative approval-gated work", async () => {
    vi.spyOn(api, "getEnterpriseWorkers").mockResolvedValue({
      department_count: 2,
      runtime: "bounded_persisted_workers",
      workers: [
        {
          worker_id: "worker-1",
          department_id: 1,
          name: "Executive Management",
          category: "Executive",
          mandate: "Coordinate priorities.",
          room: "Approval",
          capability: "bounded",
          approval_required: false,
          status: "idle",
          completed_count: 2,
          blocked_count: 3,
          failed_count: 0,
          last_heartbeat: "2026-11-01T10:00:00Z",
          started_at: "2026-11-01T09:00:00Z",
          updated_at: "2026-11-01T10:00:00Z",
        },
        {
          worker_id: "worker-2",
          department_id: 2,
          name: "Software Development",
          category: "Engineering",
          mandate: "Build safely.",
          room: "Engineering",
          capability: "bounded",
          approval_required: true,
          status: "blocked",
          completed_count: 1,
          blocked_count: 1,
          failed_count: 0,
          last_heartbeat: "2026-11-01T10:00:00Z",
          started_at: "2026-11-01T09:00:00Z",
          updated_at: "2026-11-01T10:00:00Z",
        },
      ],
    });
    vi.spyOn(api, "getEnterpriseWork").mockResolvedValue({ work: [] });
    vi.spyOn(api, "getEnterpriseHandoffs").mockResolvedValue({ handoffs: [] });

    const navigate = vi.fn();
    render(<VirtualOffice state={mockState} navigate={navigate} />);

    await waitFor(() => {
      expect(screen.getByText(/1 currently blocked · 4 approval-gated total · 3 completed/i)).toBeInTheDocument();
    });
  });
});
