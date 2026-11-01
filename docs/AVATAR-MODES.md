# ADIX particle visualization modes

**Historical checkpoint:** subsequent Antigravity edits force Dashboard CORE, hide the selector
and add portrait PNG layers. Current behavior and remaining work are in
[the 23 October assessment](PROJECT-SCAN-2026-10-23.md); do not treat this guide as current UI acceptance.

Reference refinement verified · **23 October 2026 · Asia/Dhaka**. This extends the existing
React 19/TypeScript/Vite Dashboard. The assistant's broader acceptance status remains in
`PROJECT-SCAN-2026-10-21.md`; this unit changes frontend visuals only.

## Visual direction and scope

The supplied `Recording 2026-10-21 192930.mp4` (22.53s, 614×428) was inspected through a
contact sheet and individual frames. It guides particle dispersion, dark contrast, 3D depth
and blue/white highlights. The image supplied on 23 October
(`d8582598-92c3-4bdc-88f0-7e83a0ff8d1f.png`) further specifies natural female/male facial
shape, full wavy female hair and a swept male quiff. Original references remain at the user's
Desktop paths recorded in the handoff; they are not application assets or runtime dependencies.

CORE retains the original SVG/CSS `VoiceRing`. FEMALE and MALE now sample genuine anatomical
head/neck/upper-shoulder surfaces into luminous points, with original volumetric hair strands,
curved ocular particles, subtle brow/lip pigment, blue surface lighting and sparse additive glow.
The heads are generic artistic forms, **not exact reconstructions of the reference portraits**.
The visible avatar contains no solid-color human mesh, face texture or static image. An invisible
depth-only mesh prevents rear particles obscuring the settled face; it is disabled during morphs.
Projection rings beneath the bust are decorative CSS ellipses.

## Architecture and controls

`AgentVisualization` keeps CORE mounted and lazily creates one managed Three.js scene when
an avatar is requested. A keyboard-accessible CORE/FEMALE/MALE radio pill supports arrows,
Home and End. Selection persists in localStorage `adix.visual-mode.v1` with guarded failures.
It stays independent of shared lifecycle state, `voice_gender`, backend settings and TTS voice.
Development and source-mode origins have separate browser preferences.

The same point geometry and uniform objects drive a surface color pass and a sparse glow pass.
GPU shaders apply soft directional/rim lighting, moving light clusters, scintillation and small
idle yaw/breathing. No per-frame particle regeneration or CPU position uploads occur.
Stable human endpoints also render a local depth-only prepass (`colorWrite: false`). Its yaw,
breathing/listening displacement and timing uniforms match the particle scene.

Default transition is 1200ms, configurable through `transitionDurationMs` (0–10000ms).
Particles follow coherent height-dependent swirl and dispersion rather than opacity crossfade.
Rapid switches snapshot current **positions and normals** before retargeting; colors, material
weights and sizes continue from current values. Shape buffers and graphics resources are reused.

Existing microphone RMS/shared ring states drive listening. Response playback uses actual PCM
RMS from `audio/playbackMeter.ts` at ≤30Hz. Speaking modulates facial/mouth light without
inventing phoneme timing or moving lips. Thinking sends light waves through the surface.

Reduced motion combines app and OS settings, skips spatial travel and uses event-driven frames.
Hidden/offscreen/zero-size scenes pause. Drawing is capped near 60fps, DPR at 1.75 (1.25 on
low-power devices). Current budgets: **64,000 desktop / 16,000 narrow or low-power points**,
adapting toward 8,000 when frame intervals rise. Stable CORE draws at most 4,000 subtle points
and stops the extra continuous loop. Initial CORE does not load the Three/mesh chunk.
Shader/context errors expose the original ring; retry/restoration synchronize readiness and
visibility. Owned materials, geometry, observers, listeners and frames are disposed on unmount.

## Local assets and reproducibility

Bundled bust data derives only from MakeHuman's official CC0 graphical basemesh and adult
morph targets at commit `a8bc2d54ff0ac92e78ff71431b1023eda42bf482`. Each generic shape averages
three bundled target variants, aligns semantic eye centers, applies a common scale and crops to
head/upper shoulders. Both use shared topology: **4,563 vertices / 9,072 triangles**. Smooth
normals are computed before cropping. Body helpers and lower/internal body geometry are excluded.
No MakeHuman application code is copied or executed.

