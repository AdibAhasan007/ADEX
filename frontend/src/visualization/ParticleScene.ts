import {
  AdditiveBlending,
  NormalBlending,
  BufferAttribute,
  BufferGeometry,
  DynamicDrawUsage,
  PerspectiveCamera,
  Points,
  Scene,
  ShaderMaterial,
  WebGLRenderer,
} from "three";
import {
  createParticleShape,
  type ParticleShape,
  type VisualMode,
} from "./avatarGeometry";
import {
  createMorphField,
  easeMorph,
  morphProgress,
  normalizeMorphDuration,
  sampleParticleMorph,
  sampleParticleNormals,
} from "./morph";
import { SurfaceDepth } from "./SurfaceDepth";

const PARTICLE_COUNT = 96000;

export interface ParticleSceneOptions {
  mode: VisualMode;
  reducedMotion: boolean;
  durationMs?: number;
  /** 1 exposes the existing SVG core; 0 shows only the particle avatar. */
  onCoreVisibility?: (value: number) => void;
  onError?: (message: string) => void;
  /** Called after the first successfully drawn frame, including after context recovery. */
  onReady?: () => void;
}

// Keep the morph equation identical to sampleParticleMorph. All continuous motion is GPU work.
const vertexShader = /* glsl */ `
  attribute vec3 aTarget;
  attribute vec3 aFromNormal;
  attribute vec3 aTargetNormal;
  attribute vec3 aFromColor;
  attribute vec3 aTargetColor;
  attribute float aFromSize;
  attribute float aTargetSize;
  attribute float aFromRegion;
  attribute float aTargetRegion;
  attribute float aFromSurface;
  attribute float aTargetSurface;
  attribute vec3 aScatter;
  attribute float aTwist;
  uniform float uMorph;
  uniform float uMotion;
  uniform float uTime;
  uniform float uLevel;
  uniform float uActivity;
  uniform float uCore;
  uniform float uPixelRatio;
  uniform float uGlowPass;
  varying vec3 vColor;
  varying float vOpacity;
  varying float vHair;
  void main() {
    float eased = uMorph * uMorph * (3.0 - 2.0 * uMorph);
    float envelope = (uMorph > 0.0 && uMorph < 1.0) ? sin(3.14159265359 * uMorph) * uMotion : 0.0;
    vec3 base = mix(position, aTarget, eased);
    vec3 p = base;
    vec3 n = mix(aFromNormal, aTargetNormal, eased);
    if (length(n) < 0.00001) n = eased < 0.5 ? aFromNormal : aTargetNormal;
    n = normalize(n);
    float angle = envelope * (1.6 + 0.55 * base.y + 0.15 * aTwist);
    float cs = cos(angle);
    float sn = sin(angle);
    p = vec3(p.x * cs - p.z * sn, p.y, p.x * sn + p.z * cs);
    p += envelope * (0.35 * aScatter + vec3(0.35 * sin(2.4 * base.y + 3.14159265359 * uMorph), 0.12 * sin(2.0 * base.x + 3.14159265359 * uMorph), 0.35 * cos(2.4 * base.y + 3.14159265359 * uMorph)));
    n.xz = vec2(n.x * cs - n.z * sn, n.x * sn + n.z * cs);

    float avatar = 1.0 - uCore;
    float head = smoothstep(-0.65, 0.2, p.y);
    float yaw = (0.10 + sin(uTime * 0.24) * 0.055 * uMotion) * avatar * head;
    cs = cos(yaw);
    sn = sin(yaw);
    p.xz = vec2(p.x * cs - p.z * sn, p.x * sn + p.z * cs);
    n.xz = vec2(n.x * cs - n.z * sn, n.x * sn + n.z * cs);
    p.y += sin(uTime * 1.22) * 0.011 * uMotion * avatar * (0.4 + head * 0.6);

    if (uActivity > 0.5 && uActivity < 1.5) {
      float waveRadius = length(vec2(p.x, (p.y - 0.45) * 0.85));
      float ripple = sin(waveRadius * 18.0 - uTime * 6.0) * uLevel * 0.009 * uMotion * avatar;
      vec3 surface = normalize(vec3(p.x * 0.7, (p.y - 0.45) * 0.35, max(0.25, p.z + 0.2)));
      p += surface * ripple;
    }

    float face = smoothstep(-0.48, -0.1, p.y) * (1.0 - smoothstep(1.05, 1.55, p.y)) * smoothstep(0.22, 0.55, p.z);
    float mouth = mix(aFromRegion, aTargetRegion, eased);
    float hair = mix(aFromSurface, aTargetSurface, eased);
    float brightness = 1.12;
    if (uActivity > 0.5 && uActivity < 1.5) {
      brightness += uLevel * 0.78;
    } else if (uActivity > 1.5 && uActivity < 2.5) {
      // The measured level changes light only. This does not estimate phonemes or move lips.
      float shimmer = 0.72 + 0.28 * sin(uTime * 19.0 + p.x * 21.0) * uMotion;
      brightness += uLevel * (face * 0.85 + mouth * shimmer * 0.70);
    } else if (uActivity > 2.5 && uActivity < 3.5) {
      float wave = 0.5 + 0.5 * sin(p.y * 5.4 - uTime * 3.4 * uMotion);
      brightness += pow(wave, 9.0) * 0.55;
    }
    vec3 viewDirection = normalize(cameraPosition - p);
    float facing = dot(n, viewDirection);
    float key = max(0.0, dot(n, normalize(vec3(-0.55, 0.6, 1.0))));
    float fill = max(0.0, dot(n, normalize(vec3(0.8, 0.15, 0.45))));
    float rim = pow(1.0 - max(facing, 0.0), 3.0);
    vec3 lightA = vec3(-0.17 + 0.22 * sin(uTime * 0.32), 0.62 + 0.16 * cos(uTime * 0.23), 0.71);
    vec3 lightB = vec3(0.27 * cos(uTime * 0.27), -0.65 + 0.13 * sin(uTime * 0.31), 0.46);
    float clusterA = exp(-dot(p - lightA, p - lightA) / 0.12);
    float clusterB = exp(-dot(p - lightB, p - lightB) / 0.18);
    float highlights = clamp(pow(key, 7.0) * 0.22 + (clusterA + clusterB * 0.65) * key * 0.32, 0.0, 0.75);
    vec3 blue = mix(vec3(0.003, 0.025, 0.12), vec3(0.012, 0.17, 0.52), key * 0.85 + fill * 0.15);
    float stars = pow(max(0.0, sin(dot(base, vec3(137.0, 211.0, 173.0)))), 64.0);
    // Luminous facial highlight matching 04_female_idle.jpg starlight constellation
    float frontal = max(0.0, dot(n, normalize(vec3(0.0, 0.35, 1.0))));
    float faceShine = face * smoothstep(0.05, 0.75, facing) * (0.4 * pow(frontal, 4.0) + 0.6 * pow(key, 5.0));
    vec3 whiteStarlight = vec3(0.92, 0.98, 1.0);
    vec3 cyanGlow = vec3(0.14, 0.72, 1.0);
    vec3 hologram = mix(blue, cyanGlow, clamp(highlights * 1.5 + stars * 0.32, 0.0, 1.0));
    hologram = mix(hologram, whiteStarlight, clamp(faceShine * 1.35 + highlights * 0.75, 0.0, 0.94));
    hologram += rim * vec3(0.02, 0.14, 0.45);
    float strandLight = pow(0.5 + 0.5 * sin(p.y * 14.0 + p.x * 9.0 + uTime * 0.5 * uMotion), 10.0);
    vec3 hairLight = mix(vec3(0.025, 0.43, 1.0) * (0.85 + key * 0.4), vec3(0.72, 0.94, 1.0), strandLight * 0.6 + rim * 0.3);
    hologram = mix(hologram, hairLight, hair);
    float scintillation = 0.92 + 0.08 * sin(p.x * 137.0 + p.y * 211.0 + p.z * 173.0 + uTime * 1.4 * uMotion);
    vec3 color = mix(aFromColor, aTargetColor, eased) * mix(hologram * scintillation, vec3(1.0), uCore);
    if (uGlowPass > 0.5) color = mix(vec3(0.008, 0.22, 0.95), vec3(0.23, 0.65, 1.0), strandLight * 0.4) * scintillation;
    if (uActivity > 3.5) color = mix(color, vec3(1.0, 0.35, 0.3), 0.45);
    vColor = color * brightness;
    // Attenuate rear surfaces to reveal sockets/cheeks rather than see-through facial lines.
    float surfaceVisibility = mix(0.035, 1.08, smoothstep(-0.15, 0.4, facing));
    surfaceVisibility = mix(surfaceVisibility, 0.06 + 0.94 * smoothstep(-0.2, 0.7, facing), hair);
    float dissolveBase = smoothstep(-1.49, -1.05, p.y);
    // Over central facial features, keep Picture 2 face completely crystal clear and unobstructed
    float faceZone = smoothstep(-0.45, -0.05, p.y) * (1.0 - smoothstep(1.15, 1.48, p.y)) * smoothstep(0.08, 0.35, p.z) * (1.0 - smoothstep(0.38, 0.62, abs(p.x)));
    float faceClear = mix(1.0, 0.0, faceZone * avatar);
    vOpacity = mix(surfaceVisibility * dissolveBase * faceClear, 0.12, uCore);
    vOpacity *= mix(1.0, hair * 0.95 + stars * 0.12 * avatar, uGlowPass);
    vHair = hair;
    vec4 mvPosition = modelViewMatrix * vec4(p, 1.0);
    float size = mix(aFromSize, aTargetSize, eased);
    gl_PointSize = clamp(size * mix(mix(4.8, 2.2, hair) + faceShine * 0.8, 1.68, uCore) * uPixelRatio * (6.7 / max(1.0, -mvPosition.z)), 1.0, 5.5 * uPixelRatio);
    gl_Position = projectionMatrix * mvPosition;
  }
`;

