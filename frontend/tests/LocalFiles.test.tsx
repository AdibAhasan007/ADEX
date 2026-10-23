import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Career, Documents, Media } from "../src/views/LocalFiles";
import { api } from "../src/api";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
test("unsupported document is rejected without replacing the empty preview", async () => {
  const user = userEvent.setup({ applyAccept: false });
  render(<Documents />);
  await user.upload(
    screen.getByLabelText("Open document"),
    new File(["binary"], "program.exe", { type: "application/octet-stream" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent("not supported");
  expect(screen.getByText("A little clarity starts here")).toBeInTheDocument();
});

test("large files are rejected before any browser object URL is created", async () => {
  const user = userEvent.setup();
  render(<Documents />);
  const file = new File(["x"], "large.pdf", { type: "application/pdf" });
  Object.defineProperty(file, "size", { value: 21 * 1024 * 1024 });
  await user.upload(screen.getByLabelText("Open document"), file);
  expect(await screen.findByRole("alert")).toHaveTextContent("under 20 MB");
});

test("PDF preview replacement and close release prior object URLs without uploading", async () => {
  const create = vi
    .fn()
    .mockReturnValueOnce("blob:one")
    .mockReturnValueOnce("blob:two");
  const revoke = vi.fn();
  vi.stubGlobal(
    "URL",
    class extends URL {
      static createObjectURL = create;
      static revokeObjectURL = revoke;
    },
  );
  const user = userEvent.setup();
  render(<Documents />);
  await user.upload(
    screen.getByLabelText("Open document"),
    new File(["%PDF-1.7\n"], "one.pdf", { type: "application/pdf" }),
  );
  expect(await screen.findByTitle("Preview of one.pdf")).toBeInTheDocument();
  await user.upload(
    screen.getByLabelText("Open document"),
    new File(["%PDF-1.7\n"], "two.pdf", { type: "application/pdf" }),
  );
  await waitFor(() => expect(revoke).toHaveBeenCalledWith("blob:one"));
  await user.click(screen.getByRole("button", { name: "Close document" }));
  expect(revoke).toHaveBeenCalledWith("blob:two");
  expect(screen.queryByTitle("Preview of two.pdf")).not.toBeInTheDocument();
});

test("HTML disguised with a PDF filename never receives an iframe preview", async () => {
  const user = userEvent.setup({ applyAccept: false });
  render(<Documents />);
  await user.upload(
    screen.getByLabelText("Open document"),
    new File(["<html><script>alert(1)</script></html>"], "unsafe.pdf", {
      type: "text/html",
    }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent("PDF header");
  expect(screen.queryByTitle("Preview of unsafe.pdf")).not.toBeInTheDocument();
});

test("PDF signature with an untrusted MIME is rendered with forced PDF MIME", async () => {
  let preview: Blob | undefined;
  vi.stubGlobal(
    "URL",
    class extends URL {
      static createObjectURL(blob: Blob) {
        preview = blob;
        return "blob:pdf";
      }
      static revokeObjectURL() {}
    },
  );
  const user = userEvent.setup({ applyAccept: false });
  render(<Documents />);
  await user.upload(
    screen.getByLabelText("Open document"),
    new File(["%PDF-1.7\n"], "source.pdf", { type: "text/html" }),
  );
  expect(await screen.findByTitle("Preview of source.pdf")).toBeInTheDocument();
  expect(preview?.type).toBe("application/pdf");
});

test("rejecting a media replacement preserves the current player duration", async () => {
  vi.stubGlobal(
    "URL",
    class extends URL {
      static createObjectURL() {
        return "blob:audio";
      }
      static revokeObjectURL() {}
    },
  );
  const user = userEvent.setup({ applyAccept: false });
  render(<Media />);
  await user.upload(
    screen.getByLabelText("Open media"),
    new File(["audio"], "clip.wav", { type: "audio/wav" }),
  );
  const player = screen.getByLabelText("Local media preview");
  Object.defineProperty(player, "duration", { value: 65 });
  fireEvent.loadedMetadata(player);
  expect(screen.getByText("1:05")).toBeInTheDocument();
  await user.upload(
    screen.getByLabelText("Open media"),
    new File(["bad"], "bad.exe", { type: "application/octet-stream" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent("not supported");
  expect(screen.getByText("1:05")).toBeInTheDocument();
});

test("career matching triggers on user request and displays explainable roles and skills", async () => {
  const user = userEvent.setup();
  vi.spyOn(api, "matchCareer").mockResolvedValue({
    candidate_skills: ["TypeScript", "React", "Next.js", "Git"],
    total_matches: 1,
    matches: [
      {
        id: "vercel-fullstack",
        title: "Senior Full-Stack Engineer",
        company: "Vercel",
        location: "Remote",
        career_url: "https://vercel.com/careers",
        score: 83,
        fit_level: "High Match",
        matched_skills: ["TypeScript", "React", "Next.js", "Git"],
        gap_skills: ["REST API", "Node.js"],
        fit_rationale: "Strong alignment (83%) with Vercel requirements.",
        candidate_skills_count: 4,
      },
    ],
  });

  render(<Career onSetup={vi.fn()} />);
  await user.upload(
    screen.getByLabelText("Preview CV"),
    new File(["Adib Ahasan Chowdhury CV"], "resume.txt", { type: "text/plain" }),
  );

  const matchBtn = await screen.findByRole("button", {
    name: "Analyze & Find Matching Roles",
  });
  await user.click(matchBtn);

  expect(await screen.findByText("83% MATCH")).toBeInTheDocument();
  expect(screen.getByText("Vercel")).toBeInTheDocument();
  expect(screen.getByText("Senior Full-Stack Engineer")).toBeInTheDocument();
  expect(screen.getByText("✓ TypeScript")).toBeInTheDocument();
  expect(screen.getByText("! REST API")).toBeInTheDocument();
  expect(screen.getByText("Strong alignment (83%) with Vercel requirements.")).toBeInTheDocument();
});

test("document summarization displays executive summary, key takeaways, and action items", async () => {
  const user = userEvent.setup();
  vi.spyOn(api, "summarizeDocument").mockResolvedValue({
    executive_summary: "ADIX executes offline without cloud dependencies.",
    key_takeaways: ["Bounded memory operations", "Local model isolation"],
    action_items: ["Review benchmark logs", "Verify DPAPI encryption"],
    word_count: 42,
    char_count: 280,
  });

  render(<Documents />);
  await user.upload(
    screen.getByLabelText("Open document"),
    new File(["Architecture overview text"], "doc.txt", { type: "text/plain" }),
  );

  const summarizeBtn = await screen.findByRole("button", {
    name: "Analyze & Summarize",
  });
  await user.click(summarizeBtn);

  expect(await screen.findByText("Executive Summary")).toBeInTheDocument();
  expect(screen.getByText("ADIX executes offline without cloud dependencies.")).toBeInTheDocument();
  expect(screen.getByText("Bounded memory operations")).toBeInTheDocument();
  expect(screen.getByText("Review benchmark logs")).toBeInTheDocument();
});

test("document email drafting generates structured email preview with copy button", async () => {
  const user = userEvent.setup();
  vi.spyOn(api, "draftEmail").mockResolvedValue({
    to: "Sarah Jenkins",
    subject: "Interview Follow Up: Systems Engineer",
    tone: "professional",
    body: "Dear Sarah Jenkins,\n\nThank you for the conversation.\n\nKind regards,\nAdib",
  });

  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "Email drafts" }));

  await user.type(screen.getByLabelText("Recipient"), "Sarah Jenkins");
  await user.type(screen.getByLabelText("Purpose / Intent"), "Systems Engineer follow up");

  await user.click(screen.getByRole("button", { name: "Draft Email with Local AI" }));

  expect(await screen.findByText("Interview Follow Up: Systems Engineer")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Copy Email" })).toBeInTheDocument();
});

test("media view queries and renders FFmpeg readiness status", async () => {
  vi.spyOn(api, "getMediaStatus").mockResolvedValue({
    ready: true,
    ffmpeg: true,
    ffprobe: true,
    version: "ffmpeg version 7.0",
    missing: [],
    instructions: "FFmpeg is available on PATH.",
  });

  render(<Media />);
  expect(await screen.findByText("FFmpeg Ready")).toBeInTheDocument();
});

