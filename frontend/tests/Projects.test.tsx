import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Projects } from "../src/views/Projects";
import { api } from "../src/api";
import type { BuilderProject, BuilderStatus } from "../src/types";

const mockStatus: BuilderStatus = {
  website: {
    ready: true,
    tools: { node: true, git: true },
    summary: "Node and Git detected.",
  },
  android: {
    ready: false,
    tools: { flutter: false, adb: true, java: true, android_sdk: false },
    missing: ["flutter", "android_sdk"],
    summary: "Missing prerequisites: flutter, android_sdk.",
  },
  ios: {
    ready: false,
    tools: { wsl: true, swift: false, xtool: false, apple_developer_team: false },
    missing: ["swift", "xtool", "apple_developer_team"],
    truthful_boundary: "Windows does not provide a native iOS simulator. Physical iOS device tethering and a valid Apple Developer Team profile are required.",
    summary: "Prerequisites incomplete.",
  },
};

const mockProjects: BuilderProject[] = [
  {
    project_id: "portfolio-web-site",
    target: "website",
    title: "Portfolio Site",
    created_at: "2026-10-19T10:00:00Z",
    files: ["index.html", "styles.css", "app.js", "manifest.json"],
    status: "ready",
    viewports: ["desktop", "tablet", "mobile"],
  },
  {
    project_id: "mobile-tasks-app",
    target: "android",
    title: "Mobile Tasks App",
    created_at: "2026-10-19T10:05:00Z",
    files: ["pubspec.yaml", "lib/main.dart", "manifest.json"],
    status: "ready",
  },
];

afterEach(() => {
  vi.restoreAllMocks();
});

test.each(["website", "game"] as const)("%s source files do not establish a runtime test", async target => {
  vi.spyOn(api, "getBuilderStatus").mockResolvedValue({ ...mockStatus, game: { ready: true, tools: { html5_canvas: true, web_audio: true, touch_controls: true } } });
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue([{ ...mockProjects[0], target }]);
  vi.spyOn(api, "getArtifactContent").mockResolvedValue({ path: "index.html", content: "<html>Public fixture</html>" });
  render(<Projects diagnostics={null} />);
  if (target === "game") await userEvent.setup().click(screen.getByRole("tab", { name: "Games" }));
  await screen.findByText("index.html");
  expect(screen.getByText("Runtime test").closest(".evidence-row")).toHaveTextContent("Not exercised");
  expect(screen.getByTitle("Live preview of Portfolio Site")).toHaveAttribute("sandbox", "allow-scripts");
});

test("Client briefs keeps unsaved session text across existing target tabs", async () => {
  vi.spyOn(api, "getBuilderStatus").mockResolvedValue(mockStatus);
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue([]);
  vi.spyOn(api, "agencyBriefs").mockResolvedValue({ items: [], next_cursor: null });
  const user = userEvent.setup();
  render(<Projects diagnostics={null} connected identityVerified />);
  await user.click(screen.getByRole("tab", { name: "Client briefs" }));
  const field = await screen.findByLabelText("Brief title");
  await user.type(field, "Unsaved public scope");
  await user.click(screen.getByRole("tab", { name: "Website" }));
  expect(await screen.findByText("No projects yet")).toBeInTheDocument();
  await user.click(screen.getByRole("tab", { name: "Client briefs" }));
  expect(await screen.findByLabelText("Brief title")).toHaveValue("Unsaved public scope");
  expect(screen.getByRole("tab", { name: "Android" })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "iOS" })).toBeInTheDocument();
});

test("renders projects workspace and displays empty state when target has no projects", async () => {
  vi.spyOn(api, "getBuilderStatus").mockResolvedValue(mockStatus);
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue([]);

  render(<Projects diagnostics={null} />);

  expect(screen.getByRole("heading", { name: "Projects" })).toBeInTheDocument();
  expect(await screen.findByText("No projects yet")).toBeInTheDocument();
  expect(screen.getByText("No source files yet")).toBeInTheDocument();
});

