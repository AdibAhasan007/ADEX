import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Career } from "../src/views/LocalFiles";
import { api } from "../src/api";

describe("Career Lead Hunter & Proposal Studio", () => {
  it("switches to Proposal Studio, analyzes RFP fit, and generates winning proposal", async () => {
    const user = userEvent.setup();

    vi.spyOn(api, "analyzeJobLead").mockResolvedValue({
      status: "success",
      analysis: {
        score: 92,
        readiness: "High Match (Prime Opportunity)",
        matched_skills: ["Python", "FastAPI", "React", "Docker"],
        gap_skills: [],
        required_skills: ["Python", "FastAPI", "React", "Docker"],
        candidate_skills: ["Python", "FastAPI", "React", "Docker"],
        fit_rationale: "Strong strategic fit (92%) with client requirements.",
      },
    });

    vi.spyOn(api, "generateCareerProposal").mockResolvedValue({
      status: "success",
      proposal: {
        job_title: "Enterprise AI Operations Dashboard",
        company_name: "Apex Global Solutions",
        match_score: 92,
        readiness: "High Match (Prime Opportunity)",
        matched_skills: ["Python", "FastAPI", "React", "Docker"],
        gap_skills: [],
        fit_rationale: "Strong strategic fit (92%) with client requirements.",
        estimated_timeline: "3 Weeks",
        estimated_quote: "$4,500",
        proposal_markdown: "# Executive Project Proposal: Enterprise AI Operations Dashboard\n\nTailored proposal for Apex Global Solutions.",
        language: "en",
        generated_by: "gemini_cloud_router",
      },
    });

    render(<Career onSetup={vi.fn()} />);

    // 1. Switch tab to B2B Lead Hunter & Proposal Studio
    const studioTab = screen.getByRole("button", {
      name: /B2B Lead Hunter & Winning Proposal Studio/i,
    });
    await user.click(studioTab);

    expect(screen.getByText("Client RFP & Job Intake")).toBeInTheDocument();

    // 2. Click preset example: AI Dashboard
    const presetBtn = screen.getByRole("button", {
      name: /AI Dashboard/i,
    });
    await user.click(presetBtn);

    expect(screen.getByDisplayValue("Apex Global Solutions")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Enterprise AI Operations Dashboard")).toBeInTheDocument();

    // 3. Click Analyze Fit & Skills
    const analyzeBtn = screen.getByRole("button", {
      name: /Analyze Fit & Skills/i,
    });
    await user.click(analyzeBtn);

    expect(await screen.findByText("92% MATCH")).toBeInTheDocument();
    expect(screen.getByText("High Match (Prime Opportunity)")).toBeInTheDocument();
    expect(screen.getByText("✓ Python")).toBeInTheDocument();
    expect(screen.getByText("✓ FastAPI")).toBeInTheDocument();

    // 4. Click Generate Winning Proposal
    const generateBtn = screen.getByRole("button", {
      name: /Generate Winning Proposal/i,
    });
    await user.click(generateBtn);

    expect(await screen.findByText(/Tailored proposal for Apex Global Solutions/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Copy Proposal/i })).toBeInTheDocument();
    expect(screen.getByText("$4,500")).toBeInTheDocument();
  });
});

