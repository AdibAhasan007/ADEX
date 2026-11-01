import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import { AgencyBriefPanel } from "../src/components/AgencyBriefPanel";

vi.mock("../src/api", () => ({ api: {
  agencyBriefs: vi.fn(), createAgencyBrief: vi.fn(), getAgencyBrief: vi.fn(), updateAgencyBrief: vi.fn(),
  agencyBriefRevisions: vi.fn(), reviewAgencyBrief: vi.fn(), agencyBriefProposal: vi.fn(),
} }));
const id = "16bd2e52-ad76-46a7-8367-5700ca931be5";
const doc = { title: "Public fixture", language: "auto", client_brief: "A public supplied client brief.",
  included_scope: ["Landing page"], excluded_scope: [], acceptance_criteria: ["Readable content"], assumptions: [] };
const version = (revision = 1, reviewed = false) => ({ brief_id: id, revision, digest: "a".repeat(64), document: doc,
  created_at: "2026-10-29T00:00:00Z", review: reviewed ? { revision, digest: "a".repeat(64), reviewed_at: "2026-10-29T00:01:00Z" } : null });
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.agencyBriefs).mockResolvedValue({ items: [], next_cursor: null });
  vi.mocked(api.agencyBriefRevisions).mockResolvedValue({ items: [], next_cursor: null });
  vi.spyOn(window, "confirm").mockReturnValue(true);
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });
function fill() {
  fireEvent.change(screen.getByLabelText("Brief title"), { target: { value: doc.title } });
  fireEvent.change(screen.getByLabelText("Supplied client brief"), { target: { value: doc.client_brief } });
  fireEvent.change(screen.getByLabelText("Included scope · one item per line"), { target: { value: "Landing page" } });
  fireEvent.change(screen.getByLabelText("Acceptance criteria · one item per line"), { target: { value: "Readable content" } });
}

test("unverified setup never fetches client content or offers an execution grant", () => {
  render(<AgencyBriefPanel connected identityVerified={false} />);
  expect(api.agencyBriefs).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Save brief" })).toBeDisabled();
  expect(screen.getByText(/Verify Windows identity/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Run|Send/ })).not.toBeInTheDocument();
});

test("saves supplied document only after explicit action and requires scope confirmation", async () => {
  vi.mocked(api.createAgencyBrief).mockResolvedValue(version() as never);
  vi.mocked(api.reviewAgencyBrief).mockResolvedValue(version(1, true) as never);
  render(<AgencyBriefPanel connected identityVerified />);
  await waitFor(() => expect(api.agencyBriefs).toHaveBeenCalledTimes(1));
  expect(api.createAgencyBrief).not.toHaveBeenCalled();
  fill();
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  await screen.findByText("Saved revision 1.");
  expect(api.createAgencyBrief).toHaveBeenCalledWith(expect.any(String), doc, expect.any(AbortSignal));
  expect(screen.getByRole("button", { name: "Record scope review" })).toBeDisabled();
  fireEvent.click(screen.getByLabelText(/I reviewed this exact scope/));
  fireEvent.click(screen.getByRole("button", { name: "Record scope review" }));
  await screen.findByText("Scope review recorded. No work was started.");
  expect(api.reviewAgencyBrief).toHaveBeenCalledWith(id, expect.any(String), 1, "a".repeat(64), true, expect.any(AbortSignal));
});

test("refresh and rejected stale edits keep the user's current text", async () => {
  vi.mocked(api.agencyBriefs).mockResolvedValue({ items: [{ ...version(), title: doc.title, language: "auto", reviewed: false }], next_cursor: null } as never);
  vi.mocked(api.getAgencyBrief).mockResolvedValue(version() as never);
  vi.mocked(api.updateAgencyBrief).mockRejectedValue(new Error("Agency document unavailable (brief_revision_conflict)."));
  render(<AgencyBriefPanel connected identityVerified />);
  fireEvent.click(await screen.findByRole("button", { name: "Open Public fixture" }));
  await waitFor(() => expect(screen.getByLabelText("Brief title")).toHaveValue(doc.title));
  fireEvent.change(screen.getByLabelText("Brief title"), { target: { value: "My unsaved revision" } });
  fireEvent.click(screen.getByRole("button", { name: "Refresh briefs" }));
  await waitFor(() => expect(api.agencyBriefs).toHaveBeenCalledTimes(2));
  expect(screen.getByLabelText("Brief title")).toHaveValue("My unsaved revision");
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  await screen.findByText(/A newer revision exists/);
  expect(screen.getByLabelText("Brief title")).toHaveValue("My unsaved revision");
});

