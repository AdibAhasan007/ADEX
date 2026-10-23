import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { LocalModelChecks } from "../src/components/LocalModelChecks";
import type { AIState } from "../src/types";

const ready: AIState = {
  availability: {
    state: "ready",
    model: "qwen3.5:4b",
    local_only: true,
    message: "Available",
  },
  runtime: "managed",
  check: { state: "not_run", results: [], stage: "No samples" },
};
test("missing model never enables generation or implies voice readiness", () => {
  render(
    <LocalModelChecks
      ai={{
        ...ready,
        availability: {
          ...ready.availability,
          state: "model_missing",
          message: "Download the model",
        },
      }}
      connected
      busy={false}
      run={async () => {}}
    />,
  );
  expect(
    screen.getByRole("button", { name: "Run fixed language checks" }),
  ).toBeDisabled();
  expect(screen.getByText("Download the model")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});
test("check starts only through a fixed action and locks while running", async () => {
  const run = vi.fn();
  const user = userEvent.setup();
  const { rerender } = render(
    <LocalModelChecks ai={ready} connected busy={false} run={run} />,
  );
  await user.click(
    screen.getByRole("button", { name: "Run fixed language checks" }),
  );
  expect(run).toHaveBeenCalledTimes(1);
  rerender(
    <LocalModelChecks
      ai={{
        ...ready,
        check: {
          state: "running",
          results: [],
          stage: "Generating English sample",
        },
      }}
      connected
      busy={false}
      run={run}
    />,
  );
  expect(screen.getByRole("button", { name: "Checks running" })).toBeDisabled();
  expect(screen.getByText("Generating English sample")).toBeInTheDocument();
});
test("result text is displayed with measured speed and quality review boundary", () => {
  render(
    <LocalModelChecks
      ai={{
        ...ready,
        check: {
          state: "completed",
          stage: "Review samples",
          results: [
            {
              id: "bn",
              language: "বাংলা",
              text: "আমি ADIX।",
              elapsed_seconds: 1.2,
              output_tokens: 9,
              tokens_per_second: 7.5,
              review: "Human quality review required",
              signals: { bengali_script_present: true },
            },
          ],
        },
      }}
      connected
      busy={false}
      run={async () => {}}
    />,
  );
  expect(screen.getByText("আমি ADIX।")).toBeInTheDocument();
  expect(screen.getByText(/7.5 tokens\/s/)).toBeInTheDocument();
  expect(screen.getByText("Human quality review required")).toBeInTheDocument();
});
