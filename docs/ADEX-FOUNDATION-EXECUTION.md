# Execution ledger — 2026-10-28-adex-foundation-first-release.md

Plan: `docs/superpowers/plans/2026-10-28-adex-foundation-first-release.md`.
User authorized step-by-step execution on 28 October 2026, Asia/Dhaka.
Workspace: `E:/ADEX/AI Agent`; branch: `codex/windows-agentic-step1`.

## Scope and rulings

- Current29October: Tasks6/7 final integration/regressions active. All bounded module
  workers finished; root owns every file again. Current handoff overrides historical
  module ownership below. No private runtime, live inference or distribution actions.

- Ruling: execute in the existing checkout/branch — a fresh worktree would omit the
  user's uncommitted Antigravity implementation. Preserve existing files; no reset,
  staging, automatic commit/push, runtime-data migration or private-content copying.
- Ruling: latest accepted enterprise plan is the current direction — cloud-first,
  explicit local mode, consistent bilingual persona voices, owner restrictions and
  human-controlled external effects. Old local voice assets/preferences stay intact.
- Ruling: code/runtime declarations are not live acceptance — maintain separate
  evidence states and record current failures instead of reusing historical counts.
- Root owns integration, owner/runner/frontend and continuity documents. A bounded
  Task3 worker owns ai/model_router.py, agent/model_adapter.py, the OpenAI/Claude
  retry constructors, new provider-policy tests and one existing routing fixture.
  All other delegated research/review stays read-only.

## Pre-flight interface review

| Units | Shared boundary | Decision |
|---|---|---|
| 1 → 2 | persisted TaskSpec and source/scope references | TaskSpec metadata grants no authority; only backend owner evidence may authorize effects. |
| 1 → 3/5 | provider policy in saved task | Preserve an immutable, secret-free policy snapshot; no hidden provider change on resume. |
| 2 → 4/5 | utterance/action/Stop binding | Speech/recognition success is not identity; preserve the independent owner gate. |
| 1/2 → 6/7 | saved outcomes, attempts and authority | No automatic replay/re-authorization; blocked and completed must stay distinct. |

## Task 0: complete

Read handoff/status/README/AGENTS, guide and first-release plan; current source
server was not listening at preflight. No app/cloud/native actions started.
Independent source-only capability evidence confirms prior core gaps remain.

Runner review found httpx/SMTP/native input guards but no urllib/default opener or
Windows shell-open guard. Added controlled regressions: lower urllib transport and
CPython audit hooks prevent real I/O even during the RED run. Execute through the
runner with ADIX_ISOLATED_TESTS=1 to observe the missing boundaries, then repair.
Do not run the full baseline until those guards pass.

Isolation regression observed RED6fail/1.10s with no network/native action: every
attempt reached only the synthetic transport/audit trap. Runner now blocks urlopen,
custom OpenerDirector and Windows shell-open, sets its explicit test marker, clears
credential environment names and inherited ADIX_ALLOW_TEST_BYPASS. Private data-root
redirection is unchanged. Added workspace runtime/skill scratch directories to Git
ignore; no runtime data was read, moved or deleted.

GREEN isolation+Google TTS fixtures13passed0.17s. First full isolated baseline:
973passed/2failed133.15s; both legacy success scenarios lacked a provider mock.
Repaired only those fixtures with explicit bilingual responses and invocation
counts; no fake-success fallback or production/security change. Related29passed.
Final full975passed127.22s, frontend241passed/33files47.14s, TS/Vitepass1600modules886ms,
Ruffpass, packaging20passed4.87s. Existing AnyIO rewrite warning remains.

Created docs/ADEX-DECISIONS.md and docs/ADEX-CAPABILITIES.md; reconciled stale
AGENTS product/data/Git instructions with the user-approved enterprise guide while
retaining owner restrictions and legacy local assets/settings. Recorded342 source/
config/test hashes in docs/ADEX-BASELINE-SOURCE.json; no private runtime tracked.

## Task 1: complete in source/isolated boundary; release acceptance separate

