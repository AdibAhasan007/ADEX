# ADIX — Complete UI Design Specification

**Owner:** Adib Ahasan Chowdhury  
**Date:** 16 October 2026 · Asia/Dhaka  
**Status:** Design set retained as reference. User authorized coding on 16 October 2026; the 0.1 foundation is now implemented. See [implementation status](docs/IMPLEMENTATION-STATUS.md).  
**Scope:** All main navigation screens, web/Android/iOS project views, voice states, owner enrollment and floating controls.  
**System requirements:** [Documatiation.md](Documatiation.md)

**Gallery:** [Offline HTML](ADIX-Design-Gallery.html) · [Markdown gallery](ADIX-Design-Gallery.md)

## 1. Shared design brief

ADIX একটি personal Windows assistant: নিজের local AI, বাংলা/English/Hindi, owner-only voice requests, autonomous task execution এবং cinematic teal HUD interface। User-এর পছন্দ হওয়া [original concept](assets/adix-ui-concept.png)-এর কেন্দ্রীয় ring, dark palette ও ADIX identity বজায় থাকবে।

User সিদ্ধান্ত দিয়েছেন: আগে UI design final, তারপর implementation। Latest instruction: **সব option-এর design আগে তৈরি করতে হবে; user পরে একসঙ্গে দেখবেন।** তাই আলাদা screen approval-এর জন্য কাজ থামানো হয়নি। Routine technical choice assistant নেবে; user-এর design preference ও no-paid requirement বজায় থাকবে। এই set-এর পরে user coding শুরু করার অনুমতি দিয়েছেন। Historical design-review wording নিচে preserved; runtime implementation-এর বর্তমান scope implementation-status document-এ আছে।

## 2. Dashboard preview

![ADIX Dashboard v1](assets/adix-dashboard-v1.png)

এটি built-in imagegen দিয়ে তৈরি visual design reference। Ring-এর motion এই PNG-তে চলবে না; below specification implementation-এর intended behavior। Task/conversation-এর sample copy design preview, বাস্তব execution বা owner verification-এর evidence নয়।

**Image source:** [Saved generation prompt](assets/adix-dashboard-v1-prompt.txt)। Original concept অপরিবর্তিত আছে।

## 3. Layout and hierarchy

Desktop baseline: approximately 1600 × 1000 logical pixels; image proportions illustrative। Layout implementation-এ fluid হবে; minimum desktop design check 1280 × 800।

| Region | Design | Behavior |
|---|---|---|
| Top bar | ADIX identity, Local mode, Owner voice only, profile, window controls | Owner voice only হলো configured policy; current speaker approved-এর প্রমাণ নয় |
| Left navigation | Assistant, Projects, Career, Documents, Media, Activity, Settings | Navigation view বদলাবে; click থেকে task execution বা permission change শুরু হবে না |
| Center | Welcome, cinematic ring, ADIX wordmark, current voice state | Main attention point; current request-এর state অনুযায়ী বদলাবে |
| Mission Control | Current task stage, queued work, required setup | Row select করলে task detail খোলে; demo sample real app-এ actual task data দিয়ে বদলাবে |
| Conversation | Verified owner transcript ও assistant outcome | Rejected/uncertain speaker-এর transcript থাকবে না; expanded history আলাদা view |
| Voice dock | Read-only transcript, waveform, microphone state, Mute ও Stop | Editable chat input ও Send button default-এ নেই |
| Footer | Language mode, microphone status, local-processing label | Status backend-এর actual event থেকে আসবে |

Space direction: top bar approximately 56 px, sidebar 180–220 px, right panel 300–360 px, content gaps 20–24 px। Dock content-এর জন্য reserved থাকবে; ring বা conversation-এর ওপর ভাসবে না। Ring available width/height অনুযায়ী ছোট হবে।

1280 px-এর নিচে right panel একটি accessible Tasks/Conversation drawer হবে; sidebar compact হবে। Essential Mute/Stop ও microphone state কখনো আড়াল হবে না। Window ছোট হলে layout reflow করবে; ring বড় রাখার জন্য controls clip করবে না।

## 4. Visual system

