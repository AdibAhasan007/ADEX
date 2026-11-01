import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { EnergyCore } from "../src/components/EnergyCore";

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const props = { persona: "adex" as const, label: "MIC OFF", state: "mic_off", level: 0, reduced: false };

test("uses the original live SVG core without images, human modes or preference writes", () => {
  const saved = localStorage.getItem("adix.visual-mode.v1");
  const view = render(<EnergyCore {...props} />);
  expect(view.container.querySelector("svg.ring-geometry")).toBeInTheDocument();
  expect(view.container.querySelector("img, video, canvas")).not.toBeInTheDocument();
  expect(screen.queryByRole("radiogroup")).not.toBeInTheDocument();
  expect(screen.getByText("ADEX")).toBeInTheDocument();
  expect(localStorage.getItem("adix.visual-mode.v1")).toBe(saved);
  expect(view.container.querySelector(".hud-telemetry")).not.toBeInTheDocument();
});

test("persona switches update the same mounted SVG without replacing it or audio state", () => {
  const view = render(<EnergyCore {...props} state="speaking" level={0.6} />);
  const original = view.container.querySelector("svg.ring-geometry");
  view.rerender(<EnergyCore {...props} persona="mimi" state="speaking" level={0.6} />);
  expect(view.container.querySelector("svg.ring-geometry")).toBe(original);
  expect(view.container.querySelector(".energy-core")).toHaveAttribute("data-persona", "mimi");
  expect(screen.getByText("MIMI")).toBeInTheDocument();
  expect(screen.getByText("SPEAKING")).toBeInTheDocument();
  expect(view.container.querySelector(".energy-orbit-gold")).toBeInTheDocument();
});

test("actual input level drives scale and bars; idle does not fabricate activity", () => {
  const view = render(<EnergyCore {...props} state="listening" />);
  const zero = view.container.querySelector<SVGSVGElement>(".ring-geometry")!.style.transform;
  view.rerender(<EnergyCore {...props} state="listening" level={0.8} spectrumData={[0.1, 0.8, 0.4]} />);
  expect(view.container.querySelector<SVGSVGElement>(".ring-geometry")!.style.transform).not.toBe(zero);
  expect(view.container.querySelectorAll(".ring-spectrum-rays line")).toHaveLength(3);
  expect(view.container.querySelector<HTMLElement>(".energy-core")).toHaveStyle({ "--core-level": "0.8" });
  view.rerender(<EnergyCore {...props} state="idle" level={0.8} />);
  expect(view.container.querySelector<HTMLElement>(".energy-core")).toHaveStyle({ "--core-level": "0" });
});

test.each([NaN, Infinity, -Infinity])("nonfinite audio level is safely zero (%s)", level => {
  const view = render(<EnergyCore {...props} level={level} state="speaking" />);
  expect(view.container.innerHTML).not.toMatch(/NaN|Infinity/);
  expect(view.container.querySelector<HTMLElement>(".energy-core")).toHaveStyle({ "--core-level": "0" });
});

test("multiple mounted cores have independent SVG resource identifiers", () => {
  const view = render(<><EnergyCore {...props} /><EnergyCore {...props} persona="mimi" /></>);
  const ids = [...view.container.querySelectorAll("svg [id]")].map(element => element.id);
  expect(new Set(ids).size).toBe(ids.length);
  const gradients = [...view.container.querySelectorAll(".hud-center-reticle > circle")].map(element => element.getAttribute("fill"));
  expect(gradients.filter(value => value?.startsWith("url(#"))).toHaveLength(2);
});

test("respects OS motion preference, visibility and cleans up their listeners", () => {
  const events = new EventTarget();
  const remove = vi.fn(events.removeEventListener.bind(events));
  const query = { matches: false, addEventListener: events.addEventListener.bind(events), removeEventListener: remove };
  vi.stubGlobal("matchMedia", () => query);
  const view = render(<EnergyCore {...props} />);
  act(() => { query.matches = true; events.dispatchEvent(new Event("change")); });
  expect(view.container.querySelector(".energy-core")).toHaveAttribute("data-motion", "reduced");
  vi.spyOn(document, "hidden", "get").mockReturnValue(true);
  act(() => { document.dispatchEvent(new Event("visibilitychange")); });
  expect(view.container.querySelector(".energy-core")).toHaveAttribute("data-paused", "true");
  view.unmount();
  expect(remove).toHaveBeenCalledWith("change", expect.any(Function));
});

test.each([['UNDERSTANDING', 'UNDERSTANDING'], ['THINKING', 'THINKING'], ['ERROR', 'ERROR']])("maps %s into the live visual state", (state, label) => {
  render(<EnergyCore {...props} state={state} />);
  expect(screen.getByText(label)).toBeInTheDocument();
});