Ruling: persist validated task metadata and authoritative database dispatch without
enabling a new production agentic intake before Task2 owner integration. The saved
spec is not authorization. Existing legacy API callers remain compatible; valid
existing request receipts may be recorded as provenance for server-created legacy
specs. A client-supplied spec or transient task dictionary must never enable an
agentic path. Cost if wrong: incorrect dispatch/expanded authority; test explicitly.

Implemented frozen TaskSpec/provider/criterion records, strict version/field/limit
validation, additive spec_json migration and DB-authoritative runner dispatch. API
requests save a server-derived legacy spec after existing receipt validation;
client metadata cannot choose mode/policy. Existing voice-builder intake stays
legacy until trusted authorization is integrated; no new public agentic intake.
Ruling: use frozen tuples internally and JSON arrays at the storage/API boundary
to prevent accidental policy mutation. Metadata remains secret-free and grants no
identity. Raw stored JSON is bounded before parsing, including whitespace padding.

RED23 missing-contract failures -> GREEN23. API provenance addition RED2/GREEN26;
oversized raw metadata RED1/26pass -> GREEN27. Related runner/API/command suites85
pass; read-only review caught one old observability fixture's transient mode flag,
confirmed RED1 and migrated it to stored metadata -> its5 tests pass. No assertions
removed. Full suite still running; its already-imported old fixture may report the
known failure. Pre-existing resume project-ID and weak verification issues remain
for Tasks6/7; focused success is not live resume/security acceptance.

Full Task1 run:1001pass/1fail331.31s; only the already-imported old observability
fixture failed. Its corrected focused5 pass. The later Task2 full run included that
fix:1024pass/1fail134.10s; only a separate mobile scheduler fixture lacked the newly
required scoped grant. Migrated it explicitly, preserving cleanup assertions;
related58pass. Final combined full suite is now pending under Task3's snapshot.

## Task 2: scoped-context infrastructure implemented; real acceptance still locked

Ruling: implement denial/scoped-context infrastructure without treating uncalibrated
owner comparisons as acceptance. OwnerEvidencePipeline.authorization_ready remains
false; ordinary mic/commands stay locked. Root edits only; independent source review
confirmed diagnostic legacy receipts cannot be substituted for this pipeline.

Production factory now ignores ADIX_ALLOW_TEST_BYPASS inherited environment. Source
and native launchers remove it. Explicit isolated factory injection is retained.
RED2 inherited-env cases -> command/default-lock45pass; source-launch regression
RED2 -> GREEN2; native configured-Command regression RED1 -> GREEN1 via cargo test
--offline. No backend/native window launched by these tests. Existing executable
and installer have NOT been rebuilt for distribution.

Added immutable task/goal/project/root/source/scope/profile/cancel bindings and
single-use, expiring, bounded grants held in a backend registry. An authority copy,
client score/token, metadata-only task or plain constructed fields cannot dispatch.
Owned pipeline retains exact review identity/action/expiry and consumes it only
after acceptance; authorization_ready remains false even at similarity1.0. App
registers that owned boundary; no new public agentic intake or diagnostic conversion.

RED18 missing/forged/context/revocation cases -> GREEN18. Review found interruption
resurrection: RED1 -> additive authority_generation on restart/resume/Stop/terminal
transitions, matched at dispatch. Review found legacy scope/budget expansion:
RED2 -> require create_project/write_file/verify_project and3 remaining logical
steps. Final review added stale publication and sibling-root alias cases RED2 ->
GREEN23 authority tests. Worker DB writes now use generation-conditional updates;
resumed tasks preserve their stored project ID. Owned review composition had no
failure in the Task2 full run; exact combined focused run152pass14.00s below.

Ruling: move persisted generation/CAS ahead from Task7 because otherwise scoped
revocation could be undone by resume or a late worker. Cost if wrong: stale output
could overwrite a later attempt. Existing diagnostic tests now inject explicit
synthetic owned grants, not implicit engine self-grants. Legacy model-code execution
is still an existing diagnostic path; Task6 must disable ordinary arbitrary-code
verification until R3 sandbox acceptance. Real owner capture remains closed.

## Task 3: adapter and application wiring implemented; full suite running