| Token | Initial value | Purpose |
|---|---|---|
| Background | `#060D11` | Main application surface |
| Panel | `#0B151B` | Navigation, tasks ও conversation |
| Accent | `#44DCE2` | Selected navigation, active owner-voice ring |
| Secondary accent | `#52D3CC` | Quiet highlight / original portfolio continuity |
| Primary text | `#EEF5F4` | Headings, labels ও transcript |
| Secondary text | `#93A9AF` | Supporting task/status text |
| Caution | `#F0C179` | Setup-needed / user attention |
| Stop / error | `#FF6575` | Explicit stop control ও actionable error |
| Structure | `#25404A` | Quiet dividers, inactive HUD segments |

Font direction: Windows system UI font stack, সঙ্গে Bengali/Devanagari system fallback। Body 14–16 px, secondary labels minimum 12 px, main heading approximately 36 px; technical captions limited। In-app text selection, focus indication ও readable text থাকবে; artwork-এর মধ্যে core status bake করা হবে না।

Ring glow accent-এ সীমিত। Background texture low contrast হবে, task text-এর পেছনে উজ্জ্বল detail থাকবে না। Blank জায়গা ornamental number বা fake diagnostics দিয়ে পূরণ করা হবে না।

## 5. Dashboard state rules

| State | Center and voice dock | Allowed next action |
|---|---|---|
| Setup needed | Set up your voice; neutral ring | Owner-authenticated enrollment/settings |
| Mic off | Mic off; static ring; no live mic waveform | Owner session থেকে microphone enable |
| Ready / armed | Waiting for your voice; subtle breathing | Wake phrase or push-to-talk starts capture |
| Checking speaker | Checking speaker; neutral meter | Backend owner gate decides; no task/transcript yet |
| Owner request accepted | Listening to Adib; current-request match caption | Verified utterance → command/dictation flow |
| Unknown / uncertain speaker | Return to ready; no private reply | No task, typing, permission change or retained transcript |
| Thinking | Understanding your request; slow segmented motion | Local planner produces answer or plan |
| Working | Actual task name and step, e.g. Checking responsive layout | Task detail / verified owner instruction / Stop |
| Speaking | Assistant playback-driven waveform | Playback ends or controlled interruption |
| Paused | Paused; minimal motion; reason visible | Verified owner resume or cancel |
| Blocked / failed | Exact requirement or error, readable text | Owner supplies requirement or changes task |

Current screenshot represents a sample owner-matched request, not a continuously unlocked listening session। Next utterance must pass its own gate। Overall voice-only policy label এবং current-request match status আলাদা থাকবে।

## 6. Ring and waveform motion

- **Stable center:** ADIX wordmark স্থির থাকবে; text ও controls ring-এর সঙ্গে ঘুরবে না।
- **Owner speech:** Captured audio level-এর smoothed envelope ring-এর brightness, radius ও waveform drive করবে। Quiet speech ছোট reaction, louder speech বড় bounded reaction।
- **Verification pending:** Raw microphone level neutral meter-এ দেখানো যায়, কিন্তু owner-colored full response বা match label verification-এর আগে নয়।
- **Assistant speech:** Playback audio থেকে ring response; mic activity ও TTS activity একই source হিসেবে দেখাবে না।
- **Thinking / working:** Slow segmented movement task state বোঝাবে; fake sound-reactive animation নয়। Measured progress না থাকলে percentage নয়, actual stage text।
- **Mute:** Mic waveform বন্ধ হবে। Already running task mute করলে বাতিল হবে না; actual task state থাকবে।
- **Performance:** Initial event budget সর্বোচ্চ 30 Hz; rendering target সর্বোচ্চ 60 FPS, low-power mode-এ কমবে। Minimized window-এ animation rendering pause; reduced-motion mode থাকবে। এগুলো design limits, measured performance নয়।

RMS/peak event এবং state backend audio service থেকে আসবে। UI ring-এর জন্য দ্বিতীয় microphone capture খুলবে না। Verification evidence ও task outcome UI নিজে বানাবে না।

## 7. Control behavior

### Navigation and tasks

Sidebar task শুরু করার shortcut নয়। Owner mouse দিয়ে project/task detail দেখতে পারবেন; নতুন কাজ voice request দিয়ে শুরু হবে। Mission Control-এ current stage, queued/paused/failed state ও evidence link থাকবে। Empty state-এ কোনো fake active task দেখাবে না।

### Mute

Mute click করলে mic capture বন্ধ, icon/label বদল এবং state event হবে। Input muted থাকলে শুধু voice বলে microphone unmute করা সম্ভব নয়; owner session-এর physical control লাগবে। এটি documented microphone behavior, model failure নয়।

### Stop

