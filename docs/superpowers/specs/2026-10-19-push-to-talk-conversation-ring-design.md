# Design Specification: Push-to-Talk Conversation Loop & Reactive Voice Ring

**Date:** 19 October 2026  
**Scope:** Phase 3, Step 1 of ADIX Assistant Roadmap  
**Target:** Verified push-to-talk voice interaction loop, auto-matched response language routing (Bengali & English), half-duplex TTS interlock, persistent SQLite conversation history, and live audio-reactive central ring.

---

## 1. Context & Invariants

Per `Documatiation.md` §§4, 7.1, 7.2, 11, 15, 17 and `AGENTS.md`:
- **Owner Verification on Every Utterance:** No voice interaction turn is accepted without backend speaker verification passing (`decision == "allow"`). Impostors or uncertain audio are rejected and discarded silently without response synthesis or task creation.
- **Bilingual Response Language Routing:**
  - If `settings["language"] == "auto"`: Response language strictly matches the detected language of the verified owner utterance (Bengali `bn` or English `en`).
  - If `settings["language"] == "bn"` or `"en"`: Explicit user preference overrides auto-detection.
  - Hindi (`hi`) remains completely rejected and removed.
- **Approved Voices:**
  - Female profile: English Heart (`af_heart`), Bengali Rashmi.
  - Male profile: English Puck (`am_puck`), Bengali Tapan.
- **Half-Duplex Interlock:** Assistant speech output activates `CaptureController.set_speaking(True)`, preventing acoustic loopback or assistant self-triggering.
- **Persistent Conversation History:** Stored locally in SQLite (`%LOCALAPPDATA%/ADIX/state.sqlite3`), ordered chronologically, recording message id, role (`owner` / `assistant`), text, language (`bn` / `en`), verified status, and optional audio path.
- **Live Reactive Central Ring:** Central SVG/Canvas geometry responds to real microphone RMS level during listening and playback level during speech.

---

## 2. Interaction Lifecycle & State Machine

```mermaid
stateDiagram-v2
    [*] --> MicOff
    MicOff --> Armed: Owner enrolled & Mic unmuted
    Armed --> Listening: Push-to-Talk pressed
    Listening --> Verifying: Utterance completed (PTT released / VAD hangover)
    Verifying --> Armed: Impostor / uncertain speaker (discarded silently)
    Verifying --> Thinking: Owner verified ("allow")
    Thinking --> Speaking: Assistant response text & audio synthesized
    Speaking --> Armed: Playback completed (half-duplex unmutes)
    Listening --> MicOff: Stop or Mute pressed
    Verifying --> MicOff: Stop or Mute pressed
    Speaking --> MicOff: Stop or Mute pressed
```

---

## 3. Backend Architecture

### 3.1 SQLite Conversation Schema & Store API (`backend/adix/store.py`)
- Schema:
  ```sql
  CREATE TABLE IF NOT EXISTS conversation (
      id TEXT PRIMARY KEY,
      role TEXT NOT NULL,          -- 'owner' | 'assistant'
      text TEXT NOT NULL,
      language TEXT NOT NULL,      -- 'bn' | 'en'
      verified BOOLEAN NOT NULL,
      audio_path TEXT,
      created_at TEXT NOT NULL
  );
  ```
- Methods:
  - `add_message(role: str, text: str, language: str = "en", verified: bool = True, audio_path: str | None = None) -> dict`: Inserts and returns the message.
  - `conversation(limit: int = 50) -> list[dict]`: Returns recent verified conversation turns.
  - `clear_conversation()`: Clears history on reset.

### 3.2 Voice Interaction Endpoint (`backend/adix/app.py`)
- `POST /api/voice/interaction`:
  - Request body:
    ```python
    class VoiceInteractionRequest(BaseModel):
        audio_base64: str | None = None
        request_id: str | None = None
        text: str | None = None
        language: Literal["auto", "bn", "en"] | None = None
    ```
  - Gate Verification:
    - Verifies via `app.state.verifier.verify_utterance(audio_bytes)` or `validate_receipt(request_id)`.
    - If `decision != "allow"`: Returns `403` with verification failure reason.
  - Language Resolution:
    - Detects Bengali script in utterance text (`re.search(r"[\u0980-\u09FF]", text)`) $\rightarrow$ `"bn"`, otherwise `"en"`.
    - If user setting is explicit `"bn"` or `"en"`, uses that preference.
  - Response Generation:
    - Generates context-appropriate assistant response in the resolved language.
    - If dictation mode ("টাইপিং শুরু করো" / "Start dictation"): flags `dictating = True`.
    - Otherwise, generates assistant answer/acknowledgement.
  - Assistant Speech Synthesis:
    - Generates audio file in `data_root / "conversation_audio" / f"{turn_id}.wav"` using selected profile voice.
  - Store Messages:
    - Records owner message and assistant reply in SQLite.
  - Return:
    ```json
    {
      "verified": true,
      "decision": "allow",
      "owner_message": { "id": "...", "role": "owner", "text": "...", "language": "bn" },
      "assistant_message": { "id": "...", "role": "assistant", "text": "...", "language": "bn", "audio_url": "/api/conversation/audio/{turn_id}" },
      "language": "bn",
      "dictating": false
    }
    ```
- `GET /api/conversation/audio/{audio_id}`:
  - Serves generated WAV audio with `audio/wav` MIME type and `nosniff` headers.

---

## 4. Frontend Architecture

### 4.1 Push-to-Talk & Central Reactive Ring
- `VoiceRing.tsx`:
  - Receives `level`: float (0.0 to 1.0) and `state`: `"mic_off" | "armed" | "listening" | "verifying" | "thinking" | "speaking"`.
  - Scales central core and orbital glows dynamically with actual audio energy: `transform: scale(1 + level * 0.25)`.
  - Animates orbital paths and status label accordingly.
- `Dashboard.tsx`:
  - Push-to-Talk interaction button:
    - Enabled when `voice.state === "ready"` / enrolled.
    - Click-to-start / Click-to-stop or hold-to-speak.
    - Captures microphone audio using Web Audio API / `MediaRecorder`.
    - Submits to `api.voiceInteraction(...)`.
    - On response, plays assistant audio and triggers speech level animation.
  - Conversation Panel:
    - Displays active conversation history loaded from `snapshot.conversation`.
    - Highlights `VERIFIED OWNER` and language badge (`BN` / `EN`).
    - Audio play button for assistant utterances.

---

## 5. Verification Plan
1. **Store Tests**: SQLite `conversation` table round-trip, ordering, message addition, and query.
2. **API Tests**:
   - `POST /api/voice/interaction` unenrolled $\rightarrow$ 403.
   - `POST /api/voice/interaction` impostor audio $\rightarrow$ 403.
   - `POST /api/voice/interaction` verified owner Bengali utterance $\rightarrow$ 200, responds in Bengali with approved voice profile.
   - `POST /api/voice/interaction` verified owner English utterance $\rightarrow$ 200, responds in English.
   - `GET /api/conversation/audio/{id}` returns valid 200 WAV.
3. **Frontend Tests**:
   - Push-to-talk button state in Dashboard.
   - Conversation panel renders owner and assistant messages with language badges.
   - Production Vite build and Vitest suite pass.
