# Bengali voice audition — 17 October 2026

Two fixed-text stock-voice previews were generated locally on the user's RTX 4060 Laptop GPU:

| Voice | Audio duration | Generation time | Peak PyTorch GPU allocation |
| --- | --- | --- | --- |
| Arjun | 7.512 s | 11.961 s | 2,369,074,688 bytes |
| Aditi | 8.568 s | 12.859 s | 2,429,941,248 bytes |

These are listening previews. The application still uses its previous Bengali baseline;
this experiment does not change the app's voice selection, microphone, or owner verification.
Neither preview has been approved for naturalness or pronunciation. The existing Whisper small
check returned wrong-script text for both clips (`needs_review`), including repetitive output
for Arjun. Valid WAV output alone does not establish intelligibility. User listening review
remains necessary; the source text and actual recognition results are preserved in
`bengali-voice-comparison.json`.

The fixed spoken text is:

> হ্যালো, আমি আপনার ব্যক্তিগত সহকারী। আপনার নতুন আইডিয়া নিয়ে কাজ করতে আমি প্রস্তুত। আজ আমরা কী তৈরি করব?

## Verified assets

- Model: [AI4Bharat Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts),
  Apache 2.0, revision `660bc53c64ae83150613264111708a0465211237`.
- User supplied `Voice/model.safetensors`, 3,751,321,772 bytes. Its SHA-256 matches the official file:
  `c68daecb60f80c8f1faf0a6d2e6ddd6de8e224fb19750f3e9a33bca43c552c90`.
- Small model configuration files were read through the user's authenticated browser after
  the user personally accepted the model access conditions.
