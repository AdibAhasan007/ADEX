# Pinned owner-model contract

ADIX keeps this component separate from its earlier 192-dimensional pitch/MFCC
diagnostics. Existing diagnostic owner profiles are preserved; there is no silent
profile migration. A pinned asset is a provenance/integrity check, not proof that
the owner/non-owner/replay acceptance gate has passed.

## Asset and runtime

- Model: WeSpeaker ResNet34 / VoxCeleb, 256-dimensional normalized embeddings.
- Repository: csukuangfj/speaker-embedding-models.
- Revision: 0743f301363dec56491a490f6d6cbc9d67f9a3bf.
- File: wespeaker_en_voxceleb_resnet34.onnx; 26,534,365 bytes.
- SHA-256: 5ef208a9da1453335308a6b6f4e6dfbd7e183a38b604de0a57664f45d257fe94.
- Runtime: sherpa-onnx 2.0.0 plus sherpa-onnx-core 2.0.0, CPU, two threads.
- Input: 1–20 seconds of mono PCM16 WAV at 8–48kHz, decoded locally to contiguous,
  normalized 16kHz float32. Sherpa performs model-specific filterbank/feature mean
  normalization. Native output dimension/type/finiteness/norm must match.
- The source manifest is backend/adix/owner/speaker-assets.json. Every worker
  freshly verifies size/hash before native runtime import. No heuristic fallback.

Primary sources checked 25 October 2026: [official Sherpa API example](https://github.com/k2-fsa/sherpa-onnx/blob/master/python-api-examples/speaker-identification.py),
[maintainer model pointer and SHA-256](https://huggingface.co/csukuangfj/speaker-embedding-models/blob/0743f301363dec56491a490f6d6cbc9d67f9a3bf/wespeaker_en_voxceleb_resnet34.onnx),
[official model release](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models),
[WeSpeaker model-license statement](https://github.com/wenet-e2e/wespeaker/blob/master/docs/pretrained.md#model-license).
Attribution: WeSpeaker project/VoxCeleb; ONNX distribution by k2-fsa/sherpa-onnx and
csukuangfj. The upstream states VoxCeleb pretrained models followCC-BY-4.0.

## Explicit setup

Read-only check:

```powershell
.venv/Scripts/python.exe scripts/setup-owner-model.py
```

Explicit runtime/model download:

```powershell
.venv/Scripts/python.exe scripts/setup-owner-model.py --install-runtime --download
```

The two flags may be used separately. Downloads use the fixed revision, bounded byte
size and SHA-256; failed downloads preserve the existing file. Main/Voice environments
are separate. Model installation never opens the microphone or enables owner actions.

## Evidence and remaining acceptance

Owned speaker workers pass WAV through stdin and return immutable normalized evidence
bound to exact audio/provenance. No recording file is retained. PinnedOwnerProfile
stores separate DPAPI-encrypted templates/provenance and rejects duplicate/mismatched
enrollment samples. The backend composition requires matching speaker and pinned ASR
audio digests and uses only server-recognized text for the action binding. Enrollment
change during review fails. Review results always report authorization_ready=false.

Production enrollment is available in Settings → Owner profile after explicit model
setup and native Windows verification. It uses the current-account SID and fresh
verification stamp, pinned evidence,150s deadline and exact cancel/Stop/reset/shutdown
cleanup. Raw recordings are not saved by the backend. Enrollment remains unaccepted;
details: PROJECT-REPAIR-2026-10-25-ENROLLMENT.md.

Real consenting owner/non-owner and physical replay trials, calibrated thresholds,
liveness and complete dispatch integration remain required. Bengali/English
accuracy and liveness cannot be inferred from VoxCeleb model naming, file hashes,
synthetic waveforms or a high similarity score. Production intake/mic remain locked.