Worker observed RED27 provider/SDK regressions, then GREEN27; expanded real SDK
MockTransport retry checks remain bounded to synthetic responses. Router no longer
auto-picks a cloud provider or violates cloud-only/local-only under quota/failure;
hybrid fallback requires explicit permission. Planner adapter pins saved policy,
one deadline and request/token allowance; no alternate target exists in v1 policy,
so it does not reinterpret the fallback boolean as permission to invent a route.
OpenAI/Claude constructors use max_retries=0; Gemini uses single-call httpx.

Root integration RED3 -> GREEN3: saved cloud task uses the router rather than
LocalModel, policy revocation blocks before a tool without another HTTP attempt,
and missing runtime router cannot use a heuristic. Explicit diagnostic planners
remain injectable. Engine persists safe planner-stage codes and stops on provider
errors. App starts runner only after route/owned registry wiring.

SDK review found httpx2 used by installed Anthropic. Controlled transport-sink
regression RED1 -> GREEN7 isolation tests; runner now guards both HTTP packages.
Combined task/agent/provider/mobile/metadata suites152pass14.00s, Ruffpass. Final
combined isolated backend:1062passed/0failed66.65s, one existing AnyIO warning,
log .superpowers/foundation-task3-backend.log. This supersedes earlier red fixture
snapshots, without converting synthetic checks into real owner/cloud acceptance.

## Exact next action

29October: Tasks0–7 source is integrated; final full isolated **1304pass/0fail90.27s**
is saved in .superpowers/foundation-accepted-source-backend.log. First final snapshot1294pass/2fail
249.39s contained one already-imported engine-report race and an old Stop fixture
that used now-unsupported Python goals. Both repaired; related41pass13.91s. Root
owns every file; all workers finished. Do not infer live voice quality/account
availability or unlock owner capture. Next gates: actual selected-provider/public
persona auditions and calibrated owner/non-owner/replay acceptance; then accepted
per-utterance issuer integration. R3 may define the constrained worker/agency workflow
without external or host-code effects. Browser UI verification is unavailable because local browser use is disabled
in Work settings; HTTP smoke is separately verified against disposable data.

## Task 5: selected recognition source/isolated checks complete; live accuracy pending

29 October. RecognitionRouter and inline CloudRecognitionClient preserve exact raw
words/original audio SHA, selected provider/model/policy and distinct cloud contract
revision. Local evidence retains pinned Whisper revision. Explicit speech_recognition
route, enabled audio capability, cloud permission and durable budget are required;
no opposite-mode fallback or model selection from keys. Activity gate uses original
unpadded frames and does not assert speech identity, liveness or microphone accuracy.

Owned evidence/voice checks validate the selected recognizer instead of labelling
cloud evidence local. Scoring no longer rewrites addicts/adix or Bengali variants
to pass exact phrase comparisons. Comparison context includes provider/policy/metric;
changed older reports become stale and require explicit archive. Enrollment/private
audio stay untouched. New challenge never leaks expected random words to the model.

Worker missing-contract RED -> focused77pass; root integration RED3 -> GREEN3;
legacy malformed evidence contracts normalized back to ValueError without weakening
denial. Existing mocks now target raw local service under the real router. Unknown
recognition setup codes previously crashed lookup: RED3 -> safe actionable responses;
invalid-audio fixtures now supply actual invalid WAV instead of a fabricated worker
ValueError. Existing rejection/Stop tests retained. Input UI RED1 -> GREEN; recording
permission explicitly enables provider audio capability and saves exact route.

Full backend snapshot after Tasks4/5:**1238passed/0failed64.35s**, existing AnyIO
warning only. Frontend:**244passed/34files8.27s**, strictTS/Vitepass1601modules482ms;
Ruffpass. Snapshot predates Task6 changes. No live Google request/private recording,
actual account model acceptance, public voice audition or owner readiness claimed.
Documentation sources: ai.google.dev/gemini-api/docs/audio and /api/interactions-api.
Root owns Task5 integration and Task7 store/runner/UI; Task6 worker owns only planner,
additive decision/record contracts, tools verification/attestation, verification.py
and its new tests. Keep ownership non-overlapping and preserve all earlier edits.

## Task 4: shared speech source/isolated checks complete; live auditions pending

