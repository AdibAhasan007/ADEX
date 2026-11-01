import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { SpeechRoutingSettings } from "../src/components/SpeechRoutingSettings";
import type { AISettings } from "../src/types";

const settings: AISettings = {
  mode: "cloud_only", cloud_enabled: true, allow_cloud_fallback: false,
  default_provider: "gemini", default_model: "configured-chat", routing: {}, providers: [],
  daily_budget_usd: 5, daily_token_limit: 500000,
};

describe("explicit speech configuration", () => {
  it("saves only the chosen speech route without starting audio or changing mode", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    render(<SpeechRoutingSettings settings={settings} saving={false} onSave={save} />);
    expect(save).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Speech output provider"), { target: { value: "gemini" } });
    fireEvent.change(screen.getByLabelText("Speech output model"), { target: { value: "gemini-3.8-flash-tts" } });
    fireEvent.click(screen.getByRole("button", { name: "Save speech output" }));
    await waitFor(() => expect(save).toHaveBeenCalledWith({ routing: {
      speech_synthesis: { provider: "gemini", model: "gemini-3.8-flash-tts" },
    } }));
    expect(screen.getByText(/Puck.*Aoede/)).toBeInTheDocument();
  });

  it("preserves other routes and disables duplicate saves", () => {
    const save = vi.fn();
    render(<SpeechRoutingSettings settings={{ ...settings, routing: { coding: { provider: "gemini", model: "keep-chat" } } }} saving onSave={save} />);
    expect(screen.getByRole("button", { name: "Save speech output" })).toBeDisabled();
    expect(screen.getByLabelText("Speech output provider")).toBeDisabled();
  });

  it("requires an explicit recording permission before saving a cloud input route", async () => {
    const saveInput = vi.fn().mockResolvedValue(undefined);
    const configured: AISettings = { ...settings, providers: [{
      id: "gemini", name: "Google Gemini", provider_type: "gemini", enabled: true,
      endpoint_url: "https://generativelanguage.googleapis.com/v1beta", api_key_masked: "", has_key: true,
      default_model: "configured-chat", supported_capabilities: ["text"], timeout_seconds: 30,
    }] };
    render(<SpeechRoutingSettings settings={configured} saving={false} onSave={vi.fn()} onSaveSpeechInput={saveInput} />);
    fireEvent.change(screen.getByLabelText("Speech input provider"), { target: { value: "gemini" } });
    expect(screen.getByRole("button", { name: "Save speech input" })).toBeDisabled();
    fireEvent.click(screen.getByLabelText("Allow Google to transcribe my recordings"));
    fireEvent.click(screen.getByRole("button", { name: "Save speech input" }));
    await waitFor(() => expect(saveInput).toHaveBeenCalledWith({ provider: "gemini", model: "gemini-3.8-flash" }));
    expect(screen.getByText(/Transcription supports Bengali and English/)).toBeInTheDocument();
  });
});
