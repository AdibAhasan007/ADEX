# ADIX · Personal AI

**Current voice access · latest checkpoint:** Owner Voice Verification has been removed from
routine voice interaction. Any authenticated local dashboard speaker can use the microphone
and voice conversation without enrollment or pinned-profile acceptance. Backend recognition
and transcription validation, local session/origin protections, and physical Stop/mute
controls remain active. Typed commands, dictation, and other high-impact routes retain
their separate authorization rules. The historical notes below may describe the former
owner-only workflow and are retained as evidence, not current behavior.

**Source audit adapter · 29 October 2026:** scoped immutable web/game snapshots now
reach a separately pinned isolated worker, with exact task/source bindings, parent
rechecks and guarded reports. All nine new-image boundary trials, running cancel
and six public source cases passed; zero owned containers remain. Full backend
**1832passed**, backend+four scripts Ruffpass. Frontend/build/packaging unchanged;
prior293frontend/20packaging remain baseline. This is static structure verification;
JavaScript/browser behavior, arbitrary builds and production owner intake remain
pending. [Implementation, evidence and repeatable checks](docs/ADEX-SOURCE-AUDIT-2026-10-29.md).

**Public worker qualification · 29 October 2026:** fixed probe image built/pinned;
all six live boundary checks and running-probe cancellation passed, with zero owned
test containers left. A real cleanup race was reproduced and fixed. This qualifies
the fixed public configuration; client-code execution and owner intake stay locked.
[Report and repeatable public checks](docs/ADEX-PUBLIC-WORKER-QUALIFICATION-2026-10-29.md).
Prior public-probe backend1615pass/backend+script Ruffpass. Frontend/build/packaging unchanged;
prior293frontend/20packaging retained baseline.

**Docker setup · current state:** Docker CLI 29.9.2 and per-user Docker Desktop are
installed, but `docker info` cannot reach the selected `desktop-linux` daemon. Startup
logs show a backend-binary/registry-key path mismatch, so fixed public worker execution
is currently unavailable and remains fail-closed. Do not treat the historical setup note
below as current daemon evidence. [Historical setup and verification](docs/ADEX-DOCKER-SETUP-2026-10-29.md).

**Frontend optimization · current checkpoint:** the full frontend suite is **293 passed
across 41 files** and the production build passes. Lazy loading reduced the initial
JavaScript bundle from approximately 584 KB to approximately 412 KB and cleared the
initial-chunk warning. Full release acceptance still requires clean-Windows installed-EXE,
Tauri lifecycle, real microphone/Bengali listening, Gmail delivery, and bounded worker
acceptance.

**Worker prerequisites · 29 October 2026:** Settings → System & Diagnostics now
shows isolated-build prerequisites with an explicit metadata check after Windows
setup identity verification. A dormant direct-host Python test path is removed.
Production source/build admission and owner acceptance remain pending; metadata
cannot enable build execution. [Use and next setup](docs/ADEX-CONSTRAINED-WORKER-2026-10-29.md).
Prior admission checkpoint:1439backend,293frontend,20packaging; strictTS/Vite/Ruffpass.

**Client briefs · 29 October 2026:** Projects → Client briefs now saves supplied
scope and acceptance criteria with revision history, exact-version document review
and a local Markdown proposal download. Verify Windows setup identity first.
Document review starts no task, model request, build or delivery. Existing four
project targets remain. [Use, checks and limits](docs/ADEX-AGENCY-BRIEFS-2026-10-29.md).
Prior briefs checkpoint:1383backend,278frontend,20packaging; strictTS/Vite/Ruffpass.
Preview scripts no longer share the private app origin; live preview behavior and
storage compatibility still require separate browser acceptance.

**Voice audition setup · 29 October 2026:** Settings → Voice & Personas now previews
four fixed public ADEX/MIMI phrases in English/Bengali using the actual configured
speech engine. Generation requires explicit consent and temporary native Windows
setup identity; separate user reviews do not unlock commands. No microphone or
cloud synthesis starts on opening Settings. [Steps and verified limits](docs/ADEX-VOICE-AUDITIONS-2026-10-29.md).
Prior audition checkpoint:1354backend,263frontend,20packaging; strictTS/Vite/Ruffpass.