- Generated data: `frontend/src/visualization/data/humanBust.ts` (398,243 bytes).
- Exact source URLs, SHA256 hashes, conversion parameters: `frontend/public/avatars/SOURCES.json`.
- Full asset license: `frontend/public/avatars/MAKEHUMAN-LICENSE.md`.
- Official licensing explanation: [MakeHuman LICENSE.md](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/LICENSE.md).
- Original converter: `scripts/build_avatar_mesh.py`; uses Python standard library only.

Check existing cached sources and outputs with `.venv/Scripts/python.exe scripts/build_avatar_mesh.py
--check`. Rebuild by omitting `--check`. Missing setup assets are fetched only with explicit
`--download`; downloaded files must match pinned hashes. Runtime uses bundled local data, with
no fetch, external texture, model service, paid API or silent fallback.

## Fresh verification

| Check | Result on 23 October |
|---|---|
| `npm.cmd --prefix frontend test` | **136 passed, 23 files, exit 0** |
| `npm.cmd --prefix frontend run build` | TypeScript + Vite passed, 1601 modules; `dist` rebuilt |
| Prettier on changed visualization sources/tests/data/CSS | Passed |
| Ruff for backend and avatar converter | Passed; backend source unchanged |
| Converter `--check` | Mesh, manifest and full license reproduced from pinned cached sources |
| CORE→FEMALE→MALE→CORE | Real WebGL rendering and settled mode checked |
| Seven rapid selections | Settled in FEMALE, one canvas retained |
| Reload | FEMALE remained selected |
| 1440×1000 | 64,000 points; both human forms and preserved CORE inspected |
| 390×844 | 16,000 points; no horizontal overflow; selector bottom 632.67px, HUD top 640.67px |
| Desktop render-loop interval | Observed 16.91ms during QA; RAF/draw-loop measurement, not GPU profiling |
| Browser THREE/WebGL logs | No render/shader errors observed in checked logs |

Tests cover mesh topology/bounds/normals, deterministic surface/hair sampling and quality prefixes,
ocular/facial depth and mouth-light bounds, morph endpoints/normal continuity, rapid interruption,
state propagation, depth/glow resource reuse and disposal, context recovery/failure fallback,
reduced motion, frame capping, measured PCM RMS and keyboard/storage handling. Native renderer/audio
boundaries are mocked in JSDOM; real browser shader checks are separate. An independent numeric
CPU/GLSL equation check earlier in this refinement measured max continuity error 6.04e-8.

There is no configured ESLint script. Strict TypeScript, formatting and available tests were run.
Legacy JSDOM HTMLMediaElement play/pause “not implemented” messages remain; the full suite exits 0.
The lazy Three/mesh chunk is 915.20KB minified / 397.53KB gzip in this build. It loads on first
avatar use; no warning thresholds were changed. No benchmark under simultaneous local inference
or real GPU context-loss trial is claimed.

Backend 8765 was offline during browser QA. No microphone/camera was armed, enrollment changed,
real speech inference run or message sent. Listening/speaking propagation uses real application
state connections plus test fixtures; real owner-voice acceptance depends on the pending backend
repairs. Temporary viewport overrides are reset after QA.

## Evidence and files

Current screenshots: [CORE](evidence/avatar-reference/core-desktop.jpg),
[FEMALE](evidence/avatar-reference/female-desktop.jpg),
[MALE](evidence/avatar-reference/male-desktop.jpg),
[narrow FEMALE](evidence/avatar-reference/female-mobile.jpg).
Earlier v1 screenshots remain under `evidence/avatar-modes/` as history.

Primary modules: `components/AgentVisualization.tsx`, `visualization/avatarGeometry.ts`,
`hairGeometry.ts`, `ParticleScene.ts`, `SurfaceDepth.ts`, `morph.ts`, `visualization.css` and
`audio/playbackMeter.ts`. Three.js remains pinned at 0.186.1, matching types 0.186.0 (MIT).
The owner authorization, general Stop/cancellation and Bengali worker defects in the assessment
remain pending; this visualization unit does not repair them.
