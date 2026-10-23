import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { AgentVisualization } from "../src/components/AgentVisualization";

const scene = vi.hoisted(() => ({
  setMode: vi.fn(),
  setActivity: vi.fn(),
  setReducedMotion: vi.fn(),
  setDuration: vi.fn(),
  dispose: vi.fn(),
  created: vi.fn(),
  fail: false,
}));
vi.mock("../src/visualization/ParticleScene", () => ({
  ParticleScene: class {
    setMode = scene.setMode;
    setActivity = scene.setActivity;
    setReducedMotion = scene.setReducedMotion;
    setDuration = scene.setDuration;
    dispose = scene.dispose;
    constructor(
      _host: HTMLElement,
      options: { onError?: (message: string) => void },
    ) {
      scene.created(options);
      if (scene.fail) throw new Error("WebGL unavailable");
    }
  },
}));

beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
  scene.fail = false;
});

afterEach(() => vi.unstubAllGlobals());

const props = {
  label: "VOICE READY",
  reduced: false,
  level: 0.15,
  state: "armed",
};

test("keeps the original core ring and lazily loads one reusable 3D scene", async () => {
  const user = userEvent.setup();
  const { container } = render(<AgentVisualization {...props} />);
  expect(container.querySelector(".ring-geometry")).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: "CORE" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  expect(scene.created).not.toHaveBeenCalled();
  await user.click(screen.getByRole("radio", { name: "FEMALE" }));
  await waitFor(() => expect(scene.setMode).toHaveBeenLastCalledWith("female"));
  await user.click(screen.getByRole("radio", { name: "MALE" }));
  await user.click(screen.getByRole("radio", { name: "CORE" }));
  expect(scene.setMode).toHaveBeenLastCalledWith("core");
  expect(scene.created).toHaveBeenCalledTimes(1);
  expect(container.querySelector(".ring-geometry")).toBeInTheDocument();
});

test("persists the visual choice across remounts and preserves it through agent states", async () => {
  const user = userEvent.setup();
  const view = render(<AgentVisualization {...props} />);
  await user.click(screen.getByRole("radio", { name: "FEMALE" }));
  await waitFor(() => expect(scene.setMode).toHaveBeenLastCalledWith("female"));
  view.rerender(
    <AgentVisualization {...props} state="listening" level={0.72} />,
  );
  expect(scene.setActivity).toHaveBeenLastCalledWith("listening", 0.72);
  view.rerender(
    <AgentVisualization {...props} state="speaking" level={0.38} />,
  );
  expect(scene.setActivity).toHaveBeenLastCalledWith("speaking", 0.38);
  expect(screen.getByRole("radio", { name: "FEMALE" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  view.unmount();
  expect(scene.dispose).toHaveBeenCalledTimes(1);
  render(<AgentVisualization {...props} />);
  expect(screen.getByRole("radio", { name: "FEMALE" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
});

test("supports keyboard switching, reduced motion, and rapid requests during scene loading", async () => {
  render(<AgentVisualization {...props} reduced />);
  const core = screen.getByRole("radio", { name: "CORE" });
  core.focus();
  fireEvent.keyDown(core, { key: "ArrowRight" });
  fireEvent.keyDown(screen.getByRole("radio", { name: "FEMALE" }), {
    key: "ArrowRight",
  });
  fireEvent.keyDown(screen.getByRole("radio", { name: "MALE" }), {
    key: "Home",
  });
  await userEvent.setup().click(screen.getByRole("radio", { name: "MALE" }));
  await waitFor(() => expect(scene.setMode).toHaveBeenLastCalledWith("male"));
  expect(scene.created).toHaveBeenCalledTimes(1);
  expect(scene.setReducedMotion).toHaveBeenLastCalledWith(true);
  expect(screen.getByRole("radio", { name: "MALE" })).toHaveFocus();
});

test("keeps CORE available when WebGL fails and ignores corrupt saved preferences", async () => {
  localStorage.setItem("adix.visual-mode.v1", "not-a-mode");
  scene.fail = true;
  const user = userEvent.setup();
  const { container } = render(<AgentVisualization {...props} />);
  expect(screen.getByRole("radio", { name: "CORE" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await user.click(screen.getByRole("radio", { name: "FEMALE" }));
  expect(
    await screen.findByText(/3D visualization unavailable/),
  ).toBeInTheDocument();
  expect(container.querySelector(".ring-geometry")).toBeInTheDocument();
  await user.click(screen.getByRole("radio", { name: "CORE" }));
  expect(screen.getByRole("radio", { name: "CORE" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
});

test("does not create a late renderer after leaving the dashboard", async () => {
  const { unmount } = render(<AgentVisualization {...props} />);
  fireEvent.click(screen.getByRole("radio", { name: "FEMALE" }));
  unmount();
  await act(async () => {
    await Promise.resolve();
  });
  expect(scene.created).not.toHaveBeenCalled();
});

test("recovers from context errors and applies updated transition duration", async () => {
  const user = userEvent.setup();
  const view = render(
    <AgentVisualization {...props} transitionDurationMs={900} />,
  );
  await user.click(screen.getByRole("radio", { name: "FEMALE" }));
  await waitFor(() => expect(scene.created).toHaveBeenCalledTimes(1));
  const options = scene.created.mock.calls[0][0] as {
    durationMs: number;
    onReady: () => void;
    onError: (message: string) => void;
  };
  expect(options.durationMs).toBe(900);
  act(() => options.onReady());
  expect(screen.queryByText("Preparing hologram…")).not.toBeInTheDocument();
  act(() => options.onError("context lost"));
  expect(screen.getByRole("button", { name: "Retry 3D" })).toBeInTheDocument();
  act(() => options.onReady());
  expect(
    screen.queryByRole("button", { name: "Retry 3D" }),
  ).not.toBeInTheDocument();
  view.rerender(<AgentVisualization {...props} transitionDurationMs={1450} />);
  expect(scene.setDuration).toHaveBeenLastCalledWith(1450);
  act(() => options.onError("permanent error"));
  await user.click(screen.getByRole("button", { name: "Retry 3D" }));
  await waitFor(() => expect(scene.created).toHaveBeenCalledTimes(2));
  expect(scene.dispose).toHaveBeenCalledTimes(1);
  expect(scene.created.mock.calls[1][0].durationMs).toBe(1450);
});

test("respects OS reduced motion without requiring the backend preference", async () => {
  const events = new EventTarget();
  const query = {
    matches: false,
    addEventListener: events.addEventListener.bind(events),
    removeEventListener: events.removeEventListener.bind(events),
  };
  vi.stubGlobal("matchMedia", () => query);
  const user = userEvent.setup();
  const view = render(<AgentVisualization {...props} />);
  await user.click(screen.getByRole("radio", { name: "FEMALE" }));
  await waitFor(() => expect(scene.created).toHaveBeenCalledTimes(1));
  act(() => {
    query.matches = true;
    events.dispatchEvent(new Event("change"));
  });
  expect(scene.setReducedMotion).toHaveBeenLastCalledWith(true);
  view.rerender(<AgentVisualization {...props} reduced />);
  act(() => {
    query.matches = false;
    events.dispatchEvent(new Event("change"));
  });
  expect(scene.setReducedMotion).toHaveBeenLastCalledWith(true);
});