const fragmentShader = /* glsl */ `
  varying vec3 vColor;
  varying float vOpacity;
  varying float vHair;
  void main() {
    vec2 center = gl_PointCoord - vec2(0.5);
    float radius = length(center) * 2.0;
    if (radius > 1.0) discard;
    float core = exp(-radius * radius * mix(2.7, 7.0, vHair));
    float halo = exp(-radius * radius * 2.8) * 0.12;
    float alpha = (core + halo) * vOpacity;
    if (alpha < 0.065) discard;
    gl_FragColor = vec4(vColor, alpha);
    #include <colorspace_fragment>
  }
`;

function activityCode(state: string): number {
  if (state === "listening" || state === "hearing") return 1;
  if (state === "speaking") return 2;
  if (state === "thinking" || state === "processing" || state === "working")
    return 3;
  if (state === "error" || state === "failed") return 4;
  return 0;
}

function interpolateBuffer(
  from: Float32Array,
  to: Float32Array,
  amount: number,
): void {
  for (let index = 0; index < from.length; index++)
    from[index] += (to[index] - from[index]) * amount;
}

/** One canvas/context for all modes; mode switches reuse its geometry and material. */
export class ParticleScene {
  private readonly host: HTMLElement;
  private readonly options: ParticleSceneOptions;
  private readonly scene = new Scene();
  private readonly camera = new PerspectiveCamera(36, 1, 0.1, 40);
  private readonly geometry = new BufferGeometry();
  private readonly field = createMorphField(PARTICLE_COUNT);
  private readonly shapes = new Map<VisualMode, ParticleShape>();
  private readonly fromPositions = new Float32Array(PARTICLE_COUNT * 3);
  private readonly targetPositions = new Float32Array(PARTICLE_COUNT * 3);
  private readonly fromNormals = new Float32Array(PARTICLE_COUNT * 3);
  private readonly targetNormals = new Float32Array(PARTICLE_COUNT * 3);
  private readonly fromColors = new Float32Array(PARTICLE_COUNT * 3);
  private readonly targetColors = new Float32Array(PARTICLE_COUNT * 3);
  private readonly fromSizes = new Float32Array(PARTICLE_COUNT);
  private readonly targetSizes = new Float32Array(PARTICLE_COUNT);
  private readonly fromRegions = new Float32Array(PARTICLE_COUNT);
  private readonly targetRegions = new Float32Array(PARTICLE_COUNT);
  private readonly fromSurfaces = new Float32Array(PARTICLE_COUNT);
  private readonly targetSurfaces = new Float32Array(PARTICLE_COUNT);
  private readonly material: ShaderMaterial;
  private readonly glowMaterial: ShaderMaterial;
  private readonly surfaceDepth: SurfaceDepth;
  private renderer: WebGLRenderer | null = null;
  private resizeObserver: ResizeObserver | null = null;
  private intersectionObserver: IntersectionObserver | null = null;
  private mode: VisualMode;
  private reducedMotion: boolean;
  private durationMs: number;
  private startedAt = 0;
  private transitioning = false;
  private fromCore = 1;
  private targetCore = 1;
  private reportedCore = -1;
  private targetLevel = 0;
  private activity = 0;
  private frame = 0;
  private lastFrameAt = 0;
  private averageFrameMs = 16.7;
  private frameSamples = 0;
  private adaptiveCount = PARTICLE_COUNT;
  private maximumCount = PARTICLE_COUNT;
  private inViewport = true;
  private hasSize = false;
  private contextLost = false;
  private awaitingReady = true;
  private disposed = false;
  private failed = false;
  private readonly lowPower: boolean;