test("malformed successful JSON cannot crash the workspace or enable review", async () => {
  vi.mocked(api.agencyBriefs).mockResolvedValue({ private_unknown: "PRIVATE" } as never);
  render(<AgencyBriefPanel connected identityVerified />);
  expect(await screen.findByRole("status")).toHaveTextContent(/Could not load briefs/);
  expect(screen.queryByText("PRIVATE")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Record scope review" })).toBeDisabled();
});

test("identity expiry preserves unsaved draft but stops private requests and mutations", async () => {
  const view = render(<AgencyBriefPanel connected identityVerified />);
  await waitFor(() => expect(api.agencyBriefs).toHaveBeenCalledTimes(1));
  fill();
  view.rerender(<AgencyBriefPanel connected identityVerified={false} />);
  expect(screen.getByLabelText("Brief title")).toHaveValue(doc.title);
  expect(screen.getByRole("button", { name: "Save brief" })).toBeDisabled();
  expect(api.agencyBriefs).toHaveBeenCalledTimes(1);
});

test("uncertain save retries the identical request ID and input instead of duplicating documents", async () => {
  vi.mocked(api.createAgencyBrief).mockRejectedValueOnce(new Error("Network interrupted")).mockResolvedValueOnce(version() as never);
  render(<AgencyBriefPanel connected identityVerified />);
  await waitFor(() => expect(api.agencyBriefs).toHaveBeenCalledTimes(1));
  fill();
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  await screen.findByText(/Save outcome is uncertain/);
  expect(screen.getByLabelText("Brief title")).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  await screen.findByText("Saved revision 1.");
  expect(vi.mocked(api.createAgencyBrief).mock.calls[0][0]).toBe(vi.mocked(api.createAgencyBrief).mock.calls[1][0]);
});

test("an interrupted scope review can be explicitly reconfirmed after navigation using the same request", async () => {
  vi.mocked(api.agencyBriefs).mockResolvedValue({ items: [{ ...version(), title: doc.title, language: "auto", reviewed: false }], next_cursor: null } as never);
  vi.mocked(api.getAgencyBrief).mockResolvedValue(version() as never);
  vi.mocked(api.reviewAgencyBrief).mockRejectedValueOnce(new Error("Reply interrupted")).mockResolvedValueOnce(version(1, true) as never);
  const memory = { current: null };
  const view = render(<AgencyBriefPanel connected identityVerified draftSession={memory} />);
  fireEvent.click(await screen.findByRole("button", { name: "Open Public fixture" }));
  await waitFor(() => expect(screen.getByLabelText("Brief title")).toHaveValue(doc.title));
  fireEvent.click(screen.getByLabelText(/I reviewed this exact scope/));
  fireEvent.click(screen.getByRole("button", { name: "Record scope review" }));
  await screen.findByText(/Save outcome is uncertain/);
  view.unmount();
  render(<AgencyBriefPanel connected identityVerified draftSession={memory} />);
  expect(screen.getByLabelText(/I reviewed this exact scope/)).toBeEnabled();
  fireEvent.click(screen.getByLabelText(/I reviewed this exact scope/));
  fireEvent.click(screen.getByRole("button", { name: "Record scope review" }));
  await screen.findByText("Scope review recorded. No work was started.");
  expect(vi.mocked(api.reviewAgencyBrief).mock.calls[0][1]).toBe(vi.mocked(api.reviewAgencyBrief).mock.calls[1][1]);
});

test("identity loss during save freezes the exact request until its outcome is recovered", async () => {
  vi.mocked(api.createAgencyBrief).mockImplementationOnce(() => new Promise(() => {})).mockResolvedValueOnce(version() as never);
  const view = render(<AgencyBriefPanel connected identityVerified />);
  await waitFor(() => expect(api.agencyBriefs).toHaveBeenCalledTimes(1));
  fill();
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  const first = vi.mocked(api.createAgencyBrief).mock.calls[0];
  view.rerender(<AgencyBriefPanel connected identityVerified={false} />);
  expect(first[2]?.aborted).toBe(true);
  view.rerender(<AgencyBriefPanel connected identityVerified />);
  expect(screen.getByLabelText("Brief title")).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  await screen.findByText("Saved revision 1.");
  expect(vi.mocked(api.createAgencyBrief).mock.calls[1][0]).toBe(first[0]);
  expect(vi.mocked(api.createAgencyBrief).mock.calls[1][1]).toEqual(first[1]);
});

test("late document response after unmount is aborted and ignored", async () => {
  let resolve!: (value: unknown) => void;
  vi.mocked(api.agencyBriefs).mockImplementation(() => new Promise(finish => { resolve = finish; }) as never);
  const view = render(<AgencyBriefPanel connected identityVerified />);
  const signal = vi.mocked(api.agencyBriefs).mock.calls[0][2];
  view.unmount();
  expect(signal?.aborted).toBe(true);
  await act(async () => resolve({ items: [], next_cursor: null }));
  expect(api.createAgencyBrief).not.toHaveBeenCalled();
});

test("confirmed conflict clears uncertainty from session memory while preserving edits across navigation", async () => {
  vi.mocked(api.agencyBriefs).mockResolvedValue({ items: [{ ...version(), title: doc.title, language: "auto", reviewed: false }], next_cursor: null } as never);
  vi.mocked(api.getAgencyBrief).mockResolvedValue(version() as never);
  vi.mocked(api.updateAgencyBrief).mockRejectedValue(new Error("Agency document unavailable (brief_revision_conflict)."));
  const memory = { current: null };
  const view = render(<AgencyBriefPanel connected identityVerified draftSession={memory} />);
  fireEvent.click(await screen.findByRole("button", { name: "Open Public fixture" }));
  await waitFor(() => expect(screen.getByLabelText("Brief title")).toHaveValue(doc.title));
  fireEvent.change(screen.getByLabelText("Brief title"), { target: { value: "Kept after conflict" } });
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  await screen.findByText(/A newer revision exists/);
  view.unmount();
  render(<AgencyBriefPanel connected identityVerified draftSession={memory} />);
  expect(screen.getByLabelText("Brief title")).toHaveValue("Kept after conflict");
  expect(screen.getByLabelText("Brief title")).toBeEnabled();
});

test("invalid control characters remain editable and cannot create an uncertain rejected request", async () => {
  render(<AgencyBriefPanel connected identityVerified />);
  await waitFor(() => expect(api.agencyBriefs).toHaveBeenCalledTimes(1));
  fill();
  fireEvent.change(screen.getByLabelText("Supplied client brief"), { target: { value: "Public invalid\u0000 data" } });
  fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
  expect(api.createAgencyBrief).not.toHaveBeenCalled();
  expect(screen.getByLabelText("Supplied client brief")).toBeEnabled();
});

test("historical scope is read-only and proposal export is literal text with a real download", async () => {
  vi.mocked(api.agencyBriefs).mockResolvedValue({ items: [{ ...version(2), title: doc.title, language: "auto", reviewed: false }], next_cursor: null } as never);
  vi.mocked(api.getAgencyBrief).mockImplementation(async (_id, revision) => version(revision ?? 2) as never);
  vi.mocked(api.agencyBriefRevisions).mockResolvedValue({ items: [1, 2].map(revision => ({ revision, digest: "a".repeat(64), created_at: "2026-10-29T00:00:00Z", reviewed: false })), next_cursor: null });
  const content = "# Supplied scope\n<script>public_fixture()</script>";
  vi.mocked(api.agencyBriefProposal).mockResolvedValue({ brief_id: id, revision: 1, digest: "a".repeat(64),
    filename: `adex-scope-${id}-r1.md`, media_type: "text/markdown", content, content_sha256: "b".repeat(64) });
  const createUrl = vi.fn(() => "blob:public-fixture");
  const revoke = vi.fn();
  vi.stubGlobal("URL", class extends URL { static createObjectURL = createUrl; static revokeObjectURL = revoke; });
  const files: string[] = [];
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function(this: HTMLAnchorElement) { files.push(this.download); });
  render(<AgencyBriefPanel connected identityVerified />);
  fireEvent.click(await screen.findByRole("button", { name: "Open Public fixture" }));
  await waitFor(() => expect(screen.getByLabelText("Brief title")).toHaveValue(doc.title));
  fireEvent.click(screen.getByRole("button", { name: "Revision history" }));
  fireEvent.click(await screen.findByRole("button", { name: "Open revision 1" }));
  await screen.findByText(/Historical read-only version/);
  expect(screen.getByRole("button", { name: "Save brief" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Record scope review" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Download proposal draft" }));
  expect(await screen.findByLabelText("Proposal draft")).toHaveTextContent("<script>public_fixture()</script>");
  expect(document.querySelector("script")).toBeNull();
  await waitFor(() => expect(files).toEqual([`adex-scope-${id}-r1.md`]));
  expect(createUrl).toHaveBeenCalledOnce();
  await waitFor(() => expect(revoke).toHaveBeenCalledWith("blob:public-fixture"));
});
