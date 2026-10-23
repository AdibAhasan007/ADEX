# ADIX · Personal AI

**Visualization · 23 October 2026:** Dashboard-এ **CORE / FEMALE / MALE** mode selector
যোগ হয়েছে। CORE-এ আগের ring, অন্য দুটিতে local 3D particle avatars ও morphing transition।
দেওয়া video ও ছবির ভিত্তিতে facial depth, wavy female hair ও male quiff refine করা হচ্ছে।
Mode reload-এর পরেও থাকে; TTS voice বদলায় না। [Feature details ও যাচাই](docs/AVATAR-MODES.md)।

**Current-source review · 21 October 2026:** Antigravity-তে পরের কাজের পরে অনেক module যোগ
হয়েছে। নিচের foundation বিবরণের কিছু অংশ এখন ঐতিহাসিক। বর্তমান feature status, owner/Stop
defects, fresh checks এবং পরের কাজ দেখুন
[project assessment](docs/PROJECT-SCAN-2026-10-21.md) ও
[current handoff](docs/PROJECT-HANDOFF.md)। কোনো পুরোনো “complete” বা “command locked” দাবি
বর্তমান code যাচাই ছাড়া ধরে নেবেন না।

Adib-এর personal, local-first Windows assistant। এই **0.3 offline-speech build**-এ React interface, local FastAPI service, local AI এবং speech diagnostics আছে। Full owner-voice assistant এখনো সম্পন্ন হয়নি।

**Language scope · 18 October 2026:** ব্যবহারকারীর সিদ্ধান্ত অনুযায়ী ADIX এখন **বাংলা ও English**-এর জন্য; Hindi দরকার নেই। Language preference-এ Auto / বাংলা / English থাকবে; আগে save করা `hi` preference Auto-তে যাবে। পুরোনো diagnostic evidence ও model files রাখা থাকবে; current checks ও result display কেবল supported ভাষা ব্যবহার করবে।

## এখন কী চলে

- Assistant dashboard, stable ADIX ring, সাতটি main view, Website/Android/iOS target tabs ও ছয়টি Settings section।
- SQLite-এ language / reduced-motion / ring-glow preference এবং task-history schema।
- বাস্তব RAM/GPU ও tool availability; portable Ollama + Qwen3.5 4B local adapter, fixed multilingual/code diagnostic checks ও measured inference evidence। Model download শুধুমাত্র explicit setup-এ হয়।
- Browser-session text/CV preview, local PDF.js page rendering এবং audio/video playback। কোনো file upload নেই।
- Backend-enforced command lock: typed request বা client-এর `verified: true` দিয়ে কাজ চালানো যায় না। Microphone বন্ধ।
- Settings → Voice & language-এ offline voice lab: বাংলা ও English-এর দুটি fixed public phrase-এর WAV preview, Whisper transcript, quality flags ও আসল playback-এর audio meter। বাংলা synthetic recognition-এ ভুল আছে; এগুলো production-ready হিসেবে দেখানো হয় না।
- Stop controls ও interrupted-history recovery foundation; execution worker এখনো যুক্ত হয়নি।

## চালানো

এই workspace-এ dependencies ও UI build ইতিমধ্যে তৈরি আছে। **`Start-ADIX.cmd` double-click** করুন। এটি local service চালিয়ে browser খুলবে:

http://127.0.0.1:8765

Console বন্ধ / Ctrl+C দিলে source-mode service বন্ধ হবে। Port occupied হলে আরেকটি process শুরু বা existing process বন্ধ করবে না; চলমান ADIX থাকলে উপরের address খুলুন। Native installer/Windows startup এখনো নেই।

Fresh machine / dependency restore:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1
```

Requirements: Node.js 22.12+ (এই workspace: 24.11.1), Python 3.12+ (tested: 3.12.10)। বর্তমান NumPy/PyAV lock Python 3.12 চায়। Setup-এর package download-এ internet লাগে; running foundation-এর cloud API/key লাগে না। Python dependencies project `.venv`-এ, JS dependencies `frontend/node_modules`-এ থাকবে।

## Development

```powershell
# Terminal 1, project root
.venv/Scripts/python.exe -m uvicorn adix.app:create_app --factory --host 127.0.0.1 --port 8765

# Terminal 2
cd frontend
npm.cmd run dev
```

Vite: http://127.0.0.1:5173; `/api` local backend-এ proxy হয়। UI build পরিবর্তনের পরে source launcher ব্যবহার করলে `npm.cmd run build` আবার চালান।

```powershell
# Project root
.venv/Scripts/python.exe -m pytest backend/tests -q

