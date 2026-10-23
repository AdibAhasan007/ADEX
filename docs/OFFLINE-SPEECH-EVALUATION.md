# Offline speech evaluation · ADIX 0.3

> **Historical milestone:** This document records the earlier speech implementation and measurements. The user limited ADIX to Bengali and English on 18 October 2026; Hindi samples, old voices, test counts and planned work below remain historical evidence. Current speech checks use two fixed phrases (bn/en), with Puck/Tapan or Heart/Rashmi profiles. See [current scope](../Documatiation.md) and [current implementation status](IMPLEMENTATION-STATUS.md).

This milestone installs and exercises local speech engines. It does not enable microphone capture, owner enrollment, speech authentication or arbitrary commands.

## Installed components

- faster-whisper 1.2.1, CTranslate2 4.8.3, CPU/int8, four threads and one worker.
- The current NumPy/PyAV lock requires Python 3.12; package metadata and setup documentation now reflect that floor. This laptop already uses 3.12.10.
- Kokoro ONNX 0.6.1, v1.0 int8, British male `bm_george`, speed 0.94, explicit CPU provider with four intra-op threads. eSpeak NG through espeakng-loader 0.2.4 remains the Bengali/Hindi baseline and phonemizer support; it is no longer the English waveform generator.
- Multilingual `Systran/faster-whisper-small`, revision `536b0662742c02347bc0e980a01041f333bce120`. Main weight file: 483,546,902 bytes, SHA256 `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671`. Config/tokenizer/vocabulary have independent pinned sizes and hashes in `backend/adix/speech/config.py`.
- Explicit `scripts/setup-speech.py` downloads public assets; normal runtime only reads local files. Worker sets offline environment flags and passes a local model path with `local_files_only=True`. No paid API, account, PATH change, service or startup registration.

## Historical eSpeak baseline results

Evidence: [speech-evaluation-espeak-baseline.json](speech-evaluation-espeak-baseline.json). One sample per language, not an accuracy benchmark. The script samples worker RSS every 0.5 seconds; the highest baseline observation was 569,520,128 bytes (about 543 MiB), not a guaranteed maximum. Other applications and the main LLM are outside that figure. Model initialization took 0.925 seconds; the worker exited after the run.

| Sample | Audio duration | Synthesis | Transcription | Inspection |
|---|---:|---:|---:|---|
| বাংলা | 5.245s | 0.082s | 1.686s | Wrong-script repetitive output; source did not match |
| English | 4.944s | 0.007s | 1.219s | Fixed source matched after punctuation/case normalization |
| हिन्दी | 6.003s | 0.008s | 3.821s | Multiple recognition mistakes; source did not match |

The UI shows mismatches as **Recognition needs review**, while preserving the actual public sample output. Script presence and normalized source matching are limited diagnostic signals, not semantic correctness or general speech reliability. A completed run means the engines finished, not that every language passed.

Disabling VAD and increasing the beam did not repair Bengali recognition; it produced a rough Latin transliteration. A generic Bengali language hint also failed and produced repetition. Neither experiment was adopted into the app. The current synthetic failure does not establish whether human Bengali speech would behave identically; it also cannot isolate recognition quality from the robotic input voice. Better TTS and real, consented speech evaluation remain required before accepting user commands.

A proposed public FLEURS Bengali test could not be fetched because the dataset viewer returned a parquet scan-size error. No dataset speech trial or benchmark result is claimed. A separate exploratory call to the upstream filename decoder exposed a PyAV 19 `metadata_errors` API mismatch; ADIX's tested adapter passes validated NumPy PCM directly and does not use that filename-decoding API. Generic media-file transcription is not implemented.

## British neural voice revision

English now uses Kokoro's stock `bm_george` voice with British phonemization and 0.94× speed. `bm_lewis` is the comparison alternative. These are local stock voices used for a Jarvis-inspired delivery; the user's own voice has not been sampled or cloned. Voice suitability remains a listening preference for the user to judge.

Explicit setup adds two release files from the maintainer's `model-files-v1.0` release:

- `kokoro-v1.0.int8.onnx`: 92,361,271 bytes, SHA256 `6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb`.
- `voices-v1.0.bin`: 28,214,398 bytes, SHA256 `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d`.

Missing/changed neural assets fail with setup guidance instead of reverting English to the rejected robotic voice. Inference remains in the bounded speech subprocess, with 24 kHz mono PCM16 output validated before delivery. Input text, allowed preview voices, pace, duration and output values are bounded. No new free-form HTTP endpoint was added. Per-result voice labels distinguish new samples from older persisted baseline clips.

Latest [end-to-end evaluation](speech-evaluation.json): a 4.757-second English clip took 2.510 seconds to synthesize (including first neural load), then 1.665 seconds to transcribe. It matched the fixed source after punctuation/case normalization. Combined speech-worker RSS peaked at a sampled 804,155,392 bytes (about 767 MiB). Bengali/Hindi remain mismatches; this revision does not repair them.