একটি active operation থাকলে Stop সেটি cancel করবে; শুধু TTS চললে playback বন্ধ করবে। একাধিক active task থাকলে Stop প্রথমে playback ও foreground operation থামাবে, তারপর remaining tasks-এর stop-all control দেবে। Clear scope label থাকবে। Physical Stop শুধু থামাতে পারবে; নতুন task বা private answer পাওয়ার authorization নয়। Spoken stop/resume owner gate অনুসরণ করবে।

### Attachments and language

File attach/select user-selected file reference তৈরি করবে; নিজে task চালাবে না। Attachment selection project/document view-তে থাকবে; voice দিয়ে file ব্যবহার করার নির্দেশ দিতে হবে। Auto language default; manual override settings-এ। UI locale এবং response language আলাদা রাখা হবে।

### Window controls

Minimize background work চালু রাখবে; close-to-tray behavior ও explicit Quit Settings/tray-তে থাকবে। Locked Windows session-এ new voice request ও desktop input বন্ধ হবে।

## 8. Copy direction

- Policy: `Owner voice only`.
- Ready: `Waiting for your voice`.
- Verification: `Checking speaker`.
- Current request accepted: `Listening to Adib` / `Voice matched for this request`.
- Microphone: `Mic on` / `Mic off`.
- Output: actual task result, artifact ও verification status; unsupported stage `Not verified`.
- Screen reference-এর illustrative English copy final locale-এর বাধ্যতামূলক ভাষা নয়; Bangla/Hindi UI copy পরে corresponding screens-এ review হবে।

Owner match probabilistic filter; interface biometric certainty, immunity to cloned voice বা permanent privileged unlock দাবি করবে না। Relevant limitation owner enrollment/settings-এ পরিষ্কার থাকবে।

## 9. Complete design inventory

| Order | Deliverable | Status |
|---|---|---|
| 01 | [Main Dashboard](assets/adix-dashboard-v1.png) | Draft image + behavior specification |
| 02 | [Voice and ring states](assets/adix-voice-states-v1.png) | Draft state board |
| 03 | [Projects — Website](assets/adix-projects-web-v1.png) | Draft workspace |
| 04 | [Projects — Android](assets/adix-projects-android-v1.png) | Draft workspace |
| 05 | [Projects — iOS / xtool](assets/adix-projects-ios-v1.png) | Draft workspace |
| 06 | [Career](assets/adix-career-v1.png) | Draft CV/job search view |
| 07 | [Documents](assets/adix-documents-v1.png) | Draft document/research/email view |
| 08 | [Media](assets/adix-media-v1.png) | Draft editing/export view |
| 09 | [Activity](assets/adix-activity-v1.png) | Draft task/evidence view |
| 10 | [Settings](assets/adix-settings-v1.png) | Draft configuration view |
| 11 | [Owner voice setup](assets/adix-owner-setup-v1.png) | Draft enrollment/recovery view |
| 12 | [Floating / system tray](assets/adix-floating-v1.png) | Draft compact-mode board |

সব main option-এর প্রথম design pass প্রস্তুত। Design **approved/final** বলা হবে যখন consolidated user feedback অনুযায়ী screens, flows ও motion direction final হবে। এরপর implementation plan এবং application code শুরু হবে।

## 10. This draft's review notes

- Original approved concept-এর ADIX identity, teal ring এবং mission/conversation arrangement রাখা হয়েছে।
- আগের editable-looking command dock read-only voice transcript দিয়ে বদলেছে; task-launch shortcuts সরেছে।
- Owner-only policy এবং request-specific verification status আলাদা হয়েছে; Media navigation যুক্ত হয়েছে।
- Stage text আছে, fabricated match accuracy বা hardware utilization নেই।
- Pixel-exact spacing, responsive layout, accessible focus ও motion app implementation-এ যাচাই করতে হবে। এই draft কোনো runnable UI নয়।

## 11. Projects — Website, Android and iOS

Common layout: selected project ও target tabs উপরে; left source tree; center preview/files/changes; right build evidence; compact voice dock নিচে। Sidebar Projects item থেকে saved work browse করা যাবে। নতুন project বা rebuild task owner-verified voice থেকে শুরু হবে। Preview selection বা evidence খুলতে mouse/keyboard ব্যবহার করা যায়; এগুলো arbitrary task execution নয়।

