import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import type { ConversationMessage, Snapshot } from "../src/types";

const enrolledSnapshot: Snapshot = {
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
    state: "ready",
    capturing: true,
    owner_enrolled: true,
    reason: "Owner voice profile verified.",
  },
  tasks: [],
  conversation: [],
  speech: {
    availability: { state: "ready", message: "Speech is ready" },
    check: { state: "passed", stage: "Ready", results: [] },
  },
  owner_profile: {
    enrolled: true,
    enrolled_at: "2026-10-19T10:00:00Z",
    sample_count: 4,
    languages: ["bn", "en"],
    version: 1,
  },
};

const sampleConversation: ConversationMessage[] = [
  {
    id: "msg-owner-1",
    role: "owner",
    text: "নমস্কার, আজকের কাজ কি?",
    language: "bn",
    verified: true,
    created_at: "2026-10-19T10:30:00Z",
  },
  {
    id: "msg-asst-1",
    role: "assistant",
    text: "আজকের কোনো শিডিউল করা কাজ নেই।",
    language: "bn",
    audio_url: "/api/conversation/audio/msg-asst-1",
    created_at: "2026-10-19T10:30:02Z",
  },
];

afterEach(() => {
  vi.unstubAllGlobals();
});

test("Push-to-Talk button is disabled when owner voice is not enrolled", async () => {
  const notEnrolledSnapshot: Snapshot = {
    ...enrolledSnapshot,
    voice: {
      state: "setup_needed",
      capturing: false,
      owner_enrolled: false,
      reason: "Owner verification is not configured.",
    },
    owner_profile: {
      enrolled: false,
      enrolled_at: null,
      sample_count: 0,
      languages: [],
      version: 1,
    },
  };

  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/session") return Response.json({ token: "test-token" });
      if (url === "/api/diagnostics")
        return Response.json({
          os: "Windows 11",
          ram_gb: 16,
          ram_available_gb: 8,
          python: "3.12",
          gpu: null,
          tools: {},
          ollama: { state: "ready", models: [] },
          voice: {},
          checked_at: "2026-10-19T10:00:00Z",
        });
      return Response.json(notEnrolledSnapshot);
    }),
  );

  render(<App />);

  const pttBtn = await screen.findByRole("button", {
    name: "Push to talk requires voice enrollment",
  });
  expect(pttBtn).toBeDisabled();
});

test("Push-to-Talk is enabled when enrolled, triggers voice interaction and renders turns", async () => {
  let serverConversation: ConversationMessage[] = [];
  const user = userEvent.setup();

  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, _init?: RequestInit) => {
      if (url === "/api/session") return Response.json({ token: "test-token" });
      if (url === "/api/diagnostics")
        return Response.json({
          os: "Windows 11",
          ram_gb: 16,
          ram_available_gb: 8,
          python: "3.12",
          gpu: null,
          tools: {},
          ollama: { state: "ready", models: [] },
          voice: {},
          checked_at: "2026-10-19T10:00:00Z",
        });
      if (url === "/api/voice/interaction") {
        const ownerMsg: ConversationMessage = {
          id: "req-123",
          role: "owner",
          text: "Open workspace notes",
          language: "en",
          verified: true,
          created_at: new Date().toISOString(),
        };
        const asstMsg: ConversationMessage = {
          id: "resp-123",
          role: "assistant",
          text: "Opening workspace notes for you, Adib.",
          language: "en",
          audio_url: "/api/conversation/audio/resp-123",
          created_at: new Date().toISOString(),
        };
        serverConversation = [ownerMsg, asstMsg];
        return Response.json({
          verified: true,
          decision: "allow",
          language: "en",
          dictating: false,
          duration_s: 1.2,
          owner_message: ownerMsg,
          assistant_message: asstMsg,
        });
      }
      if (url === "/api/conversation/playback") {
        return Response.json({ half_duplex_muted: true });
      }
      return Response.json({
        ...enrolledSnapshot,
        conversation: serverConversation,
      });
    }),
  );

  render(<App />);

  const pttBtn = await screen.findByRole("button", {
    name: "Push to talk",
  });
  expect(pttBtn).toBeEnabled();

  // Trigger push-to-talk via click
  await user.click(pttBtn);

  // Wait for conversation messages to appear in the dashboard
  expect(await screen.findByText("Open workspace notes")).toBeInTheDocument();
  expect(
    screen.getByText("Opening workspace notes for you, Adib."),
  ).toBeInTheDocument();
  expect(screen.getByText("VERIFIED OWNER")).toBeInTheDocument();
});

test("renders conversation history with audio playback and clears conversation", async () => {
  let currentSnapshot = {
    ...enrolledSnapshot,
    conversation: [...sampleConversation],
  };
  let deleteCalled = false;
  const user = userEvent.setup();

  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/session") return Response.json({ token: "test-token" });
      if (url === "/api/diagnostics")
        return Response.json({
          os: "Windows 11",
          ram_gb: 16,
          ram_available_gb: 8,
          python: "3.12",
          gpu: null,
          tools: {},
          ollama: { state: "ready", models: [] },
          voice: {},
          checked_at: "2026-10-19T10:00:00Z",
        });
      if (url === "/api/conversation" && init?.method === "DELETE") {
        deleteCalled = true;
        currentSnapshot.conversation = [];
        return Response.json({ cleared: true });
      }
      return Response.json(currentSnapshot);
    }),
  );

  render(<App />);

  // Check that the existing conversation turns are rendered
  expect(
    await screen.findByText("নমস্কার, আজকের কাজ কি?"),
  ).toBeInTheDocument();
  expect(
    screen.getByText("আজকের কোনো শিডিউল করা কাজ নেই।"),
  ).toBeInTheDocument();
  expect(screen.getByText("2 TURNS")).toBeInTheDocument();

  // Play audio button is rendered for assistant turn
  const playBtn = screen.getByRole("button", { name: "Play audio response" });
  expect(playBtn).toBeInTheDocument();

  // Clear conversation button
  const clearBtn = screen.getByRole("button", {
    name: "Clear conversation history",
  });
  await user.click(clearBtn);

  await waitFor(() => {
    expect(deleteCalled).toBe(true);
    expect(
      screen.getByText(
        "Once your voice is set up, your verified requests and ADIX responses will appear here.",
      ),
    ).toBeInTheDocument();
  });
});
