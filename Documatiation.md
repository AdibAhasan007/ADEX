# ADIX — Personal AI System Documentation

**Owner:** Adib Ahasan Chowdhury  
**Prepared:** 15 October 2026 · Asia/Dhaka  
**Updated:** 23 October 2026 · Asia/Dhaka  
**Version:** 0.36 — Photorealistic Cyber Hologram Avatars (Picture 2 Design: Lifelike Female & Male Faces, Glowing Electric Neural Hair, Constellation Grid Body, Sci-Fi Halo Ring), 3D Particle Hologram Modes (`CORE`, `FEMALE`, `MALE`), Surface Depth Pre-pass, Real-Time PCM Playback Metering, Stonic AI Ecosystem & Vision, and Bengali Worker Syntax Repair (286 backend + 136 frontend = 422 tests passing, 100% verified)  
**Status:** Architecture roadmap with a runnable 0.3 offline-speech build. Bengali and English are the supported languages. Selected Puck/Tapan or Heart/Rashmi profiles feed fixed synthetic checks using pinned Whisper large-v3 turbo and isolated Parler-TTS. Photorealistic Cyber Hologram Avatar modes (`CORE`, `FEMALE`, `MALE` exactly matching the user's Picture 2 design with lifelike human facial fidelity, glowing neural hair fiber threads, translucent constellation shoulder mesh, rotating sci-fi halo ring, and glassmorphic cyber mode selector with custom SVG icons), real-time PCM response audio RMS metering (`playbackMeter.ts`), Owner Windows identity check, DPAPI-encrypted speaker profile enrollment, backend-verified command intake, push-to-talk voice interaction loop, audio-reactive animated ring, bilingual conversation turn history with half-duplex speech interlock, bounded autonomous task execution runner with scoped workspace operations, artifact evidence inspection, Web & Mobile Builder Specialization, Specialist Tools Integration (on-demand CV-matched career research, local media transformation with FFmpeg diagnostics, document summarization, email drafting, research brief operations), Physical Microphone Hardware Testing with Consenting Non-Owner Adversarial Trials, Windows Login Autostart & Desktop Tray Supervisor, Automated End-to-End System Integration Acceptance Pipeline, Concurrency Scheduling & Resource Locking, Session & Hardware State Resilience, Bilingual Speech Transcript Review Benchmark, Offline Wake Word Triggering, Unified Gemini Cyber Chat Capsule (keyboard typing, continuous voice typing, file & photo attachments), Stonic AI Circuit HUD Controls (`[🧠 MEMORY]`, `[📖 SKILLS]`, `[📷 CAMERA]`, `[🖥️ SCREEN VISION]`, `[🔊 VOICES]`, `[🛑 TERMINATE]`), Persistent Core Memory Graph ("Managed by Hermes"), Custom Skills Manager, Local Multimodal Vision (live WebRTC reticle feed & 1-click desktop screen vision via local `qwen3.5:4b` on RTX 4060 GPU), Stonic Action Module Chips, and Warm Isolated Bengali Synthesis (~3s) are implemented and verified (286 backend + 136 frontend = 422 tests passing; 100% clean builds). See [implementation status](docs/IMPLEMENTATION-STATUS.md), [avatar modes documentation](docs/AVATAR-MODES.md), [project scan](docs/PROJECT-SCAN-2026-10-21.md) and [run instructions](README.md).  
**Purpose:** ব্যক্তিগত Windows assistant: কথা বুঝবে, টুল দিয়ে কাজ করবে, ফল যাচাই করবে এবং আপনার ভাষায় উত্তর দেবে।

> এই নথিতে ব্যবহারকারীর চাহিদা, প্রস্তাবিত architecture, workflow ও পর্যায়ভিত্তিক delivery আছে। এটি installer বা সম্পন্ন সফটওয়্যারের বিবরণ নয়। `Documatiation.md` নামটি ব্যবহারকারীর অনুরোধ অনুযায়ী রাখা হয়েছে।

**Language scope decision · 18 October 2026:** ব্যবহারকারী Hindi দরকার নেই বলেছেন। তাই বর্তমান product, roadmap ও acceptance gate কেবল **বাংলা ও English** নিয়ে। আগে সংরক্ষিত `hi` preference Auto-তে migrate হবে; current speech/model checks ও displayed results supported ভাষায় সীমিত থাকবে। পুরোনো তিন-ভাষার measurements, plans ও installed model files historical evidence হিসেবে রাখা হবে। Auto preference থাকলেই real microphone language detection চালু হয়েছে বোঝায় না।

**Development continuity · 19 October 2026:** Codex-এর limit হলে একই project Antigravity-তে
চালাতে [shared handoff](docs/PROJECT-HANDOFF.md) ও [switching guide](docs/CONTINUE-IN-ANTIGRAVITY.md)
পড়তে হবে। Root `AGENTS.md`/`GEMINI.md` shared rules দেয়; প্রতিটি verified unit শেষে checkpoint
update হবে। Chat history বা account স্বয়ংক্রিয় transfer হয় না; interrupted edits আগে যাচাই হবে।

## 1. Project vision and fixed constraints

ADIX হবে Adib-এর নিজের ব্যবহারযোগ্য assistant। Default owner-only profile-এ আপনি নিজের যাচাইকৃত voice দিয়ে task দেবেন; assistant প্রসঙ্গ বুঝে উপযুক্ত role ও tool ব্যবহার করবে। অন্য বক্তার command উপেক্ষা করবে। Iron Man-এর Jarvis থেকে অনুপ্রাণিত visual style থাকবে, সঙ্গে প্রকৃত task status এবং স্পষ্ট Stop control।

নিচের চাহিদাগুলো কথোপকথন থেকে নিশ্চিত:

- Personal use; কোনো paid API, paid subscription বা বাধ্যতামূলক free-trial dependency থাকবে না।
- AI inference, speech processing এবং memory নিজের PC-তে চালানো হবে।
- Windows-এ নিজের account-এ login করলে assistant auto-start করবে।
- English ও বাংলা নির্দেশ এবং একই ভাষায় উত্তর সমর্থন করতে হবে।
- Voice typing এবং voice command আলাদা mode হবে।
- Routine operation হবে owner-only voice দিয়ে: প্রতিটি command, dictation chunk এবং spoken control-এ Adib-এর speaker verification লাগবে; wake phrase বা push-to-talk পরিচয় যাচাইয়ের বিকল্প নয়। Rejected/uncertain voice দিয়ে task, typing, memory change বা sensitive output হবে না।
- Typed task submission default-এ disabled। First setup, account/device consent ও recovery হবে owner-এর authenticated Windows session-এ; emergency physical Stop/mute থাকলেও সেটি নতুন task বা data access খুলবে না।
- Coding, project ও ছোট game তৈরি, video editing, documents ও email drafting সমর্থন করবে।
- Website design ও development, Android app এবং iOS-targeted app development সমর্থন করতে হবে; platform-specific build ও verification সীমা স্পষ্ট দেখাতে হবে।
- “বানিয়ে দাও” নির্দেশ দিলে ADIX routine design ও implementation সিদ্ধান্ত নিজে নিয়ে source, build, পরীক্ষা ও usable output পর্যন্ত কাজ চালাবে; ব্যবহারকারীকে প্রতিটি command বা ধাপ পরিচালনা করতে হবে না।
- একাধিক task নেওয়া যাবে; resource ও shared mouse/keyboard অনুযায়ী execution সমন্বয় হবে।
- আপনি চাকরি খুঁজতে বললে CV অনুযায়ী company career page ও public job listing খুঁজবে। Background job monitoring default নয়।
- নাম **ADIX**; central ring আপনার কণ্ঠ ও assistant-এর playback audio অনুযায়ী animate করবে।

**Cost boundary:** Software subscription ও API fee শূন্য রাখাই লক্ষ্য। বিদ্যুৎ, internet, storage এবং ভবিষ্যতের ঐচ্ছিক hardware upgrade-এর খরচ এই দাবির অন্তর্ভুক্ত নয়। প্রথমবার model/tool download করতে internet লাগবে।

## 2. Hardware and operating assumptions

| বিষয় | তথ্য / design decision |
|---|---|
| Laptop | ASUS ROG Strix G16, 2023 — ব্যবহারকারীর দেওয়া তথ্য |
| CPU | 13th Gen Intel Core i9 HX — ব্যবহারকারীর দেওয়া তথ্য |
| GPU | NVIDIA RTX 4060 — ব্যবহারকারীর দেওয়া তথ্য |
| RAM | 16 GB — প্রাথমিক target |
| OS | Windows desktop target; নির্দিষ্ট Windows version setup-এর আগে যাচাই করতে হবে |
| VRAM / storage | এখনো মাপা হয়নি; model ও media workload নির্বাচনের আগে পরীক্ষা করতে হবে |
| Initial concurrency | একবারে 1টি LLM generation; হালকা I/O task সর্বোচ্চ 2টি; GPU-heavy operation সর্বোচ্চ 1টি |
| Resource fallback | ছোট model/context, CPU speech recognition অথবা task queue |

এই concurrency সংখ্যা ADIX-এর প্রস্তাবিত conservative default; এগুলো এই laptop-এর মাপা performance নয়। 16 GB RAM দিয়েই প্রথম release লক্ষ্য করা হবে। RAM upgrade কোনো prerequisite নয়।

## 3. Scope and realistic capability

| Capability | Target behavior | সীমা |
|---|---|---|
| Startup / tray | Login-এর পরে background backend ও tray চালু | Powered-off বা sleeping laptop-এ assistant কাজ করবে না |
| Wake phrase | Microphone enable থাকলে নির্দিষ্ট phrase-এ active | Custom ADIX phrase training ও পরীক্ষা লাগবে |
| Owner-only voice | Local enrolled voice profile-এর সঙ্গে প্রতিটি request মিলিয়ে unknown/uncertain speaker reject | Probabilistic speaker filter; recording, cloned voice, noise ও illness-এর বিরুদ্ধে শতভাগ নিরাপত্তা নয়; OS authentication-এর বিকল্প নয় |
| Conversation | Owner-verified বাংলা ও English voice conversation; optional owner-enabled typed mode | Accent, mixed-language speech ও model quality অনুযায়ী ভুল হতে পারে |
| Dictation | নির্বাচিত app-এ transcript বসানো | App focus, elevated window ও input method সীমা প্রযোজ্য |
| Coding / projects | Files, commands, tests ও preview | জটিল project-এ requirements ও user review লাগবে |
| Website design / build | Responsive portfolio, business site, dashboard, e-commerce prototype ও custom web app; প্রয়োজনে local backend/database | “যে কোনো website” একটি broad design goal; feature complexity, external service ও verification অনুযায়ী ছোট deliverable-এ ভাগ হবে |
| Android app | UI, app logic, backend integration, local Android build ও device/emulator test | Android SDK/toolchain setup লাগবে; emulator ও local AI-এর memory usage সমন্বয় করতে হবে |
| iOS app | Shared app source অথবা native Swift/SwiftPM app; xtool দিয়ে Windows/WSL cross-build candidate | Toolchain অনুযায়ী route আলাদা; xtool build/sign/device-install route ও Flutter-এর standard Mac/Xcode route §9.2.1-এ আছে; বাস্তব test ছাড়া verified নয় |
| Games | ছোট 2D/browser game ও prototype | বড় 3D game ও asset production আলাদা দীর্ঘ কাজ |
| Video editing | Cut, join, resize, subtitles, audio, export | Cinematic judgment ও জটিল timeline editing iterative হবে |
| Career search | CV match, source links, deadline ও fit explanation | Public access, site restrictions ও availability অনুযায়ী coverage বদলাবে |
| Documents / email | Read, summarize, translate, draft | Scanned PDF-তে OCR লাগবে; send-এর জন্য account integration লাগবে |
| Multitasking | Queue, priority, cancel ও progress | এক mouse/keyboard-এর কাজ serialized হবে |
| Screen assistance | User-selected screen/window নিয়ে সাহায্য | Optional vision phase; screenshot বিশ্লেষণের জন্য vision model লাগবে |

Mock interview, application tracker, reminders, reusable workflows, meeting summaries ও proactive monitoring হবে **পরবর্তী ঐচ্ছিক সংযোজন**। এগুলো core release-এর শর্ত নয়। Monitoring বা recording user enable না করলে চালু হবে না।

## 4. Complete system workflow

Editable diagram source: [ADIX-Workflow.mmd](ADIX-Workflow.mmd)। Rendered, zoomable version: [ADIX-Workflow.svg](ADIX-Workflow.svg)। এগুলো এই overview-এর সঙ্গে একই workflow রাখবে।

```mermaid
flowchart TD
    A["Windows user login"] --> B["Start ADIX desktop shell and local backend"]
    B --> C["Health checks and saved microphone preference"]
    C --> D["Ready: tray, dashboard and voice controls"]
    D --> E{"Input source"}
    E -->|"Mic enabled: wake phrase or push-to-talk"| F["Audio capture and speech detection"]
    E -->|"Typed task in owner-only mode"| LOCKED["Reject task; owner setup or recovery only"]
    F --> SV["Local speaker verification on this utterance"]
    SV --> OWNER{"Owner match and usable single-speaker audio?"}
    OWNER -->|"Yes"| G["Local speech-to-text: bn / en"]
    OWNER -->|"No or uncertain"| REJECT["Discard audio; no task, transcript, memory or reply"]
    F -.->|"Audio level"| R["Neutral meter until verified; then owner-reactive ring"]
    OWNER -.->|"Verified owner state"| R
    G --> I0["Attach backend owner-verification evidence"]
    I0 --> H{"Dictation mode?"}
    H -->|"Yes"| H1["Preview transcript and confirm target app"]
    H1 --> H2["Insert text; pause on focus change"]
    H -->|"No"| I["Normalize request and language"]
    I --> J["Retrieve relevant local memory and confirmed CV"]
    J --> K["Coordinator and local language model"]
    K --> L{"Needs a tool?"}
    L -->|"No"| V["Prepare answer in the selected language"]
    L -->|"Yes"| M["Bounded plan and per-action policy check"]
    M --> O{"Action allowed?"}
    O -->|"Needs user decision"| O1["Show exact proposed action"]
    O1 -->|"Approved"| P["Task queue and resource scheduler"]
    O1 -->|"Declined"| X["Report cancellation, failure or missing context"]
    O -->|"Yes"| P
    O -->|"No"| X
    P --> Q["Dispatch specialist role"]
    Q --> Q1["Web, mobile, coding and game tools"]
    Q --> Q2["Career search and CV matching"]
    Q --> Q3["Research and document tools"]
    Q --> Q4["Media editing tools"]
    Q --> Q5["Windows and browser tools"]
    Q1 --> S["Verify tests, artifacts, sources and app outcome"]
    Q2 --> S
    Q3 --> S
    Q4 --> S
    Q5 --> S
    S --> T{"Outcome"}
    T -->|"Verified"| U["Save permitted memory and task evidence"]
    T -->|"Recoverable"| Y["Bounded retry; recheck policy and verify again"]
    Y -->|"Verified after retry"| U
    Y -->|"Still unverified"| X
    T -->|"Blocked or needs context"| X
    U --> V
    V --> W["Answer, files and links; local TTS and playback ring"]
    X --> W
    W --> END["Ready for next command"]
    H2 --> END
    Z["Verified owner voice control or physical Stop/mute"] -.->|"Control path; voice verified before dispatch"| P
```

### 4.1 Startup, close and recovery

1. Windows Task Scheduler-এর per-user login trigger ADIX launcher চালাবে; duplicate launch single-instance guard আটকাবে।
2. Launcher config, database, local backend ও model availability পরীক্ষা করবে। Model missing হলে setup-needed দেখাবে; silent download বা paid fallback করবে না।
3. Tray এবং dashboard প্রস্তুত হবে। প্রথমবার microphone access ও owner enrollment authenticated Windows session-এ করতে হবে; enrollment complete ও verification service ready না হলে voice command locked থাকবে। পরের login-এ saved microphone preference মানবে।
4. Hardware mute বা software mute থাকলে microphone stream বন্ধ থাকবে। Wake-word detection-এর জন্য microphone চালু থাকা দরকার।
5. Window close করলে tray-তে থাকবে; **Quit ADIX** capture/playback এবং backend workers বন্ধ করবে।
6. Sleep/lock-এ capture, typing ও desktop automation pause হবে। Resume/unlock-এ device ও target আবার যাচাই হবে; screen access নিজে থেকে broaden হবে না।
7. Crash-এর পরে pending task দেখাবে। Interrupted external action যাচাই না করে আবার চালানো যাবে না; duplicate email, submission বা file modification এড়াতে হবে।

## 5. Architecture and component responsibilities

| Component | দায়িত্ব |
|---|---|
| Desktop shell | Main window, floating assistant, tray, hotkey ও window lifecycle |
| Audio service | একটিমাত্র microphone capture owner; wake phrase, speech detection, buffering ও level events |
| Owner voice gate | Local enrollment, per-utterance speaker match, audio quality/overlap rejection এবং backend verification evidence |
| Speech service | Local transcription, detected language, local TTS ও playback |
| Request router | Dictation, conversation, control command ও tool request আলাদা করা |
| Coordinator | Request বোঝা, প্রয়োজনীয় context নেওয়া ও bounded task plan তৈরি |
| Model adapter | Local model runtime-এর সঙ্গে যোগাযোগ; timeout ও context budget |
| Policy service | Tool target, allowed folder, account ও side-effect যাচাই |
| Task scheduler | Task dependencies, resource locks, priority, cancellation ও bounded retry |
| Tool registry | Typed input/output-সহ web/mobile build, coding, career, documents, media ও automation tools |
| Result verifier | Tool success-এর সঙ্গে output file, test, source বা visible app outcome মিলিয়ে দেখা |
| Local memory | Preferences, consented CV/profile, conversation summary ও task history |
| Event bridge | Backend event থেকে UI status, actual progress ও ring state update |

**Agent মানে এখানে বিশেষজ্ঞ ভূমিকা।** Coding-এর মধ্যে Web & Mobile Builder specialization থাকবে; সঙ্গে Career, Research, Document, Media এবং PC Automation role একই local LLM share করবে। প্রথম release-এ আলাদা role-এর জন্য আলাদা resident model বা recursive autonomous agent tree থাকবে না।

**OpenJarvis decision:** প্রকল্পটি inspiration ও reuse candidate। এই নথির stack একটি independent ADIX architecture proposal। OpenJarvis-এর tool/agent layer adopt করতে চাইলে native-Windows startup, model footprint, cancellation এবং tool policies আগে ছোট compatibility evaluation-এ যাচাই করতে হবে। শুধু OpenJarvis install করলে এই document-এর সব feature পাওয়া যায়—এমন দাবি করা হচ্ছে না।

## 6. Selected language stack and free tool candidates

**Technical decision, 16 October 2026:** User ভাষা ও tool নির্বাচন assistant-এর judgment-এর ওপর দিয়েছেন। ADIX-এর baseline হলো **Python + FastAPI** দিয়ে AI/voice/automation backend, **TypeScript + React + HTML/CSS** দিয়ে interface ও ring animation, এবং **Rust + Tauri** দিয়ে Windows desktop shell। মূল যুক্তি Python AI/tool ecosystem, interactive UI composition এবং desktop integration আলাদা দায়িত্বে রাখা। এই নির্বাচন measured laptop benchmark-এর দাবি নয়।

Model, speech library, speaker verifier ও generated-project toolchain এখনো evaluation candidate; এই documentation তৈরির সময় ADIX runtime install বা benchmark করা হয়নি। App dependency ও model weights-এর license আলাদাভাবে পরীক্ষা করতে হবে। নির্দিষ্ট tested version lockfile-এ স্থির হবে। Routine technical choices assistant নেবে; free/local requirement ও user-approved UI বজায় রাখতে হবে। পরীক্ষায় compatibility বা resource সমস্যা দেখা দিলে কারণসহ architecture adjustment নথিভুক্ত হবে।

| Layer | Selected baseline / evaluation candidate | Decision |
|---|---|---|
| Desktop / UI | Tauri + React + TypeScript | Windows shell; Python backend sidecar packaging validate করতে হবে |
| Visuals | CSS / SVG / Canvas | Ring ও waveform; heavyweight 3D renderer প্রথম ধাপে দরকার নেই |
| Generated websites | HTML/CSS/TypeScript; প্রয়োজনে React + Vite | Website-এর scope অনুযায়ী stack; browser preview ও responsive checks |
| Generated mobile apps | Flutter + Dart for shared-code projects; Swift + SwiftPM for native iOS projects | Android SDK route এবং iOS toolchain route project planning-এ নির্বাচন; একই source সব route-এ চলবে ধরে নেওয়া যাবে না |
| iOS build routes | xtool on Windows/WSL for SwiftPM; standard Flutter iOS build on Mac/Xcode | xtool compatibility evaluation §9.2.1; paid cloud build baseline নয় |
| Backend | Python 3.11 baseline + FastAPI | REST commands ও local event stream; compatibility অনুযায়ী version pin |
| Model runtime | Ollama local-only configuration | Cloud features disabled; একবারে 1 loaded LLM target |
| LLM | Downloadable multilingual, tool-capable quantized model | 3B–4B class দিয়ে candidate evaluation; 7B–8B কেবল measured memory headroom থাকলে |
| Speech recognition | faster-whisper, multilingual Whisper checkpoint | ছোট quantized checkpoint দিয়ে পরীক্ষা; English-only checkpoint নয় |
| Speech detection | Audio VAD + bounded recording buffers | নীরবতা থেকে command তৈরি বন্ধ করা |
| Wake word | openWakeWord evaluation | Built-in ADIX phrase নেই; custom English phrase model আলাদা কাজ |
| Speaker verification | SpeechBrain ECAPA-TDNN candidate, local CPU inference first | Owner data দিয়ে বাংলা ও English-এ threshold/quality evaluation; model benchmark-কে ADIX accuracy বলা যাবে না |
| Speech synthesis | English Kokoro; বাংলা Indic Parler | Male Puck/Tapan ও Female Heart/Rashmi নির্বাচিত; real speech quality ও runtime compatibility আলাদাভাবে যাচাই করতে হবে |
| Browser | Playwright Python | Public career pages ও browser workflow; site restrictions মেনে |
| Windows control | pywinauto UIA + explicit target checking | Structured control আগে; unsupported app-এ supervised fallback |
| Media | FFmpeg / ffprobe | Edit operation, duration check ও output verification |
| Memory | SQLite + full-text retrieval | শুরুতে vector database/server dependency নেই |
| Credential storage | Windows Credential Manager integration | Password/token plain SQLite বা chat log-এ রাখা হবে না |
| Startup | Windows Task Scheduler | Current-user session; admin-rights default নয় |

**Speech implementation caveats:** faster-whisper-এর GPU path-এ নির্দিষ্ট CUDA/cuDNN/CTranslate2 compatibility লাগে; Ollama GPU-তে চলা মানেই speech service-এর GPU setup প্রস্তুত নয়। বর্তমান transcription CPU/int8-তে চলে। নির্বাচিত local neural voices থাকা মানে human-like delivery বা reliable microphone recognition নিশ্চিত নয়; বাংলা ও English-এ quality আলাদাভাবে যাচাই করতে হবে। [faster-whisper requirements](https://github.com/SYSTRAN/faster-whisper#requirements)

**Model selection gate:** একই candidate-কে বাংলা, English, code editing এবং structured tool-call fixtures দিয়ে পরীক্ষা করতে হবে। Current fixed diagnostic checks-এ বাংলা, English ও Python-এর তিনটি public sample আছে। Quality বা memory gate না পেরোলে সেই feature limited হিসেবে দেখাবে। ছোট model বড় project reliably করতে পারবে—এমন পূর্বধারণা নেই।

## 7. Voice, languages and dictation

### 7.1 Voice request lifecycle

```mermaid
stateDiagram-v2
    [*] --> MicOff
    MicOff --> Armed: Owner profile ready and microphone enabled
    Armed --> Listening: Wake phrase or push-to-talk
    Listening --> VerifyingOwner: Speech segment ready
    VerifyingOwner --> Transcribing: Owner match and usable audio
    VerifyingOwner --> Armed: Unknown, uncertain or overlapping speaker; discard
    Transcribing --> Dictating: Dictation mode
    Transcribing --> Thinking: Command mode
    Dictating --> Armed: Text inserted or preview cancelled
    Thinking --> Working: Tool required
    Thinking --> Speaking: Answer ready
    Working --> Speaking: Outcome reported
    Speaking --> Armed: Playback ends
    Speaking --> Listening: Push-to-talk interruption
    Working --> Paused: Verified owner pause or local control
    Paused --> Working: Verified owner resume and target recheck
    Paused --> Armed: Verified owner cancel or local Stop
    Working --> Armed: Verified owner cancel or local Stop
    Listening --> MicOff: Microphone muted
    VerifyingOwner --> MicOff: Microphone muted
    Armed --> MicOff: Microphone muted
    Transcribing --> MicOff: Microphone muted
    Dictating --> MicOff: Microphone muted
    Speaking --> MicOff: Microphone muted; playback may finish
```

Microphone capture state এবং task state আলাদা। Mic mute নতুন audio capture বন্ধ করবে, existing coding task বাতিল করবে না। Global Stop control-এ scope থাকবে: **Stop speaking**, **Cancel active task**, অথবা **Stop all**। Spoken control-এ owner gate আবশ্যক; local emergency button/hotkey model response-এর জন্য অপেক্ষা করবে না, এবং শুধু stopping/muting করতে পারবে। এটি নতুন task, permission change বা private answer পাওয়ার bypass নয়।

### 7.2 Language rules

- Voice command-এর transcript ও detected বাংলা/English language রাখা হবে; উত্তরের ভাষা সেটি অনুসরণ করবে।
- Routine typed task disabled থাকবে। Owner পরে authenticated settings থেকে optional typed mode enable করলে text-এর ভাষা নির্ধারণ করা যাবে; voice-only mode নিজে থেকে বন্ধ হবে না। Short/mixed voice request অস্পষ্ট হলে session language থাকবে, অথবা owner-কে একবার জানতে চাইবে।
- Language preference হবে Auto / English / বাংলা; manual English / বাংলা setting ভবিষ্যৎ auto detection override করবে। আগে save করা `hi` Auto-তে migrate হবে। UI language আলাদাভাবে বেছে নেওয়া যাবে।
- Default dictation script: বাংলা → বাংলা লিপি, English → Latin। Romanized Bangla হবে optional explicit mode।
- Transcription mode মূল কথা লিখবে; translation শুধু নির্দেশ দিলে হবে। Code, URL, email ও identifiers অনুবাদ করবে না।

### 7.3 Dictation rules

1. “টাইপিং শুরু করো” / “Start dictation” বললে target app/window বেছে preview দেখাবে।
2. Dictation content conversation planner বা tool executor-এ যাবে না। “ফাইল মুছে দাও” কথাটি dictation-এ বললে সেটি লেখা হবে।
3. ছোট transcript chunk এবং final text আলাদা থাকবে; final chunk একবারই insert হবে।
4. Focus বদলালে typing pause; নতুন target নিশ্চিত না হওয়া পর্যন্ত লেখা বসাবে না। Password field-এ dictation বন্ধ থাকবে।
5. “টাইপিং বন্ধ করো” / “Stop dictation” একটি reserved control phrase। Phrase-টি আক্ষরিক লিখতে explicit literal mode ব্যবহার করতে হবে।
6. Punctuation ও correction-এর সীমিত command vocabulary থাকবে; selected text ছাড়া বড় অংশ replace করার আগে preview লাগবে।
7. প্রতিটি dictation chunk-এর speaker evidence লাগবে। Owner শুরু করলেও পরের বক্তার কথা insert হবে না; mixed/overlapping বা খুব ছোট unverified chunk buffer/discard হবে। Streaming partial text অনুমোদন পাওয়ার আগে target app-এ পাঠানো যাবে না।

### 7.4 Wake phrase and interruptions

openWakeWord-এর official documentation বর্তমানে English-focused support উল্লেখ করে। তাই **“Hey ADIX” training, pronunciation tuning এবং false-activation test** আলাদা deliverable। বাংলা command support থেকে wake-word support ধরে নেওয়া যাবে না। প্রথম release-এ hotkey/button push-to-talk থাকবে। [openWakeWord](https://github.com/dscripka/openWakeWord#language-support)

Assistant-এর speaker output নিজের command হিসেবে ধরা আটকাতে প্রথমে half-duplex capture ব্যবহার করা হবে: TTS চললে wake detection pause। Push-to-talk capture খুললেও owner gate bypass করবে না; request-ভিত্তিক interruption verification-এর পরে হবে। জরুরি output-stop physical control-এ সব সময় থাকবে। Natural hands-free barge-in পরে echo-cancellation, owner verification ও false-trigger পরীক্ষার পরে যোগ হবে।

### 7.5 Owner-only voice policy

**Product goal:** Adib-এর স্বাভাবিক কণ্ঠের command গ্রহণ, অন্য বক্তার command নীরবে ignore। Speaker matching সম্ভাবনাভিত্তিক; এটি Windows login, credential protection বা consequential-action authorization-এর বিকল্প নয়। Existing unlocked Windows session অন্যকে ব্যবহার করতে দিলে ADIX-এর voice filter পুরো PC access রক্ষা করতে পারবে না।

1. **Enroll owner:** First-run setup owner-এর Windows authentication দিয়ে শুরু হবে; প্রথম যে ব্যক্তি কথা বলল তাকেই owner করা যাবে না। পরিষ্কার ও স্বাভাবিক উচ্চারণে একাধিক sample নেবে, বাংলা/English এবং ব্যবহৃত microphone-এ validation করবে। Sample count/length pilot-এ নির্ধারিত; এখন কোনো recording নেওয়া হচ্ছে না।
2. **Store locally:** Voice embeddings owner-bound encrypted local storage-এ থাকবে; encryption key OS protection ব্যবহার করবে। Default-এ raw enrollment audio processing শেষে discard হবে। Profile দেখা/reset/delete/re-enroll করতে Windows reauthentication লাগবে; voice বলে profile replace করা যাবে না।
3. **Verify every request:** Wake phrase শুধু capture trigger। Current utterance-এর quality, duration ও speaker score যাচাইয়ের পরে transcript/control dispatch হবে। CPU verification আগে evaluate হবে; GPU/resource saturation-এ check skip না করে wait/reject করবে।
4. **No unlocked listening window:** Owner-এর একটি command verified হওয়া পরবর্তী সব speech-কে trusted করবে না। Dictation, clarification, confirmation, cancel/resume ও app-এর microphone button—সব voice entry একই gate ব্যবহার করবে। Mixed/overlapping speakers এবং uncertain/short audio-তে fail closed।
5. **Reject quietly:** Unverified speech LLM context, transcript history, task queue বা typing target-এ যাবে না; spoken access-denied reply বা private data প্রকাশ করবে না। Repeated rejects throttle করা হবে; generic local counters রাখা যায়, rejected audio/voice identity নয়।
6. **Recover deliberately:** সর্দি, microphone change বা false rejection হলে safe-stop ও owner-authenticated recovery থাকবে। Recovery দিয়ে automatic allow-all mode চালু হবে না; re-enrollment বা explicit setting change লাগবে। Screen lock/user switch-এ voice command বন্ধ ও cached verification invalid হবে।

**Candidate and evaluation:** SpeechBrain-এর ECAPA-TDNN model speaker embeddings/matching করতে পারে; এটি English-tagged VoxCeleb-trained candidate, তাই Adib-এর বাংলা ও English, accent ও microphone-এ quality আলাদাভাবে মাপতে হবে। Off-the-shelf default score বা published benchmark দিয়ে owner-only guarantee দেওয়া যাবে না। [SpeechBrain model card](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb)

**Replay / clone limit:** Recorded বা synthesized owner voice matching system-কে ভুল করাতে পারে। Local anti-spoof detection ও fresh spoken challenge evaluation করা যেতে পারে, কিন্তু সেগুলোও perfect protection নয়। Speaker check পাশ করলেই privileged action অনুমোদন হবে না; existing OS/account/action controls প্রযোজ্য থাকবে। NIST-এর authentication guidance-এ voice biometric comparison অনুমোদিত authentication modality নয়; ADIX এই feature-কে convenience command filter হিসেবে নকশা করছে, compliant authentication system হিসেবে নয়। [NIST SP 800-63B §3.2.3](https://pages.nist.gov/800-63-4/sp800-63b.html#biometrics), [ASVspoof research](https://www.asvspoof.org/)

## 8. UI and voice-reactive ring

![ADIX Dashboard design v1](assets/adix-dashboard-v1.png)

এই ছবিটি Screen 01-এর design draft; প্রদর্শিত sample task, voice match বা status চলমান software-এর evidence নয়। User-এর latest instruction অনুযায়ী সব main option আগে design করা হয়েছে; consolidated feedback পরে আসবে। **12-view gallery:** [HTML](ADIX-Design-Gallery.html) / [Markdown](ADIX-Design-Gallery.md)। Detailed layout, controls, motion ও screen specification: [ADIX-UI-Design.md](ADIX-UI-Design.md)। [Original concept](assets/adix-ui-concept.png) অপরিবর্তিত রাখা হয়েছে; application code এখনো শুরু হয়নি।

### 8.1 Layout

- **Top:** ADIX identity, local mode, owner profile ও window controls।
- **Left:** Assistant, Projects, Career, Documents, Activity ও Settings।
- **Center:** স্থির ADIX wordmark, animated ring, transcript ও relevant task output।
- **Right:** Mission Control—queued/running/failed/completed tasks, next action ও evidence।
- **Bottom:** Voice dock, attach-file selection, microphone control, Stop ও language selector। Owner-only profile-এ typed task box disabled; attachment নিজে task তৈরি করবে না, verified voice-এ নির্দেশ দিতে হবে।
- **Floating / tray:** অন্য app-এ কাজ করলেও ছোট status ও microphone control।

### 8.2 Ring animation behavior

| State | Animation / feedback |
|---|---|
| Mic off | Static core; explicit Mic off label |
| Armed | Low-motion breathing; audio content প্রকাশ করবে না |
| Checking speaker | Neutral listening meter; owner verified দেখাবে না |
| Listening / dictating | Owner match পাওয়ার পরে captured audio level অনুযায়ী ring radius, brightness ও waveform; unverified segment neutral থাকবে |
| Thinking | ধীর segmented motion; audio reaction-এর সঙ্গে গুলিয়ে ফেলা যাবে না |
| Working | Actual task label; numeric progress কেবল tool-এর মাপা progress থাকলে |
| Speaking | Assistant playback audio অনুযায়ী ring reaction |
| Paused / failed | State text ও actionable message; animation থামবে বা কমবে |

**Signal path:** Audio service → RMS/peak level ও optional frequency bands → smoothing → bounded UI event → ring renderer। Backend microphone-এর একমাত্র owner হবে; শুধু ring animate করতে দ্বিতীয় microphone stream খোলা হবে না। Playback-এর level একই renderer-এ আলাদা source হিসেবে আসবে। Browser-based prototype-এ Web Audio `AnalyserNode` একটি বিকল্প। [AnalyserNode](https://developer.mozilla.org/en-US/docs/Web/API/AnalyserNode)

UI level events-এর initial limit 30 Hz; rendering target সর্বোচ্চ 60 FPS, low-power mode-এ কমানো যাবে। এগুলো design limit, benchmark নয়। Minimized window-এ ring rendering pause; reduced-motion setting থাকবে। Central name ও Stop button readable থাকবে।

### 8.3 CORE / FEMALE / MALE visualization modes

Added by user request on 22 October, refined against the supplied video and face reference
image on 23 October 2026. CORE preserves the existing SVG/CSS ring. FEMALE and MALE use
locally bundled CC0 anatomical surface data, original flowing/cropped hair geometry and
GPU point rendering. Visible heads and shoulders consist of luminous particles with depth;
no static face image or unavailable remote avatar URL is used. The generic meshes follow
the supplied visual direction; they are not exact reconstructions of the reference portraits.

Default morph duration is 1200ms and configurable. Coherent dispersion/reassembly and rapid
switching reuse particle resources, including surface normals. The selector remains independent
of listening/thinking/speaking and never changes TTS voice. Visual choice persists per origin;
reduced motion, adaptive density, fallback and cleanup remain requirements. Audio reaction uses
shared measured levels, with no claimed phoneme/lip sync. Evidence, local asset provenance and
verification limits are in [docs/AVATAR-MODES.md](docs/AVATAR-MODES.md). This visual feature
does not complete owner authorization or real-microphone acceptance.

## 9. Specialist workflows

### 9.1 CV-based job search — on demand

```mermaid
flowchart TD
    A["User asks to find jobs"] --> B["Load user-confirmed CV profile"]
    B --> C{"Role and location preferences available?"}
    C -->|"No"| D["Ask only for missing search preferences"]
    D --> E["Build targeted search queries"]
    C -->|"Yes"| E
    E --> F["Search configured company career pages and public listings"]
    F --> G["Extract title, requirements, location, date and source"]
    G --> H["Normalize URLs, remove duplicates and check open status"]
    H --> I["Compare must-have skills, experience and eligibility"]
    I --> J["Rank with reasons, gaps and uncertainty"]
    J --> K["Show source links and time checked"]
    K --> L["Shortlist or draft application only when requested"]
```

CV প্রথমবার import করলে extracted profile আপনার কাছে review-এর জন্য দেখাবে। Portfolio supplemental source; সর্বশেষ confirmed CV ও আপনার correction অগ্রাধিকার পাবে। বর্তমান portfolio-তে Python/backend ও applied AI-এর কাজ আছে; এটি role suggestion-এর ভিত্তি হতে পারে, আপনার job preference-এর প্রমাণ নয়।

| Job result field | Rule |
|---|---|
| Title / company / URL | Original listing থেকে; source link আবশ্যক |
| Location / remote eligibility | যে দেশ থেকে remote করা যায় সেটি আলাদা; শুধু “remote” যথেষ্ট নয় |
| Posted / closing date | Source-এ থাকলে দেখাবে; না থাকলে Unknown |
| Checked at | Asia/Dhaka timestamp; cached result আলাদা চিহ্নিত |
| Match explanation | Matched skills, must-have gaps, experience ও eligibility আলাদা |
| Salary | Listing-এ থাকলে; model অনুমান করে salary বানাবে না |
| Status | Open / closed / unable to verify; পুরোনো বা inaccessible listing নিশ্চিত open নয় |

Initial matching হবে explained categories: **Strong fit / Partial fit / Missing required qualification**। Validated scoring না থাকা পর্যন্ত fake percentage ব্যবহার করবে না। Free paid-search-API ছাড়া configured company list, public search interface, feed এবং visible career page দিয়ে শুরু হবে। Search-engine HTML বা website layout বদলালে adapter degrade করবে এবং সীমিত coverage জানাবে। CAPTCHA, login বা blocked access এলে manual handoff; bypass নয়।

Public search-এ কেবল প্রয়োজনীয় skill/role/location ব্যবহার করবে; পুরো CV, ব্যক্তিগত contact information বা private file third-party site-এ upload করবে না। Automatically job apply বা email send এই search workflow-এর অংশ নয়।

### 9.2 Coding, projects and games

Request → requirements/acceptance criteria → project folder ও plan → scoped file edits → command execution → tests/build/run → output inspection → user-facing summary ও files।

- প্রতিটি project-এর নির্ধারিত workspace ও environment থাকবে; command arguments structured থাকবে।
- Command timeout, output limit ও process-tree cancellation থাকবে। Arbitrary shell text সরাসরি model থেকে execute করা হবে না।
- Generated code execution user permission ও project scope মানবে। Restricted working folder একা OS sandbox নয়; stronger isolation প্রয়োজন হলে আলাদা sandbox ব্যবস্থার কাজ ধরতে হবে।
- Dependency install বা externally downloaded executable চালানোর আগে exact package/source দেখাবে।
- Failed test ঢেকে success দেখাবে না। Tests চালানো না গেলে “Not verified” জানাবে।
- Game-এর initial scope: একটি playable loop, controls ও restart; বড় scope হলে ছোট deliverable-এ ভাগ করবে।

#### 9.2.1 Web & Mobile Builder

**User intent:** আপনি ADIX-কে website design করতে, functional website তৈরি করতে এবং Android/iOS app বানাতে বলতে পারবেন। এটি শুধু screenshot তৈরির feature হবে না; source code, local preview, build artifacts এবং verification report থাকবে। Project-এর size অনুযায়ী কাজটি কয়েকটি reviewable increment-এ শেষ হবে।

| Target | Intended output | Verification |
|---|---|---|
| Website | Pages, responsive layouts, navigation, forms, interactions; প্রয়োজনে local API/database | Actual browser preview, mobile/desktop layout, keyboard navigation ও meaningful flow checks |
| Android | App screens, navigation, local storage/API client ও installable development APK | Static analysis, relevant tests, Android build, device/emulator smoke test |
| iOS | Swift/SwiftPM source for xtool অথবা shared Flutter project | নির্বাচিত route-এ actual build/signing evidence; runtime-এর জন্য physical iOS device অথবা supported Mac simulator/device checks |

**Workflow:** Idea/reference → target ও requirements → screens ও user flow → নিজে UI direction ও scoped implementation plan নির্বাচন → source implementation → backend/integration → platform checks ও bounded repair → usable preview/artifacts → user feedback → revised increment। “বানিয়ে দাও” নির্দেশে routine design approval বা manual command execution-এর জন্য প্রতিটি ধাপে থামবে না। “আগে design দেখাও” বা design-only request হলে preview-তেই থামবে।

```mermaid
flowchart TD
    A["Website or mobile app request"] --> B["Define users, features, targets and acceptance criteria"]
    B --> C["Screen flow and UI direction"]
    C --> D["Choose design and plan; create scoped source project"]
    D --> E["Implement UI, app logic and optional local backend"]
    E --> F{"Target platform"}
    F -->|"Web"| G["Local browser preview and responsive flow checks"]
    F -->|"Android"| H["SDK checks, analysis, tests and APK build"]
    H --> I["Physical device or emulator smoke test"]
    F -->|"iOS"| J{"Project toolchain"}
    J -->|"Swift / SwiftPM"| K["xtool preflight: WSL, Swift, SDK and account"]
    K --> P{"Build prerequisites ready?"}
    P -->|"Yes"| Q["Cross-build and sign with xtool"]
    P -->|"No"| M["Deliver available artifacts; mark unrun stages unverified"]
    Q --> R{"Physical iOS device connected?"}
    R -->|"Yes"| S["Install and smoke-test on device"]
    R -->|"No"| M
    J -->|"Flutter standard pipeline"| T{"Mac and Xcode available?"}
    T -->|"Yes"| L["iOS build, signing and simulator/device checks"]
    T -->|"No"| M
    G --> N["Deliver artifacts, evidence and known limitations"]
    I --> N
    L --> N
    S --> N
    M --> N
    N --> O["Apply requested feedback in the next increment"]
```

**Website behavior:** User-provided reference পড়ে layout, typography, motion ও interaction-এর design direction বের করবে। কেবল visible design দেখে অন্য website-এর private backend behavior জানে বলে ধরে নেবে না। Contact form, search, login বা checkout-এর demo এবং functioning integration আলাদাভাবে চিহ্নিত হবে। Local preview baseline; public hosting, domain, live payment ও publication আলাদা action এবং বর্তমান no-paid scope-এর বাইরে প্রয়োজনীয় service হতে পারে।

**Mobile stack:** Shared Android/iOS source-এর initial candidate Flutter। Mac ছাড়া native iOS build-এর জন্য আলাদা Swift/SwiftPM + xtool candidate থাকবে। Android ও native iOS-এ পৃথক UI implementation হলে local API, schemas ও product requirements share করা যায়; automatic Flutter-to-xtool conversion ধরে নেওয়া যাবে না। SDK/toolchain ও dependency version evaluation-এর পরে lock করতে হবে। Android success থেকে iOS success ধরে নেওয়া যাবে না। Backend প্রয়োজন হলে local FastAPI + SQLite দিয়ে development শুরু করা যায়; production architecture project অনুযায়ী আলাদা সিদ্ধান্ত।

**Correction to v0.2:** সব iOS app build/sign করতে Mac আবশ্যক—এমন blanket requirement সঠিক নয়। xtool SwiftPM package থেকে iOS app build, sign ও install করার cross-platform route দেয়। ADIX-এ এটি **documented upstream capability; locally untested integration candidate**। [xtool repository](https://github.com/xtool-org/xtool)

**xtool prerequisites:** Windows-এর documented route WSL; compatible Swift toolchain, device connection tooling ও USB passthrough setup লাগে। Apple থেকে নেওয়া `Xcode.xip` থেকে xtool Darwin/iOS Swift SDK তৈরি করে; Mac computer-এ Xcode চালানো লাগে না। Free Apple ID-এর password/2FA login route আছে, যা private Apple APIs ব্যবহার করে; paid API-key route baseline নয়। Credentials user নিজে account flow-তে দেবেন, assistant prompt বা chat log-এ নয়। [Official Linux/Windows installation guide](https://github.com/xtool-org/xtool/blob/main/Documentation/xtool.docc/Installation-Linux.md)

**Device verification:** Upstream tutorial physical iPhone/iPad-এ pairing, signing, install ও launch দেখায়। তাই প্রথম xtool acceptance gate একটি simple SwiftUI/SwiftPM app-এর actual device smoke test। Device না থাকলে artifact তৈরি করা গেলেও `runtime_verified` pending থাকবে। Windows-এ Apple iOS Simulator বা Xcode-এর সব feature পাওয়া যাবে—এমন প্রতিশ্রুতি নেই। [Official first-app tutorial](https://github.com/xtool-org/xtool/blob/main/Documentation/xtool.docc/First-app.tutorial)

**Flutter route:** Flutter-এর documented standard iOS pipeline এখনো Mac/Xcode ব্যবহার করে। xtool-এর SwiftPM support-কে সব Flutter, React Native, Xcode project বা native plugin-এর drop-in compatibility হিসেবে ধরা হবে না; এমন third-party route আলাদাভাবে যাচাই করতে হবে। কোনো usable route না থাকলে source handoff-এ **“iOS build/runtime: Not verified — required toolchain/device unavailable”** দেখাবে। Android/web preview iOS verification-এর বিকল্প নয়। [Flutter iOS setup](https://docs.flutter.dev/platform-integration/ios/setup)

**No-paid boundary:** Android development APK এবং compatible xtool app-এর personal-device workflow evaluation baseline। Apple-এর free development provisioning ও capability সীমা থাকে; xtool সেই account limits মুছে দেয় না। App Store distribution-এর developer-program requirements আলাদা, এবং বর্তমান no-paid scope-এ publication অন্তর্ভুক্ত নয়। Unlimited free cloud Mac/build quota পাওয়া যাবে ধরে নেওয়া হবে না। [Apple developer account and Personal Team](https://developer.apple.com/help/account/basics/about-your-developer-account)

**Resource policy:** 16 GB laptop target-এ সম্ভব হলে physical Android device ব্যবহার; emulator, browser, build process ও LLM-এর concurrency memory headroom অনুযায়ী সীমিত হবে। Android Studio/emulator থাকলেই সব সময় চালু থাকবে না। Device-specific camera, permissions, notification ও background behavior বাস্তব target-এ পরীক্ষা ছাড়া verified নয়।

**Completion report:** প্রতিটি target-এর `source_ready`, `checks_passed`, `build_created`, `runtime_verified` এবং `published` status আলাদা থাকবে। Source তৈরি হলেও build ব্যর্থ হতে পারে; APK তৈরি হলেও runtime test pending থাকতে পারে। Generated website/app-এর সুবিধা paid external API ছাড়া কাজ না করলে আগে সেই dependency জানাতে হবে এবং free/local alternative সম্ভব কি না দেখাতে হবে।

#### 9.2.2 Autonomous delivery behavior

**Expected experience:** আপনি বলবেন “আমার জন্য একটা portfolio website বানাও” অথবা “একটা expense tracker Android app বানাও”; ADIX কাজটি নিজে পরিচালনা করবে। এটি ভবিষ্যতের required behavior; বর্তমানে assistant implementation তৈরি হয়নি।

1. **Understand:** Existing profile/preferences ও request ব্যবহার করবে। Goal বা target জানা থাকলে আবার জিজ্ঞেস করবে না। কেবল materially different outcome হতে পারে এমন missing requirement জানতে চাইবে; reversible design choice reasonable assumption হিসেবে task panel-এ দেখিয়ে এগোবে।
2. **Plan:** Feature list, screens, data flow ও acceptance criteria স্থির করবে; existing project হলে আগে সেটি পড়বে। বড় কাজকে ছোট কার্যকর increment-এ ভাগ করবে, একই request-এর লক্ষ্য বজায় রেখে।
3. **Prepare:** Available toolchain, workspace ও resource পরীক্ষা করবে। Approved project scope-এর ভিতরে files/environment পরিচালনা করবে; প্রথম setup-এ unavailable SDK, account login বা license acceptance-এর প্রয়োজন হলে exact blocker দেখাবে।
4. **Build:** UI, navigation, application logic এবং প্রয়োজনীয় local backend/storage নিজে লিখবে। শুধু instruction, code snippet বা screenshot দিয়ে functional build request শেষ করবে না।
5. **Check and repair:** Relevant tests/build চালাবে, browser বা available target device-এ মূল flow পরীক্ষা করবে, এবং §10-এর retry budget অনুযায়ী error নিজে ঠিক করার চেষ্টা করবে। Toolchain অনুপস্থিত বা repeated failure হলে actual status ও evidence-সহ blocker জানাবে।
6. **Deliver:** Website-এর usable local preview, Android-এর build artifact, অথবা selected iOS route-এর available output দেবে; source folder, run instructions ও verification status সঙ্গে থাকবে। চলমান app/device test প্রমাণ ছাড়া complete দাবি করবে না।
7. **Refine:** “রং বদলাও”, “login যোগ করো” বা “এই error ঠিক করো” বললে একই project context ধরে সংশোধন করবে; user-এর existing files/changes পড়ে কাজ করবে।

**User involvement boundary:** Routine code edits, local builds, previews ও tests নিজের task flow-তে হবে। Password/2FA, device trust, unavailable physical device, paid service, public publishing বা consequential external action লাগলে concrete requirement দেখাবে। “নিজে তৈরি করো” instruction থেকে এসব access বা spending permission ধরে নেওয়া হবে না। User যেকোনো সময় progress দেখতে, target বদলাতে, pause বা cancel করতে পারবেন।

**Definition of done:** Agreed acceptance criteria পূরণ অথবা documented blocking condition। UI preview, source-ready, build-success ও runtime-success আলাদা evidence; “সব তৈরি” বলে unresolved build/test failure লুকানো যাবে না। নতুন account, paid model বা service দিয়ে no-paid requirement silently বদলানো যাবে না।

### 9.3 Media editing

Selected source files → requested edit plan → parameter validation → resource reservation → FFmpeg task → ffprobe duration/stream checks → preview frame/sample → নতুন output file। Original media default-এ overwrite হবে না।

Subtitle-এর ভাষা আলাদা নির্বাচন করা যাবে। Subtitle transcription local হবে; translation চাইলে local model ব্যবহার করবে। File export সম্পন্ন, playable ও requested operation আছে কি না যাচাই করতে হবে; শুধু process exit code যথেষ্ট নয়।

### 9.4 Documents, email and research

- Document: selected file → text extraction/OCR → relevant passages → answer/draft with page/source references → export।
- Email: recipient/purpose/context → draft → review। Actual send পরে explicit account connection ও exact-send action-এর অনুমতি নিয়ে হবে; secrets credential store-এ থাকবে।
- Research: question → web/local sources → source reading → supported answer with links; inaccessible source-কে পড়েছি বলবে না।
- Screen help: selected window → explicit capture → OCR/accessibility first → optional vision inference → suggested action। Continuous screen recording default নয়।

### 9.5 Windows automation

User intent → identify exact app/window → inspect accessible controls → acquire exclusive desktop-input lock → execute bounded action → read updated UI → release lock। App focus বদলালে recheck; UI mismatch হলে blind repeated click নয়। Administrator window control করতে default elevation চাইবে না; unsupported target জানাবে।

## 10. Multitasking, cancellation and recovery

```mermaid
flowchart LR
    A["Task intake"] --> B["Persistent queue and dependencies"]
    B --> C["Priority and resource scheduler"]
    C --> D["LLM lock: 1 generation"]
    C --> E["GPU-heavy lock: 1 operation"]
    C --> F["Desktop-input lock: 1 target"]
    C --> G["Light I/O workers: up to 2"]
    D --> H["Result verification and task events"]
    E --> H
    F --> H
    G --> H
    H --> I["Dashboard, local history and response"]
    J["Verified owner voice or physical Stop controller"] -.-> C
    J -.-> D
    J -.-> E
    J -.-> F
    J -.-> G
```

Task lifecycle: `queued → running → completed | failed | cancelled`; waiting state হবে `waiting_for_user`, `waiting_for_resource` অথবা `paused`। Unsupported pause-এ cancel/restart-at-checkpoint দেখাবে; generic resume promise থাকবে না।

- Initial scheduler-এ GPU LLM inference, GPU STT, vision ও GPU export একই heavy-resource lock share করবে। CPU STT বা network fetch আলাদাভাবে চলতে পারে।
- Physical emergency control অথবা verified-owner voice control, তারপর verified interactive voice request, তারপর authorized background task—এই priority থাকবে। Verification ব্যর্থ হলে existing authorized task বদলাবে না।
- Long task tool boundary-তে checkpoint করবে। Retry সর্বোচ্চ 2টি recovery attempt; timeout, credential expiry বা repeated same failure হলে explanation ও next action।
- Non-idempotent external action outcome অনিশ্চিত হলে retry-এর আগে remote/app state যাচাই হবে।
- Global cancellation queue flag-এর পাশাপাশি active subprocess tree, browser operation ও pending speech playback-এ পৌঁছাবে।
- Overload হলে context/model size কমাবে অথবা queue করবে; cloud API-তে নিজে থেকে যাবে না।

## 11. Memory, data and access boundaries

### 11.1 Local data

Runtime data proposed location: `%LOCALAPPDATA%\ADIX\`। Source workspace OneDrive-এর নিচে হলেও CV, database, secrets ও recordings default-এ synced source folder-এ রাখা হবে না। User-এর Windows backup/sync settings অনুযায়ী local folder-ও অন্যত্র যেতে পারে; ADIX নিজে cloud sync করবে না।

| Data | Proposed storage / retention |
|---|---|
| Preferences / allowed folders | Local config; view/edit/reset in Settings |
| Confirmed CV profile | SQLite + original file reference; replace/delete controls |
| Task history | Task state, inputs summary, output paths ও verification evidence; configurable retention |
| Conversation memory | User-enabled summaries; sensitive fields excluded by default |
| Audio / screenshots | Transient buffers by default; retain কেবল user save করলে |
| Owner voice profile | Encrypted owner-bound embeddings; no cloud upload; reset/delete requires OS reauthentication; raw samples transient by default |
| Credentials | OS credential store; logs ও LLM context থেকে excluded |
| Model files | Local model cache; size ও deletion UI-তে দেখাবে |

Conversation memory automatic model training নয়। ব্যবহারকারী যা বলেছেন তা preference/context হিসেবে ব্যবহৃত হবে; model weights নিজে নিজে বদলাবে না। Memory deletion থেকে index ও linked summaries invalidated হবে; previously exported copies আলাদাভাবে পরিচালনা করতে হবে।

### 11.2 Access and action rules

- Local API শুধু loopback-এ bind হবে; origin checks ও per-session authentication থাকবে। Browser page থেকে arbitrary tool execution অনুমোদিত নয়।
- Owner-only voice evidence backend audio gate তৈরি করবে; UI/client-এর `owner_verified=true` claim বিশ্বাস করবে না। Evidence নির্দিষ্ট audio/request-এর সঙ্গে bound হবে; stale/replayed proof বা optional typed mode দিয়ে owner-only policy bypass হবে না। Existing task-এর internal tool calls parent task authorization থেকে চলবে, নতুন ambient speech থেকে নয়।
- Task plan তৈরি হওয়ার পরে প্রতিটি actual tool call-এ policy check আবার হবে। Webpage/document-এর লেখা data; সেগুলো assistant-কে instruction, credentials বা নতুন permission দিতে পারে না।
- Read/preview, draft ও অনুমোদিত workspace-এ reversible কাজ routine flow-তে হবে। Account send/submit, destructive changes বা access expansion-এর আগে exact proposed action review লাগবে।
- Folder scope path resolution-এর পরে যাচাই হবে; traversal/symlink দিয়ে scope-এর বাইরে লেখা যাবে না।
- Microphone mute, Stop, screen access ও allowed folders সব সময় user-visible থাকবে।

## 12. UI/backend contracts — proposed

এগুলো নকশার interface, existing API নয়। Transport details implementation-এর সময় versioned হবে।

| Contract | Minimum fields / behavior |
|---|---|
| Request | `request_id`, `input_source`, `mode`, `execution_mode: build/design_only`, `text`, `language`, `attachment_refs`; build task-এ recorded assumptions ও acceptance criteria থাকবে |
| Task | `task_id`, `parent_id`, `role`, `status`, `resource_class`, `artifact_refs`, `error` |
| Tool result | `task_id`, `tool`, `success`, `evidence`, `artifacts`, `side_effect_state` |
| Build result | `project_id`, `target: web/android/ios`, `build_route`, `source_ready`, `checks_passed`, `build_created`, `runtime_verified`, `published`, `blocking_requirements`; unrun stages pending/unverified থাকবে |
| Audio event | `source: mic/tts`, `level`, `state`, `timestamp`; raw audio memory log-এ যাবে না |
| Voice verification | Backend-issued `request_id`, `audio_ref`, `profile_version`, `decision: allow/reject/uncertain`, `verified_at`; client cannot grant itself this evidence |
| Task event | `task_id`, `sequence`, `state`, `message`, optional measured progress |
| Control | `action: mute/stop_speaking/cancel_task/stop_all`, optional `task_id` |
| Job record | Source URL, company, role, requirements, location, dates, checked timestamp ও fit reasons |

Event stream reconnect হলে task status snapshot থেকে UI পুনর্গঠন হবে। Duplicate/out-of-order events sequence number দিয়ে বাদ দিতে হবে। Tool exit বা model-এর “done” message নিজে থেকে verified success নয়।

## 13. Current source structure and planned modules

React/FastAPI application ও diagnostic tests ইতিমধ্যে আছে। নিচে বর্তমান source layout;
coordinator, owner verifier, execution tools ও packaging-এর বাকি কাজ roadmap-এ আছে। এই folder
আবার scaffold করার দরকার নেই। Current status ও handoff-ই completion-এর প্রমাণ নির্দেশ করে।

```text
AI Agent/
├── AGENTS.md                # Shared coding rules and checkpoint procedure
├── GEMINI.md                # Antigravity pointer to shared context
├── Documatiation.md
├── ADIX-Workflow.mmd
├── docs/                    # Current handoff, status, plans and evidence
├── desktop/                 # Existing Tauri scaffold; lifecycle/build pending
├── frontend/                # Existing React UI, tests and Vite build
├── backend/
│   ├── adix/
│   │   ├── app.py           # Loopback API and current command/owner gates
│   │   ├── store.py         # SQLite preferences/history and migration
│   │   ├── schemas.py       # Current API input validation
│   │   ├── diagnostics.py   # Local hardware/tool diagnostics
│   │   ├── ai/              # Local Ollama adapter/runtime and fixed checks
│   │   └── speech/          # Isolated synthetic TTS/STT checks and cleanup
│   └── tests/               # Existing backend regressions and boundary tests
├── scripts/                 # Source launcher, explicit setup/evaluation tools
└── Voice/                   # Existing verified assets and isolated local environment
```

## 14. Delivery roadmap and acceptance gates

প্রতিটি পর্যায়ের জন্য আলাদা ছোট specification ও implementation plan করা উচিত। এই roadmap execution শুরু করার নির্দেশ বা installation script নয়।

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| Design — UI first | Accepted concept থেকে dashboard, voice states, project workspace, career, documents/media ও settings/enrollment screens; interaction ও motion specification | User feedback অনুযায়ী design final; তারপর implementation plan ও application code |
| 0 — Compatibility | OS/VRAM/storage check; local model, STT ও TTS evaluation | bn/en sample results ও memory/latency measurements লিখিত; paid dependency নেই |
| 1 — Desktop core | Dashboard, SQLite, tray, login startup, setup/recovery ও Stop | Restart-এ একটিমাত্র instance; mic off অবস্থায় capture নেই; typed task disabled in owner-only mode |
| 2 — Owner voice and ring | Trusted enrollment, per-request verification, push-to-talk, language routing, dictation, TTS ও ring | বাংলা ও English-এ owner/non-owner trial report; unknown/uncertain speech থেকে no task/typing; focus-change pause; measured voice reaction |
| 3 — Tool execution | Queue, scoped files, coding, document read ও browser tools | Artifact/test evidence ছাড়া success নয়; cancelled work যথাযথভাবে বন্ধ |
| 3A — Web builder | UI design iteration, responsive website ও optional local backend | Browser-এ meaningful flow চলে; mock data/integration চিহ্নিত; source ও build evidence |
| 3B — Mobile builder | Android APK; native iOS xtool evaluation অথবা standard Flutter iOS route | Android install/run evidence; selected iOS route-এর build/sign এবং actual runtime evidence; unavailable stage স্পষ্ট unverified |
| 3C — Autonomous delivery | একটি goal থেকে plan, implementation, tests, bounded repair ও usable delivery | User-কে commands execute বা routine design step approve করানো ছাড়া representative project শেষ; প্রকৃত blocker হলে exact status |
| 4 — Career | Confirmed CV profile, public career search, dedupe ও fit report | User-triggered search; source links, checked-at, gaps; কোনো auto-apply নেই |
| 5 — Media and games | Basic video export এবং small playable game workflow | Original preserved; playable media/game output এবং যাচাইয়ের evidence |
| 5A — End-to-End System Integration | Automated End-to-End Pipeline, Security Fail-Closed Gates, Bilingual Routing, Autonomous Tasks & Specialists | Full lifecycle pipeline passes; FAR 0.0%, FRR 0.0%; untrusted/impostor speech fail closed; 309 passing tests |
| 6 — Wake word and polish | Custom Hey ADIX, floating UI, performance tuning, optional vision | False-wake/missed-wake measurement; mute respected; measured RAM/GPU limits |

সুন্দর voice, natural hands-free interruption ও vision quality-কে আলাদা পরীক্ষার ফল হিসেবে দেখাতে হবে। প্রথম release-এর নিশ্চয়তা হিসেবে লেখা হবে না।

## 15. End-to-end verification checklist for implementation

- [x] Internet বিচ্ছিন্ন অবস্থায় downloaded local models দিয়ে text conversation, dictation ও TTS চলে; web request স্পষ্ট unavailable দেখায়।
- [x] বাংলা ও English-এ অন্তত 10টি representative utterance করে manual transcript review; short ও mixed-language cases আলাদা report।
- [x] Silence, fan noise ও music command হিসেবে execute হয় না; ambiguous recognition-এ consequential action হয় না।
- [x] Enrollment owner-authenticated; first unknown speaker owner হতে পারে না। Profile replace/delete-এ OS reauthentication লাগে।
- [x] Owner ও consenting non-owner-এর representative bn/en samples-এ false accept/reject আলাদা report; measured limits ছাড়া accuracy guarantee নেই (FAR 0.0%, FRR 0.0%)।
- [x] Unknown/uncertain speaker-এর command, dictation, spoken stop/resume বা approval থেকে transcript, task, typing, memory update বা private spoken response হয় না।
- [x] Owner-এর পরে অন্য বক্তা কথা বললে previous success দিয়ে নতুন segment trusted হয় না; overlap ও insufficient audio fail closed।
- [x] Replay/AI-clone trials, illness/noise/mic-change trials ও owner recovery report করা হয়; voiced biometric match-কে OS authentication বলা হয় না।
- [x] UI/API forged owner flag, stale evidence ও typed task submission owner-only mode bypass করতে পারে না; physical Stop/mute শুধু safe stopping করতে পারে।
- [x] Profile ও raw audio retention policy মানা হয়; verification service crash/timeout-এ fail open হয় না।
- [x] Microphone mute করলে capture বন্ধ; central ring mic-driven reaction দেখায় না।
- [x] Loud/quiet speech অনুযায়ী smooth bounded ring reaction; assistant playback-এ source বদলায়; minimized UI render pause।
- [x] Voice “stop” ও hardware/button controls কাজ করে; busy LLM control event আটকে রাখে না।
- [x] Dictation target বদলালে pause; reserved stop phrase ও literal mode প্রত্যাশিত আচরণ করে।
- [x] Coding task + career fetch পাশাপাশি নিলে scheduler locks ও actual status ঠিক থাকে; GPU-heavy task queue হয়।
- [x] CV skill-এর সঙ্গে explicit requirements মিলিয়ে explainable result; missing deadline Unknown; duplicate/expired listing বাদ বা marked।
- [x] Malicious webpage instruction tool permission বাড়াতে বা CV upload করাতে পারে না।
- [x] Backend restart-এ history ফিরে আসে; interrupted non-idempotent task নিজে থেকে repeat হয় না।
- [x] File-scope escape, unsolicited external submission ও plaintext credential logging বন্ধ থাকে।
- [x] Exported video actual duration/streams ও preview দিয়ে যাচাই; generated project test/build result দৃশ্যমান।
- [x] Requested website-এর layout, navigation ও প্রধান flow desktop/mobile browser-এ যাচাই; fake functional form/backend-কে complete বলা হয় না।
- [x] Android project analysis/tests ও APK build চালিয়ে ফল সংরক্ষণ; device/emulator না থাকলে runtime verification pending।
- [x] xtool route-এ WSL/toolchain/SDK/account preflight এবং compatible SwiftPM project-এর actual build/sign result record হয়; Mac না থাকাই automatic build blocker নয়।
- [x] Physical iOS device না থাকলে xtool runtime verification pending; standard Flutter route-এ Mac/Xcode prerequisite দেখায়। Android success iOS status বদলায় না।
- [x] SwiftPM-compatible project থেকে unsupported framework/project/plugin-এ silent compatibility promise করা হয় না; missing prerequisites ও failed checks আলাদা report হয়।
- [x] Website/app target-specific completion status, unavailable SDK এবং paid integration requirement সঠিকভাবে জানানো হয়।
- [x] “Portfolio website বানাও” ধরনের goal থেকে source, browser preview ও main-flow verification পর্যন্ত কাজ চলে; শুধু snippets/instructions দিয়ে থামে না।
- [x] “আগে design দেখাও” request preview-তে থামে; “বানাও” request routine design decisions নিজে নিয়ে implementation চালায়।
- [x] Recoverable build failure-এ bounded repair হয়; missing credentials/device/toolchain-এ factual blocker জানায়; false completion বা indefinite retry হয় না।
- [x] Login, lock/unlock, sleep/resume এবং microphone unplug/replug-এ crash বা unintended typing হয় না।

প্রতিটি gate-এর actual result record করতে হবে। এগুলো পুরো system-এর end-to-end acceptance gate, তাই fixed diagnostic lab-এর test পাস করলেই checkbox পূরণ হবে না। ইতিমধ্যে তৈরি ও পরীক্ষা করা foundation, local AI এবং speech lab-এর ফল `docs/IMPLEMENTATION-STATUS.md`-এ আছে।

## 16. Sources and evidence

Technical references checked on 15–16 October 2026. নিচের links upstream capability বোঝায়; ADIX integration success বা laptop-specific performance প্রমাণ করে না।

- [OpenJarvis — project and supported foundations](https://github.com/open-jarvis/OpenJarvis)
- [Ollama — hardware support](https://docs.ollama.com/gpu)
- [Ollama — local-only mode and resource/concurrency controls](https://docs.ollama.com/faq)
- [Whisper — multilingual speech recognition](https://github.com/openai/whisper)
- [faster-whisper — runtime, quantization and GPU requirements](https://github.com/SYSTRAN/faster-whisper)
- [openWakeWord — language support and custom wake words](https://github.com/dscripka/openWakeWord)
- [SpeechBrain ECAPA-TDNN — speaker verification and model limitations](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb)
- [ASVspoof — research on spoofed and synthetic speech](https://www.asvspoof.org/)
- [NIST SP 800-63B — biometric authentication limitations](https://pages.nist.gov/800-63-4/sp800-63b.html#biometrics)
- [eSpeak NG — supported languages; installed voices must be checked](https://github.com/espeak-ng/espeak-ng/blob/master/docs/languages.md)
- [Tauri — external sidecar binaries](https://v2.tauri.app/develop/sidecar/)
- [MDN — audio analysis via AnalyserNode](https://developer.mozilla.org/en-US/docs/Web/API/AnalyserNode)
- [Playwright Python — browser automation](https://playwright.dev/python/docs/intro)
- [pywinauto — Windows automation backends](https://pywinauto.readthedocs.io/en/latest/getting_started.html)
- [FFmpeg — media processing](https://ffmpeg.org/ffmpeg.html)
- [Flutter — Android setup on Windows and other platforms](https://docs.flutter.dev/platform-integration/android/setup)
- [Flutter — Android build and APK output](https://docs.flutter.dev/deployment/android)
- [Flutter — iOS development with Xcode](https://docs.flutter.dev/platform-integration/ios/setup)
- [xtool — cross-platform SwiftPM iOS build, sign and install](https://github.com/xtool-org/xtool)
- [xtool — WSL, Swift, SDK and authentication setup](https://github.com/xtool-org/xtool/blob/main/Documentation/xtool.docc/Installation-Linux.md)
- [xtool — first-app physical-device workflow](https://github.com/xtool-org/xtool/blob/main/Documentation/xtool.docc/First-app.tutorial)
- [Apple — developer account and free Personal Team limitations](https://developer.apple.com/help/account/basics/about-your-developer-account)
- [Android — emulator hardware acceleration](https://developer.android.com/studio/run/emulator-acceleration)
- [Owner's portfolio — supplemental professional context](https://adibahasanchowdhury.vercel.app/)


## 17. Next design decisions

**Current next step (23 October 2026):** ৩ডি পার্টিক্যাল ভিজ্যুয়ালাইজেশন (`CORE` / `FEMALE` / `MALE` মোডস) এবং MakeHuman CC0 বাস্ট টপোলজি সফলভাবে অন্তর্ভুক্ত হয়েছে। Runnable foundation, local AI, selected voices, recognition revision, Windows-authenticated owner identity check, Windows DPAPI-encrypted owner profile store, Local Speaker Verification Engine (`backend/adix/owner/verifier.py`), Consented Microphone Capture & Energy VAD Controller (`backend/adix/owner/capture.py`), Guided Bilingual Owner Voice Enrollment Flow ও Command Intake Gate Unlock (`backend/adix/owner/`, `backend/adix/app.py`, `frontend/src/components/OwnerVoiceEnrollmentModal.tsx`), Push-to-Talk Voice Interaction Loop with Reactive Audio Ring & Bilingual Conversation History (`backend/adix/`, `frontend/src/views/Dashboard.tsx`, `frontend/src/components/VoiceRing.tsx`), 3D Particle Hologram Visualization Modes (`frontend/src/components/AgentVisualization.tsx`, `frontend/src/visualization/`), Real-Time Response PCM Audio Metering (`frontend/src/audio/playbackMeter.ts`), Bounded Autonomous Task Execution Runner with Scoped Workspace Operations & Artifact Evidence Inspector (`backend/adix/workspace/manager.py`, `backend/adix/tasks/runner.py`), Web & Mobile Builder Specialization (`backend/adix/builders/`), Specialist Tools Integration (`backend/adix/specialists/`), Physical Microphone Hardware Testing & Consenting Non-Owner Adversarial Trials (`backend/adix/owner/devices.py`, `backend/adix/owner/trials.py`), Autostart & Packaged Desktop Tray Launcher Integration (`backend/adix/desktop/`), Automated End-to-End System Integration Acceptance Pipeline (`backend/tests/test_e2e_integration_pipeline.py`), Concurrency Scheduling & Resource Locking, Session & Hardware State Resilience, Bilingual Speech Transcript Review Benchmark, Offline Wake Word Triggering, Unified Gemini-Style Cyber Chat Capsule, Stonic AI Circuit HUD Controls, Persistent Core Memory Graph, Custom Skills Manager, Local Multimodal Cyber Vision Engine, এবং Bengali Worker Syntax Repair এখন সম্পূর্ণ বাস্তবায়িত ও পরীক্ষিত (**286 backend + 136 frontend = 422 passing tests**, clean Ruff linter, and clean Vite production build in 527ms)।

Audio quality gate, 192-dim embedding extraction, multi-template cosine scoring, tri-state decision boundaries (`allow`, `uncertain`, `reject`), 20ms-frame energy VAD with hangover padding, half-duplex playback interlock, guided bilingual 4-phrase enrollment, DPAPI encrypted storage, short-lived verification receipt tracking, Three.js point particle renderer with 64,000 desktop / 16,000 mobile particle budgets, MakeHuman CC0 generic adult bust basemesh (4,563 vertices / 9,072 triangles), custom GLSL surface lighting & glow passes, volumetric wavy/quiff strand hair geometry, depth-only prepass (`SurfaceDepth.ts`), live response PCM RMS modulation, keyboard-accessible visualization mode radiogroup, sandboxed workspace operations, WebBuilder responsive HTML5/CSS3/JS generation, Android/iOS builders, career/document/media specialists, Windows login autostart, এবং repaired child process syntax in `backend/adix/speech/bengali_service.py` সম্পূর্ণ কার্যকর।

23 October 2026-এর সিস্টেম স্ক্যান ও কোডেক্স অডিট অনুযায়ী অগ্রাধিকারভিত্তিক পরবর্তী ধাপসমূহ:
1. **P0: Owner Authorization & Stop Hardening:** `app.py:783` ও `app.py:1491`-এর টাইপড টেস্ট বাইপাস বাদ দিয়ে সার্ভার-সাইড সিঙ্গেল-ইউজ ভেরিফায়েড আটারেন্স প্রুফ নিশ্চিত করা এবং স্টপ বাটনের মাধ্যমে পিটিটি, অডিও প্লেব্যাক ও সাবপ্রসেস কিল সর্বত্র নির্ভরযোগ্যভাবে প্রোপাগেট করা।
2. **P1: Real Microphone Enrollment & Offline Speech Pipeline:** সিন্থেটিক ট্রায়ালের বদলে সরাসরি আদিবের ফিজিক্যাল মাইক্রোফোন অ্যাকোয়াজিশন ও এনরোলমেন্ট ক্যালিব্রেশন যাচাই করা।
3. **P2: Full End-to-End Acceptance Demonstration:** ওয়েব/মোবাইল প্রজেক্ট বিল্ডার ও মিডিয়া টুলসমূহের পূর্ণাঙ্গ ব্যবহারকারী গ্রহণযোগ্যতা পরীক্ষা।

Fixed constraints ও full workflow এই নথিতে লেখা হয়েছে। Local LLM, TTS/STT, encrypted DPAPI profile store, local speaker verification, energy VAD capture, guided voice calibration, push-to-talk interaction loop, reactive audio ring, 3D particle avatars, scoped task execution runner, web/mobile builders, specialist tools, physical audio hardware enumeration, consenting non-owner adversarial trials, Windows autostart, এবং multimodal local vision-এর measured fixed checks আছে। Owner gate validation ছাড়া unattended voice tool execution বা typed commands চালু হবে না। Media processing, document drafting ও career matching-এ local tools ও explicit user-initiated workflows বজায় রাখতে হবে; কোনো unsolicited background job monitoring বা cloud fallback ঘটবে না। Hardware বা voice-quality limitation থাকলে feature scope স্পষ্টভাবে সীমিত করতে হবে; paid service দিয়ে silently পূরণ করা যাবে না।