cd frontend
npm.cmd test
npm.cmd run build
npm.cmd audit
```

## Data ও policy

Default database: `%LOCALAPPDATA%\ADIX\state.sqlite3`, project-এর OneDrive folder-এর বাইরে। Tests temporary databases ব্যবহার করে। আপনার microphone audio, embeddings, CV profile বা credentials সংগ্রহ করা হয়নি। Speech lab-এর fixed synthetic WAV ও diagnostic report local disk-এ থাকে। Files view বদলালে/reload করলে selected preview clear হয়; imported files save/upload হয় না।

Local session token শুধুমাত্র browser-origin/CSRF protection; এটি owner identity নয়। Service `127.0.0.1`-এ bind হয়, untrusted origins/hosts ও token-বিহীন mutation reject করে। Local computer compromise থেকে এটি authentication boundary নয়। Voice identity/Windows-authenticated enrollment unavailable থাকায় command endpoint সর্বদা reject করে।

## Desktop এবং পরের ধাপ

[Tauri source host](desktop/README.md) রাখা আছে। WebView2 ও MSVC পাওয়া গেছে; Rust/Cargo নেই, তাই `.exe` build/test হয়নি। এটি আলাদাভাবে চালানো local service load করার source scaffold; Python sidecar lifecycle, installer, tray, floating window এবং login startup pending।

Next milestone: real speech quality evaluation/improvement, Windows-authenticated voice enrollment ও per-utterance speaker check; তারপর verified voice conversation, microphone-driven main ring ও dictation। এরপর execution workers, web/mobile builders, job search, document AI, editing/export ও desktop automation। কোনো feature-এর successful outcome fake status দিয়ে দেখানো হবে না।

- [Implementation status](docs/IMPLEMENTATION-STATUS.md)
- [Current project handoff](docs/PROJECT-HANDOFF.md)
- [Continue in Codex or Antigravity](docs/CONTINUE-IN-ANTIGRAVITY.md)
- [System documentation](Documatiation.md)
- [Design specification](ADIX-UI-Design.md)
- [Design gallery](ADIX-Design-Gallery.html)

## References

Implementation references: [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/), [Vite](https://vite.dev/guide/), [Ollama model list](https://docs.ollama.com/api/tags), [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

PDF renderer: [Mozilla PDF.js](https://mozilla.github.io/pdf.js/), Apache-2.0. Supporting assets and license are copied locally during build; no CDN.


## Local AI setup and checks · 0.2

```powershell
# Explicit first-time runtime/model download; several GB, no paid key or login.
.venv/Scripts/python.exe -X utf8 scripts/setup-local-ai.py --download-model

