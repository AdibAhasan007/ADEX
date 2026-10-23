# AI Agent 3D Particle Morphing: Reference Pack

The reference video is a continuous animation, NOT a set of still images for the UI.
The storyboard and numbered JPG files show time-ordered keyframes sampled from that video.
Do NOT render any image in this folder inside the app. These are design references only.

## Intended three visual modes
- CORE: preserve the EXISTING working CORE mode animation in the actual app. The video core is an example of a blue particle sphere; do not replace the user's working ring unless requested.
- FEMALE: preserve the existing moving particle-based holographic avatar. Update only its facial geometry / point distribution to resemble `female_face_identity_reference.jpg`, especially eye/brow shape, oval face, soft facial proportions, side-swept updo hairstyle, and gentle expression. Do not display or texture-map the original photo.
- MALE: preserve the existing live 3D particle male avatar and animation.

## Motion sequence in storyboard
01 1.5s  - Idle particle sphere with slight turbulence and shimmering.
02 3.0s  - Core particles redistribute; nonrigid silhouette emerges.
03 4.5s  - Face and shoulder particle geometry assembles with swirling motion.
04 7.5s  - Female hologram complete, continuously animated in place.
05 10.5s - Female particles disassemble and swirl toward male silhouette.
06 12.0s - Male facial form emerges from the particle cloud.
07 15.0s - Male hologram complete; particles continue moving.
08 19.5s - Male avatar dissolves back toward central spherical form.
09 22.0s - Return to core.

## Implementation guardrails
1. First inspect and preserve working animation component, particle shaders, render loop and voice state logic.
2. Keep or upgrade real 3D geometry: mesh/point-cloud face, GPU particles, point positions, velocities, shader-based motion.
3. Preserve morph paths, glows, audio-responsive changes, and idle/listening/thinking/speaking states.
4. DO NOT implement <img>, CSS background-image, an unanimated texture, an image sequence, or a video player as the avatar.
5. A single face photo is only a 2D reference: the 3D likeness will necessarily be approximate. Make best use of facial proportions and hairstyle.
6. Validate actual movement by checking two captures of the app 1 second apart in the same mode. If screenshots are pixel-identical aside from UI clocks, the animation is broken.
7. Do not ship these reference images to production or use them in frontend imports.
