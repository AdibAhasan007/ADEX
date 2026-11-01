# ADIX source repair · 25 October 2026

Later enrollment/source continuation: `PROJECT-REPAIR-2026-10-25-ENROLLMENT.md`.
It supersedes pending enrollment/setup and older test counts below. Current release
build/acceptance status is in `PROJECT-HANDOFF.md`.

Continued the user's broad bug-fix request in the existing source. Current source
checks pass; the full owner-voice assistant remains unaccepted. Production routine
commands/microphone stay locked. Earlier evidence is preserved in the 24 October record.

## Verified changes

- Added a pinned WeSpeaker 256-dimensional CPU model adapter, manifest, explicit setup
  and owned worker. Model size/hash/runtime/preprocessing, output shape/finiteness/
  norm, exact audio digest and worker deadline/output bounds are checked. No heuristic
  or remote fallback. Model setup/encoder/evidence tests reproduced8+9 missing contracts;
  30 model-component checks pass. [Model contract and primary sources](OWNER-MODEL-CONTRACT.md).
- Added separate DPAPI-encrypted pinned enrollment and backend ASR/speaker/action
  composition. Wrong-model/duplicate/malformed samples cannot replace a saved profile.
  Backend text replaces client text; ASR/speaker digests, recognizer revision and current
  profile revision must match. 12 initial missing-contract cases now pass. Review always
  reports authorization_ready=false and cannot issue grants. Existing diagnostic profiles
  are preserved. Trusted enrollment UI/acceptance/dispatch integration remains pending.
- Replaced in-process conversation synthesis and unapproved fallback with the owned
  selected-voice service. Stop/shutdown and caller cancellation retain worker/family
  ownership; stale/invalid output is rejected and publication is atomic.24 controlled
  worker tests pass after20 initial missing-contract failures. App fixtures sink synthesis.
- Real selected-voice validation exposed an eager-import bug: ai.config imported all
  cloud SDKs inside the isolated Voice runtime and failed on missing anthropic. A fresh
  stdlib-only config-import regression failed; lazy public AI exports repaired this while
  preserving router/registry APIs.57 related checks pass, followed by real synthesis.
- Direct project scaffold/build APIs now await owned BuilderOperations and connect to
  Stop/shutdown. Root completed interrupted builder edits after agent credit failures.
  APK/IPA completion requires a valid artifact archive with size/hash; connected adb
  devices do not imply runtime verification. Windows/WSL builds and preflight explicitly
  report unsupported until Linux cancellation exists. Dart/Swift/YAML title escaping and
  ASCII Flutter package IDs repaired.5 integrity regressions reproduced; final related
  builder suite42 checks passes. No native build/install/device execution was performed.
- Stop attempts every owned component even when another cleanup fails, then reports
  failure with503. Existing source/profile data and main/Voice environment pins preserved.
- Source staging now includes the separate owner package lock and model contract;
  explicit setup defaults read-only. Existing EXE/ZIP remain older and were not rebuilt.

## Actual local component probes

These are fixed public synthetic inputs, without microphone or owner acceptance.
No raw personal recording or biometric embedding is included in this report.

| Component | Observed result |
| --- | --- |
| Explicit pinned model setup | Exact26,534,365-byte/SHA-256 model downloaded into an owned temporary LOCALAPPDATA; Sherpa/core2.0.0 installed only in retained clean test environment |
| Owned speaker CPU worker | Two-second generated waveform;256 dimensions, L2 norm0.9999999994, exact audio digest match;1.702s |
| Approved English Heart worker |100,396-byte valid WAV;2.091s audio;2.433s synthesis/worker total |
| Approved Bengali Rashmi worker |223,276-byte valid WAV;2.531s audio;16.772s synthesis/worker total |
| Owned offline ASR on Heart clip | Completed in14.736s; ADIX was transcribed as “addict's” |
| Owned offline ASR on Rashmi clip | Completed in9.102s; Bengali word errors observed |

The ASR worker returned real model output; it was not corrected using the expected
phrase. These samples demonstrate functioning bounded components and observed errors,
not real microphone accuracy, owner/non-owner separation or replay resistance. No
speech accuracy gate or command authorization was enabled.

Owned probe directory:
`C:/Users/prant/AppData/Local/Temp/adix-owner-validation-5j97cynj`.
Retained clean interpreter:
`C:/Users/prant/AppData/Local/Temp/adix-dependency-clean-y1yudn04/env/Scripts/python.exe`.
The personal main environment and Voice environment were not changed. Existing approved
local voice/Whisper assets were reused offline. No model was silently substituted.

## Final verification

- Existing-environment isolated backend: 652 passed in 44.96s.
- Clean locked environment, including optional owner/browser packages: 652 passed in 45.27s.
- Frontend: 172 tests/27 files passed in 6.53s; strict TypeScript/Vite production build
  passed, 1603 modules, Vite phase 445ms.
- Packaging fixtures: 19 passed in 3.80s; backend/scripts/packaging Ruff passed.
- 208 Python source/test files parsed with zero syntax errors.
- Clean environment pip check and prerequisite-only setup passed.
- **843 unique tests passed**; the clean backend rerun is additional environment evidence.

Known warnings: AnyIO rewrite, newer Starlette deprecated AnyIO alias and the existing
large Vite visualization chunk. Existing main browser-use/click conflict remains preserved;
clean restoration has no broken requirements. No fresh browser rendering acceptance was
run this continuation. No SMTP/cloud action, startup write or real native typing occurred.

## Exact next work

Wire explicit Windows-verified pinned enrollment setup and real consented owner/non-owner/
replay acceptance, calibrate thresholds/liveness policy, then connect verified evidence to
dispatch while preserving the current default deny until acceptance. New review objects
are not grants. Real ASR errors above also need broader fixed-input/microphone evaluation.
Native toolchains/devices, tray lifecycle, installer/clean-machine acceptance and remaining
resource scheduling/general builder/media/job-search integration are still incomplete or
unaccepted. Background monitoring/auto-apply remain disabled.