| View | Main content | Required evidence / boundary |
|---|---|---|
| Website | Responsive browser preview, device-size choices, source files, build stages | Source, build, browser-flow check ও publish state আলাদা |
| Android | App design/device preview, Dart source tree, APK artifact ও SDK/device readiness | APK created মানে device tested নয়; missing device আলাদা attention state |
| iOS | SwiftPM/xtool route, source tree, app design preview, toolchain requirements | Design preview live Windows iOS Simulator নয়; SDK/signing/device check measured না হলে unverified |

Project detail flow: open project → choose target/view → inspect artifact/source/evidence → voice instruction for change → task appears in Activity → latest preview refresh। Source/file viewer প্রথমে read-only; user-requested edits task policy অনুসরণ করবে।

Empty state: “No projects yet. Describe what you want to build.” SDK missing state: exact dependency ও setup route। Build failure: error, attempted repair ও retained source দেখাবে। Device unavailable: source/APK/IPA availability এবং runtime pending আলাদা দেখাবে। Unsaved user changes preserve করতে হবে।

## 12. Career — CV and job search

Layout: sample profile/skill context ও role/location chips উপরে, results প্রধান pane-এ, selected listing-এর match/gaps/source ডানে। Voice dock-এর search request owner gate-এর পরে চলবে। Automatic recurring search default-এ নেই।

Displayed fit labels: Strong fit, Partial fit, Review requirements। Requirements, location/remote eligibility, deadline, source এবং checked-at time থাকবে। Unknown field Unknown-ই থাকবে। Listing open করা ও shortlist browse করা view action; auto-apply বা email send নয়।

CV import flow: select local CV → authenticated owner review of extracted fields → confirmed profile → voice search। Missing CV হলে import/review state; inaccessible listing হলে unable to verify; zero result হলে filters/coverage ও alternative suggestion দেখাবে। New preference sample থেকে স্থায়ী user preference তৈরি হবে না।

Mockup-এর Example Labs, Sample Systems ও Demo Studio illustrative; বাস্তব vacancy বা employer recommendation নয়।

## 13. Documents — reading, drafting and research

Layout: file library বামে, document preview ও page references মাঝখানে, summary/action items/source details ডানে। Top tabs Document, Email drafts ও Research একই workspace-এর context বদলাবে। Bottom transcript accepted voice request দেখাবে।

Document mode: selected file + page → voice question/summary → answer with page references। Email mode: draft body/subject/recipient state; Send baseline-এ থাকবে না। Research mode: source list, supported claims ও unavailable-source state। Source attachment task শুরু করবে না।

Empty/missing file: select a document। OCR needed: scanned content ও extraction quality দেখাবে। Unknown recipient/account: draft-only status। Unsaved draft replace করার আগে change preview। Permission-protected file থেকে access failure জানাবে; content বানিয়ে উত্তর নয়।

## 14. Media — editing and export

Layout: media bin, central frame/video preview, multi-track timeline, right edit plan/export settings। Read-only preview ও selection navigation; actual transform/export verified voice request-এর task।

Tracks: video, audio ও subtitle। Requested trim/join/caption operations একটি edit plan হবে। Export state separate: not started, queued, rendering, failed, exported and checked। Original file preservation default; output location ও file evidence দেখাতে হবে।

Missing media, missing FFmpeg, invalid clip range বা unsupported stream actionable state হবে। Source thumbnails, timeline duration ও export progress real metadata থেকে আসবে। Preview না হওয়া পর্যন্ত final result playable দাবি করা যাবে না। Sample image-এর scenery ও timestamps illustrative।

## 15. Activity — queue, history and evidence

Layout: All/Running/Queued/Completed/Needs attention filters, task table, selected task event timeline ও evidence panel। Task state ও current step visible; no invented overall progress percentage।

Owner যে task শুরু করেছেন সেটি background-এ চলতে পারে; unknown speaker সেটি alter করবে না। Task selection evidence খুলবে। Pause/resume/cancel voice command owner gate অনুসরণ করবে; physical Stop only-safe-control rule বজায় থাকবে। Stop foreground এবং Stop all-এর scope visible থাকবে।

Completed status verifier evidence-সাপেক্ষ। Queued task-এর resource wait reason; cancelled task-এর partial artifacts; failed task-এর exact requirement দেখাবে। Restart-এর পরে interrupted external action auto-repeat হবে না। Empty history-এ fake demo task real screen-এ ঢোকানো যাবে না।

## 16. Settings — full option map

