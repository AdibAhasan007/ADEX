# Recognition upgrade implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline, with isolated frontend/review subtasks. Preserve the existing non-Git workspace.

**Goal:** Improve fixed Bengali/Hindi recognition with a measured local model change and identify the actual recognizer used by every new report.

**Architecture:** Compare the existing pinned Whisper small with pinned large-v3-turbo using identical saved WAVs and identical decoding options. Adopt turbo only if script/character agreement improves on Bengali and Hindi while English remains correct and the laptop completes bounded checks. Keep one CPU/int8 transcriber per cancellable speech worker; all selected TTS voices remain unchanged.

**Tech stack:** Existing FastAPI/Python/SQLite, faster-whisper 1.2.1, CTranslate2 4.8.3, React/TypeScript. No new inference service/dependency.

**Spec:** `Documatiation.md` sections 1, 2, 14–15 and the approved remaining-work instructions; `docs/voice-preferences.json`; measured failures in `docs/selected-voice-live-female.json` and `docs/speech-decoder-probe.json`.

## Constraints and review focus

- No paid service, cloud inference, runtime model download, owner enrollment or microphone/command gate changes.
- New public download is explicit, revision/size/SHA256 pinned, outside OneDrive in the existing ADIX data directory. Preserve small assets for historical comparison.
- Turbo requires matching `preprocessor_config.json` with 128 mel bins plus matching tokenizer/vocabulary/model; missing or changed assets fail before loading. Never silently load small instead.
- Keep CPU/int8, 4 threads, one worker, existing fixed public bn/en/hi texts, 180-second service timeout and owned-process Stop cleanup.
- No expected transcript is injected as a decoding prompt, and no transliteration/correction is presented as recognized speech.
- Saved results identify `recognition_model` and `recognition_revision`; legacy reports lacking these remain labelled as a previous recognizer.
- Synthetic exact-source agreement is not real microphone accuracy or owner verification. Bengali/Hindi mismatches remain visible.

## Task 1 — Controlled diagnosis and candidate acceptance

- [x] Check language prefix/vocabulary/config consistency and PCM timing/rate; compare unchanged audio with baseline, beam/VAD change and generic script prompt. Keep measured failures; no decoder patch selected without improvement.
- [x] Download candidate revision `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf` from the upstream-mapped conversion repository `dropbox-dash/faster-whisper-large-v3-turbo`; verify LFS SHA256 and small-file Git hashes, record SHA256 manifest.
- [x] Run identical-WAV CPU/int8 comparison with no source prompt. Record transcripts, script/source checks, normalized character distance, latency, load time and sampled RSS. Accept only a measured improvement with English preserved.

## Task 2 — Pinned recognizer and complete run identity

Files: `backend/adix/speech/config.py`, `engines.py`, `worker.py`, `checks.py`, `backend/pyproject.toml`, `scripts/setup-speech.py`, and a pinned recognition manifest; tests in `backend/tests/test_recognition.py` / existing speech tests.

Interfaces: retain `model_path()`, `validate_weights(path)`, `LocalTranscriber(path).transcribe(data, language)` and existing fixed-check HTTP contract. Export `MODEL_LABEL`, `REPOSITORY`, `REVISION`, `FILES` for setup/worker. New check fields: `recognition_model: str`, `recognition_revision: str`.

- [x] RED: missing/changed preprocessing asset prevents model loading even when other files are present; complete pinned tiny fixture loads only from local path on CPU/int8, and changed cached asset fails validation.
- [x] RED: new completed/report-persisted checks retain actual recognizer identity independently of later availability changes; old saved check is not rewritten.
- [x] Implement only after candidate acceptance: pin all five turbo files, adapt explicit setup URL, make transcriber verify complete assets before loading, capture/persist recognizer identity. Keep runtime offline and original voice choices.
- [x] GREEN: targeted then complete backend suites; basic Ruff; actual integrated fixed checks and Stop with the new model.

## Task 3 — Truthful UI, verification and documentation

Files: `frontend/src/components/SpeechChecks.tsx`, `frontend/src/types.ts`, `frontend/tests/SpeechChecks.test.tsx`; README and status/evaluation notes. Frontend changes can proceed independently of candidate acceptance.

- [x] RED then GREEN: show backend availability.model dynamically; display the captured check.recognition_model separately; a legacy check never inherits the available model label.
- [x] Run frontend suite/build, both pip checks, actual cold full speech run with sampled memory, and verify current browser results/playback/Stop and console.
- [x] Review changed source independently and resolve findings. Record results, remaining real-speech/owner work and model provenance. Finish this milestone without claiming the full assistant is complete.

## Execution ledger

- Ruling: continue inline under the user's standing authorization to build and choose routine implementation details; no extra approval cycle, Git initialization or worktree. Cost if a model choice is unsuitable: retain measured evidence and keep the previous model.
- Read-only independent diagnosis verified bn token50302 and matching vocabulary; the supplied hint is honoured. PCM duration/rate and decoder boundaries are coherent. Wrong-script output is a model-quality/format-control issue, not a demonstrated language-token bug.
- Existing model probe: changing beam/VAD still gives Devanagari for Bengali; a generic script prompt produces Bengali repetition. Neither is selected. Hindi remains inaccurate; English matches.
- Resource decision: evaluate turbo on CPU int8 to avoid competing with Bengali TTS/local LLM for the 8GB GPU. Download size is 1,617,884,929 bytes for model.bin plus small configuration/tokenizer files.
- Latent PyAV19 file-decoder incompatibility is outside this change: the application passes validated NumPy PCM directly, bypassing the affected upstream file-decoding call.
- Ruling: raise transcription budget 128→256 after a controlled identical-audio probe showed mid-character truncation at 128 and a completed phrase at 256. No source prompt or post-recognition correction is added. Cost: a larger bounded decode budget; 180s whole-worker deadline remains.
- Candidate accepted: matched 256-budget comparison kept English exact, changed Bengali to the expected script and reduced normalized character error 1.0000→0.2558; Hindi 0.4528→0.2642. CPU latency rises to 5–6s/sample. Both languages remain review-needed; these results do not establish real voice accuracy.
- Task2 complete: five pinned files include 128-mel preprocessing; model loading validates them. Recognizer identity is captured/persisted by service and worker. Six targeted regressions were observed failing before implementation; all targeted and full suites pass. Same-size preprocessor edits now exercise SHA256/cache invalidation.
- Task3 complete: dynamic availability and per-check recognizer labels, explicit legacy status; three UI regressions observed RED→GREEN. Current production UI started the new female run; playback meter measured nonzero and physical Stop reset it. Default1280×720 had no overflow, visible Stop and no console warnings/errors.
- Live evidence: female UI/API run completed; peak worker RSS 4,344,594,432 bytes, minimum available RAM 2,453,659,648 bytes sampled. Male direct-service run completed in isolated storage. Another direct-service run cancelled after Bengali recognition stopped worker/helper in 0.219s, no remaining captured PID. App female preference/report retained, mic false, owner request 403.
- Final checks: 83 backend + 32 frontend = 115 passing; TypeScript/Vite build, Ruff, both pip checks, explicit setup verification passed. Independent source review found no actionable defect. Evaluation in `docs/RECOGNITION-UPGRADE.md`; remaining owner/real microphone/commands work is explicit.
