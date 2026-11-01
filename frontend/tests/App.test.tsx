import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";

const snapshot = {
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
    state: "setup_needed",
    capturing: false,
    owner_enrolled: false,
    reason: "Not configured",
  },
  tasks: [],
  conversation: [],
};
function serveApi(speechState = "not_run", language = "auto") {
  let settings = { ...snapshot.settings, language };
  const speech = {
    availability: { state: "setup_needed", message: "Run speech setup" },
    check: { state: speechState, stage: "No samples", results: [] },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/session") return Response.json({ token: "test-token" });
      if (url === "/api/speech/status") return Response.json(speech);
      if (url === "/api/diagnostics")
        return Response.json({
          os: "Windows 11",
          ram_gb: 16,
          ram_available_gb: 8,
          python: "3.12",
          gpu: null,
          tools: {},
          ollama: { state: "unavailable", models: [] },
          voice: {},
          checked_at: "2026-10-16T00:00:00Z",
        });
      if (url === "/api/settings") {
        expect(new Headers(init?.headers).get("X-Adix-Token")).toBe(
          "test-token",
        );
        settings = { ...settings, ...JSON.parse(init?.body as string) };
        return Response.json(settings);
      }
      return Response.json({ ...snapshot, settings, speech });
    }),
  );
}
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

test("ADEX energy core starts by default while legacy appearance preferences remain preserved", async () => {
  serveApi();
  localStorage.setItem("adix.visual-mode.v1", "female");
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  await user.click(screen.getByRole("button", { name: "Appearance & Animations" }));
  expect(screen.queryByRole("button", { name: "Female 3D Hologram" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Assistant" }));
  expect(screen.getByRole("region", { name: "ADEX live energy Core" })).toHaveAttribute("data-persona", "adex");
  expect(localStorage.getItem("adix.visual-mode.v1")).toBe("female");
});

test("disconnected service never appears voice ready or shows fabricated tasks", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(await screen.findByText("Backend offline")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: "Microphone unavailable" }),
  ).toBeDisabled();
});

test("navigation keeps command input locked and shows real empty project targets", async () => {
  serveApi();
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Projects" }));
  expect(screen.getByRole("heading", { name: "Projects" })).toBeInTheDocument();
  await user.click(screen.getByRole("tab", { name: "iOS" }));
  expect(screen.getByText("SwiftPM + xtool")).toBeInTheDocument();
  expect(screen.getByText("No projects yet")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});

test("response languages offer only automatic, Bengali and English choices", async () => {
  serveApi();
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  const options = within(
    screen.getByRole("combobox", { name: "Response language" }),
  ).getAllByRole("option");
  expect(options.map((option) => (option as HTMLOptionElement).value)).toEqual([
    "auto",
    "bn",
    "en",
  ]);
  expect(
    screen.queryByRole("option", { name: "हिन्दी" }),
  ).not.toBeInTheDocument();
});

test.each([
  { initial: "auto", selected: "bn" },
  { initial: "auto", selected: "en" },
  { initial: "bn", selected: "auto" },
])(
  "$selected language preference is saved through the local API and survives view changes",
  async ({ initial, selected }) => {
    serveApi("not_run", initial);
    const user = userEvent.setup();
    render(<App />);
    await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
    await user.click(screen.getByRole("button", { name: "Settings" }));
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Response language" }),
      selected,
    );
    await waitFor(() =>
      expect(
        screen.getByRole("combobox", { name: "Response language" }),
      ).toHaveValue(selected),
    );
    await user.click(screen.getByRole("button", { name: "Assistant" }));
    await user.click(screen.getByRole("button", { name: "Settings" }));
    expect(
      screen.getByRole("combobox", { name: "Response language" }),
    ).toHaveValue(selected);
  },
);

test("failed save preserves the confirmed preference and exposes the error", async () => {
  serveApi();
  const original = globalThis.fetch;
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
    url === "/api/settings"
      ? Promise.resolve(
          Response.json({ detail: "Save failed" }, { status: 500 }),
        )
      : original(url, init),
  );
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  await user.selectOptions(
    screen.getByRole("combobox", { name: "Response language" }),
    "en",
  );
  expect(await screen.findByRole("alert")).toHaveTextContent("Save failed");
  expect(
    screen.getByRole("combobox", { name: "Response language" }),
  ).toHaveValue("auto");
});

test("selected voice profile saves through the API and survives navigation", async () => {
  serveApi();
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  const selector = screen.getByRole("combobox", { name: "Voice profile" });
  expect(selector).toHaveValue("male");
  await user.selectOptions(selector, "female");
  await waitFor(() => expect(selector).toHaveValue("female"));
  await user.click(screen.getByRole("button", { name: "Assistant" }));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  expect(screen.getByRole("combobox", { name: "Voice profile" })).toHaveValue(
    "female",
  );
  expect(
    screen.getByRole("option", { name: /Heart.*Rashmi/ }),
  ).toBeInTheDocument();
});

test("voice profile cannot change while another preference save is pending", async () => {
  serveApi();
  const original = globalThis.fetch;
  let finishSave!: (response: Response) => void;
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
    url === "/api/settings"
      ? new Promise<Response>((resolve) => {
          finishSave = resolve;
        })
      : original(url, init),
  );
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  const selector = screen.getByRole("combobox", { name: "Voice profile" });
  expect(selector).toBeEnabled();
  await user.selectOptions(
    screen.getByRole("combobox", { name: "Response language" }),
    "bn",
  );
  expect(selector).toBeDisabled();
  await user.selectOptions(selector, "female");
  expect(selector).toHaveValue("male");
  finishSave(Response.json({ ...snapshot.settings, language: "bn" }));
  await waitFor(() => expect(selector).toBeEnabled());
});

test("voice profile stays locked while the speech check is running", async () => {
  serveApi("running");
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getAllByText("VOICE UNAVAILABLE").length).toBeGreaterThan(0));
  await user.click(screen.getByRole("button", { name: "Settings" }));
  const selector = screen.getByRole("combobox", { name: "Voice profile" });
  expect(selector).toBeDisabled();
  await user.selectOptions(selector, "female");
  expect(selector).toHaveValue("male");
});

test("voice profile stays locked when the backend is disconnected", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  const user = userEvent.setup();
  render(<App />);
  await screen.findByText("Backend offline");
  await user.click(screen.getByRole("button", { name: "Settings" }));
  const selector = screen.getByRole("combobox", { name: "Voice profile" });
  expect(selector).toBeDisabled();
  await user.selectOptions(selector, "female");
  expect(selector).toHaveValue("male");
});
