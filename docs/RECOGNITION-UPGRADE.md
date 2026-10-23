# Local recognition revision · 18 October 2026

> **Historical evaluation:** These measurements precede the user's 18 October 2026 decision to limit ADIX to Bengali and English. Hindi results below are preserved as evidence of the earlier scope; they are not current requirements. Current speech checks use two fixed phrases (bn/en), and the selected Puck/Tapan and Heart/Rashmi pairs are unchanged. See [current scope](../Documatiation.md).

ADIX's fixed offline voice lab now uses **Whisper large-v3 turbo, CPU int8, four threads**.
The selected TTS pairs remain Puck/Tapan and Heart/Rashmi; Hindi synthesis remains eSpeak.
Bengali now transcribes in Bengali script in the measured samples, and Hindi character agreement
improved. Both still contain spelling/word errors and remain visibly marked for review.
No microphone, owner enrollment, language auto-detection or command intake was enabled.

## Diagnosis and controlled comparison

Read-only inspection confirmed the old small checkpoint's hashes, language prefix tokens and
tokenizer round trips. `language="bn"` was passed correctly; Faster Whisper echoes a supplied
hint, so its reported language is not an independent detection result. PCM rate, duration and
serialization were coherent. Linear resampling correlated above 0.998 with a PyAV resampling
probe, with no gross pitch/endian error. These checks did not establish perfect audio quality.

Changing beam/VAD settings retained the wrong script. A generic Bengali context prompt caused
repetition, so no prompting workaround was adopted. Expected source text was never supplied as
a decoding prompt. See [decoder probe](speech-decoder-probe.json).

The candidate's initial 128-token budget cut Bengali in the middle of a multibyte character.
A controlled 256-token run completed the same utterance. The production budget is now 256;
incomplete Unicode output is rejected rather than returned as usable text. This does not prove
every possible utterance will fit the budget. [Budget probe](speech-token-budget-probe.json).

The final model comparison used **identical WAV SHA256s and identical decoding settings for both
models**, including budget 256, explicit language, beam3, VAD, temperature0 and no previous-text
conditioning. Only the checkpoint changed:

| Fixed synthetic sample | Small character error | Turbo character error | Small transcription | Turbo transcription |
|---|---:|---:|---:|---:|
| Bengali, Rashmi | 1.0000, wrong script | 0.2558, Bengali script | 1.688s | 5.688s |
| English, Heart | 0.0000 | 0.0000 | 1.235s | 4.921s |
| Hindi, eSpeak baseline | 0.4528 | 0.2642 | 1.750s | 5.313s |

Character error is Levenshtein distance over NFC letters/marks/numbers divided by source length,
with punctuation/spacing excluded. It is a sample comparison, **not an accuracy percentage for
the user or real speech**. Cross-script spelling naturally scores poorly. Text, hashes, segment
metrics and memory are in [comparison](speech-model-comparison.json); the matched small baseline
is [here](speech-baseline-256.json). The earlier budget 128 comparison is retained separately in
`speech-model-comparison-initial.json` and is not substituted for the fair comparison above.

Turbo's standalone CPU load took 2.437s and sampled RSS peaked at 1,716,879,360 bytes (~1.60GiB).
The quality improvement costs latency: these short CPU samples took roughly 5–6s each. No GPU
transcription or live dictation latency is claimed.

## Integrated execution and cancellation

The new female profile check was started through the production browser UI and completed through
the actual API/service. All three WAV endpoints returned RIFF audio with HTTP200. English matched
its source; Bengali and Hindi retained review status. Model load alongside the TTS runtime took
8.073s; transcription times were 6.185 / 5.012 / 5.548s for bn/en/hi. Actual integrated wording
can vary slightly from the isolated comparison; no transcript correction is injected.

The combined worker's sampled RSS peaked at 4,344,594,432 bytes (~4.05GiB), with minimum available
system RAM 2,453,659,648 bytes (~2.29GiB). Sampling began just after UI start at 0.25s intervals,
so this is not an absolute OS peak. The monitor observed the remaining 40.188s of the run.
[Female/API evidence](recognition-upgrade-live-female.json).

An actual male check also completed through `SpeechChecks`, using isolated diagnostic storage
without changing the app's saved female preference. It synthesized Tapan/Puck, decoded all three
WAVs and took 54.594s including setup/model load. Sampled RSS peaked at 4,328,853,504 bytes.
This was a service-level run, not a separate male browser/API run.
[Male/service evidence](recognition-upgrade-live-male.json).

A second isolated service run was cancelled after Bengali transcription had completed and the
English WAV had been generated, so the larger recognizer was demonstrably loaded. The real
`SpeechChecks.cancel()` method (also awaited by the app's control API) stopped the worker and
its captured helper in 0.219s. No captured process remained. The app's female results stayed
available, and microphone capture remained false.
[Cancellation evidence](recognition-upgrade-cancellation.json).

The 180-second worker deadline, repeated-Stop shielding and spawn/pipe cleanup remain in force.
Arbitrary/custom audio/text requests are still rejected, and forged owner command intake remains
403. No owner's voice was recorded or enrolled.

## Assets, restoration and report identity

The conversion repository is `dropbox-dash/faster-whisper-large-v3-turbo`, revision
`0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf`. Faster Whisper's upstream turbo mapping used its former
`mobiuslabsgmbh` repository name, which redirects to this repository. This snapshot converts
OpenAI's large-v3-turbo to CTranslate2 FP16; the app loads it as CPU int8.

Model.bin is 1,617,884,929 bytes with SHA256
`e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da`.
Matching config, tokenizer, vocabulary.json and **128-mel preprocessor_config.json** are also
pinned in `backend/adix/speech/recognition-assets.json`. Initial small-file downloads matched
the repository's Git blob hashes; the committed manifest records SHA256 for runtime validation.

`scripts/setup-speech.py` explicitly restores these assets and existing Kokoro assets. It was
run successfully against the installed files; all were already verified. Runtime inference
uses local files only and never substitutes the old small checkpoint when turbo assets fail.
The old small model remains on disk for comparison.

New checks capture `recognition_model` and `recognition_revision` in both service state and worker
report, and persist those fields. The UI distinguishes the available model from the recognizer
used by saved results. Legacy reports without model identity explicitly say previous revision;
they are not retroactively labelled turbo.

## Verification and remaining work

- Backend: **83 passing**; frontend: **32 passing**; TypeScript/Vite production build passed.
- Ruff and both Python environments' `pip check` passed. One existing Starlette/AnyIO test
  deprecation warning remains unsuppressed.
- Independent source review found no actionable defect. Same-length preprocessing corruption
  now exercises hash/cache invalidation, alongside missing asset, offline CPU load, captured
  identity, token budget and incomplete-Unicode regressions observed RED→GREEN.
- Browser: current production run, legacy/current labels, locked profile while running, Bengali
  playback, nonzero actual meter, physical Stop returning idle, no console warnings/errors.
  At default 1280×720 there was no horizontal overflow and Stop stayed visible. This revision
  did not repeat narrow/mobile breakpoint checks. [Browser record](recognition-upgrade-browser-qa.json).

Real multilingual microphone trials, noise/overlap/replay evaluation, Windows-authenticated owner
enrollment and per-request verification are still required. The synthetic comparison is useful
progress, not permission to unlock commands or a claim that the complete assistant is ready.

Primary references: [Faster Whisper model mapping](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/utils.py),
[conversion model card](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo),
[OpenAI model card](https://huggingface.co/openai/whisper-large-v3-turbo),
[pinned preprocessing config](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/blob/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf/preprocessor_config.json).
