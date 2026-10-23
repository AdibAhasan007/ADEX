import {
  act,
  render,
  renderHook,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import { api } from "../src/api";
import { useAdix } from "../src/useAdix";
import type { OwnerIdentity, Snapshot } from "../src/types";

const identity: OwnerIdentity = {
  available: true,
  state: "not_checked",
  message: "Windows identity has not been checked.",
};
const snapshot = {
  version: "0.3.0",
  mode: "local",
  settings: {
    language: "auto" as const,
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
};
function serveOwner(
  initial: OwnerIdentity | null = identity,
  startError = false,
) {
  let current = initial ?? undefined;
  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/session") return Response.json({ token: "test-token" });
    if (url === "/api/owner/identity/check") {
      expect(init?.method).toBe("POST");
      expect(JSON.parse(init?.body as string)).toEqual({});
      expect(new Headers(init?.headers).get("X-Adix-Token")).toBe("test-token");
      if (startError) throw new Error("Identity service unavailable");
      current = {
        ...identity,
        state: "checking",
        message: "Complete the Windows dialog.",
      };
      return Response.json(current, { status: 202 });
    }
    if (url === "/api/control") {
      current = {
        ...identity,
        state: "cancelled",
        message: "Windows identity check cancelled.",
      };
      return Response.json({
        capturing: false,
        message: "Identity check stopped",
      });
    }
    if (url === "/api/diagnostics")
      return Response.json({
        tools: {},
        ollama: { state: "unavailable", models: [] },
      });
    if (url === "/api/ai/status")
      return Response.json({
        availability: {
          state: "unchecked",
          model: "local",
          message: "Not checked",
        },
        runtime: "not_started",
        check: { state: "not_run", stage: "Not run", results: [] },
      });
    if (url === "/api/speech/status")
      return Response.json({
        availability: { state: "unchecked", message: "Not checked" },
        check: { state: "not_run", stage: "Not run", results: [] },
      });
    return Response.json({ ...snapshot, owner_identity: current });
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
async function openOwner() {
  const user = userEvent.setup();
  render(<App />);
  await screen.findByText("Set up your voice");
  await user.click(screen.getByRole("button", { name: "Settings" }));
  await user.click(screen.getByRole("button", { name: "Owner profile" }));
  return user;
}
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

test("identity check starts through a fixed authenticated API while Stop remains usable", async () => {
  const fetcher = serveOwner();
  const user = await openOwner();
  await user.click(
    screen.getByRole("button", { name: "Verify Windows identity" }),
  );
  expect(
    await screen.findByText("Complete the Windows dialog."),
  ).toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: "Checking Windows identity…" }),
  ).toBeDisabled();
  const stop = screen.getByRole("button", { name: "Stop" });
  await waitFor(() => expect(stop).toBeEnabled());
  expect(
    fetcher.mock.calls.some(([url]) => url === "/api/owner/identity/check"),
  ).toBe(true);
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(
    screen.getByText(/native Windows password dialog/),
  ).toBeInTheDocument();
  await user.click(stop);
  expect(
    await screen.findByText("Windows identity check cancelled."),
  ).toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: "Microphone unavailable" }),
  ).toBeDisabled();
});

test.each<Pick<OwnerIdentity, "state" | "message">>([
  { state: "failed", message: "Windows credentials could not be verified." },
  { state: "cancelled", message: "Windows identity check cancelled." },
  {
    state: "verified",
    message: "Current Windows account checked temporarily.",
  },
  { state: "expired", message: "The temporary check has expired." },
])(
  "$state identity status never enables enrollment or microphone commands",
  async (value) => {
    serveOwner({ ...identity, ...value });
    await openOwner();
    expect(screen.getByText(value.message)).toBeInTheDocument();
    expect(screen.getByText("Voice profile not enrolled")).toBeInTheDocument();
    expect(
      screen.getByText(/informational setup check only/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Microphone unavailable" }),
    ).toBeDisabled();
    expect(
      screen.queryByRole("button", { name: /record|enroll/i }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  },
);

test("a missing identity capability is unavailable rather than assumed ready", async () => {
  serveOwner(null);
  await openOwner();
  expect(
    screen.getByRole("button", { name: "Verify Windows identity" }),
  ).toBeDisabled();
  expect(
    screen.getByText("Windows identity check unavailable."),
  ).toBeInTheDocument();
});

test("a failed start exposes the network error and leaves checking retryable", async () => {
  serveOwner(identity, true);
  const user = await openOwner();
  await user.click(
    screen.getByRole("button", { name: "Verify Windows identity" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Identity service unavailable",
  );
  expect(
    screen.getByRole("button", { name: "Verify Windows identity" }),
  ).toBeEnabled();
  expect(
    screen.getByRole("button", { name: "Microphone unavailable" }),
  ).toBeDisabled();
});

test("disconnected backend keeps the identity check disabled", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  const user = userEvent.setup();
  render(<App />);
  await screen.findByText("Backend offline");
  await user.click(screen.getByRole("button", { name: "Settings" }));
  await user.click(screen.getByRole("button", { name: "Owner profile" }));
  expect(
    screen.getByRole("button", { name: "Verify Windows identity" }),
  ).toBeDisabled();
});

test("a snapshot started before checking cannot overwrite checking and later polling supplies the result", async () => {
  vi.useFakeTimers();
  const initial: Snapshot & { owner_identity: OwnerIdentity } = {
    ...snapshot,
    owner_identity: identity,
  };
  let finishOldPoll!: (value: typeof initial) => void;
  let current = initial;
  vi.spyOn(api, "snapshot")
    .mockResolvedValueOnce(initial)
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finishOldPoll = resolve;
        }),
    )
    .mockImplementation(async () => current);
  vi.spyOn(api, "diagnostics").mockRejectedValue(new Error("No hardware"));
  vi.spyOn(api, "aiStatus").mockRejectedValue(new Error("No model"));
  vi.spyOn(api, "speechStatus").mockRejectedValue(new Error("No speech"));
  vi.spyOn(api, "checkOwnerIdentity").mockImplementation(async () => {
    current = {
      ...initial,
      owner_identity: {
        ...identity,
        state: "checking",
        message: "Complete the Windows dialog.",
      },
    };
    return current.owner_identity;
  });
  const { result } = renderHook(() => useAdix());
  await act(async () => {});
  await act(async () => {
    await vi.advanceTimersByTimeAsync(5000);
  });
  await act(async () => {
    await result.current.checkOwnerIdentity();
  });
  expect(result.current.snapshot?.owner_identity?.state).toBe("checking");
  expect(result.current.busy).toBe(false);
  await act(async () => {
    finishOldPoll(initial);
  });
  expect(result.current.snapshot?.owner_identity?.state).toBe("checking");
  current = {
    ...initial,
    owner_identity: {
      ...identity,
      state: "verified",
      message: "Current Windows account checked temporarily.",
    },
  };
  await act(async () => {
    await vi.advanceTimersByTimeAsync(5000);
  });
  expect(result.current.snapshot?.owner_identity?.state).toBe("verified");
  expect(result.current.snapshot?.voice.capturing).toBe(false);
  expect(result.current.snapshot?.voice.owner_enrolled).toBe(false);
});
