# Implementation Plan: Push-to-Talk Conversation Loop & Reactive Voice Ring

**Date:** 19 October 2026  
**Scope:** Phase 3, Step 1 of ADIX Assistant Roadmap  

---

## Proposed Changes

### 1. Backend SQLite Store & Schemas
- `backend/adix/store.py`:
  - Add `conversation` table to SQLite schema with columns: `id`, `role`, `text`, `language`, `verified`, `audio_path`, `created_at`.
  - Add `add_message(role: str, text: str, language: str = "en", verified: bool = True, audio_path: str | None = None) -> dict`.
  - Add `conversation(limit: int = 50) -> list[dict]`.
  - Add `clear_conversation()`.
- `backend/adix/schemas.py`:
  - Add `VoiceInteractionRequest(audio_base64: str | None, request_id: str | None, text: str | None, language: Literal["auto", "bn", "en"] | None)`.

### 2. Backend Interaction API
- `backend/adix/app.py`:
  - Update `snapshot()` to return real `app.state.store.conversation()`.
  - Implement `POST /api/voice/interaction`:
    - Strict owner verification gate: must pass `verifier.verify_utterance(audio)` with `allow` or validate recent `request_id`.
    - Language resolution: matches detected utterance language (Bengali if Bengali characters, else English), or respects explicit user setting (`settings["language"]`).
    - Local response generation: context-aware response in the resolved language.
    - Speech synthesis: generates audio WAV for assistant reply using selected profile.
    - Half-duplex coordination: sets `capture.set_speaking(True)` during playback.
    - Persists owner utterance and assistant reply to SQLite.
  - Implement `GET /api/conversation/audio/{audio_id}`:
    - Serves generated WAV file.

### 3. Frontend Types & API
- `frontend/src/types.ts`:
  - Update `ConversationMessage`: `{ id: string; role: "owner" | "assistant"; text: string; language: "bn" | "en"; verified: boolean; audio_url?: string; created_at: string; }`.
  - Add `VoiceInteractionResponse`.
- `frontend/src/api.ts`:
  - Add `voiceInteraction(req: VoiceInteractionRequest)`.
- `frontend/src/useAdix.ts`:
  - Add `sendVoiceInteraction(req)` method.
  - Track `ringLevel` and `ringState` for real-time reactivity.

### 4. Frontend UI: Reactive VoiceRing & Push-to-Talk Dashboard
- `frontend/src/components/VoiceRing.tsx`:
  - Modulate ring scale, orbital speed, and glow from actual `level` and `state`.
- `frontend/src/views/Dashboard.tsx`:
  - Add interactive Push-to-Talk button with click/hold states and mic audio recording.
  - Connect live mic RMS to `VoiceRing`.
  - Render conversation turns in the Conversation aside panel with `VERIFIED OWNER` and language badges.
  - Provide audio playback button for assistant responses.

### 5. Verification & Tests
- Create `backend/tests/test_conversation_interaction.py`.
- Update `frontend/tests/App.test.tsx` and related tests.
- Run full pytest suite, Ruff, frontend Vitest, and production build.
- Update `Documatiation.md`, `docs/IMPLEMENTATION-STATUS.md`, and `docs/PROJECT-HANDOFF.md`.
