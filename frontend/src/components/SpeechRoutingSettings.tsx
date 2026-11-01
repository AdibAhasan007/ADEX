import { useState } from "react";
import type { AISettings } from "../types";

const ttsModels = [
  "gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview",
  "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts",
];

const sttModels = [
  "gemini-flash-lite-latest",
  "gemini-3.5-flash-lite",
  "gemini-3.1-flash-lite-preview",
  "gemini-3.8-flash",
];

export function SpeechRoutingSettings({ settings, saving, onSave, onSaveSpeechInput }: {
  settings: AISettings;
  saving: boolean;
  onSave: (patch: Partial<AISettings>) => Promise<void>;
  onSaveSpeechInput?: (route: { provider: string; model: string }) => Promise<void>;
}) {
  const route = settings.routing.speech_synthesis;
  const [provider, setProvider] = useState(route?.provider ?? "");
  const [model, setModel] = useState(route?.model ?? "");
  const local = provider === "local";
  const valid = local || provider === "gemini" && ttsModels.includes(model);
  const inputRoute = settings.routing.speech_recognition;
  const google = settings.providers.find(item => item.id === "gemini");
  const [inputProvider, setInputProvider] = useState(inputRoute?.provider ?? "");
  const [inputModel, setInputModel] = useState(inputRoute?.model || "gemini-3.8-flash");
  const [allowRecordings, setAllowRecordings] = useState(inputRoute?.provider === "gemini" && Boolean(google?.supported_capabilities.includes("audio")));
  const inputAllowed = inputProvider === "local" || inputProvider === "gemini" && allowRecordings && settings.cloud_enabled && google?.enabled;

  return <><section className="setting-card" aria-labelledby="speech-output-title">
    <h3 id="speech-output-title">Speech output</h3>
    <p className="small muted">ADEX uses Puck and MIMI uses Aoede with Google speech. Local mode keeps Puck/Tapan and Heart/Rashmi. Activate a persona to check its selected voice.</p>
    <p className="small muted">Cloud speech requires cloud access and an enabled Google provider. Each request uses this one model; a failure keeps the previous persona selected.</p>
    <div className="field-grid">
      <label>Speech output provider
        <select className="speech-routing-select" aria-label="Speech output provider" value={provider} disabled={saving} onChange={event => {
          const next = event.target.value;
          setProvider(next);
          setModel(next === "local" ? "selected-voices-v1" : next === "gemini" ? ttsModels[0] : "");
        }}>
          <option value="">Choose an engine</option>
          <option value="local">Selected local voices</option>
          <option value="gemini">Google Gemini speech</option>
        </select>
      </label>
      <label>Speech output model
        <select className="speech-routing-select" aria-label="Speech output model" value={model} disabled={saving || !provider || local} onChange={event => setModel(event.target.value)}>
          <option value="">Choose a model</option>
          {local ? <option value="selected-voices-v1">Existing local voice pair</option> : ttsModels.map(id => <option key={id} value={id}>{id}</option>)}
          {model && !local && !ttsModels.includes(model) && <option value={model}>{model} · review required</option>}
        </select>
      </label>
    </div>
    <p className="small muted">{settings.mode === "local_only" ? "Local Only uses your existing local pair; no text is uploaded." : "Save an explicit engine and model before cloud persona activation. Account availability and voice quality are checked separately."}</p>
    <button className="button quiet" disabled={saving || !valid} onClick={() => void onSave({
      routing: { ...settings.routing, speech_synthesis: { provider, model } },
    })}>Save speech output</button>
    <p className="small muted">Cloud audio is limited to 50 requests per direction each day. Audio billing is not included in the token cost estimate.</p>
  </section>
  <section className="setting-card" aria-labelledby="speech-input-title">
    <h3 id="speech-input-title">Speech input</h3>
    <p className="small muted">Transcription supports Bengali and English. Cloud recordings go to Google; Local Only keeps recordings on this computer. A transcript does not approve speaker identity.</p>
    <div className="field-grid">
      <label>Speech input provider
        <select className="speech-routing-select" aria-label="Speech input provider" disabled={saving} value={inputProvider} onChange={event => {
          const next = event.target.value;
          setInputProvider(next);
          setAllowRecordings(false);
          if (next === "local") setInputModel("pinned-whisper-v1");
          else if (next === "gemini" && (!inputModel || inputModel === "pinned-whisper-v1")) setInputModel("gemini-flash-lite-latest");
        }}>
          <option value="">Choose an engine</option>
          <option value="local">Pinned local Whisper</option>
          <option value="gemini">Google · gemini-3.8-flash</option>
        </select>
      </label>
      {inputProvider === "gemini" && (
        <label>Speech input model
          <select className="speech-routing-select" aria-label="Speech input model" disabled={saving} value={inputModel} onChange={event => setInputModel(event.target.value)}>
            {sttModels.map(id => (
              <option key={id} value={id}>
                {id}{id === "gemini-flash-lite-latest" ? " (Fastest, 2.5s)" : ""}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
    {inputProvider === "gemini" && <label className="checkbox-row">
      <input type="checkbox" checked={allowRecordings} disabled={saving} onChange={event => setAllowRecordings(event.target.checked)} />
      Allow Google to transcribe my recordings
    </label>}
    {inputProvider === "gemini" && (!settings.cloud_enabled || !google?.enabled) && <p className="small muted">Enable cloud access and the Google provider first.</p>}
    <button className="button quiet" disabled={saving || !inputAllowed || !onSaveSpeechInput} onClick={() => {
      if (onSaveSpeechInput) void onSaveSpeechInput({ provider: inputProvider, model: inputProvider === "local" ? "pinned-whisper-v1" : inputModel });
    }}>Save speech input</button>
    <p className="small muted">Changing the recognizer starts a separate comparison round after you archive older voice checks. Your enrollment is preserved.</p>
  </section></>;
}