এই first-pass settings image-এ Voice & language selected; অন্য settings categories-এর content নিচে নির্দিষ্ট আছে। এগুলো menu structure ও behavior draft, প্রত্যেক submenu-এর আলাদা image দাবি করা হচ্ছে না।

| Category | Options | Important behavior |
|---|---|---|
| Voice & language | Auto/bn/en/hi, microphone selection, local TTS voice/rate, capture indicator | Owner gate maintained; language choice identity bypass নয় |
| Owner profile | Enroll, test, re-enroll, delete profile, recovery | Windows reauthentication; no first-speaker enrollment |
| Local models | Installed local LLM/STT/TTS/verifier, ready/missing/error state, disk footprint | Manual setup/download context; paid/cloud providers disabled |
| Folders & tools | Allowed project/document folders, tool availability, browser/device adapters | Exact scope displayed; scope expansion requires owner authorization |
| Privacy & memory | Retention, memory summaries, CV profile, history, delete/export choices | No cloud sync by ADIX; credentials/raw recordings excluded by default |
| Startup & appearance | Login startup, close-to-tray, UI language, glow intensity, reduced motion | Actual task state separated from mic state; animation paused when minimized |

Changes that affect enrollment, access or external side effects follow the owner-authenticated flow। A visual toggle in a mockup does not define backend permission. Owner-only mode remains default; optional typed task input cannot silently turn on।

## 17. Owner voice setup and recovery

Enrollment steps: owner Windows verification → multilingual sample capture → owner/non-owner recognition checks → finish or retry। Screenshot illustrates sample capture, not real recordings or a completed identity check।

Samples stay local while processing; retained profile uses encrypted embeddings। Raw samples discarded unless owner explicitly chooses retention। No model-derived numeric confidence shown as security guarantee। Profile replace/delete/recovery requires Windows authentication; saying “I am Adib” is insufficient।

Poor audio/mic unplug/too short sample: capture stops and explains what to retry। Failed recognition: owner recovery/re-enrollment path; no automatic allow-all fallback। Locked/switched Windows session: enrollment and command intake blocked। Recording controls are permitted setup actions, not regular voice-command execution bypasses।

## 18. Floating assistant and system tray

Compact state board includes movable orb, expanded voice status panel, accepted-request sample ও system tray menu। No private transcript appears before owner verification। Orb opens/expands the view; it cannot itself authorize a new task।

System tray actions: Open ADIX, microphone control, Stop active task, Quit ADIX। Mic-off means no wake phrase can reactivate it; owner session physical control is needed। Stop controls remain stopping-only, never account/data access। User can disable the floating overlay without stopping existing background work।

## 19. State and accessibility coverage

| Cross-screen condition | Required visual behavior |
|---|---|
| Loading / resource wait | Task stage or waiting reason; avoid fake percentages |
| No content | Specific empty state with a voice example |
| Blocked setup | Exact missing tool/device/profile and navigation to relevant settings |
| Rejected speaker | No retained transcript or private spoken error; return quietly to Ready |
| Microphone muted | Visible Mic off; no live input waveform |
| Windows locked | No new command capture or desktop typing |
| Task failed / cancelled | Actual state, partial artifact availability ও next step |
| Reduced motion | Static/bounded motion; status still readable |
| Keyboard / screen reader | Visible focus, named controls, status text independent of color |
| Small window | Panels collapse/reflow; essential Mute/Stop visible |

PNG mockups illustrate layout and art direction; backend-driven state, text wrapping, scroll behavior, tab focus ও precise responsive measurements implementation-এ যাচাই করতে হবে। Sample waveform or status frozen in an image is not live evidence।

## 20. Delivery and next step

- 12 design views are indexed in [ADIX-Design-Gallery.md](ADIX-Design-Gallery.md) and [ADIX-Design-Gallery.html](ADIX-Design-Gallery.html).
- Original concept এবং first Dashboard preserved। সব new asset আলাদা filename-এ রাখা হয়েছে।
- Built-in imagegen দিয়ে visuals তৈরি; each exact prompt gallery index-এ linked।
- User পরে একসঙ্গে feedback দেবেন; meantime কোনো per-screen approval চাওয়া হয়নি।
- Application code, SDK/model installation, microphone recording, account login অথবা public publishing এই design task-এ করা হয়নি।
- Consolidated feedback অনুযায়ী design revisions হবে; user design final করার পরে implementation planning শুরু হবে।