  constructor(host: HTMLElement, options: ParticleSceneOptions) {
    this.host = host;
    this.options = options;
    this.mode = options.mode;
    this.reducedMotion = options.reducedMotion;
    this.durationMs = normalizeMorphDuration(options.durationMs);
    const memory = (navigator as Navigator & { deviceMemory?: number })
      .deviceMemory;
    this.lowPower =
      navigator.hardwareConcurrency <= 4 ||
      (memory !== undefined && memory <= 4);
    this.material = new ShaderMaterial({
      vertexShader,
      fragmentShader,
      transparent: true,
      depthWrite: false,
      depthTest: true,
      blending: NormalBlending,
      uniforms: {
        uMorph: { value: 1 },
        uMotion: { value: options.reducedMotion ? 0 : 1 },
        uTime: { value: 0 },
        uLevel: { value: 0 },
        uActivity: { value: 0 },
        uCore: { value: options.mode === "core" ? 1 : 0 },
        uPixelRatio: { value: 1 },
        uGlowPass: { value: 0 },
      },
    });
    // The same point buffers supply a sparse additive glow over the readable blue
    // surface. Uniform objects are shared, so both passes use exactly the same morph.
    this.glowMaterial = new ShaderMaterial({
      vertexShader,
      fragmentShader,
      transparent: true,
      depthWrite: false,
      depthTest: true,
      blending: AdditiveBlending,
      uniforms: { ...this.material.uniforms, uGlowPass: { value: 1 } },
    });
    this.surfaceDepth = new SurfaceDepth(this.material.uniforms);

    try {
      this.loadShape(this.shape(options.mode));
      this.fromPositions.set(this.targetPositions);
      this.fromNormals.set(this.targetNormals);
      this.fromColors.set(this.targetColors);
      this.fromSizes.set(this.targetSizes);
      this.fromRegions.set(this.targetRegions);
      this.fromSurfaces.set(this.targetSurfaces);
      this.fromCore = this.targetCore;
      this.addAttribute("position", this.fromPositions, 3);
      this.addAttribute("aTarget", this.targetPositions, 3);
      this.addAttribute("aFromNormal", this.fromNormals, 3);
      this.addAttribute("aTargetNormal", this.targetNormals, 3);
      this.addAttribute("aFromColor", this.fromColors, 3);
      this.addAttribute("aTargetColor", this.targetColors, 3);
      this.addAttribute("aFromSize", this.fromSizes, 1);
      this.addAttribute("aTargetSize", this.targetSizes, 1);
      this.addAttribute("aFromRegion", this.fromRegions, 1);
      this.addAttribute("aTargetRegion", this.targetRegions, 1);
      this.addAttribute("aFromSurface", this.fromSurfaces, 1);
      this.addAttribute("aTargetSurface", this.targetSurfaces, 1);
      this.geometry.setAttribute(
        "aScatter",
        new BufferAttribute(this.field.scatter, 3),
      );
      this.geometry.setAttribute(
        "aTwist",
        new BufferAttribute(this.field.twist, 1),
      );
      const points = new Points(this.geometry, this.material);
      points.frustumCulled = false;
      this.scene.add(points);
      const glow = new Points(this.geometry, this.glowMaterial);
      glow.frustumCulled = false;
      glow.renderOrder = 1;
      this.scene.add(glow);
      this.scene.add(this.surfaceDepth.object);
      this.renderer = new WebGLRenderer({
        alpha: true,
        antialias: false,
        powerPreference: "low-power",
        depth: true,
      });
      this.renderer.debug.onShaderError = () =>
        this.fail(
          "The 3D particle shader is unsupported. The CORE visualization is still available.",
        );
      this.renderer.setClearColor(0x000000, 0);
      this.renderer.domElement.setAttribute("aria-hidden", "true");
      this.renderer.domElement.className = "adix-particle-canvas";
      Object.assign(this.renderer.domElement.style, {
        width: "100%",
        height: "100%",
        display: "block",
        pointerEvents: "none",
      });
      this.renderer.domElement.addEventListener(
        "webglcontextlost",
        this.onContextLost,
      );
      this.renderer.domElement.addEventListener(
        "webglcontextrestored",
        this.onContextRestored,
      );
      this.host.appendChild(this.renderer.domElement);
      document.addEventListener("visibilitychange", this.onVisibilityChange);
      window.addEventListener("resize", this.resize);
      if (typeof ResizeObserver !== "undefined") {
        this.resizeObserver = new ResizeObserver(this.resize);
        this.resizeObserver.observe(host);
      }
      if (typeof IntersectionObserver !== "undefined") {
        this.intersectionObserver = new IntersectionObserver((entries) => {
          this.inViewport = entries[0]?.isIntersecting ?? true;
          this.refreshLoop();
        });
        this.intersectionObserver.observe(host);
      }
      this.reportCore(this.targetCore);
      this.resize();
    } catch {
      this.fail(
        "3D particles are unavailable on this device. The CORE visualization is still available.",
      );
    }
  }