Two identical fixed greeting previews were also generated locally: George 5.525 seconds of audio in 2.481 seconds, Lewis 5.440 seconds in 1.406 seconds. These are single observations; the second preview reused the loaded model. Repeat with `scripts/preview-british-voices.py`; outputs/report go to `%LOCALAPPDATA%\ADIX\speech\voice-comparison`.

## Controls, bounds and privacy

### American accent auditions · 17 October 2026

Six additional stock English presets are available for local auditions: male Michael/Fenrir/Puck and female Heart/Bella/Nova. Each routes phonemization to `en-us`, at 1.0× pace in the audition script. British presets retain `en-gb`; the current George default is unchanged pending the user's listening choice. No Gemini voice recording or external inference service was used. Glow/Orbit are user-supplied style references, not the source of these voices or a measured similarity claim.

Evidence: [american-voice-comparison.json](american-voice-comparison.json). All six fixed-source transcriptions matched after punctuation/case normalization; this is an intelligibility signal for one synthetic phrase, not a guarantee of naturalness, accent fidelity or broader fluency. Sample durations were 5.120–5.867 seconds; synthesis took 1.069–2.403 seconds, with the first sample including initial model loading. Run `scripts/preview-american-voices.py` to reproduce. Six new routing regressions were observed failing on the British-only allowlist, then passing with US pronunciation. Latest complete backend suite: 60 passing tests, one known upstream deprecation. Python lint passes. No frontend surface or default profile changed in this audition expansion.

- Backend-only audio decoding accepts mono PCM16 WAV, 1–20 seconds, 8–48 kHz, at most 2 MB; malformed, truncated, stereo, oversized and effectively silent inputs fail. No audio upload endpoint was added.
- HTTP accepts only an empty fixed-check request; typed text, audio and claimed owner flags are rejected. Existing origin/host/session checks remain.
- A short-lived owned subprocess synthesizes and transcribes only three built-in public phrases. It has a 180-second deadline. Stop/Mute await cleanup, including cancellation while the process is being spawned. Repeated simultaneous Stop cannot interrupt cleanup.
- [Live cancellation evidence](speech-cancellation.json): check was running, Stop returned cancelled, no worker remained, microphone stayed off.
- Last report survives restart without replay. Report-write errors are visible and cannot skip worker cleanup.
- Audio delivery is restricted to the current completed run ID and fixed bn/en/hi sample names. No arbitrary file-serving path was introduced. Only generated public samples are retained; no owner's voice is collected.
- Preview uses user-initiated local WAV playback. Web Audio's actual playback PCM drives a bounded meter. Stop, Mute, route unmount, hidden/offline transition and replacement preview release playback. This is a small preview meter; the main dashboard ring is not connected to a microphone.
- Owner command endpoint still returns 403 and enrollment remains unavailable. No speech transcript enters the LLM/task queue.

## Verification and remaining checks

54 backend + 23 frontend tests pass. They cover real bn/en/hi synthesis, British neural dispatch/PCM, missing neural assets without robotic fallback, voice/pace bounds, audio bounds, corrupt/missing assets, real subprocess stop/late-spawn/repeated-stop/deadline cleanup, worker failure recovery, API gates, persisted interruption, fixed audio serving, mismatch presentation, playback cleanup and meter derivation. TypeScript/Vite build, basic Python lint and dependency consistency pass. One previously documented upstream AnyIO/Starlette test deprecation remains.

Rendered browser QA could not be performed: the existing IAB tab was on a connection-error page, and the browser security policy refused authority to inspect it. No alternate browser/CDP/screenshot workaround was attempted. Desktop/mobile layout, actual browser playback/output-device behavior, console health and acoustic voice quality are therefore **not verified for 0.3**. The 0.2 screenshots are historical and are not evidence for the new speech UI.

An independent source-review agent could not run because its workspace credit quota was exhausted. A local source review and regression tests found and fixed simultaneous-Stop cleanup. No completed independent review is claimed.

Next: verify the rendered voice lab, improve Bengali/Hindi quality with consented real-speech trials, then Windows-authenticated enrollment, encrypted speaker profiles, per-utterance verification, microphone capture, verified conversation and dictation. No synthetic voice is enrolled as the owner.

Primary references: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Whisper small conversion/model card](https://huggingface.co/Systran/faster-whisper-small), [eSpeak NG supported languages](https://github.com/espeak-ng/espeak-ng/blob/master/docs/languages.md), [eSpeak NG source/license](https://github.com/espeak-ng/espeak-ng), [loader source](https://github.com/thewh1teagle/espeakng-loader). Upstream code and model licenses must be preserved if the application is later redistributed.

Neural voice references: [Kokoro voice catalogue and language coverage](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md), [Kokoro ONNX runtime](https://github.com/thewh1teagle/kokoro-onnx), [maintainer's v1.0 release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). Runtime code is MIT; the Kokoro model is Apache-2.0 according to the upstream project/model card.