test("renders website project with live preview iframe and viewport controls", async () => {
  vi.spyOn(api, "getBuilderStatus").mockResolvedValue(mockStatus);
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue(mockProjects);
  vi.spyOn(api, "getArtifactContent").mockResolvedValue({
    path: "index.html",
    content: "<html><body><h1>Portfolio Site</h1></body></html>",
  });

  const user = userEvent.setup();
  render(<Projects diagnostics={null} />);

  // Should load files in rail
  expect(await screen.findByText("index.html")).toBeInTheDocument();
  expect(screen.getByText("styles.css")).toBeInTheDocument();
  expect(screen.getByText("app.js")).toBeInTheDocument();

  // Live preview iframe is rendered by default
  const iframe = screen.getByTitle("Live preview of Portfolio Site");
  expect(iframe).toBeInTheDocument();
  expect(iframe).toHaveAttribute("src", "/api/builders/preview/portfolio-web-site");

  // Viewport switcher buttons
  const tabletBtn = screen.getByRole("button", { name: "Tablet viewport" });
  const mobileBtn = screen.getByRole("button", { name: "Mobile viewport" });
  const desktopBtn = screen.getByRole("button", { name: "Desktop viewport" });

  expect(tabletBtn).toBeInTheDocument();
  expect(mobileBtn).toBeInTheDocument();
  expect(desktopBtn).toBeInTheDocument();

  // Switch to tablet viewport
  await user.click(tabletBtn);
  const viewportContainer = iframe.parentElement;
  expect(viewportContainer).toHaveClass("tablet");

  // Switch to mobile viewport
  await user.click(mobileBtn);
  expect(viewportContainer).toHaveClass("mobile");

  // Toggle View Code
  const viewCodeBtn = screen.getByRole("button", { name: "View source code" });
  await user.click(viewCodeBtn);

  // In code mode, source content is shown
  expect(await screen.findByText("<html><body><h1>Portfolio Site</h1></body></html>")).toBeInTheDocument();
});

test("switches to Android target and displays project files and preflight status", async () => {
  vi.spyOn(api, "getBuilderStatus").mockResolvedValue(mockStatus);
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue(mockProjects);
  vi.spyOn(api, "getArtifactContent").mockResolvedValue({
    path: "pubspec.yaml",
    content: "name: mobile_tasks_app\nversion: 1.0.0",
  });

  const user = userEvent.setup();
  render(<Projects diagnostics={null} />);

  // Switch to Android tab
  await user.click(screen.getByRole("tab", { name: "Android" }));

  // Shows Android project files
  expect(await screen.findByText("pubspec.yaml")).toBeInTheDocument();
  expect(screen.getAllByText("lib/main.dart")).toHaveLength(2);

  // Shows tool readiness
  expect(screen.getByText("Flutter + Android SDK")).toBeInTheDocument();
});

test("switches to iOS target and displays truthful physical device requirement", async () => {
  vi.spyOn(api, "getBuilderStatus").mockResolvedValue(mockStatus);
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue(mockProjects);

  const user = userEvent.setup();
  render(<Projects diagnostics={null} />);

  // Switch to iOS tab
  await user.click(screen.getByRole("tab", { name: "iOS" }));

  expect(screen.getByText("DEVICE TEST PENDING")).toBeInTheDocument();
  expect(screen.getByText(/Physical iOS device tethering and a valid Apple Developer Team profile/)).toBeInTheDocument();
  expect(screen.getByText("No projects yet")).toBeInTheDocument();
});

test("displays truthful Android runtime verification pending and preserves iOS independence", async () => {
  const projectsWithRuntime: BuilderProject[] = [
    {
      project_id: "android-app-1",
      target: "android",
      title: "Android Task App",
      created_at: "2026-10-19T10:00:00Z",
      files: ["pubspec.yaml", "manifest.json"],
      status: "ready",
      runtime_verification: "pending (no physical device or emulator connected)",
      build_record: { status: "tools_missing" },
    },
    {
      project_id: "ios-app-1",
      target: "ios",
      title: "iOS Native App",
      created_at: "2026-10-19T10:05:00Z",
      files: ["Package.swift", "manifest.json"],
      status: "ready",
      runtime_verification: "pending (physical iOS device required)",
      build_record: { status: "preflight_missing" },
    },
  ];

  vi.spyOn(api, "getBuilderStatus").mockResolvedValue(mockStatus);
  vi.spyOn(api, "getBuilderProjects").mockResolvedValue(projectsWithRuntime);

  const user = userEvent.setup();
  render(<Projects diagnostics={null} />);

  // Switch to Android
  await user.click(screen.getByRole("tab", { name: "Android" }));
  expect(await screen.findByText("pending (no physical device or emulator connected)")).toBeInTheDocument();
  expect(screen.getByText("Tools missing")).toBeInTheDocument();

  // Switch to iOS
  await user.click(screen.getByRole("tab", { name: "iOS" }));
  expect(screen.getByText("Physical device required")).toBeInTheDocument();
  // Android status does not bleed into iOS
  expect(screen.queryByText("Tools missing")).not.toBeInTheDocument();
});
