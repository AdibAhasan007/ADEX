import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import { VoiceAuditionPanel } from "../src/components/VoiceAuditionPanel";

afterEach(() => vi.restoreAllMocks());

test.each([
  {},
  { version: "old-service", tasks: [], voice: { capturing: false } },
  { plan: { ready: true, digest: "a".repeat(64), cases: {} }, run: null },
])("unexpected status JSON keeps Settings usable and cannot authorize synthesis: %j", async invalid => {
  vi.spyOn(api, "voiceAuditions").mockResolvedValue(invalid as never);
  const start = vi.spyOn(api, "startVoiceAuditions");
  render(<VoiceAuditionPanel identityVerified connected />);
  expect(await screen.findByRole("status")).toHaveTextContent("Voice audition request could not complete");
  expect(screen.getByRole("button", { name: "Generate four public voice clips" })).toBeDisabled();
  expect(start).not.toHaveBeenCalled();
});