  setMode(mode: VisualMode): void {
    if (this.disposed || this.failed || mode === this.mode) return;
    const now = performance.now();
    const progress = this.progress(now);
    sampleParticleNormals(
      this.fromNormals,
      this.targetNormals,
      this.fromPositions,
      this.targetPositions,
      this.field,
      progress,
      this.fromNormals,
      !this.reducedMotion,
    );
    // Evaluate exactly the same dispersion as the GPU before replacing either endpoint.
    sampleParticleMorph(
      this.fromPositions,
      this.targetPositions,
      this.field,
      progress,
      this.fromPositions,
      !this.reducedMotion,
    );
    const eased = easeMorph(progress);
    interpolateBuffer(this.fromColors, this.targetColors, eased);
    interpolateBuffer(this.fromSizes, this.targetSizes, eased);
    interpolateBuffer(this.fromRegions, this.targetRegions, eased);
    interpolateBuffer(this.fromSurfaces, this.targetSurfaces, eased);
    this.fromCore += (this.targetCore - this.fromCore) * eased;
    this.mode = mode;
    this.loadShape(this.shape(mode));
    this.startedAt = now;
    this.transitioning = !this.reducedMotion && this.durationMs > 0;
    this.surfaceDepth.setMode(mode, !this.transitioning);
    this.material.uniforms.uMorph.value = this.transitioning ? 0 : 1;
    this.updateAttributes();
    this.updateDrawRange();
    if (!this.transitioning && !this.contextLost)
      this.reportCore(this.targetCore);
    this.scheduleFrame();
  }