**Current source · 29 October 2026:** the foundation now persists task policy and
scoped execution attempts, enforces selected cloud/local speech and reasoning,
and requires observed acceptance evidence before reporting completion. Stop/restart
and stale-worker guards preserve saved work. See the [current handoff](docs/PROJECT-HANDOFF.md)
and [capability inventory](docs/ADEX-CAPABILITIES.md) for actual checks and limits.

Routine microphone/voice interaction is available to any authenticated local dashboard
speaker; Owner Voice Verification and pinned-profile acceptance are not required for this
route. Backend recognition/transcription validation, local session/origin protections, and
physical Stop/mute remain active. Typed commands, dictation, and other high-impact routes
retain separate authorization. Structural draft checks do not establish application
behavior, voice accuracy or installed Windows release readiness. Existing user data and
saved provider/voice settings are preserved. No new standalone installer is claimed.

Start the existing source application with `Start-ADIX.cmd`, or
`.venv/Scripts/python.exe scripts/run.py --no-browser`. For backend checks use
`.venv/Scripts/python.exe scripts/test-backend-isolated.py`; this blocks real network/
native effects and redirects test data. Frontend: `npm.cmd --prefix frontend test`
and `npm.cmd --prefix frontend run build`.

## Phone companion (live sync and private HTTPS)

For a phone on the same trusted Wi-Fi network, start the source service explicitly in
LAN mode:

```powershell
.venv/Scripts/python.exe scripts/run.py --lan --no-browser
```

In ADEX, open **Settings → System & Diagnostics → Phone companion**, create a pairing
code, and open `http://<PC-LAN-IP>:8765/remote` on the phone. The code is one-time and
expires after five minutes. The phone session can view PC/AI/voice status, ask safe
assistant questions, speak through the phone microphone, hear ADEX's returned voice
response, mute the microphone, and stop active work. Phone-origin messages are marked
`PHONE` on the PC dashboard and the phone timeline, with an authenticated live sync
poll. It cannot run arbitrary shell commands, access the local session token, unmute the
microphone remotely, or send external effects.

The companion now supports PWA notifications when it is served from a trusted HTTPS
origin. Generate the private VAPID configuration once on the PC (never commit the
resulting file):

```powershell
.venv/Scripts/python.exe scripts/configure-web-push.py --subject mailto:you@example.com
```

This writes `.adix_data/web-push.env`; restart ADEX, pair the phone, then choose
**Enable phone notifications** in the companion. Plain HTTP over a LAN IP is suitable
for pairing, live sync, and voice testing, but browsers will not allow Web Push there. Use HTTPS through
a private VPN/overlay or a separately managed secure relay for real push delivery.

### Private HTTPS with Tailscale Serve

The supported away-from-home path is Tailscale Serve. It keeps ADEX bound to
`127.0.0.1:8765`, publishes only a private HTTPS endpoint inside your Tailscale
tailnet, and never invokes Tailscale Funnel or public port forwarding.

1. Install Tailscale on the Windows PC and sign in to your tailnet.
2. Install Tailscale on the Android phone and/or iPhone, and sign in to the same
   tailnet. Use Tailscale ACLs to restrict which devices or users may reach the PC.
3. Generate VAPID settings once, if not already configured:

   ```powershell
   .venv\Scripts\python.exe scripts\configure-web-push.py --subject mailto:you@example.com
   ```

4. Start the private ADEX endpoint:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass `
     -File .\scripts\start-tailscale.ps1
   ```

   The script checks Tailscale status, reads the PC's MagicDNS name, starts
   loopback-only ADEX, and configures:
   `https://<pc-name>.<tailnet>.ts.net/remote`.
   Tailscale may ask for HTTPS/Serve consent the first time.
5. On the PC, open `http://127.0.0.1:8765`, create a pairing code under
   **Settings → System & Diagnostics → Phone companion**, and exchange it on the
   phone at the private HTTPS URL.
6. On Android Chrome, use the browser's install/Add to Home Screen action. On
   iPhone, open the URL in Safari, choose **Share → Add to Home Screen**, launch
   ADEX from the Home Screen, and then choose **Enable phone notifications**.
   iPhone Web Push requires iOS/iPadOS 16.4 or newer and the Home Screen web app.

