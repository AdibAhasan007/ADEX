import { useState, useEffect } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cloud,
  CloudOff,
  Cpu,
  DollarSign,
  Key,
  Lock,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sliders,
  Trash2,
} from "lucide-react";
import { api } from "../api";
import { SpeechRoutingSettings } from "./SpeechRoutingSettings";
import type {
  AIConnectionTestResult,
  AIModelInfo,
  AIProviderConfig,
  AISettings,
  AIUsageSummary,
} from "../types";

export function AIProvidersSettings() {
  const [settings, setSettings] = useState<AISettings | null>(null);
  const [usage, setUsage] = useState<AIUsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<Record<string, AIConnectionTestResult>>({});
  const [providerModels, setProviderModels] = useState<Record<string, AIModelInfo[]>>({});
  const [loadingModelsId, setLoadingModelsId] = useState<string | null>(null);

  // Key edits in-flight: provider_id -> new key
  const [keyEdits, setKeyEdits] = useState<Record<string, string>>({});
  const [endpointEdits, setEndpointEdits] = useState<Record<string, string>>({});
  const [modelEdits, setModelEdits] = useState<Record<string, string>>({});

  // Add custom provider form
  const [showAddModal, setShowAddModal] = useState(false);
  const [newCustom, setNewCustom] = useState({
    id: "",
    name: "",
    endpoint_url: "https://api.together.xyz/v1",
    api_key: "",
    default_model: "meta-llama/Llama-3.3-70B-Instruct-Turbo",
  });

  const loadData = async () => {
    try {
      setLoading(true);
      const [s, u] = await Promise.all([api.getAISettings(), api.getAIUsage()]);
      setSettings(s);
      setUsage(u);
    } catch (e: any) {
      setNotice(`Failed to load AI settings: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleUpdateGeneral = async (patch: Partial<AISettings>) => {
    try {
      setSaving(true);
      const res = await api.updateAISettings(patch);
      setSettings(res.settings);
      setNotice("AI settings updated.");
      setTimeout(() => setNotice(null), 3000);
    } catch (e: any) {
      setNotice(`Update failed: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleSaveProvider = async (providerId: string) => {
    if (!settings) return;
    try {
      setSaving(true);
      const patch: any = { id: providerId };
      if (keyEdits[providerId] !== undefined) {
        patch.api_key = keyEdits[providerId];
      }
      if (endpointEdits[providerId] !== undefined) {
        patch.endpoint_url = endpointEdits[providerId];
      }
      if (modelEdits[providerId] !== undefined) {
        patch.default_model = modelEdits[providerId];
      }

      await api.saveAIProvider(patch);
      // Clear in-flight edit states
      setKeyEdits((prev) => {
        const copy = { ...prev };
        delete copy[providerId];
        return copy;
      });
      await loadData();
      setNotice(`Saved configuration for ${providerId}.`);
      setTimeout(() => setNotice(null), 3000);
    } catch (e: any) {
      setNotice(`Failed saving provider: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleSaveSpeechInput = async (route: { provider: string; model: string }) => {
    if (!settings) return;
    setSaving(true);
    try {
      if (route.provider === "gemini") {
        const provider = settings.providers.find(item => item.id === "gemini");
        if (!settings.cloud_enabled || !provider?.enabled) throw new Error("Enable cloud access and Google first.");
        await api.saveAIProvider({ id: "gemini", supported_capabilities: [...new Set([...provider.supported_capabilities, "audio"])] });
      }
      await api.updateAISettings({ routing: { ...settings.routing, speech_recognition: route } });
      await loadData();
      setNotice("Speech input settings saved. Voice checks remain separate from owner authorization.");
    } catch (error) {
      setNotice(`Speech input could not be saved: ${error instanceof Error ? error.message : "Review provider setup."}`);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleProvider = async (provider: AIProviderConfig) => {
    try {
      setSaving(true);
      await api.saveAIProvider({ id: provider.id, enabled: !provider.enabled });
      await loadData();
    } catch (e: any) {
      setNotice(`Toggle failed: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleTestConnection = async (providerId: string) => {
    try {
      setTestingId(providerId);
      const res = await api.testAIProviderConnection({
        provider_id: providerId,
        api_key: keyEdits[providerId],
        endpoint_url: endpointEdits[providerId],
        model: modelEdits[providerId],
      });
      setTestResults((prev) => ({ ...prev, [providerId]: res }));
    } catch (e: any) {
      setTestResults((prev) => ({
        ...prev,
        [providerId]: {
          success: false,
          status: "network_error",
          message: e.message,
          latency_ms: 0,
        },
      }));
    } finally {
      setTestingId(null);
    }
  };

  const handleFetchModels = async (providerId: string) => {
    try {
      setLoadingModelsId(providerId);
      const res = await api.getAIProviderModels(providerId);
      setProviderModels((prev) => ({ ...prev, [providerId]: res.models }));
    } catch (e: any) {
      setNotice(`Could not fetch models for ${providerId}: ${e.message}`);
    } finally {
      setLoadingModelsId(null);
    }
  };

  const handleDeleteCustomProvider = async (providerId: string) => {
    if (!confirm(`Are you sure you want to delete custom provider '${providerId}'?`)) return;
    try {
      setSaving(true);
      await api.deleteAIProvider(providerId);
      await loadData();
      setNotice(`Deleted provider '${providerId}'.`);
      setTimeout(() => setNotice(null), 3000);
    } catch (e: any) {
      setNotice(`Delete failed: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleCreateCustom = async () => {
    if (!newCustom.id.trim() || !newCustom.name.trim()) {
      alert("Provider ID and Name are required.");
      return;
    }
    const cleanId = newCustom.id.toLowerCase().replace(/[^a-z0-9_-]/g, "");
    try {
      setSaving(true);
      await api.saveAIProvider({
        id: cleanId,
        name: newCustom.name,
        provider_type: "custom",
        endpoint_url: newCustom.endpoint_url,
        api_key: newCustom.api_key,
        default_model: newCustom.default_model,
        enabled: true,
      });
      setShowAddModal(false);
      setNewCustom({
        id: "",
        name: "",
        endpoint_url: "https://api.together.xyz/v1",
        api_key: "",
        default_model: "meta-llama/Llama-3.3-70B-Instruct-Turbo",
      });
      await loadData();
      setNotice("Custom provider added successfully.");
      setTimeout(() => setNotice(null), 3000);
    } catch (e: any) {
      setNotice(`Failed to add custom provider: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleResetUsage = async () => {
    if (!confirm("Reset all AI usage tracking metrics to zero?")) return;
    try {
      setSaving(true);
      const res = await api.resetAIUsage();
      setUsage(res.usage);
      setNotice("Usage metrics reset.");
      setTimeout(() => setNotice(null), 3000);
    } catch (e: any) {
      setNotice(`Reset failed: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  if (loading && !settings) {
    return (
      <div className="empty-notice">
        <RefreshCw className="spin" size={24} />
        <p>Loading AI Providers & Models configuration...</p>
      </div>
    );
  }

  if (!settings) {
    return (
      <div className="attention-box">
        <AlertTriangle size={20} />
        <p>AI Provider system is unavailable. Ensure local backend is active.</p>
      </div>
    );
  }

  const isLocalOnly = settings.mode === "local_only";
  const isCloudOnly = settings.mode === "cloud_only";
  const isHybrid = settings.mode === "hybrid";

  return (
    <div className="ai-providers-panel" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      {notice && (
        <div className="status-banner" style={{ background: "rgba(0, 240, 255, 0.1)", border: "1px solid var(--accent)", padding: "0.75rem 1rem", borderRadius: "8px", display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <CheckCircle2 size={18} color="var(--accent)" />
          <span>{notice}</span>
        </div>
      )}

      {/* 1. GENERAL OPERATION MODE */}
      <section className="setting-card" style={{ background: "rgba(255, 255, 255, 0.03)", border: "1px solid rgba(255, 255, 255, 0.08)", borderRadius: "12px", padding: "1.25rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
          <div>
            <h3 style={{ margin: 0, fontSize: "1.1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Cpu size={18} color="var(--accent)" /> AI Operation Mode
            </h3>
            <p className="small muted" style={{ margin: "0.25rem 0 0" }}>
              Choose whether ADIX operates exclusively on your RTX 4060 or connects to external models.
            </p>
          </div>
          <div className="mode-pill-selector" style={{ display: "flex", background: "rgba(0, 0, 0, 0.4)", padding: "4px", borderRadius: "8px", border: "1px solid rgba(255, 255, 255, 0.1)" }}>
            <button
              className={`button small ${isLocalOnly ? "" : "quiet"}`}
              style={{ borderRadius: "6px", background: isLocalOnly ? "var(--accent)" : "transparent", color: isLocalOnly ? "#000" : "var(--text)" }}
              onClick={() => handleUpdateGeneral({ mode: "local_only" })}
              disabled={saving}
            >
              <Cpu size={14} style={{ marginRight: "4px" }} /> Local Only
            </button>
            <button
              className={`button small ${isHybrid ? "" : "quiet"}`}
              style={{ borderRadius: "6px", background: isHybrid ? "var(--accent)" : "transparent", color: isHybrid ? "#000" : "var(--text)" }}
              onClick={() => handleUpdateGeneral({ mode: "hybrid", cloud_enabled: true })}
              disabled={saving}
            >
              <Sliders size={14} style={{ marginRight: "4px" }} /> Hybrid
            </button>
            <button
              className={`button small ${isCloudOnly ? "" : "quiet"}`}
              style={{ borderRadius: "6px", background: isCloudOnly ? "var(--accent)" : "transparent", color: isCloudOnly ? "#000" : "var(--text)" }}
              onClick={() => handleUpdateGeneral({ mode: "cloud_only", cloud_enabled: true })}
              disabled={saving}
            >
              <Cloud size={14} style={{ marginRight: "4px" }} /> Cloud Only
            </button>
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "1rem", marginTop: "1rem" }}>
          {/* Cloud Access Toggle */}
          <div style={{ background: "rgba(0,0,0,0.2)", padding: "1rem", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.05)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <strong>Global Cloud Access</strong>
                <p className="small muted" style={{ margin: "2px 0 0" }}>When disabled, all external network requests are strictly forbidden.</p>
              </div>
              <button
                className={`button small ${settings.cloud_enabled ? "" : "quiet"}`}
                style={{ background: settings.cloud_enabled ? "var(--accent)" : "rgba(255,255,255,0.1)", color: settings.cloud_enabled ? "#000" : "var(--text)" }}
                onClick={() => handleUpdateGeneral({ cloud_enabled: !settings.cloud_enabled })}
                disabled={saving}
              >
                {settings.cloud_enabled ? <Cloud size={14} /> : <CloudOff size={14} />}
                {settings.cloud_enabled ? "Enabled" : "Disabled"}
              </button>
            </div>
          </div>

          {/* Cloud Fallback Toggle */}
          <div style={{ background: "rgba(0,0,0,0.2)", padding: "1rem", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.05)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <strong>Local Fallback on Error</strong>
                <p className="small muted" style={{ margin: "2px 0 0" }}>Fall back to local Ollama if an external cloud model fails or times out.</p>
              </div>
              <button
                className={`button small ${settings.allow_cloud_fallback ? "" : "quiet"}`}
                style={{ background: settings.allow_cloud_fallback ? "var(--accent)" : "rgba(255,255,255,0.1)", color: settings.allow_cloud_fallback ? "#000" : "var(--text)" }}
                onClick={() => handleUpdateGeneral({ allow_cloud_fallback: !settings.allow_cloud_fallback })}
                disabled={saving}
              >
                <ShieldCheck size={14} />
                {settings.allow_cloud_fallback ? "Authorized" : "Blocked"}
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* 2. PROVIDER MANAGEMENT */}
      <section className="setting-card" style={{ background: "rgba(255, 255, 255, 0.03)", border: "1px solid rgba(255, 255, 255, 0.08)", borderRadius: "12px", padding: "1.25rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
          <div>
            <h3 style={{ margin: 0, fontSize: "1.1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Key size={18} color="var(--accent)" /> Registered Providers
            </h3>
            <p className="small muted" style={{ margin: "0.25rem 0 0" }}>
              Credentials are encrypted at rest with Windows DPAPI. Plaintext keys are never stored in SQLite or exposed in logs.
            </p>
          </div>
          <button className="button small" onClick={() => setShowAddModal(true)}>
            <Plus size={14} /> Add Custom API
          </button>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          {settings.providers.map((p) => {
            const isOllama = p.provider_type === "ollama";
            const testResult = testResults[p.id];
            const isTesting = testingId === p.id;
            const hasPendingEdits =
              keyEdits[p.id] !== undefined ||
              endpointEdits[p.id] !== undefined ||
              modelEdits[p.id] !== undefined;

            return (
              <div
                key={p.id}
                style={{
                  background: "rgba(0, 0, 0, 0.3)",
                  border: `1px solid ${p.enabled ? "rgba(0, 240, 255, 0.2)" : "rgba(255, 255, 255, 0.05)"}`,
                  borderRadius: "10px",
                  padding: "1rem",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                    <div style={{ width: "32px", height: "32px", borderRadius: "8px", background: isOllama ? "rgba(0,240,255,0.15)" : "rgba(255,255,255,0.08)", display: "flex", alignItems: "center", justifyContent: "center" }}>
                      {isOllama ? <Cpu size={18} color="var(--accent)" /> : <Cloud size={18} />}
                    </div>
                    <div>
                      <strong style={{ fontSize: "1rem" }}>{p.name}</strong>
                      <span className="small muted" style={{ marginLeft: "0.5rem" }}>
                        ({p.provider_type.toUpperCase()})
                      </span>
                    </div>
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    {p.has_key ? (
                      <span className="badge" style={{ background: "rgba(0, 255, 136, 0.15)", color: "#00ff88", padding: "2px 8px", borderRadius: "4px", fontSize: "0.75rem", display: "flex", alignItems: "center", gap: "4px" }}>
                        <Lock size={12} /> DPAPI Secured
                      </span>
                    ) : !isOllama ? (
                      <span className="badge" style={{ background: "rgba(255, 170, 0, 0.15)", color: "#ffaa00", padding: "2px 8px", borderRadius: "4px", fontSize: "0.75rem" }}>
                        Key Missing
                      </span>
                    ) : null}

                    <button
                      className={`button small ${p.enabled ? "" : "quiet"}`}
                      onClick={() => handleToggleProvider(p)}
                      disabled={saving}
                    >
                      {p.enabled ? "Enabled" : "Disabled"}
                    </button>

                    {p.provider_type === "custom" && (
                      <button
                        className="button quiet small"
                        style={{ color: "#ff4444" }}
                        onClick={() => handleDeleteCustomProvider(p.id)}
                        disabled={saving}
                        title="Delete custom provider"
                      >
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "0.75rem", fontSize: "0.85rem" }}>
                  {/* Endpoint URL */}
                  <div>
                    <label className="ai-hud-label">Endpoint URL</label>
                    <input
                      type="text"
                      className="ai-hud-input"
                      style={{ width: "100%" }}
                      value={endpointEdits[p.id] !== undefined ? endpointEdits[p.id] : p.endpoint_url}
                      onChange={(e) => setEndpointEdits({ ...endpointEdits, [p.id]: e.target.value })}
                      placeholder="https://..."
                      disabled={isOllama}
                    />
                  </div>

                  {/* API Key */}
                  {!isOllama && (
                    <div>
                      <label className="ai-hud-label">
                        API Key {p.api_key_masked && <span style={{ color: "var(--accent)" }}>({p.api_key_masked})</span>}
                      </label>
                      <input
                        type="password"
                        className="ai-hud-input"
                        style={{ width: "100%" }}
                        value={keyEdits[p.id] !== undefined ? keyEdits[p.id] : ""}
                        onChange={(e) => setKeyEdits({ ...keyEdits, [p.id]: e.target.value })}
                        placeholder={p.has_key ? "•••••••••••• (Leave blank to keep)" : "Enter API key"}
                      />
                    </div>
                  )}

                  {/* Default Model */}
                  <div>
                    <label className="ai-hud-label">Default Model</label>
                    <div style={{ display: "flex", gap: "4px" }}>
                      <input
                        type="text"
                        className="ai-hud-input"
                        style={{ width: "100%" }}
                        value={modelEdits[p.id] !== undefined ? modelEdits[p.id] : p.default_model}
                        onChange={(e) => setModelEdits({ ...modelEdits, [p.id]: e.target.value })}
                        placeholder="e.g. gpt-4o-mini"
                      />
                      <button
                        className="button quiet small"
                        style={{ padding: "0 8px" }}
                        onClick={() => handleFetchModels(p.id)}
                        disabled={loadingModelsId === p.id}
                        title="Query available models"
                      >
                        <RefreshCw size={14} className={loadingModelsId === p.id ? "spin" : ""} />
                      </button>
                    </div>
                  </div>
                </div>

                {/* Model Catalog Dropdown if loaded */}
                {providerModels[p.id] && providerModels[p.id].length > 0 && (
                  <div style={{ marginTop: "0.5rem", padding: "0.5rem", background: "rgba(0,0,0,0.3)", borderRadius: "6px" }}>
                    <span className="small muted">Discovered Models: </span>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "4px", marginTop: "4px" }}>
                      {providerModels[p.id].slice(0, 8).map((m) => (
                        <button
                          key={m.id}
                          className="button quiet small"
                          style={{ fontSize: "0.75rem", padding: "2px 6px" }}
                          onClick={() => setModelEdits({ ...modelEdits, [p.id]: m.id })}
                        >
                          {m.id}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Test Connection / Save Action Row */}
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "0.75rem", paddingTop: "0.75rem", borderTop: "1px solid rgba(255,255,255,0.05)" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    <button
                      className="button quiet small"
                      onClick={() => handleTestConnection(p.id)}
                      disabled={isTesting}
                    >
                      <Activity size={14} className={isTesting ? "spin" : ""} />
                      {isTesting ? "Testing..." : "Test Connection"}
                    </button>

                    {testResult && (
                      <span
                        className="small"
                        style={{
                          color: testResult.success ? "#00ff88" : "#ff4444",
                          display: "flex",
                          alignItems: "center",
                          gap: "4px",
                        }}
                      >
                        {testResult.success ? <CheckCircle2 size={14} /> : <AlertTriangle size={14} />}
                        {testResult.message} ({testResult.latency_ms.toFixed(0)}ms)
                      </span>
                    )}
                  </div>

                  {hasPendingEdits && (
                    <button
                      className="button small"
                      style={{ background: "var(--accent)", color: "#000" }}
                      onClick={() => handleSaveProvider(p.id)}
                      disabled={saving}
                    >
                      Save Changes
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <SpeechRoutingSettings
        key={`${settings.routing.speech_synthesis?.provider ?? ""}:${settings.routing.speech_synthesis?.model ?? ""}:${settings.routing.speech_recognition?.provider ?? ""}`}
        settings={settings} saving={saving} onSave={handleUpdateGeneral}
        onSaveSpeechInput={handleSaveSpeechInput}
      />

      {/* 3. TASK-SPECIFIC MODEL ROUTING (HYBRID MODE) */}
      <section className="setting-card" style={{ background: "rgba(255, 255, 255, 0.03)", border: "1px solid rgba(255, 255, 255, 0.08)", borderRadius: "12px", padding: "1.25rem" }}>
        <div style={{ marginBottom: "1rem" }}>
          <h3 style={{ margin: 0, fontSize: "1.1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Sliders size={18} color="var(--accent)" /> Task Model Routing
          </h3>
          <p className="small muted" style={{ margin: "0.25rem 0 0" }}>
            In Hybrid mode, route individual AI tasks to your preferred specialized providers.
          </p>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "1rem" }}>
          {[
            { key: "general_chat", label: "General Chat", desc: "Everyday conversation & queries" },
            { key: "coding", label: "Coding & Builders", desc: "Software engineering & script creation" },
            { key: "vision", label: "Vision & OCR", desc: "Camera feeds, screen inspection & image analysis" },
            { key: "reasoning", label: "Complex Reasoning", desc: "Deep logic, mathematics & research" },
            { key: "skills", label: "Custom Skills Engine", desc: "Multi-step tool workflow execution" },
          ].map((task) => {
            const currentRoute = settings.routing[task.key] || { provider: "ollama", model: "qwen3.5:4b" };
            return (
              <div
                key={task.key}
                style={{
                  background: "rgba(0, 0, 0, 0.2)",
                  border: "1px solid rgba(255, 255, 255, 0.05)",
                  borderRadius: "8px",
                  padding: "0.75rem 1rem",
                }}
              >
                <div style={{ marginBottom: "0.5rem" }}>
                  <strong>{task.label}</strong>
                  <p className="small muted" style={{ margin: 0 }}>{task.desc}</p>
                </div>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <select
                    className="ai-hud-select"
                    style={{ flex: 1 }}
                    value={currentRoute.provider}
                    onChange={(e) => {
                      const newProv = e.target.value;
                      const defMod = settings.providers.find((p) => p.id === newProv)?.default_model || "";
                      handleUpdateGeneral({
                        routing: {
                          ...settings.routing,
                          [task.key]: { provider: newProv, model: defMod },
                        },
                      });
                    }}
                    disabled={saving || isLocalOnly}
                  >
                    {settings.providers.map((p) => (
                      <option key={p.id} value={p.id} style={{ background: "#061720", color: "#00f0ff" }}>
                        {p.name} {p.enabled ? "" : "(Disabled)"}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 4. USAGE & ESTIMATED COST TRACKER */}
      {usage && (
        <section className="setting-card" style={{ background: "rgba(255, 255, 255, 0.03)", border: "1px solid rgba(255, 255, 255, 0.08)", borderRadius: "12px", padding: "1.25rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
            <div>
              <h3 style={{ margin: 0, fontSize: "1.1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <DollarSign size={18} color="var(--accent)" /> AI Usage & Cost Tracker
              </h3>
              <p className="small muted" style={{ margin: "0.25rem 0 0" }}>
                Estimated costs using official published pricing. Local inference is 100% free ($0.00).
              </p>
            </div>
            <button className="button quiet small" onClick={handleResetUsage} disabled={saving}>
              Reset Metrics
            </button>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
            <div style={{ background: "rgba(0,0,0,0.3)", padding: "1rem", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.05)" }}>
              <span className="small muted">Total Requests</span>
              <div style={{ fontSize: "1.4rem", fontWeight: "bold", marginTop: "4px" }}>
                {usage.total_requests}
              </div>
              <span className="small muted">{usage.total_errors} errors</span>
            </div>

            <div style={{ background: "rgba(0,0,0,0.3)", padding: "1rem", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.05)" }}>
              <span className="small muted">Tokens Processed</span>
              <div style={{ fontSize: "1.4rem", fontWeight: "bold", marginTop: "4px" }}>
                {usage.total_tokens.toLocaleString()}
              </div>
              <span className="small muted">In: {usage.total_input_tokens.toLocaleString()} | Out: {usage.total_output_tokens.toLocaleString()}</span>
            </div>

            <div style={{ background: "rgba(0,0,0,0.3)", padding: "1rem", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.05)" }}>
              <span className="small muted">Today's Estimated Cost</span>
              <div style={{ fontSize: "1.4rem", fontWeight: "bold", marginTop: "4px", color: "var(--accent)" }}>
                ${usage.daily_cost_usd.toFixed(4)}
              </div>
              <span className="small muted">Cap: ${usage.daily_budget_usd.toFixed(2)} / day</span>
            </div>

            <div style={{ background: "rgba(0,0,0,0.3)", padding: "1rem", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.05)" }}>
              <span className="small muted">All-Time Estimated Cost</span>
              <div style={{ fontSize: "1.4rem", fontWeight: "bold", marginTop: "4px" }}>
                ${usage.total_cost_usd.toFixed(4)}
              </div>
              <span className="small muted">Local Ollama: $0.00</span>
            </div>
          </div>
        </section>
      )}

      {/* ADD CUSTOM PROVIDER MODAL */}
      {showAddModal && (
        <div
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: "rgba(0, 0, 0, 0.75)",
            backdropFilter: "blur(4px)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 9999,
          }}
        >
          <div
            style={{
              background: "#12141a",
              border: "1px solid rgba(0, 240, 255, 0.3)",
              borderRadius: "12px",
              padding: "1.5rem",
              width: "480px",
              maxWidth: "90vw",
              boxShadow: "0 10px 40px rgba(0,0,0,0.8)",
            }}
          >
            <h3 style={{ margin: "0 0 1rem" }}>Add Custom AI Provider</h3>

            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", fontSize: "0.85rem" }}>
              <div>
                <label className="ai-hud-label">Identifier (Slug)</label>
                <input
                  type="text"
                  className="ai-hud-input"
                  style={{ width: "100%", marginTop: "4px" }}
                  placeholder="e.g. together-ai, groq, vllm-local"
                  value={newCustom.id}
                  onChange={(e) => setNewCustom({ ...newCustom, id: e.target.value })}
                />
              </div>

              <div>
                <label className="ai-hud-label">Display Name</label>
                <input
                  type="text"
                  className="ai-hud-input"
                  style={{ width: "100%", marginTop: "4px" }}
                  placeholder="e.g. Together AI (Llama-3.3)"
                  value={newCustom.name}
                  onChange={(e) => setNewCustom({ ...newCustom, name: e.target.value })}
                />
              </div>

              <div>
                <label className="ai-hud-label">
                  Base URL <span style={{ color: "var(--accent)" }}>(HTTPS required for remote)</span>
                </label>
                <input
                  type="text"
                  className="ai-hud-input"
                  style={{ width: "100%", marginTop: "4px" }}
                  placeholder="https://api.together.xyz/v1"
                  value={newCustom.endpoint_url}
                  onChange={(e) => setNewCustom({ ...newCustom, endpoint_url: e.target.value })}
                />
              </div>

              <div>
                <label className="ai-hud-label">API Key</label>
                <input
                  type="password"
                  className="ai-hud-input"
                  style={{ width: "100%", marginTop: "4px" }}
                  placeholder="Bearer token or API key"
                  value={newCustom.api_key}
                  onChange={(e) => setNewCustom({ ...newCustom, api_key: e.target.value })}
                />
              </div>

              <div>
                <label className="ai-hud-label">Model Identifier</label>
                <input
                  type="text"
                  className="ai-hud-input"
                  style={{ width: "100%", marginTop: "4px" }}
                  placeholder="e.g. meta-llama/Llama-3.3-70B-Instruct-Turbo"
                  value={newCustom.default_model}
                  onChange={(e) => setNewCustom({ ...newCustom, default_model: e.target.value })}
                />
              </div>

              <div className="small muted" style={{ background: "rgba(0,0,0,0.3)", padding: "0.5rem", borderRadius: "6px" }}>
                🔒 SSRF Protected: Remote endpoints require HTTPS. Loopback HTTP is permitted for local dev servers (127.0.0.1:8000). Private network IP ranges are rejected.
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "1.25rem" }}>
              <button className="button quiet" onClick={() => setShowAddModal(false)}>
                Cancel
              </button>
              <button
                className="button"
                style={{ background: "var(--accent)", color: "#000" }}
                onClick={handleCreateCustom}
                disabled={saving}
              >
                Register Provider
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