# Run ADIX after setup finishes
Start-ADIX.cmd
```

Settings → Local models → **Run fixed language checks** generates three built-in public samples (বাংলা, English and Python). Stop cancels an active check. Samples/latency/tokens per second are displayed separately from language-quality review. A successful generation is not proof of useful coding, tool use or voice readiness. No editable task prompt or command bypass was added.

Internal evaluation CLI (while ADIX runs):

```powershell
.venv/Scripts/python.exe -X utf8 scripts/evaluate-local-ai.py
```

Runtime: `%LOCALAPPDATA%\ADIX\runtime\ollama-0.40.5`; weights: `%LOCALAPPDATA%\ADIX\models`; runtime log: `%LOCALAPPDATA%\ADIX\logs\ollama.log`; last fixed report: `%LOCALAPPDATA%\ADIX\local-ai-checks.json`. These contain no imported personal documents or microphone samples. Downloads are normal internet traffic; after installation, model generation uses loopback only.

ADIX starts its installed portable runtime when needed, with `OLLAMA_NO_CLOUD=1`, one loaded model, one generation and a 4096-token context. It stops only a process it started. An existing external Ollama service is not terminated/reconfigured; the adapter still rejects remote aliases and requires local weights. No global PATH, login startup or user environment variables are modified. Runtime download is pinned to the official release SHA-256 and archive paths are checked before extraction.

References: [Ollama Windows standalone](https://docs.ollama.com/windows), [local-only configuration](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features), [Qwen3.5 4B](https://ollama.com/library/qwen3.5:4b).

## Offline speech lab · 0.3

এই workspace-এ speech dependencies ও pinned **Whisper large-v3 turbo** weights install করা আছে। Fresh setup-এ `scripts/setup.ps1` dependencies restore করে; weights-এর প্রায় ১.৬GB download আলাদা ও explicit:

```powershell
.venv/Scripts/python.exe -X utf8 scripts/setup-speech.py
```

ADIX চালু রেখে **Settings → Voice & language → Run speech checks**, তারপর sample-এর **Play** চাপুন। কোনো microphone permission লাগে না। Stop/Mic off preview বন্ধ করে; Stop চলমান speech worker-ও বন্ধ করে। Preview meter Web Audio দিয়ে ওই sample মাপে; এটি microphone activity নয়।

```powershell
.venv/Scripts/python.exe -X utf8 scripts/evaluate-speech.py
```

Runtime transcription CPU/int8-তে 4 threads ব্যবহার করে। Matching model, tokenizer, vocabulary এবং 128-mel preprocessing config-এর পাঁচটি file hash যাচাই হয়; missing/changed file-এ inference শুরু হয় না। Worker শেষ বা cancel হলে model process বন্ধ হয়। Runtime নিজে model download করে না। Model এবং sample data: `%LOCALAPPDATA%\ADIX\speech`; fixed results: `speech/checks.json`; current synthetic previews: `speech/previews/<run-id>`. Next run previous known previews পরিষ্কার করার চেষ্টা করে। পুরোনো small checkpoint comparison-এর জন্য disk-এ রাখা আছে; সেটিতে silent fallback হয় না।

Voice lab-এ available recognizer এবং completed check-এর captured recognizer আলাদা দেখায়। পুরোনো report-এ recognizer metadata না থাকলে তা আগের revision হিসেবে চিহ্নিত থাকে।

**Selected voices:** **Settings → Voice & language → Voice profile**-এ Male বাছলে English **Puck** ও বাংলা **Tapan**; Female বাছলে English **Heart** ও বাংলা **Rashmi** ব্যবহৃত হয়। নির্বাচন SQLite-এ সংরক্ষিত থাকে। চলমান speech check-এর সময় profile বদলানো যায় না; supported পুরোনো results তাদের আসল voice label ধরে রাখে।

এই source workspace-এর existing `Voice/.venv`-এ selected engines ও verified Indic Parler assets আছে। Runtime যাচাই করতে:

```powershell
.venv/Scripts/python.exe -X utf8 scripts/setup-selected-voices.py
```

`--install` existing Voice environment-এ Whisper/Kokoro/eSpeak dependencies restore করে; এটি Bengali model বা পুরো Voice environment তৈরি/download করে না। Fresh-machine restore-এর source revisions, dependencies ও model/tokenizer hashes [Bengali voice notes](docs/BENGALI-VOICE-AUDITION.md)-এ আছে। `Voice/requirements-lock.txt` বর্তমান environment-এর package record।

English Kokoro CPU-তে `en-us`, 1.0× pace-এ চলে। বাংলা Indic Parler CUDA-তে bfloat16 ব্যবহার করে; বাছাই করা original audition clips float32 ছিল, তাই runtime delivery কিছুটা আলাদা হতে পারে। বাংলা model-এর জন্য GPU memory যথেষ্ট না থাকলে check স্পষ্টভাবে fail করে। Missing/changed neural assets-এ robotic fallback হয় না। Actual base Python `-S` ও শুধু isolated Voice packages ব্যবহার করে worker চলে; Stop/timeout worker এবং তার captured helper processes বন্ধ করে।

Windows model load-এ দেখা native mmap crash-এর জন্য Bengali worker safetensors-এর supported
`pread` reader কেবল model-loading call চলাকালে ব্যবহার করে; loader পরে restore হয়। বাংলা ও
English-এর actual two-language run সম্পন্ন হয়েছে এবং দুই WAV API দিয়ে যাচাই হয়েছে।
[Loader evidence](docs/bilingual-loader-regression.json), [app/API evidence](docs/bilingual-speech-check.json)।
শেষ visual/playback recheck browser security policy-তে blocked; [QA status](docs/bilingual-browser-qa.json)-এ
অসম্পূর্ণ অংশ আলাদা লেখা আছে। Synthetic result-কে real microphone readiness বলা হয় না।

**Quality:** turbo-এর measured comparison-এ বাংলা এখন বাংলা script-এ এসেছে; English fixed sample মিলেছে। বাংলা বানান ও শব্দে এখনও ভুল আছে এবং সেগুলো review হিসেবে দেখায়। Transcription token budget 256 করা হয়েছে; incomplete Unicode output usable speech হিসেবে ফেরত যায় না। Synthetic test-এ উন্নতি মানে real microphone accuracy নয়; CPU-তে আগের small model-এর চেয়ে ধীর। Real human speech, owner/non-owner verification, microphone capture, automatic language detection ও spoken commands এখনও চালু হয়নি। `Speech assets ready` model hashes ও required package presence বোঝায়; runtime compatibility fixed checks দিয়ে যাচাই হয়। তুলনা ও সীমা [historical recognition evaluation](docs/RECOGNITION-UPGRADE.md)-এ, বর্তমান ফল [implementation status](docs/IMPLEMENTATION-STATUS.md)-এ আছে।

পুরোনো British/American audition scripts তুলনার জন্য রাখা হয়েছে; app-এর selected profile তাদের পুরোনো George default ব্যবহার করে না।

See [speech evaluation and limitations](docs/OFFLINE-SPEECH-EVALUATION.md).
