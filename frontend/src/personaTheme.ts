import type { CSSProperties } from "react";
import type { PersonaId } from "./types";

export const theme = {
  adex: {
    name: "ADEX", accent: "#28dcf2", soft: "#8be9ff", secondary: "#1774d8", gold: "#67f4ed",
    rgb: "40, 220, 242", bg: "#030b14", surface: "#081620", muted: "#83a7b9", text: "#edf8ff",
    aura: "#083c62", orbit: "#1375a9", border: "#1b4c60",
  },
  mimi: {
    name: "MIMI", accent: "#f28cdd", soft: "#f5c0ff", secondary: "#a370f0", gold: "#ffd08a",
    rgb: "242, 140, 221", bg: "#0d0618", surface: "#1b1028", muted: "#bea4cb", text: "#fff3fc",
    aura: "#542061", orbit: "#c690c7", border: "#623954",
  },
} as const;

export function personaTokens(persona: PersonaId): CSSProperties {
  const p = theme[persona];
  return {
    "--persona-accent": p.accent, "--persona-accent-soft": p.soft, "--persona-secondary": p.secondary,
    "--persona-gold": p.gold, "--persona-warm": p.gold, "--persona-rgb": p.rgb, "--persona-bg": p.bg,
    "--persona-surface": p.surface, "--persona-muted": p.muted, "--persona-text": p.text,
    "--persona-aura": p.aura, "--persona-orbit": p.orbit, "--persona-border": p.border,
    "--accent": p.accent, "--cyan": p.accent, "--neon-cyan": p.accent, "--neon-blue": p.secondary,
    "--neon-green": p.gold, "--bg": p.bg, "--bg-primary": p.bg, "--bg-surface": p.surface,
    "--text": p.text, "--text-primary": p.text, "--muted": p.muted, "--text-secondary": p.muted, "--text-muted": p.muted,
  } as CSSProperties;
}
