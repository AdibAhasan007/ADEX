import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Career, Documents, Media } from "../src/views/LocalFiles";
import { api } from "../src/api";

const pdf = vi.hoisted(() => ({ text: "Actual PDF contents: React and TypeScript engineering skills.", destroy: vi.fn() }));
vi.mock("pdfjs-dist", () => ({
  GlobalWorkerOptions: { workerSrc: "" },
  getDocument: () => ({
    promise: Promise.resolve({
      numPages: 1,
      getPage: async () => ({
        getTextContent: async () => ({ items: [{ str: pdf.text, hasEOL: true }] }),
        cleanup: vi.fn(),
      }),
    }),
    destroy: pdf.destroy,
  }),
}));

beforeEach(() => {
  pdf.text = "Actual PDF contents: React and TypeScript engineering skills.";
  vi.stubGlobal("URL", class extends URL {
    static createObjectURL() { return "blob:local-test"; }
    static revokeObjectURL() {}
  });
});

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

test("PDF summarization sends extracted page contents instead of an invented filename prompt", async () => {
  const summarize = vi.spyOn(api, "summarizeDocument").mockResolvedValue({ executive_summary: "Real PDF summary", key_takeaways: [], action_items: [], word_count: 8, char_count: 60 });
  const user = userEvent.setup();
  render(<Documents />);
  await user.upload(screen.getByLabelText("Open document"), new File(["%PDF-1.7\n"], "report.pdf", { type: "application/pdf" }));
  await screen.findByTitle("Preview of report.pdf");
  await user.click(screen.getByRole("button", { name: "Analyze & Summarize" }));
  await waitFor(() => expect(summarize).toHaveBeenCalledWith(pdf.text));
});

test("a scanned PDF without readable text cannot be summarized as invented content", async () => {
  pdf.text = "";
  const summarize = vi.spyOn(api, "summarizeDocument");
  const user = userEvent.setup();
  render(<Documents />);
  await user.upload(screen.getByLabelText("Open document"), new File(["%PDF-1.7\n"], "scan.pdf", { type: "application/pdf" }));
  await screen.findByTitle("Preview of scan.pdf");
  await user.click(screen.getByRole("button", { name: "Analyze & Summarize" }));
  expect(await screen.findByText(/No readable text.*OCR/i)).toBeInTheDocument();
  expect(summarize).not.toHaveBeenCalled();
});

test("closing a document discards its pending summary response", async () => {
  let finish!: (value: any) => void;
  vi.spyOn(api, "summarizeDocument").mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  const user = userEvent.setup();
  render(<Documents />);
  await user.upload(screen.getByLabelText("Open document"), new File(["private source"], "doc.txt", { type: "text/plain" }));
  await screen.findByText("private source");
  await user.click(screen.getByRole("button", { name: "Analyze & Summarize" }));
  await user.click(screen.getByRole("button", { name: "Close document" }));
  await act(async () => { finish({ executive_summary: "Discarded source result", key_takeaways: [], action_items: [] }); });
  expect(screen.queryByText("Discarded source result")).not.toBeInTheDocument();
});

test("PDF career matching analyzes actual CV contents", async () => {
  const match = vi.spyOn(api, "matchCareer").mockResolvedValue({ matches: [], candidate_skills: [], total_matches: 0 });
  const user = userEvent.setup();
  render(<Career onSetup={vi.fn()} />);
  await user.upload(screen.getByLabelText("Preview CV"), new File(["%PDF-1.7\n"], "resume.pdf", { type: "application/pdf" }));
  await screen.findByTitle("Preview of resume.pdf");
  await user.click(screen.getByRole("button", { name: "Analyze & Find Matching Roles" }));
  await waitFor(() => expect(match).toHaveBeenCalledWith(pdf.text, ""));
});

test("closing a CV discards pending matching results", async () => {
  let finish!: (value: any) => void;
  vi.spyOn(api, "matchCareer").mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  const user = userEvent.setup();
  render(<Career onSetup={vi.fn()} />);
  await user.upload(screen.getByLabelText("Preview CV"), new File(["React developer"], "resume.txt", { type: "text/plain" }));
  await screen.findByText("React developer");
  await user.click(screen.getByRole("button", { name: "Analyze & Find Matching Roles" }));
  await user.click(screen.getByRole("button", { name: "Close CV" }));
  await act(async () => { finish({ matches: [], candidate_skills: ["Discarded skill"], total_matches: 0 }); });
  expect(screen.queryByText("Discarded skill")).not.toBeInTheDocument();
});

