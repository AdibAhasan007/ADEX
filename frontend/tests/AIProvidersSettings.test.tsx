import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { AIProvidersSettings } from "../src/components/AIProvidersSettings";
import { api } from "../src/api";

describe("AIProvidersSettings", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  const mockSettings = {
    mode: "local_only" as const,
    default_provider: "ollama",
    default_model: "qwen3.5:4b",
    cloud_enabled: false,
    allow_cloud_fallback: false,
    routing: {
      general_chat: { provider: "ollama", model: "qwen3.5:4b" },
      coding: { provider: "ollama", model: "qwen3.5:4b" },
      vision: { provider: "ollama", model: "qwen3.5:4b" },
      reasoning: { provider: "ollama", model: "qwen3.5:4b" },
      skills: { provider: "ollama", model: "qwen3.5:4b" },
    },
    providers: [
      {
        id: "ollama",
        name: "Local Ollama (RTX 4060)",
        provider_type: "ollama" as const,
        enabled: true,
        endpoint_url: "http://127.0.0.1:11434",
        api_key_masked: "",
        has_key: true,
        default_model: "qwen3.5:4b",
        supported_capabilities: ["text", "vision", "streaming"],
        timeout_seconds: 60,
      },
      {
        id: "openai",
        name: "OpenAI",
        provider_type: "openai" as const,
        enabled: false,
        endpoint_url: "https://api.openai.com/v1",
        api_key_masked: "",
        has_key: false,
        default_model: "gpt-4o-mini",
        supported_capabilities: ["text", "vision", "streaming"],
        timeout_seconds: 30,
      },
    ],
    daily_budget_usd: 5.0,
    daily_token_limit: 500000,
  };

  const mockUsage = {
    total_requests: 14,
    total_input_tokens: 1400,
    total_output_tokens: 600,
    total_tokens: 2000,
    total_cost_usd: 0.0035,
    total_errors: 0,
    daily_requests: 14,
    daily_tokens: 2000,
    daily_cost_usd: 0.0035,
    daily_budget_usd: 5.0,
    daily_token_limit: 500000,
    providers: {
      ollama: { requests: 12, input_tokens: 1200, output_tokens: 500, cost_usd: 0.0, errors: 0, total_latency_seconds: 4.5 },
      openai: { requests: 2, input_tokens: 200, output_tokens: 100, cost_usd: 0.0035, errors: 0, total_latency_seconds: 1.2 },
    },
    models: {},
  };

  it("renders AI Operation Mode pills, registered providers, and usage stats", async () => {
    vi.spyOn(api, "getAISettings").mockResolvedValue(mockSettings);
    vi.spyOn(api, "getAIUsage").mockResolvedValue(mockUsage);

    render(<AIProvidersSettings />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /AI Operation Mode/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Local Only/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Hybrid/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Cloud Only/i })).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: /Registered Providers/i })).toBeInTheDocument();
      expect(screen.getAllByText("Local Ollama (RTX 4060)")[0]).toBeInTheDocument();
      expect(screen.getAllByText("OpenAI")[0]).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: /Task Model Routing/i })).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: /AI Usage & Cost Tracker/i })).toBeInTheDocument();
    });
  });

  it("triggers connection test and displays verified status", async () => {
    vi.spyOn(api, "getAISettings").mockResolvedValue(mockSettings);
    vi.spyOn(api, "getAIUsage").mockResolvedValue(mockUsage);
    vi.spyOn(api, "testAIProviderConnection").mockResolvedValue({
      success: true,
      status: "connected",
      message: "Connected to local Ollama v0.40.5",
      latency_ms: 12.5,
    });

    render(<AIProvidersSettings />);

    await waitFor(() => {
      expect(screen.getAllByText("Local Ollama (RTX 4060)")[0]).toBeInTheDocument();
    });

    const testButtons = screen.getAllByRole("button", { name: /Test Connection/i });
    fireEvent.click(testButtons[0]);

    await waitFor(() => {
      expect(screen.getByText(/Connected to local Ollama v0.40.5/i)).toBeInTheDocument();
    });
  });

  it("updates AI operation mode to Hybrid when clicked", async () => {
    vi.spyOn(api, "getAISettings").mockResolvedValue(mockSettings);
    vi.spyOn(api, "getAIUsage").mockResolvedValue(mockUsage);
    const updateSpy = vi.spyOn(api, "updateAISettings").mockResolvedValue({
      status: "updated",
      settings: { ...mockSettings, mode: "hybrid", cloud_enabled: true },
    });

    render(<AIProvidersSettings />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Hybrid/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Hybrid/i }));

    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith({ mode: "hybrid", cloud_enabled: true });
    });
  });
});
