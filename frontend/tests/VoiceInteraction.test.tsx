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

test("camera introduction keeps keyboard focus inside and restores its trigger without capture", async () => {
  const capture = vi.fn();
  vi.stubGlobal("navigator", { ...navigator, mediaDevices: { getUserMedia: capture } });
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    return Response.json({ ...enrolledSnapshot, voice: { ...enrolledSnapshot.voice, capturing: false, command_authorization_ready: true } });
  }));
  const user = userEvent.setup();
  render(<App />);
  const trigger = await screen.findByRole("button", { name: "Camera" });
  await waitFor(() => expect(trigger).toBeEnabled());
  await user.click(trigger);
  const close = screen.getByRole("button", { name: "Close camera setup" });
  expect(close).toHaveFocus();
  await user.keyboard("{Shift>}{Tab}{/Shift}");
  expect(screen.getByRole("button", { name: "Start camera preview" })).toHaveFocus();
  await user.keyboard("{Tab}");
  expect(close).toHaveFocus();
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("dialog", { name: "Camera & visual understanding" })).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
  expect(capture).not.toHaveBeenCalled();
});

test.each(["Memory", "Skills"])("%s module opens a keyboard-dismissible dialog", async name => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    if (url === "/api/memory/core" || url === "/api/skills/custom") return Response.json([]);
    return Response.json(enrolledSnapshot);
  }));
  const user = userEvent.setup();
  render(<App />);
  const trigger = await screen.findByRole("button", { name });
  await user.click(trigger);
  const dialog = screen.getByRole("dialog", { name: name === "Memory" ? "Core Memory" : "Skills" });
  expect(dialog).toContainElement(document.activeElement as HTMLElement);
  await user.keyboard("{Escape}");
  expect(dialog).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});

test("Push-to-Talk remains available when owner voice is not enrolled", async () => {
  const notEnrolledSnapshot: Snapshot = {
    ...enrolledSnapshot,
    voice: {
      state: "ready",
      capturing: false,
      owner_enrolled: false,
      command_authorization_ready: true,
      reason: "Voice commands are available to all speakers.",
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
    name: "Push to talk",
  });
  expect(pttBtn).toBeEnabled();
});

test("missing microphone capture never fabricates a voice interaction", async () => {
  const user = userEvent.setup();
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    return Response.json({
      ...enrolledSnapshot,
      voice: { ...enrolledSnapshot.voice, command_authorization_ready: true },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);
  const ptt = await screen.findByRole("button", { name: "Push to talk" });
  expect(ptt).toBeEnabled();
  await user.click(ptt);
  expect(fetchMock.mock.calls.some(([url]) => url === "/api/voice/interaction")).toBe(false);
  expect(await screen.findByText(/Microphone capture is unavailable/)).toBeInTheDocument();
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

  // Conversation remains available in its contextual drawer.
  await user.click(await screen.findByRole("button", { name: /Conversation/ }));
  expect(
    await screen.findByText("নমস্কার, আজকের কাজ কি?"),
  ).toBeInTheDocument();
  expect(
    screen.getByText("আজকের কোনো শিডিউল করা কাজ নেই।"),
  ).toBeInTheDocument();
  expect(screen.getByText("2 messages")).toBeInTheDocument();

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
        "Your requests and responses will appear here after a conversation.",
      ),
    ).toBeInTheDocument();
  });
});

test("sends Conversation-panel text to the active persona", async () => {
  const response = {
    verified: true,
    decision: "allow" as const,
    language: "en" as const,
    dictating: false,
    duration_s: 0.4,
    owner_message: {
      id: "typed-owner",
      role: "owner" as const,
      text: "What is my next task?",
      language: "en" as const,
      verified: true,
    },
    assistant_message: {
      role: "assistant" as const,
      text: "MIMI will speak this answer.",
      language: "en" as const,
      audio_url: "",
    },
    persona: {
      active: "mimi" as const,
      name: "MIMI" as const,
      gender: "female" as const,
      voice: { en: "af_heart", bn: "Rashmi" },
      state: "ready" as const,
      message: "MIMI is ready.",
    },
  };
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    void init;
    if (url === "/api/session") return Response.json({ token: "test-token" });
    if (url === "/api/voice/interaction") return Response.json(response);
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
    return Response.json({
      ...enrolledSnapshot,
      persona: response.persona,
      conversation: [],
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();

  render(<App />);
  await user.click(await screen.findByRole("button", { name: /Conversation/ }));
  const input = await screen.findByRole("textbox", { name: "Message MIMI" });
  await user.type(input, "What is my next task?");
  await user.click(screen.getByRole("button", { name: "Send to MIMI" }));

  await waitFor(() => {
    expect(fetchMock.mock.calls.some(([url, request]) =>
      url === "/api/voice/interaction" &&
      (request as RequestInit)?.body?.toString().includes("What is my next task?"),
    )).toBe(true);
  });
  expect(await screen.findByText("MIMI will speak this answer.")).toBeInTheDocument();
});

test("progressively syncs the active persona response while audio plays", async () => {
  const response = {
    verified: true,
    decision: "allow" as const,
    language: "en" as const,
    dictating: false,
    duration_s: 2,
    owner_message: {
      id: "sync-owner",
      role: "owner" as const,
      text: "Tell me a short update.",
      language: "en" as const,
      verified: true,
    },
    assistant_message: {
      id: "sync-assistant",
      role: "assistant" as const,
      text: "First part, then the rest of the spoken answer.",
      language: "en" as const,
      audio_url: "/api/conversation/audio/sync-assistant",
    },
  };
  const audioInstances: Array<{
    currentTime: number;
    duration: number;
    ontimeupdate: (() => void) | null;
    onended: (() => void) | null;
    onerror: ((event: unknown) => void) | null;
    play: ReturnType<typeof vi.fn>;
    pause: ReturnType<typeof vi.fn>;
  }> = [];
  class MockAudio {
    currentTime = 0;
    duration = 10;
    ontimeupdate: (() => void) | null = null;
    onended: (() => void) | null = null;
    onerror: ((event: unknown) => void) | null = null;
    play = vi.fn(() => Promise.resolve());
    pause = vi.fn();

    constructor() {
      const audio = this as typeof this;
      audioInstances.push(audio);
    }
  }
  vi.stubGlobal("Audio", MockAudio);
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    if (url === "/api/voice/interaction") return Response.json(response);
    return Response.json({
      ...enrolledSnapshot,
      conversation: [],
    });
  }));
  const user = userEvent.setup();

  render(<App />);
  await user.click(await screen.findByRole("button", { name: /Conversation/ }));
  await user.type(await screen.findByRole("textbox", { name: "Message ADEX" }), "Tell me a short update.");
  await user.click(screen.getByRole("button", { name: "Send to ADEX" }));

  const speaking = await screen.findByRole("status", {
    name: "Speaking response from ADEX",
  });
  expect(speaking).toHaveTextContent("SPEAKING 0%");
  expect(audioInstances).toHaveLength(1);

  audioInstances[0].currentTime = 5;
  audioInstances[0].ontimeupdate?.();
  await waitFor(() => expect(speaking).toHaveTextContent("SPEAKING 50%"));
  expect(screen.getByText(/First part, then/)).toBeInTheDocument();

  audioInstances[0].onended?.();
  await waitFor(() => {
    expect(screen.queryByRole("status", { name: "Speaking response from ADEX" })).not.toBeInTheDocument();
    expect(screen.getByText("First part, then the rest of the spoken answer.")).toBeInTheDocument();
  });
});
