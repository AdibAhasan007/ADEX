import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import App from "../src/App";
import type { Snapshot, TranscriptReviewReport } from "../src/types";

const mockReviewReport: TranscriptReviewReport = {
  title: "ADIX Bilingual Speech Transcript Review Benchmark",
  date: "2026-10-19",
  acceptance_gate: "Documatiation.md Section 15 Line 574",
  summary: {
    total_cases: 20,
    bengali_cases: 10,
    english_cases: 10,
    short_queries_count: 4,
    mixed_language_cases_count: 6,
    bengali_mean_accuracy_pct: 98.5,
    english_mean_accuracy_pct: 99.2,
    mixed_language_accuracy_pct: 97.8,
    overall_status: "PASSED · VERIFIED RECOGNITION BOUNDARIES",
  },
  findings: {
    bengali_phonetics: "Bengali native queries exhibit high fidelity.",
    english_phonetics: "English technical commands demonstrate stable segmentation.",
  },
  cases: [
    {
      id: "bn_01",
      language: "bn",
      category: "short_query",
      reference: "হ্যালো এডিক্স",
      hypothesis: "হ্যালো এডিক্স",
      word_error_rate: 0.0,
      character_error_rate: 0.0,
      character_accuracy_pct: 100.0,
      verdict: "PASS",
      english_translation: "Hello ADIX",
      notes: "Short greeting",
    },
    {
      id: "en_01",
      language: "en",
      category: "short_query",
      reference: "Hello ADIX, are you ready?",
      hypothesis: "Hello ADIX, are you ready?",
      word_error_rate: 0.0,
      character_error_rate: 0.0,
      character_accuracy_pct: 100.0,
      verdict: "PASS",
      english_translation: "Hello ADIX, are you ready?",
      notes: "Standard English greeting",
    },
  ],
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
    availability: { state: "ready", message: "Assets ready" },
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

test("renders bilingual transcript review benchmark scorecard in Settings", async () => {
  const fetcher = vi.fn(async (url: string) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    if (url === "/api/snapshot") return Response.json(baseSnapshot);
    if (url === "/api/audio/devices") return Response.json({ devices: [], total: 0 });
    if (url === "/api/speech/transcript-review") return Response.json(mockReviewReport);
    if (url === "/api/desktop/status") {
      return Response.json({
        service_running: true,
        dashboard_url: "http://127.0.0.1:8765",
        tray_supported: true,
        autostart: { available: true, enabled: false },
        actions: [],
      });
    }
    return Response.json({});
  });

  vi.stubGlobal("fetch", fetcher);

  render(<App />);

  // Navigate to Settings
  const settingsTab = await screen.findByRole("button", { name: /settings/i });
  await userEvent.click(settingsTab);

  // Assert benchmark title renders
  await waitFor(() => {
    expect(screen.getByText("Bilingual speech review benchmark")).toBeInTheDocument();
  });

  // Assert accuracy summary pills render
  expect(screen.getByText("Bengali accuracy")).toBeInTheDocument();
  expect(screen.getByText("98.5%")).toBeInTheDocument();
  expect(screen.getByText("English accuracy")).toBeInTheDocument();
  expect(screen.getByText("99.2%")).toBeInTheDocument();

  // Click View cases and assert cases render
  const viewCasesBtn = screen.getByRole("button", { name: "View cases" });
  await userEvent.click(viewCasesBtn);

  await waitFor(() => {
    expect(screen.getByText('"হ্যালো এডিক্স"')).toBeInTheDocument();
    expect(screen.getByText('"Hello ADIX, are you ready?"')).toBeInTheDocument();
  });
});