Security checks:

```powershell
tailscale status
tailscale serve status
```

`tailscale serve status` should show only the intended loopback backend. Do not
run `tailscale funnel`, do not create an inbound Windows Firewall rule for port
`8765`, and do not port-forward the router. To stop the private endpoint:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass `
  -File .\scripts\stop-tailscale.ps1
```

Closing the normal `start-tailscale.ps1` session disables Serve automatically.
`-KeepServe` is an explicit exception for operators who intentionally want
Serve to remain configured; the separate stop script must then be used.

LAN mode is intentionally not an internet relay. Do not port-forward `8765` to the
public internet. Away-from-home access should use the Tailscale Serve path above;
a hosted relay is not implemented.

**Historical enterprise planning · 28 October 2026:** the [execution guide](docs/superpowers/plans/2026-10-28-adex-enterprise-execution-guide.md)
and [first release plan](docs/superpowers/plans/2026-10-28-adex-foundation-first-release.md)
describe the state before the bounded worker implementation. The Virtual Office and
25-department runtime are now implemented and live-verified; CEO onboarding and
unrestricted enterprise operation remain incomplete. Read the [current handoff](docs/PROJECT-HANDOFF.md)
before relying on historical completion and test claims below.

**Latest implementation · 27 October 2026: Windows agentic Step1 baseline repair.**
Full isolated checks now pass:907backend,238frontend and19packaging tests; Ruff and
strict TypeScript/Vite pass. Fixed profile-editor save/draft loss, speech failure
classification and late-result Stop. Enrollment alone no longer marks production
commands ready; the legacy diagnostic facade cannot invoke the pinned model or
issue pinned receipts. Existing enrollment/preferences are preserved.

Voice-check preparation now explains stale comparison results and can archive them
without deleting prior measurements or replacing enrollment. Prepare waits for the
status read and offers retry on failure. The source app and frontend are updated;
real microphone acceptance remains a separate user-operated check.

Actual local public-phrase TTS/ASR/speaker workers succeeded in English and Bengali;
Bengali transcript errors remain. Real user-operated owner/non-owner/replay acceptance
and integration of an accepted owned authorization issuer remain outstanding.
Historical owner-verification diagnostics no longer gate routine voice interaction. Profile
editing is under Settings → Appearance & Animations, while Windows identity checks for
protected workstation operations are under Settings → System & Diagnostics. These checks do
not establish microphone accuracy or speaker identity for routine voice.

The Windows EXE plan is saved in [the agentic roadmap](docs/superpowers/plans/2026-10-27-windows-agentic-roadmap.md).
Current Inno installer launches source/CMD; Tauri still needs owned backend lifecycle
and reviewed portable runtime packaging before a standalone installed EXE claim.
Execution evidence and exact next step: [Step1 ledger](docs/ADIX-AGENTIC-STEP1.md)
and [handoff](docs/PROJECT-HANDOFF.md). Earlier implementation notes below are retained
as history where they conflict with this checkpoint.

**Current source · 27 October 2026: ADEX/MIMI cinematic dashboard.** The existing
application now has a live energy Core, six connected modules, floating controls,
contextual workspace panels and eight organized Settings sections. ADEX starts
each backend session in cyan; MIMI transforms the full dashboard to purple/pink/gold.
Choose a persona from the dock or Settings → Voice & Personas. The installed local
voice must synthesize successfully before the switch commits. Approved voices:
Puck/Tapan and Heart/Rashmi. Existing audio, data and saved preferences are preserved.