- Prompt tokenizer: the identical files published in the official
  [AI4Bharat Bhili model repository](https://huggingface.co/ai4bharat/bhili-tts), pinned revision
  `b2b1f407533c9a2f3509c535416c07df7ac98cb0`. Its tokenizer JSON Git blob ID
  `4e69255622d209ad444a019a340bfbab4a602fb5` matches Indic Parler-TTS exactly. Its SentencePiece
  SHA-256 is `bc8fa773221597d09cfadb23a2b1bd717488a0481505469ea56d42cb044de9b5`;
  both downloaded files were checked against those identifiers.
- Caption tokenizer: [Google FLAN-T5 Large](https://huggingface.co/google/flan-t5-large),
  revision `0613663d0d48ea86ba8cb3d7a44f0f65dc596a2a`. Only tokenizer assets were downloaded;
  each was checked against the repository's Git blob or LFS digest. No additional model weights.

## Isolated runtime and reproduction

The experiment lives in the ignored `Voice/` folder, with a separate Python 3.12 environment.
The main ADIX environment and dependency lock were not modified.

- PyTorch `2.6.0+cu124`, torchaudio `2.6.0+cu124`, official PyTorch wheel index.
- Transformers `4.46.1`, accelerate `1.15.0`, safetensors `0.8.0`.
- Official [Hugging Face Parler-TTS source](https://github.com/huggingface/parler-tts), commit
  `d108732cd57788ec86bc857d99a6cabd66663d68` (package version 0.2.2).
- Official [Descript audiotools source](https://github.com/descriptinc/audiotools), commit
  `348ebf2034ce24e2a91a553e3171cb00c0c71678` (version 0.7.4), with compatible protobuf 4.25.9.
- Local package snapshot: `Voice/requirements-lock.txt`; original source snapshots: `Voice/vendor/`.

Run from the project folder with the already prepared assets:

```powershell
Voice/.venv/Scripts/python.exe scripts/preview-bengali-voices.py
```

Output: `Voice/previews/bengali-arjun.wav`, `bengali-aditi.wav`, and `comparison.json`.
Both files were separately decoded and verified as non-silent, finite, mono 44,100 Hz PCM16 WAV,
under 20 seconds. Copies are also available in this chat's visualization output directory.

Inference uses bfloat16 on CUDA with four CPU threads. Model load was 3.136 seconds in the
successful run. Per-clip generation is slower than playback; no streaming or latency claim
is made. GPU figures are PyTorch allocations, excluding other applications and CUDA context.

Explicitly forcing SDPA for every component initially failed because this Transformers version's
T5 encoder requires eager attention. The script now lets each component select its supported
implementation: T5 eager and Parler decoder SDPA. No vendor source modification was needed.

The audition verifies the model digest, uses local-only loading, disables Hub telemetry and
online lookups during inference, and limits generation to 1,400 new tokens / 120 seconds.
No voice recordings, private text, uploads, paid services, API keys, or new account credentials
were used. Script lint and isolated-environment `pip check` passed. This is not a test of live
microphone recognition or app integration.

## Additional listening options after user rejection

The user rejected Arjun, Aditi, and the separate unsupported Heart/Bengali phoneme experiment.
Five new clips were generated from the same fixed Bengali text:

| Option | Engine / stock voice | Audio duration | Generation time |
| --- | --- | --- | --- |
| 1 | Indic Parler — Riya | 8.115 s | 9.733 s |
| 2 | Indic Parler — Rashmi | 10.263 s | 12.436 s |
| 3 | Indic Parler — Arnav | 8.812 s | 10.238 s |
| 4 | Indic Parler — Tapan | 9.416 s | 11.493 s |
| 5 | Meta MMS Bengali — single stock voice | 8.208 s | 3.234 s |

The four new Parler auditions use full float32 on CUDA, with a caption explicitly requesting
Bengali conversational speech. They do not overwrite the original two auditions. Reproduce with:

```powershell
Voice/.venv/Scripts/python.exe scripts/preview-bengali-voices.py --set additional --precision float32
Voice/.venv/Scripts/python.exe scripts/preview-bengali-mms.py
```

Meta assets came from [facebook/mms-tts-ben](https://huggingface.co/facebook/mms-tts-ben), revision
`0da99de6074c8829121cdabfbdba423af18e8e56`. The 145,255,160-byte safetensors file was verified against
SHA-256 `6a0e055ec13ecd0a07ead04dec7974a071846e64a9fe0c0b188f61b32a9bd5ba`.
Configuration and vocabulary files were also checked against their Git blob hashes.
The model is **CC-BY-NC-4.0**, suitable for this personal noncommercial audition subject to that
license. It runs locally on CPU using the already installed Transformers runtime. Use the script's
explicit `--download` flag only when restoring missing or changed assets; inference uses local
files and no remote service.

Actual measurements and file digests are recorded in `bengali-voice-additional-comparison.json`.
All five clips were decoded and verified as finite, non-silent mono PCM16 WAV under 20 seconds.
The Parler clips are 44.1 kHz and MMS is 16 kHz. These checks establish usable audio files,
not naturalness or correct pronunciation. User listening review remains pending. No application
setting, microphone path, command dispatcher, or default voice was changed.

## User selection

The user selected **option 2, Rashmi (female)** and **option 4, Tapan (male)**.
The preference is recorded in `voice-preferences.json`, alongside the previously accepted
English Puck/Heart choices. Both pairs are available through Settings' Voice profile selector;
the initial profile is male, and the current saved preference after verification is female.

## Fixed speech lab integration · 18 October 2026

The following integration record predates the user's removal of Hindi later on 18 October.
Current ADIX checks contain Bengali and English only; the historical measurements below are preserved.

The app's offline speech lab now synthesizes Tapan with English Puck, or Rashmi with English
Heart. This integration is limited to three fixed public diagnostic phrases; owner voice
intake and the microphone remain disabled. Hindi keeps its explicitly labelled eSpeak baseline.
Original audition files and measurements above remain historical comparisons.

The runtime uses CUDA bfloat16 when supported to fit alongside the local LLM on this 8GB GPU;
the selected listening auditions above used float32. If bfloat16 is unavailable, float32 requires
at least 5.5GiB free GPU memory; bfloat16 requires 3GiB. Generation is bounded to 1400 tokens /
120 seconds, and the whole worker has a 180-second deadline. Output must be finite, non-silent
mono PCM16 of 1–20 seconds. Pinned model/tokenizer hashes are checked before loading, all model
loads use local files, and there is no missing-model fallback or runtime download.

Run `.venv/Scripts/python.exe -X utf8 scripts/setup-selected-voices.py` to probe the existing
isolated runtime. Its optional `--install` restores the three speech adapter dependencies only.
The complete current package record is `Voice/requirements-lock.txt`; the pinned Parler and
audiotools source snapshots remain under ignored `Voice/vendor`.

The worker uses actual base Python with `-S` and an explicit Voice package path. This prevents
global torchvision from contaminating the isolated Torch environment. Bengali synthesis starts
before Whisper/CTranslate2 initialization, avoiding the observed cuDNN symbol conflict on Windows.
Stop captures and terminates worker-owned helpers before draining inherited output pipes.

Both actual profile runs completed, and their WAV endpoints returned valid RIFF audio. This
does not establish naturalness: Bengali recognition still produced Devanagari text instead of
Bengali, and Hindi recognition also needs work. See `selected-voice-live-male.json`,
`selected-voice-live-female.json`, and `selected-voice-cancellation.json` for measured evidence.