test("email drafting and research show backend errors and remain retryable", async () => {
  vi.spyOn(api, "draftEmail").mockRejectedValue(new Error("Local model unavailable"));
  vi.spyOn(api, "researchBrief").mockRejectedValue(new Error("Research engine unavailable"));
  const user = userEvent.setup();
  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "Email drafts" }));
  await user.type(screen.getByLabelText("Purpose / Intent"), "Project update");
  await user.click(screen.getByRole("button", { name: "Draft Email with Local AI" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Local model unavailable");
  expect(screen.getByRole("button", { name: "Draft Email with Local AI" })).toBeEnabled();
  await user.click(screen.getByRole("tab", { name: "Research" }));
  await user.type(screen.getByLabelText("Research Topic"), "Local computing");
  await user.click(screen.getByRole("button", { name: "Create Research Brief" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Research engine unavailable");
});

test("SMTP authorization for a prior draft never carries into a new draft", async () => {
  vi.spyOn(api, "draftEmail").mockResolvedValue({ to: "first@example.test", subject: "Update", tone: "professional", body: "A draft" });
  const user = userEvent.setup();
  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "Email drafts" }));
  await user.type(screen.getByLabelText("Purpose / Intent"), "Project update");
  await user.click(screen.getByRole("button", { name: "Draft Email with Local AI" }));
  await user.click(screen.getByRole("checkbox"));
  await user.click(screen.getByRole("button", { name: "Draft Another" }));
  await user.click(screen.getByRole("button", { name: "Draft Email with Local AI" }));
  expect(await screen.findByRole("checkbox")).not.toBeChecked();
  expect(screen.getByRole("button", { name: "Send via SMTP Direct" })).toBeDisabled();
});

test("failed clipboard access shows an error without claiming the email was copied", async () => {
  vi.spyOn(api, "draftEmail").mockResolvedValue({ to: "owner@example.test", subject: "Update", body: "A draft", tone: "professional" });
  const user = userEvent.setup();
  vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("Clipboard denied"));
  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "Email drafts" }));
  await user.type(screen.getByLabelText("Purpose / Intent"), "Project update");
  await user.click(screen.getByRole("button", { name: "Draft Email with Local AI" }));
  await user.click(await screen.findByRole("button", { name: "Copy Email" }));
  expect(await screen.findByText(/Could not copy.*clipboard/i)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Copied" })).not.toBeInTheDocument();
});

function ocrFile(name: string) {
  const file = new File(["image"], name, { type: "image/png" });
  Object.defineProperty(file, "arrayBuffer", { value: async () => new Uint8Array([1, 2, 3]).buffer });
  return file;
}

const ocrResponse = (filename: string) => ({ success: true, filename, combined_text: `Text from ${filename}`, total_pages: 1, total_words: 3, engine: "Test OCR" });

test("oversized OCR input is rejected before reading or uploading", async () => {
  const extract = vi.spyOn(api, "extractOcr");
  const file = ocrFile("large.png");
  Object.defineProperty(file, "size", { value: 21 * 1024 * 1024 });
  const user = userEvent.setup();
  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "OCR Extraction" }));
  await user.upload(screen.getByLabelText("Select Document or Image for OCR"), file);
  expect(await screen.findByRole("alert")).toHaveTextContent("under 20 MB");
  expect(extract).not.toHaveBeenCalled();
});

test("a late OCR response cannot replace the newly selected OCR result", async () => {
  let finish!: (value: any) => void;
  const extract = vi.spyOn(api, "extractOcr")
    .mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(ocrResponse("new.png"));
  const user = userEvent.setup();
  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "OCR Extraction" }));
  await user.upload(screen.getByLabelText("Select Document or Image for OCR"), ocrFile("old.png"));
  await waitFor(() => expect(extract).toHaveBeenCalledTimes(1));
  await user.upload(screen.getByLabelText("Select Document or Image for OCR"), ocrFile("new.png"));
  expect(await screen.findByDisplayValue("Text from new.png")).toBeInTheDocument();
  await act(async () => finish(ocrResponse("old.png")));
  expect(screen.queryByDisplayValue("Text from old.png")).not.toBeInTheDocument();
  expect(screen.getByDisplayValue("Text from new.png")).toBeInTheDocument();
});

test("OCR summary failures are visible and the result remains retryable", async () => {
  vi.spyOn(api, "extractOcr").mockResolvedValue(ocrResponse("source.png"));
  vi.spyOn(api, "summarizeDocument").mockRejectedValue(new Error("Summary unavailable"));
  const user = userEvent.setup();
  render(<Documents />);
  await user.click(screen.getByRole("tab", { name: "OCR Extraction" }));
  await user.upload(screen.getByLabelText("Select Document or Image for OCR"), ocrFile("source.png"));
  await user.click(await screen.findByRole("button", { name: "Summarize Extracted Text" }));
  expect(await screen.findByText("Summary unavailable")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Summarize Extracted Text" })).toBeEnabled();
});

test("closing media during upload prevents the stale transform from starting", async () => {
  vi.spyOn(api, "getMediaStatus").mockResolvedValue({ ready: true, ffmpeg: true } as any);
  let finish!: (value: any) => void;
  const upload = vi.spyOn(api, "uploadMedia").mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  const transform = vi.spyOn(api, "transformMedia").mockResolvedValue({ output_path: "old.mp4", size_bytes: 2048 });
  const user = userEvent.setup();
  render(<Media />);
  await user.upload(screen.getByLabelText("Open media"), new File(["clip"], "old.wav", { type: "audio/wav" }));
  await user.click(await screen.findByRole("button", { name: "Apply Transform" }));
  expect(upload).toHaveBeenCalledTimes(1);
  await user.click(screen.getByRole("button", { name: "Close media" }));
  await act(async () => finish({ file_path: "old.wav", file_name: "old.wav", size_bytes: 4 }));
  expect(transform).not.toHaveBeenCalled();
});

test("invalid trim ranges fail before uploading the selected media", async () => {
  vi.spyOn(api, "getMediaStatus").mockResolvedValue({ ready: true, ffmpeg: true } as any);
  const upload = vi.spyOn(api, "uploadMedia");
  const user = userEvent.setup();
  render(<Media />);
  await user.upload(screen.getByLabelText("Open media"), new File(["clip"], "clip.wav", { type: "audio/wav" }));
  await user.clear(await screen.findByRole("spinbutton", { name: "Start (s):" }));
  await user.type(screen.getByRole("spinbutton", { name: "Start (s):" }), "10");
  await user.type(screen.getByRole("spinbutton", { name: "End (s):" }), "5");
  await user.click(screen.getByRole("button", { name: "Apply Transform" }));
  expect(await screen.findByText(/end time must be greater/i)).toBeInTheDocument();
  expect(upload).not.toHaveBeenCalled();
});