29 October 2026 Asia/Dhaka. SpeechRouter/VoiceSelection/SpeechEvidence now unify
persona activation and replies. All four language/persona pairs follow explicit
mode/provider/model selection; scope/config/Stop changes prevent late publication.
Cloud route must be explicitly saved under routing.speech_synthesis; absence yields
a setup code, not API-key-based selection or local fallback. Existing saved local
assets/preferences remain unchanged. Bounded spoken excerpt policy is preserved
for both modes, and request digest covers the exact excerpt. No private text logged.

New speech contract RED18 missing-module cases -> GREEN18; persona+cloud-startup
RED2 -> GREEN21. Native runtime startup now skips Ollama/local probes in cloud-only.
Persona commits only after matching requested selection/path/request/audio evidence;
failed activation retains prior persona. Actual provider/model/voice is in status.

Google boundary uses one async HTTP request, header key, bounded body/deadline,
cancellable cleanup, documented3.8 Interactions/WAV and explicitly selected older
PCM models. No model inventory retry loop or thread capable of publishing late.
Worker observed missing-client RED plus malformed edge-case REDs; final77tests pass.
Isolated-I/O Google regression now guards the new HTTP boundary, not removed urllib.

Ruling: a supported model name is capability documentation, not account or gender/
pronunciation acceptance. Official primary contracts read29October:
https://ai.google.dev/gemini-api/docs/speech-generation
https://ai.google.dev/api/interactions-api
Older model pages remain explicit compatibility support; no automatic alternate.

Added UsageTracker durable audio reservations:50/day per direction including errors/
Stop; storage failure denies before call (RED2 -> GREEN2). Existing LLM budget still
checked; audio dollar/token usage is explicitly unavailable, never fabricated zero.
Settings now saves a distinct speech route without starting audio or changing mode;
new form RED missing import -> GREEN2, related16pass, full243pass/34files8.37s,
TS/Vitepass1601modules579ms. Combined speech/owner-stop/conversation/budget/isolation
backend214pass9.24s; Ruffpass. No live cloud, real microphone, public audition,
gender/intelligibility acceptance or distribution installer build performed.

## Task 6: typed outcomes and bounded observed completion

29October. Planner now produces ToolDecision/FinishDecision/BlockDecision with strict
shape/allowlist validation. Model-supplied evidence never satisfies acceptance.
Gateway seals exact successful result identity, arguments/output digests, task,
project and attempt in memory. Copies/serialized old results cannot recreate proof.
CompletionVerifier re-reads bounded current bytes, requires current owned effects
and supported criteria, and emits versioned VerificationRecord per criterion.
HTML/declared assets/canvas, bounded document reports and organization manifests
are supported structural scopes; unavailable runtime/build checks block honestly.

Ruling: structural acceptance proves named file contracts only, not the user's full
natural-language objective, browser behavior, visual quality or executable safety.
No arbitrary generated Python/native build execution in routine runner until the
constrained worker release. Existing raw diagnostic helpers remain internal and
explicit. Cost if wrong: a draft could be mistaken for production delivery; status,
records and manifests disclose runtime-untested scope and unsupported criteria fail.

Module RED23 ->25pass; organization bounded-preflight RED6 ->19pass; artifact/source
alias RED2 ->21pass; final module43pass0.73s. Engine integration RED3 ->3pass, then
legacy source/hash check RED1 caught self-manifest hash drift; records bind source
files and enclosing manifest embeds them without claiming a self-referential hash.
Current-hash and record-persistence regression now passes in final lifecycle41.
Old tuple fixtures migrated to typed decisions and exact revocation-code assertions,
retaining denial/expiry/replay/Stop coverage. Saved history alone does not authorize
blind resume or count as fresh current-attempt effects.

## Task 7: durable attempts, guarded effects and truthful status

Additive task columns store attempt/lease/error/recovery/verification records.
Atomic queued+generation claim admits one worker. Every active runner/engine update
also matches attempt+lease. Expiry/restart interrupts and preserves artifacts; resume
retires previous grant, keeps project identity and needs fresh owner authorization.
Concurrent Stop during resume now returns state-changed instead of false success
(RED1 -> GREEN); completion-commit lease-loss report race RED1 -> GREEN, while a
revoked old attempt stays blocked and cannot overwrite a newer queued continuation.

