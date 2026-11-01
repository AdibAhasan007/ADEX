import type { VisualMode } from "./avatarGeometry";

export const VISUAL_MODE_KEY = "adix.visual-mode.v1";
const LEGACY_KEY = "adix_avatar_mode";

function isMode(value: string | null): value is VisualMode {
  return value === "core" || value === "female" || value === "male";
}

export function readVisualMode(): VisualMode {
  try {
    // The newer Settings screen wrote this key while Dashboard overwrote the old
    // key with CORE. Preserve that explicit Settings choice during migration.
    const legacy = localStorage.getItem(LEGACY_KEY);
    if (isMode(legacy)) return legacy;
    const saved = localStorage.getItem(VISUAL_MODE_KEY);
    return isMode(saved) ? saved : "core";
  } catch {
    return "core";
  }
}

export function writeVisualMode(mode: VisualMode) {
  localStorage.setItem(VISUAL_MODE_KEY, mode);
  localStorage.removeItem(LEGACY_KEY);
}
