import {
  BufferAttribute,
  BufferGeometry,
  Group,
  Mesh,
  ShaderMaterial,
  type IUniform,
} from "three";
import { FEMALE_BUST, MALE_BUST } from "./data/humanBust";

// Stable endpoint motion must match ParticleScene. No surface is drawn during a morph.
const vertexShader = /* glsl */ `
  uniform float uTime;
  uniform float uMotion;
  uniform float uCore;
  uniform float uActivity;
  uniform float uLevel;
  void main() {
    vec3 p = position;
    float avatar = 1.0 - uCore;
    float head = smoothstep(-0.65, 0.2, p.y);
    float yaw = (0.10 + sin(uTime * 0.24) * 0.055 * uMotion) * avatar * head;
    float cs = cos(yaw);
    float sn = sin(yaw);
    p.xz = vec2(p.x * cs - p.z * sn, p.x * sn + p.z * cs);
    p.y += sin(uTime * 1.22) * 0.011 * uMotion * avatar * (0.4 + head * 0.6);
    if (uActivity > 0.5 && uActivity < 1.5) {
      float waveRadius = length(vec2(p.x, (p.y - 0.45) * 0.85));
      float ripple = sin(waveRadius * 18.0 - uTime * 6.0) * uLevel * 0.009 * uMotion * avatar;
      vec3 surface = normalize(vec3(p.x * 0.7, (p.y - 0.45) * 0.35, max(0.25, p.z + 0.2)));
      p += surface * ripple;
    }
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
    // Bias away from the viewer: particles sampled on the surface must pass depth testing.
    gl_Position.z += 0.0003 * gl_Position.w;
  }
`;

/** Invisible depth occlusion only; all visible hologram color comes from particle passes. */
export class SurfaceDepth {
  readonly object = new Group();
  private readonly material: ShaderMaterial;
  private readonly meshes: Mesh<BufferGeometry, ShaderMaterial>[];
  private disposed = false;

  constructor(sharedUniforms: Record<string, IUniform>) {
    this.material = new ShaderMaterial({
      uniforms: sharedUniforms,
      vertexShader,
      fragmentShader: "void main() { gl_FragColor = vec4(0.0); }",
      colorWrite: false,
      depthWrite: true,
      depthTest: true,
      transparent: false,
    });
    this.meshes = [FEMALE_BUST, MALE_BUST].map((data) => {
      const geometry = new BufferGeometry();
      geometry.setAttribute("position", new BufferAttribute(data.positions, 3));
      geometry.setIndex(new BufferAttribute(data.triangles, 1));
      const mesh = new Mesh(geometry, this.material);
      mesh.renderOrder = -1;
      mesh.frustumCulled = false;
      mesh.visible = false;
      this.object.add(mesh);
      return mesh;
    });
    this.object.name = "avatar-surface-depth";
    this.object.renderOrder = -1;
    this.object.visible = false;
  }

  setMode(mode: "core" | "female" | "male", enabled: boolean): void {
    if (this.disposed) return;
    this.object.visible = enabled && mode !== "core";
    this.meshes[0].visible = mode === "female";
    this.meshes[1].visible = mode === "male";
  }

  restore(): void {
    if (this.disposed) return;
    this.material.needsUpdate = true;
    this.meshes.forEach(({ geometry }) => {
      geometry.getAttribute("position").needsUpdate = true;
      if (geometry.index) geometry.index.needsUpdate = true;
    });
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.object.visible = false;
    this.meshes.forEach(({ geometry }) => geometry.dispose());
    this.material.dispose();
    this.object.clear();
  }
}