  setActivity(state: string, level: number): void {
    if (this.disposed || this.failed) return;
    const nextActivity = activityCode(state);
    const nextLevel = Number.isFinite(level)
      ? Math.max(0, Math.min(1, level))
      : 0;
    if (
      nextActivity === this.activity &&
      Math.abs(nextLevel - this.targetLevel) < 0.001
    )
      return;
    this.activity = nextActivity;
    this.targetLevel = nextActivity === 1 || nextActivity === 2 ? nextLevel : 0;
    this.material.uniforms.uActivity.value = nextActivity;
    this.scheduleFrame();
  }

  setReducedMotion(value: boolean): void {
    if (this.disposed || this.failed || value === this.reducedMotion) return;
    this.reducedMotion = value;
    this.material.uniforms.uMotion.value = value ? 0 : 1;
    if (value) {
      this.transitioning = false;
      this.material.uniforms.uMorph.value = 1;
      if (!this.contextLost) this.reportCore(this.targetCore);
    }
    this.refreshLoop();
  }

  setDuration(durationMs: number): void {
    const progress = this.progress(performance.now());
    this.durationMs = normalizeMorphDuration(durationMs);
    if (this.transitioning) {
      this.startedAt = performance.now() - progress * this.durationMs;
      if (this.durationMs === 0) this.transitioning = false;
      this.scheduleFrame();
    }
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.stopFrame();
    this.resizeObserver?.disconnect();
    this.intersectionObserver?.disconnect();
    document.removeEventListener("visibilitychange", this.onVisibilityChange);
    window.removeEventListener("resize", this.resize);
    const canvas = this.renderer?.domElement;
    canvas?.removeEventListener("webglcontextlost", this.onContextLost);
    canvas?.removeEventListener("webglcontextrestored", this.onContextRestored);
    this.geometry.dispose();
    this.material.dispose();
    this.glowMaterial.dispose();
    this.surfaceDepth.dispose();
    this.scene.clear();
    this.renderer?.dispose();
    this.renderer?.forceContextLoss();
    canvas?.remove();
    this.renderer = null;
    this.shapes.clear();
  }

