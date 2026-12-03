# Explicit pinned owner enrollment · 25 October 2026

This supersedes the earlier pending enrollment-setup notes. The source setup flow is
implemented and verified. Full owner assistance still requires genuine speaker,
liveness/ASR acceptance and dispatch integration.

## Implemented

Production `/api/owner/enroll` uses pinned256-dimensional backend evidence, the native
current Windows account SID and the same fresh Windows verification stamp before and
after extraction. The192-dimensional diagnostic extractor is factory-test-only. Neither
profile unlocks production commands. Enrollment requires3–10 bilingual1–20s recordings,
strict bounded Base64/WAV/quality checks and matching model/audio provenance. Raw and
normalized-PCM duplicates are rejected, including changed WAV metadata.

The150s owned service joins extraction on per-attempt UUID cancel, Stop, reset and
shutdown. Cancellation before a delayed start is remembered; recently used/cancelled
UUIDs are bounded to256 entries/10minutes. Publication won before cancellation is
reported as completed. Expiry, account/profile replacement, invalid evidence, timeout
and cancellation before publication preserve the existing profile. Raw recordings are
not persisted by the backend; templates/provenance/SID remain DPAPI-encrypted outside
source. Status omits SID/vectors; rejected audio is omitted from validation errors.
Profile reads are bounded before allocation. Explicit Windows-verified reset cancels
pending enrollment/review and deletes both pinned and legacy profiles.

Settings/Dashboard distinguish pinned enrollment, legacy diagnostics, installed assets
and command readiness. Recording requires explicit interaction plus model/Windows
setup. Capture stops at19s, bounds chunks and validates decoded1–20s duration. Enrollment,
calibration and push-to-talk WAV headers use the actual decoded sample rate. Close,
expiry, unmount and Stop discard pending capture/decoding and late completion. The hook
starts physical Stop and exact UUID cancel independently; failed cancellation can retry.
Frontend180s timeout exceeds the service deadline. Unsupported accuracy and legacy
'VOICE READY' labels were removed. Narrow header overflow and setup-command wrapping
were repaired; physical Stop remains visible while connected.

Changed backend: owner/enrollment_service.py,pinned_profile.py,native.py,access.py,
app.py,schemas.py and three new focused test files. Frontend: API/types/hooks, enrollment
modal, Settings/Dashboard, VoiceDock, Shell, responsive styles and related tests.

## Verification

-708 isolated backend tests pass48.18s in main; the same708 pass49.51s in the clean
  locked interpreter. These are708 unique checks, not1416.
-190 frontend tests/27files pass5.80s after final changes. Strict TypeScript/Vite passes
 1603modules; final responsive build321ms. Existing ParticleScene ~917kB chunk warning.
-19 packaging fixtures pass (root5.57s; release review3.00s). Ruff over backend/scripts/
  packaging,212 Python AST checks, clean pip check and setup.ps1 -CheckOnly pass.
  **917 unique passing tests** (708+190+19).
- Read-only review reproduced PCM-container duplicates, publication/cancel reporting
  and unbounded profile reads; root repaired them. RED validation-error test confirmed
  private input echo, now sanitized. In-flight API tests cover exact cancel, Stop/reset
  joining extraction without a late save. All account/audio fixtures are synthetic.
- Real built-UI smoke used a separate temporary runtime with native hotkeys disabled,
  reading only the installed model. No personal profile, capture, native prompt, command
  or preference mutation was used. It showed INSTALLED · UNACCEPTED, disabled enrollment
  before Windows verification, disabled routine mic and an enabled physical Stop.
  Original319px viewport/body418px overflow was reproduced; repaired client/body both
 304px. At360px client/body both345px and Stop was inside the viewport.

## Explicit setup performed

Root announced and ran:

```powershell
.venv/Scripts/python.exe scripts/setup-owner-model.py --install-runtime --download
```

Main `.venv` now additionally contains sherpa-onnx2.0.0 and sherpa-onnx-core2.0.0;
no existing dependency was replaced. Normal LOCALAPPDATA/ADIX/owner-model now contains
the exact26,534,365-byte pinned SHA-256 model. Status reports model_valid/runtime_pinned
true, assets_available_unaccepted and authorization=false. An actual main owned CPU
worker on a generated2s waveform returned256 dimensions, norm0.999999999958 and matching
digest in0.406s. This establishes the installed component, not speaker/liveness accuracy.
Existing personal biometric profiles and Voice preferences/packages remain untouched.
The unrelated browser-use/click conflict persists only in the existing main environment;
the clean project lock passes pip check. No extra was silently removed/downgraded.

## Remaining work

The user must perform native Windows verification and explicitly record their own
Bengali/English samples in Settings → Owner profile. Do not impersonate the owner with
synthetic clips or open the microphone automatically. Enrollment is template setup;
owner/non-owner/physical replay acceptance remains NOT RUN.

26 October update: the user completed four samples in the temporary test app and
explicitly confirmed their ownership and normal-runtime use. Root validated account/
encrypted profile integrity, copied ciphertext atomically to the normal runtime and
verified four samples there. No existing pinned target was overwritten; legacy and
temporary source are preserved. Normal source service is now running at127.0.0.1:8765;
routine mic/intake remain locked. Root did not record or inspect raw audio. No held-out
speaker/liveness acceptance was inferred from the user's enrollment confirmation.

Current source ZIP and Inno EXE compiled successfully; the907-file ZIP passed CRC and
stage/source byte comparison. No runtime/biometric/database/model/venv files are included.
The57 audio fixtures under pinned audiotools vendor tests are upstream public fixtures.
Old EXE/ZIP are archived in dist/archive-2026-10-23. Final release file hashes are outside
the archive in dist/ADIX-release-2026-10-26.json. Installer execution and clean-install
acceptance remain unperformed. Documentation refresh is included in the final staging.

Next implement a consented pinned-model acceptance session using held-out owner/non-owner
speech, ASR review and physical replay/liveness evidence, calibrate model-specific policy,
then complete backend per-utterance action dispatch. Exact-file/PCM duplicate detection
does not establish physical replay resistance. Keep production default-deny middleware
and command capability false until the entire gate is verified. Synthetic diagnostic
trials must never issue authority. Observed Bengali/English ASR word errors remain
documented in PROJECT-REPAIR-2026-10-25.md.

Native toolchains/devices, tray/autostart lifecycle, clean-machine installer execution
and wider builders/media/on-demand CV job-search requirements remain unfinished or
unaccepted. No background monitoring/auto-apply is authorized. Release output generation
is separate from executing the installer or accepting the full product; see the current
workspace handoff and release manifest for actual build results.
