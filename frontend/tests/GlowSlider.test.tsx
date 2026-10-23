import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { GlowSlider } from "../src/components/GlowSlider";

test("dragging previews locally and persists only when released", async () => {
  const save = vi.fn().mockResolvedValue(true);
  render(<GlowSlider value={0.7} disabled={false} save={save} />);
  const slider = screen.getByRole("slider", { name: "Ring glow" });
  fireEvent.change(slider, { target: { value: "0.4" } });
  expect(save).not.toHaveBeenCalled();
  fireEvent.pointerUp(slider);
  await waitFor(() => expect(save).toHaveBeenCalledWith(0.4));
});

test("failed glow preference restores the last confirmed value", async () => {
  render(<GlowSlider value={0.7} disabled={false} save={async () => false} />);
  const slider = screen.getByRole("slider", { name: "Ring glow" });
  fireEvent.change(slider, { target: { value: "0.3" } });
  fireEvent.pointerUp(slider);
  await waitFor(() => expect(slider).toHaveValue("0.7"));
});
