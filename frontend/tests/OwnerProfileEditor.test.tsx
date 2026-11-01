import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api } from "../src/api";
import type { AdixState } from "../src/useAdix";
import { Settings } from "../src/views/Settings";

vi.mock("../src/components/SpeechChecks", () => ({ SpeechChecks: () => null }));
vi.mock("../src/components/LocalModelChecks", () => ({ LocalModelChecks: () => null }));

const originalProfile = {
  full_name: "Fixture Owner",
  nickname: "Fixture",
  title_or_bio: "Original role",
  avatar_data: null,
};
const editedProfile = {
  full_name: "Updated Owner",
  nickname: "Updated",
  title_or_bio: "Updated role",
  avatar_data: null,
};

beforeEach(() => {
  vi.spyOn(api, "getAudioDevices").mockResolvedValue({ devices: [] } as any);
  vi.spyOn(api, "getTranscriptReview").mockRejectedValue(new Error("Not measured"));
});
afterEach(() => vi.restoreAllMocks());

async function editProfile(patchSettings: ReturnType<typeof vi.fn>) {
  const state = {
    connected: true,
    busy: false,
    patchSettings,
    snapshot: {
      settings: { language: "auto", voice_gender: "male", owner_profile: originalProfile },
      voice: { capturing: false, owner_enrolled: false },
      owner_profile: { enrolled: false, sample_count: 0 },
    },
    diagnostics: null,
  } as unknown as AdixState;
  const user = userEvent.setup();
  const view = render(<Settings state={state} />);
  await user.click(screen.getByRole("button", { name: "Appearance & Animations" }));
  await user.click(screen.getByRole("button", { name: "Edit Profile" }));
  const dialog = screen.getByRole("dialog", { name: "Edit Owner Profile" });
  for (const [label, value] of [
    ["Full Name", editedProfile.full_name],
    ["Nickname / Call Sign", editedProfile.nickname],
    ["Title / Details", editedProfile.title_or_bio],
  ]) {
    const field = within(dialog).getByRole("textbox", { name: label });
    await user.clear(field);
    await user.type(field, value);
  }
  return { user, dialog, view, state };
}

test.each(["false", "rejection"])("failed profile save (%s) keeps the editor and entered values for retry", async failure => {
  const patchSettings = failure === "false"
    ? vi.fn().mockResolvedValue(false)
    : vi.fn().mockRejectedValue(new Error("Fixture save failure"));
  const { user, dialog } = await editProfile(patchSettings);
  await user.click(within(dialog).getByRole("button", { name: "Save Profile" }));
  await waitFor(() => expect(patchSettings).toHaveBeenCalledExactlyOnceWith({ owner_profile: editedProfile }));
  expect(screen.getByRole("dialog", { name: "Edit Owner Profile" })).toBe(dialog);
  expect(within(dialog).getByRole("textbox", { name: "Full Name" })).toHaveValue(editedProfile.full_name);
  expect(within(dialog).getByRole("textbox", { name: "Nickname / Call Sign" })).toHaveValue(editedProfile.nickname);
  expect(within(dialog).getByRole("textbox", { name: "Title / Details" })).toHaveValue(editedProfile.title_or_bio);
  expect(within(dialog).getByRole("button", { name: "Save Profile" })).toBeEnabled();
});

test("confirmed profile save closes the editor with the requested profile", async () => {
  const patchSettings = vi.fn().mockResolvedValue(true);
  const { user, dialog } = await editProfile(patchSettings);
  await user.click(within(dialog).getByRole("button", { name: "Save Profile" }));
  await waitFor(() => expect(screen.queryByRole("dialog", { name: "Edit Owner Profile" })).not.toBeInTheDocument());
  expect(patchSettings).toHaveBeenCalledExactlyOnceWith({ owner_profile: editedProfile });
});

test("snapshot polling after a failed save preserves the open profile draft for retry", async () => {
  const patchSettings = vi.fn().mockResolvedValue(false);
  const { user, dialog, view, state } = await editProfile(patchSettings);
  await user.click(within(dialog).getByRole("button", { name: "Save Profile" }));
  await waitFor(() => expect(within(dialog).getByRole("button", { name: "Save Profile" })).toBeEnabled());
  view.rerender(<Settings state={{ ...state, snapshot: {
    ...state.snapshot!, settings: { ...state.snapshot!.settings, owner_profile: { ...originalProfile } },
  } }} />);
  expect(within(dialog).getByRole("textbox", { name: "Full Name" })).toHaveValue(editedProfile.full_name);
  expect(within(dialog).getByRole("textbox", { name: "Nickname / Call Sign" })).toHaveValue(editedProfile.nickname);
  expect(within(dialog).getByRole("textbox", { name: "Title / Details" })).toHaveValue(editedProfile.title_or_bio);
});