  private shape(mode: VisualMode): ParticleShape {
    let shape = this.shapes.get(mode);
    if (!shape) {
      shape = createParticleShape(mode, PARTICLE_COUNT);
      this.shapes.set(mode, shape);
    }
    return shape;
  }

  private loadShape(shape: ParticleShape): void {
    this.targetPositions.set(shape.positions);
    this.targetNormals.set(shape.normals);
    this.targetColors.set(shape.colors);
    this.targetSizes.set(shape.sizes);
    this.targetRegions.set(shape.regions);
    this.targetSurfaces.set(shape.surfaces);
    this.targetCore = this.mode === "core" ? 1 : 0;
  }

  private addAttribute(name: string, values: Float32Array, size: number): void {
    this.geometry.setAttribute(
      name,
      new BufferAttribute(values, size).setUsage(DynamicDrawUsage),
    );
  }

  private updateAttributes(): void {
    for (const name of [
      "position",
      "aTarget",
      "aFromNormal",
      "aTargetNormal",
      "aFromColor",
      "aTargetColor",
      "aFromSize",
      "aTargetSize",
      "aFromRegion",
      "aTargetRegion",
      "aFromSurface",
      "aTargetSurface",
    ]) {
      this.geometry.getAttribute(name).needsUpdate = true;
    }
  }

  private progress(now: number): number {
    return this.transitioning
      ? morphProgress(now, this.startedAt, this.durationMs)
      : 1;
  }

  private reportCore(value: number): void {
    this.material.uniforms.uCore.value = value;
    if (
      Math.abs(this.reportedCore - value) > 0.001 ||
      value === 0 ||
      value === 1
    ) {
      if (this.reportedCore === value) return;
      this.reportedCore = value;
      this.options.onCoreVisibility?.(value);
    }
  }

  private resize = (): void => {
    if (!this.renderer || this.disposed) return;
    const width = this.host.clientWidth;
    const height = this.host.clientHeight;
    this.hasSize = width > 0 && height > 0;
    if (!this.hasSize) {
      this.stopFrame();
      return;
    }
    const ratio = Math.min(
      window.devicePixelRatio || 1,
      this.lowPower ? 1.25 : 1.75,
    );
    this.renderer.setPixelRatio(ratio);
    this.renderer.setSize(width, height, false);
    this.material.uniforms.uPixelRatio.value = ratio;
    this.camera.aspect = width / height;
    const tangent = Math.tan((36 * Math.PI) / 360);
    this.camera.position.set(
      0,
      0.04,
      Math.max(1.85 / tangent, 1.9 / (tangent * this.camera.aspect)) + 0.55,
    );
    this.camera.lookAt(0, 0.04, 0);
    this.camera.updateProjectionMatrix();
    this.maximumCount =
      this.lowPower || window.innerWidth < 600 ? 16000 : PARTICLE_COUNT;
    this.adaptiveCount = Math.min(this.adaptiveCount, this.maximumCount);
    this.updateDrawRange();
    this.scheduleFrame();
  };

  private onVisibilityChange = (): void => this.refreshLoop();

  private onContextLost = (event: Event): void => {
    event.preventDefault();
    this.contextLost = true;
    this.awaitingReady = true;
    this.stopFrame();
    this.options.onError?.(
      "The 3D graphics context was lost. CORE is available while graphics recover.",
    );
  };

