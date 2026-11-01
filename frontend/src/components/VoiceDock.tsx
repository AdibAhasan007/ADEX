import {
  ArrowUp,
  FileCode,
  FileText,
  Globe2,
  Image as ImageIcon,
  Mic,
  MicOff,
  Monitor,
  Plus,
  Square,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type ChangeEvent, type KeyboardEvent } from "react";
import { api } from "../api";
import type { AdixState } from "../useAdix";
import type { FileAttachment, View } from "../types";
import { disposePlaybackMeter, startPlaybackMeter } from "../audio/playbackMeter";

export function VoiceDock({
  state,
  onSetup,
  view = "Assistant",
}: {
  state: AdixState;
  onSetup: () => void;
  view?: View;
}) {
  const isCapturing = Boolean(state.snapshot?.voice?.capturing);
  const commandsReady = state.snapshot?.voice?.command_authorization_ready === true;
  const isChatAvailable = Boolean(state.connected && commandsReady && state.snapshot?.settings.typed_commands === true && view === "Assistant");

  const [inputText, setInputText] = useState("");
  const [attachments, setAttachments] = useState<FileAttachment[]>([]);
  const [isSending, setIsSending] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const responseAudioRef = useRef<HTMLAudioElement | null>(null);
  const responseMeterCleanupRef = useRef<(() => void) | null>(null);

  const stopResponseAudio = () => {
    const audio = responseAudioRef.current;
    if (!audio) return;
    audio.onended = audio.onerror = null;
    responseMeterCleanupRef.current?.();
    responseMeterCleanupRef.current = null;
    audio.pause();
    disposePlaybackMeter(audio);
    responseAudioRef.current = null;
    state.setRingLevel(0);
  };

  useEffect(() => {
    window.addEventListener("adix-stop-speech-preview", stopResponseAudio);
    return () => {
      window.removeEventListener("adix-stop-speech-preview", stopResponseAudio);
      stopResponseAudio();
    };
  }, []);

  const toggleMic = () => {
    if (!state.connected || (state.busy && !isCapturing) || (!commandsReady && !isCapturing)) return;
    void state.control(isCapturing ? "mute" : "unmute");
  };

  const handleStop = () => {
    if (!state.connected) return;
    state.setRingState(isCapturing ? "armed" : "mic_off");
    void state.control("stop");
  };

  // File & Photo Attachment Upload Handler
  const handleFilesSelected = (e: ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    Array.from(files).forEach((file) => {
      const isImg = file.type.startsWith("image/");
      const isTextFile =
        file.type.includes("text") ||
        file.type.includes("json") ||
        /\.(txt|md|py|ts|js|jsx|tsx|json|csv|html|css|yaml|yml)$/i.test(file.name);

      const reader = new FileReader();

      if (isImg) {
        reader.onload = () => {
          const result = reader.result as string;
          const base64Data = result.split(",")[1] || "";
          setAttachments((prev) => [
            ...prev,
            {
              name: file.name,
              type: file.type || "image/png",
              size: file.size,
              preview_url: result,
              data_base64: base64Data,
            },
          ]);
        };
        reader.readAsDataURL(file);
      } else if (isTextFile) {
        reader.onload = () => {
          const textContent = reader.result as string;
          setAttachments((prev) => [
            ...prev,
            {
              name: file.name,
              type: file.type || "text/plain",
              size: file.size,
              content_text: textContent,
            },
          ]);
        };
        reader.readAsText(file);
      } else {
        // PDF or binary document
        reader.onload = () => {
          const result = reader.result as string;
          const base64Data = result.split(",")[1] || "";
          setAttachments((prev) => [
            ...prev,
            {
              name: file.name,
              type: file.type || "application/octet-stream",
              size: file.size,
              data_base64: base64Data,
            },
          ]);
        };
        reader.readAsDataURL(file);
      }
    });

    // Reset input so same file can be selected again
    e.target.value = "";
  };

  const removeAttachment = (indexToRemove: number) => {
    setAttachments((prev) => prev.filter((_, idx) => idx !== indexToRemove));
  };

  // Submit Typed / Attached Turn to ADIX
  const handleSend = async () => {
    const textToSend = inputText.trim();
    if (!isChatAvailable || (!textToSend && attachments.length === 0) || isSending || !state.connected) {
      return;
    }

    setIsSending(true);
    state.setRingState("thinking");

    try {
      const resp = await state.sendVoiceInteraction({
        text: textToSend || undefined,
        language: state.snapshot?.settings.language === "auto" ? undefined : state.snapshot?.settings.language,
        attachments: attachments.length > 0 ? attachments : undefined,
      });

      setInputText("");
      setAttachments([]);

      if (resp && resp.assistant_message && resp.assistant_message.audio_url) {
        stopResponseAudio();
        state.setRingState("speaking");
        const audio = new Audio(resp.assistant_message.audio_url);
        responseAudioRef.current = audio;
        responseMeterCleanupRef.current = startPlaybackMeter(audio, state.setRingLevel);
        const finish = () => {
          if (responseAudioRef.current !== audio) return;
          stopResponseAudio();
          state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
        };
        audio.onended = finish;
        audio.onerror = finish;
        void audio.play()?.catch(finish);
      } else {
        state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
      }
    } catch (err) {
      state.setNotice(err instanceof Error ? err.message : "Interaction failed");
      state.setRingState(state.snapshot?.voice?.capturing ? "armed" : "mic_off");
    } finally {
      setIsSending(false);
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  };

  return (
    <div className={`voice-area ${view === "Settings" ? "voice-area-hidden-settings" : ""}`}>
      {/* If Chat is available (Connected, Enrolled, and on Assistant View): Render Gemini-Style Unified Input Console */}
      {isChatAvailable ? (
        <div className="gemini-chat-dock">
          {/* Attachment Chips Bar */}
          {attachments.length > 0 && (
            <div className="chat-attachments-tray" role="region" aria-label="Attached files">
              {attachments.map((att, idx) => (
                <div key={idx} className="chat-attachment-chip">
                  {att.preview_url ? (
                    <img src={att.preview_url} alt={att.name} className="attachment-thumb" />
                  ) : att.type.includes("image") ? (
                    <ImageIcon size={14} className="attachment-icon" />
                  ) : att.name.endsWith(".py") || att.name.endsWith(".ts") || att.name.endsWith(".js") ? (
                    <FileCode size={14} className="attachment-icon" />
                  ) : (
                    <FileText size={14} className="attachment-icon" />
                  )}
                  <span className="attachment-name" title={att.name}>
                    {att.name.length > 18 ? `${att.name.slice(0, 15)}...` : att.name}
                  </span>
                  <span className="attachment-size">({roundKb(att.size)}KB)</span>
                  <button
                    type="button"
                    className="attachment-remove-btn"
                    onClick={() => removeAttachment(idx)}
                    title="Remove attachment"
                    aria-label={`Remove ${att.name}`}
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Main Gemini Capsule Input Bar */}
          <div className="gemini-input-capsule">
            {/* Hidden File Input */}
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="image/*,.pdf,.txt,.doc,.docx,.py,.ts,.js,.json,.csv,.md"
              onChange={handleFilesSelected}
              style={{ display: "none" }}
              aria-hidden="true"
            />

            {/* + Add Photo and Files Button */}
            <button
              type="button"
              className="chat-action-btn add-file-btn"
              onClick={() => fileInputRef.current?.click()}
              title="Add Photo and Files (+)"
              aria-label="Add Photo and Files"
            >
              <Plus size={18} />
            </button>

            {/* Screen Snap & Attach Button */}
            <button
              type="button"
              className="chat-action-btn"
              onClick={async () => {
                try {
                  const res = await api.captureDesktopScreen();
                  if (res?.data_url) {
                    setAttachments((prev) => [
                      ...prev,
                      {
                        name: "screen_capture.bmp",
                        type: "image/bmp",
                        size: res.bytes || 250000,
                        data_url: res.data_url,
                      },
                    ]);
                  }
                } catch {
                  state.setNotice("Screen capture failed or unavailable.");
                }
              }}
              title="Snap Desktop Screen & Attach"
              aria-label="Attach Desktop Screenshot"
            >
              <Monitor size={17} />
            </button>

            {/* Normal Type Text Input */}
            <input
              type="text"
              role="textbox"
              className="gemini-text-input"
              placeholder="Ask ADIX anything in English or বাংলা... (Press Enter to send)"
              aria-label="Ask ADIX anything"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isSending || state.busy}
            />

            {/* Voice Type (Mic) Button */}
            <button
              type="button"
              className="chat-action-btn voice-type-btn"
              disabled
              title="Voice typing requires trusted local backend transcription."
              aria-label="Voice typing"
            >
              <Mic size={18} />
            </button>

            {/* Send Button */}
            <button
              type="button"
              className={`chat-action-btn send-btn ${inputText.trim() || attachments.length > 0 ? "active" : ""}`}
              onClick={() => void handleSend()}
              disabled={(!inputText.trim() && attachments.length === 0) || isSending || state.busy}
              title="Send message (Enter)"
              aria-label="Send message"
            >
              <ArrowUp size={18} />
            </button>

            {/* Authoritative Physical Stop Button */}
            <button
              type="button"
              className="button danger chat-stop-btn"
              onClick={handleStop}
              disabled={!state.connected}
              title="Stop active tasks and voice output"
            >
              <Square size={13} fill="currentColor" />
              Stop
            </button>
          </div>
        </div>
      ) : (
        /* Classic dock bar for offline or non-Assistant views. */
        <div className="voice-dock">
          <div className="idle-wave" aria-hidden="true">
            {Array.from({ length: 25 }, (_, i) => (
              <i key={i} />
            ))}
          </div>
          <div className="transcript">
            <span className="mono">VOICE TRANSCRIPT</span>
            <p>
              {state.snapshot?.conversation && state.snapshot.conversation.length > 0
                ? `${state.snapshot.conversation[state.snapshot.conversation.length - 1].role === "owner" ? "Adib: " : "ADIX: "}“${state.snapshot.conversation[state.snapshot.conversation.length - 1].text}”`
                : state.connected
                  ? isCapturing
                    ? "Microphone is live and listening."
                    : commandsReady
                      ? "Use Push-to-Talk for voice commands. Typed commands are disabled."
                      : "Voice commands are currently unavailable."
                  : "Connect the local service to continue."}
            </p>
          </div>
          <button
            type="button"
            className={`mic-button ${isCapturing ? "capturing" : ""}`}
            onClick={toggleMic}
            disabled={!state.connected || (!isCapturing && (state.busy || !commandsReady))}
            aria-label={
              !state.connected || !commandsReady
                ? "Microphone unavailable"
                : isCapturing
                  ? "Mute microphone"
                  : "Arm microphone"
            }
            title={isCapturing ? "Click to mute microphone" : !commandsReady ? "Voice input is unavailable" : "Click to arm microphone"}
          >
            {isCapturing ? <Mic size={24} /> : <MicOff size={24} />}
          </button>
          <button
            type="button"
            className={`button quiet mute-button ${isCapturing ? "active" : ""}`}
            onClick={toggleMic}
            disabled={!state.connected || (!isCapturing && (state.busy || !commandsReady))}
            aria-label={isCapturing ? "Mute microphone" : !commandsReady ? "Microphone unavailable" : "Arm microphone"}
            title={isCapturing ? "Mute microphone" : !commandsReady ? "Voice input is unavailable" : "Arm microphone"}
          >
            {isCapturing ? <Mic size={17} /> : <MicOff size={17} />}
            {isCapturing ? "Mic on" : "Mic off"}
          </button>
          <button
            type="button"
            className="button danger"
            onClick={handleStop}
            disabled={!state.connected}
            title="Stop active tasks and voice output"
          >
            <Square size={14} fill="currentColor" />
            Stop
          </button>
        </div>
      )}

      {/* Footer Meta Details */}
      <div className="voice-meta">
        <span>
          <Globe2 size={15} />{" "}
          {
            (
              {
                auto: "Auto language",
                bn: "বাংলা",
                en: "English",
              } as const
            )[state.snapshot?.settings.language ?? "auto"]
          }
        </span>
        <span className="language-list">
          বাংলা <b>·</b> English
        </span>
        <button className="text-button" onClick={onSetup}>
          "Voice settings"
        </button>
        <span className="mic-state">
          <i className={`dot ${isCapturing ? "green" : ""}`} />
          {isCapturing ? "Mic live" : "Mic off"}
        </span>
      </div>
    </div>
  );
}

function roundKb(bytes: number): number {
  return Math.round((bytes / 1024) * 10) / 10;
}