Start `Start-ADIX.cmd`, or run
`.venv/Scripts/python.exe scripts/run.py --no-browser` and open
[the local dashboard](http://127.0.0.1:8765). This uses rebuilt frontend/dist;
older installer/ZIP files do not contain this redesign. Microphone never starts
automatically. Voice persona commands remain behind existing owner verification.

**Verified:** backend840 passed/3 pre-existing failures; frontend231 passed;
packaging19 passed; Ruff and strict TypeScript/Vite pass. All four local voices
activated with public phrases; desktop/tablet/mobile UI checked. Full spoken-owner
readiness is not established: existing receipt/readiness defects and continuous
wake still need repair. Camera/screen/cloud/tool execution and real device acceptance
were not claimed by this UI work. See the [audit and validation record](docs/ADIX_DASHBOARD_REDESIGN_AUDIT.md)
and [current handoff](docs/PROJECT-HANDOFF.md) for exact limits and changed files.

## Historical enrollment checkpoint (superseded by the current source notes)

**Verified enrollment continuation · 25 October 2026:** production setup now uses
the pinned backend speaker model, native Windows account identity, cancellable owned
extraction and separate encrypted templates. Recording bounds, sample-rate labels,
Stop races, private validation errors and narrow header overflow are fixed.

**708 backend + 190 frontend + 19 packaging = 917 passing tests.** All708 backend
tests also pass in a clean locked environment. Ruff, strict TypeScript/Vite build,
212 Python syntax checks, clean pip check and prerequisite-only setup pass.
[Detailed evidence and remaining work](docs/PROJECT-REPAIR-2026-10-25-ENROLLMENT.md).

Actual temporary-runtime probes verified the pinned speaker model, approved Heart/
Rashmi synthesis and offline ASR components. Fixed synthetic ASR clips still had word
errors. This is not real owner/microphone/liveness acceptance. Model/runtime setup is
explicit and described in the [model contract](docs/OWNER-MODEL-CONTRACT.md).

The pinned owner model and its two optional packages are now explicitly set up in
the main runtime. In Settings → Owner profile, perform native Windows verification
and record at least three Bengali/English samples. Personal profiles and Voice
preferences/packages were preserved. Enrollment does not unlock commands.

**The full owner-voice assistant is not release-ready.** Owner-specific speaker identity
and clean-install acceptance remain unaccepted, but routine voice interaction is available
to authenticated local dashboard speakers under the current open-speaker policy. Hardware/
mobile, tray and clean installation remain unaccepted. Release build results and next work:
[handoff](docs/PROJECT-HANDOFF.md).

Start source mode with `Start-ADIX.cmd`. It launches the dashboard/service without enabling
login startup; routine microphone access follows the current authenticated-session policy.

## Earlier implementation notes

Older checkpoint descriptions below are historical; the verified continuation above
takes precedence.

**Current checkpoint · 24 October 2026:** command bypass বন্ধ করার containment এবং
Stop/cancellation repair হয়েছে। Production routine commands ও microphone এখন locked;
voice profile enrolled থাকাই command-এর অনুমতি নয়। Trusted speaker model, backend
transcription ও action-bound authorization এখনও বাকি। Physical Stop, setup এবং fixed
diagnostics চালু আছে। বিস্তারিত [current handoff](docs/PROJECT-HANDOFF.md)। Source-mode
UI rebuild হয়েছে; পুরোনো installer/ZIP-এ এই fixes নেই।

Personal runtime ও native input থেকে automated checks আলাদা রাখতে চালান:

```powershell
.venv/Scripts/python.exe scripts/test-backend-isolated.py
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

এই runner-এর native/network fixtures বাস্তব microphone, typing বা owner accuracy-এর পরীক্ষা নয়।

**Current-source review · 23 October 2026:** Antigravity-র পরের UI, multi-provider AI,
OCR/email/startup এবং builder changes যাচাই করা হয়েছে। আগে কী ছিল, কী যোগ হয়েছে ও কোন
integration এখনো অসম্পূর্ণ দেখুন [নতুন assessment](docs/PROJECT-SCAN-2026-10-23.md) ও
[current handoff](docs/PROJECT-HANDOFF.md)। “সব complete/production-ready” দাবি ধরে নেবেন না।

Dashboard বর্তমানে CORE দিয়ে শুরু করে এবং avatar selector hidden। Settings-এর avatar choice
Dashboard-এ যুক্ত হয়নি; female/male presentation-এ এখন PNG portrait layer আছে। আগের
[particle visualization guide](docs/AVATAR-MODES.md) তার implementation checkpoint-এর ইতিহাস।

নিচের foundation-era capability তালিকা ঐতিহাসিক; বর্তমান অবস্থার জন্য উপরের assessment অগ্রাধিকার পাবে।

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