  private onContextRestored = (): void => {
    if (this.disposed) return;
    this.contextLost = false;
    this.awaitingReady = true;
    this.reportedCore = -1;
    this.updateAttributes();
    this.geometry.getAttribute("aScatter").needsUpdate = true;
    this.geometry.getAttribute("aTwist").needsUpdate = true;
    this.material.needsUpdate = true;
    this.glowMaterial.needsUpdate = true;
    this.surfaceDepth.restore();
    this.resize();
  };

  private canRender(): boolean {
    return (
      !this.disposed &&
      !this.failed &&
      !this.contextLost &&
      !!this.renderer &&
      this.hasSize &&
      this.inViewport &&
      !document.hidden
    );
  }

  private refreshLoop(): void {
    this.stopFrame();
    this.lastFrameAt = 0;
    this.scheduleFrame();
  }

  private stopFrame(): void {
    if (this.frame) cancelAnimationFrame(this.frame);
    this.frame = 0;
  }

  private scheduleFrame(): void {
    if (!this.frame && this.canRender())
      this.frame = requestAnimationFrame(this.render);
  }

  private render = (now: number): void => {
    this.frame = 0;
    if (!this.canRender() || !this.renderer) return;
    // High-refresh laptop panels can deliver 144–240 callbacks/s; drawing at most
    // approximately 60fps avoids needlessly competing with local AI for GPU time.
    if (
      !this.reducedMotion &&
      this.lastFrameAt > 0 &&
      now - this.lastFrameAt < 16
    ) {
      this.scheduleFrame();
      return;
    }
    const elapsed = this.lastFrameAt
      ? Math.min(100, now - this.lastFrameAt)
      : 16.7;
    this.lastFrameAt = now;
    const progress = this.progress(now);
    if (progress >= 1 && this.transitioning) {
      this.transitioning = false;
      this.updateDrawRange();
    }
    this.material.uniforms.uMorph.value = progress;
    this.material.uniforms.uTime.value = this.reducedMotion ? 0 : now / 1000;
    const oldLevel = this.material.uniforms.uLevel.value as number;
    this.material.uniforms.uLevel.value = this.reducedMotion
      ? this.targetLevel
      : oldLevel +
        (this.targetLevel - oldLevel) * (1 - Math.exp(-elapsed / 85));
    this.reportCore(
      this.fromCore + (this.targetCore - this.fromCore) * easeMorph(progress),
    );
    this.surfaceDepth.setMode(this.mode, !this.transitioning);
    try {
      this.renderer.render(this.scene, this.camera);
    } catch {
      this.fail(
        "3D rendering stopped. The CORE visualization is still available.",
      );
      return;
    }
    if (this.failed || this.disposed || this.contextLost) return;
    if (this.awaitingReady) {
      this.awaitingReady = false;
      this.options.onReady?.();
    }
    if (!this.reducedMotion) {
      this.adaptQuality(elapsed);
      const settling =
        Math.abs(this.material.uniforms.uLevel.value - this.targetLevel) >
        0.002;
      if (this.transitioning || this.mode !== "core" || settling)
        this.scheduleFrame();
    }
  };

  private adaptQuality(elapsed: number): void {
    this.averageFrameMs += (elapsed - this.averageFrameMs) * 0.05;
    if (++this.frameSamples < 90) return;
    this.frameSamples = 0;
    if (this.renderer)
      this.renderer.domElement.dataset.frameTimeMs =
        this.averageFrameMs.toFixed(2);
    if (this.averageFrameMs > 27) {
      this.adaptiveCount = Math.max(8000, this.adaptiveCount - 4000);
    } else if (this.averageFrameMs < 18.5) {
      this.adaptiveCount = Math.min(
        this.maximumCount,
        this.adaptiveCount + 500,
      );
    }
    this.updateDrawRange();
  }

  private updateDrawRange(): void {
    this.geometry.setDrawRange(
      0,
      this.mode === "core" && !this.transitioning
        ? Math.min(4000, this.adaptiveCount)
        : this.adaptiveCount,
    );
    if (this.renderer) {
      this.renderer.domElement.dataset.particleCount = String(
        this.geometry.drawRange.count,
      );
      this.renderer.domElement.dataset.visualMode = this.mode;
      this.renderer.domElement.dataset.morphing = String(this.transitioning);
    }
  }

  private fail(message: string): void {
    this.failed = true;
    this.stopFrame();
    if (this.renderer) this.renderer.domElement.style.visibility = "hidden";
    this.reportCore(1);
    this.options.onError?.(message);
  }
}