Workspace writes stage exclusive temporary files, flush/fsync, then replace. Reads
honor their byte limit at the actual file handle. Interruption RED3 ->3pass. Final
review demonstrated revocation during fsync could still replace old bytes (RED1).
Context-scoped publication guards now revalidate immediately before each directory/
replacement/delete/folder-open effect and serialize final synchronous publication
with revocation. Root runner and gateway bind the scope; existing legacy draft also
has a regression proving revoked replacement preserves prior bytes. Related37pass.
This is bounded synchronous publication, not a rollback of earlier accepted writes.

Activity separates blocked/interrupted from failed and displays safe stage/code,
recovery and criterion summaries. Resume is disabled while real owner readiness is
false; returned backend state controls notices. RED UI regression -> targeted16pass;
final frontend245pass/35files23.91s, strictTS/Vite1601modules532ms. Packaging20pass
12.86s and offline native launcher1pass; Ruffpass. No installer rebuilt.

Final review speech findings: noncooperative synthesis previously hung Stop/parent/
persona cancellation, and local Bengali could use Parler while labelled VITS.
Six observed RED regressions -> related55pass11.95s. Router cleanup is bounded2s
and keeps pending operation ownership until actual exit, suppressing late audio and
overlap. Routine English/Bengali workers explicitly pin Kokoro/VITS. Missing VITS
reports setup failure instead of silent Parler fallback; diagnostic legacy API and
all original assets/preferences stay intact.

Disposable real HTTP smoke on127.0.0.1:8766: dashboard200, ADEX default, cloud-only,
mic off/owner false, blocked/interrupted records visible, resume403, typed intake403,
physical Stop200 and no new task. Separate empty temp data; no cloud/model/native
capture. Test server stopped afterward. Browser launch returned 'Local browser use
is disabled in Work settings'; no rendered UI/viewport inspection is claimed and
that setting was not bypassed. Full isolated rerun pending at this checkpoint.

The second complete full run1295pass/1fail259.31s exposed an actual timeout-context
gap: a worker catching CancelledError could return success after the timeout fired
but before the host monotonic deadline comparison. Deterministic early-context
regressions RED2 -> related105pass7.02s. Both speech routers now explicitly reject
expired timeout contexts; no assertion was weakened or timeout loosened.

Final mobile scope inspection found subprocess-created WorkspaceManager could not
inherit parent ContextVar authority. RED3 showed Android/iOS revoked writes changed
accepted bytes and cancellation left draft files. Fixed by new disposable staging,
owned child cleanup, post-await authority check and full bounded/alias/hard-link
preflight before publishing through the original guarded parent manager. No existing
project/user data is copied or relocated. Added missing/oversized/hard-link preflight
cases; updated result-only synthetic fixtures to produce real staged bytes. Related
50pass11.89s; Ruffpass. Existing trusted template diagnostics retained, native/build
verification still unavailable. Final full rerun log named above; do not infer pass.

## Final source verification checkpoint

Final full isolated backend1304passed/0failed90.27s, one existing AnyIO rewrite
warning; current Ruffpass. Frontend245passed/35files23.91s; strictTS/Vite1601modules
532ms; packaging20passed12.86s; offline native launcher1passed. No production source
changed after the green full run.369 selected source/test/build files recorded in
docs/ADEX-FOUNDATION-SOURCE-2026-10-29.json, fingerprint
3c190f5b1d3c17e5e17e89da49c3f982d406d53afc376838a1d9d5002b8d8cf1.
Current report:docs/ADEX-FOUNDATION-VERIFICATION-2026-10-29.md. All prior red snapshots
are retained as diagnosis history, not current failures or acceptance evidence.

Tasks0–7 source/isolated boundaries are implemented. Public voice/account/microphone,
real owner/non-owner/replay and rendered browser/viewport gates remain unchecked.
No installer/EXE distribution was rebuilt, and no full enterprise/Virtual Office/
department/financial workflow is declared shipped. Private runtime/settings/data
and all dirty Antigravity work preserved; no reset/stage/commit/push.
