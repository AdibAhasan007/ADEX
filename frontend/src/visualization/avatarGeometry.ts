import { FEMALE_BUST, MALE_BUST, type BustMeshData } from "./data/humanBust";
import { sampleHair } from "./hairGeometry";

export type VisualMode = "core" | "female" | "male";

export interface ParticleShape {
  positions: Float32Array;
  normals: Float32Array;
  colors: Float32Array;
  /** Continuous spatial mouth-light mask. No phoneme or lip-motion estimation. */
  regions: Float32Array;
  sizes: Float32Array;
  /** 0 anatomical surface, 1 luminous hair strands. */
  surfaces: Float32Array;
}

type Point = [number, number, number];
const TAU = Math.PI * 2;

function fract(value: number) {
  return value - Math.floor(value);
}

/** An independent stream per index preserves quality-level prefixes and correspondence. */
function randomAt(index: number) {
  let seed = (0x51f15e5d ^ Math.imul(index + 1, 0x9e3779b1)) >>> 0;
  return () => {
    seed += 0x6d2b79f5;
    let value = seed;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function unit(x: number, y: number, z: number): Point {
  const length = Math.hypot(x, y, z);
  return length > 1e-8 ? [x / length, y / length, z / length] : [0, 0, 1];
}

function triangleWeight(mesh: BustMeshData, offset: number) {
  const a = mesh.triangles[offset] * 3;
  const b = mesh.triangles[offset + 1] * 3;
  const c = mesh.triangles[offset + 2] * 3;
  const p = mesh.positions;
  const ab = [p[b] - p[a], p[b + 1] - p[a + 1], p[b + 2] - p[a + 2]];
  const ac = [p[c] - p[a], p[c + 1] - p[a + 1], p[c + 2] - p[a + 2]];
  const area = Math.hypot(
    ab[1] * ac[2] - ab[2] * ac[1],
    ab[2] * ac[0] - ab[0] * ac[2],
    ab[0] * ac[1] - ab[1] * ac[0],
  );
  const y = (p[a + 1] + p[b + 1] + p[c + 1]) / 3;
  const z = (p[a + 2] + p[b + 2] + p[c + 2]) / 3;
  // Area sampling keeps a continuous surface, with extra resolution on facial planes.
  // No points are assigned to drawn eye, nostril, brow or lip outlines.
  const density =
    y > -0.48 && y < 1.2 && z > 0.28 ? 3.8 : y > -0.48 ? 0.7 : 0.9;
  return area * density;
}

let surfaceDistribution: Float64Array | undefined;
function distribution() {
  if (surfaceDistribution) return surfaceDistribution;
  const weights = new Float64Array(FEMALE_BUST.triangles.length / 3);
  let sum = 0;
  for (let i = 0; i < weights.length; i++) {
    sum +=
      (triangleWeight(FEMALE_BUST, i * 3) + triangleWeight(MALE_BUST, i * 3)) /
      2;
    weights[i] = sum;
  }
  for (let i = 0; i < weights.length; i++) weights[i] /= sum;
  surfaceDistribution = weights;
  return weights;
}

function surfacePoint(mesh: BustMeshData, u: number, v: number, w: number) {
  const cdf = distribution();
  let low = 0;
  let high = cdf.length - 1;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if (u > cdf[middle]) low = middle + 1;
    else high = middle;
  }
  const root = Math.sqrt(v);
  const barycentric = [1 - root, root * (1 - w), root * w];
  const point: Point = [0, 0, 0];
  const normal: Point = [0, 0, 0];
  for (let corner = 0; corner < 3; corner++) {
    const index = mesh.triangles[low * 3 + corner] * 3;
    for (let axis = 0; axis < 3; axis++) {
      point[axis] += mesh.positions[index + axis] * barycentric[corner];
      normal[axis] += mesh.normals[index + axis] * barycentric[corner];
    }
  }
  return { point, normal: unit(...normal) };
}

function corePoint(selector: number, u: number, v: number, w: number): Point {
  const angle = TAU * u;
  if (selector < 0.72) {
    const radius = 1.105 + (v - 0.5) * 0.055 + 0.012 * Math.sin(angle * 12);
    return [
      radius * Math.cos(angle),
      radius * Math.sin(angle),
      0.055 * Math.sin(angle * 3) + (w - 0.5) * 0.07,
    ];
  }
  const z = (v * 2 - 1) * 1.035;
  const radius = Math.sqrt(Math.max(0, 1.035 ** 2 - z ** 2));
  return [radius * Math.cos(angle), radius * Math.sin(angle), z];
}

/** Small curved ocular surfaces fill the mesh sockets; iris/pupil color is volumetric data. */
function eyePoint(u: number, v: number, mode: VisualMode = "female") {
  const side = u < 0.5 ? -1 : 1;
  const across = fract(u * 2);
  let x = (across * 2 - 1) * 0.135;
  let y = (v * 2 - 1) * 0.048 * Math.sin(across * Math.PI);
  if (mode === "female") {
    // Almond eye shape: subtle upward tilt towards the temple
    const wingedLift = (across - 0.45) * 0.018;
    y += wingedLift;
  }
  const depth = Math.sqrt(Math.max(0.001, 0.145 ** 2 - x ** 2 - y ** 2));
  const radius = Math.hypot(x, y);
  const pigment: Point =
    radius < 0.027
      ? [0.018, 0.04, 0.07]
      : radius < 0.061
        ? [0.12, 0.5, 0.78]
        : [0.64, 0.79, 0.9];
  return {
    point: [side * 0.285 + x, 0.65 + y, 0.58 + depth] as Point,
    normal: unit(x, y, depth),
    pigment,
  };
}

/**
 * Sculpt the female bust particle distribution to match the facial proportions
 * and features of female_face_identity_reference.jpg:
 * - Slender, tapered feminine oval jawline and delicate rounded chin
 * - High, soft rounded cheekbones
 * - Slender, refined nasal bridge and neat tip
 * - Defined lips with cupid's bow and gentle warm expression
 */
function applyFemaleIdentity(
  point: Point,
  normal: Point,
): { point: Point; normal: Point } {
  let [x, y, z] = point;
  // Front facial planes
  if (z > 0.15 && y > -0.45 && y < 1.25) {
    // 1. Oval face contour with tapered feminine jawline
    if (y < 0.35 && y > -0.32) {
      const jawProgress = Math.max(0, Math.min(1, (0.35 - y) / 0.55));
      const taper =
        1.0 -
        jawProgress * 0.11 * Math.exp(-(((Math.abs(x) - 0.32) / 0.22) ** 2));
      x *= taper;
    }

    // 2. Delicate rounded chin
    const chin = Math.exp(-((x / 0.13) ** 2 + ((y + 0.2) / 0.08) ** 2));
    z += chin * 0.018;

    // 3. High, soft cheekbones
    const cheek = Math.exp(
      -(((Math.abs(x) - 0.32) / 0.12) ** 2 + ((y - 0.42) / 0.13) ** 2),
    );
    z += cheek * 0.022;

    // 4. Slender, refined nasal bridge and tip
    if (Math.abs(x) < 0.14 && y > 0.18 && y < 0.68) {
      const bridge = Math.exp(-((x / 0.09) ** 2 + ((y - 0.44) / 0.16) ** 2));
      x *= 1.0 - bridge * 0.12;
      const tip = Math.exp(-((x / 0.07) ** 2 + ((y - 0.26) / 0.065) ** 2));
      z += tip * 0.02;
    }

    // 5. Defined lips with cupid's bow and subtle gentle upturn
    const cornerSmile = Math.exp(
      -(((Math.abs(x) - 0.17) / 0.07) ** 2 + ((y - 0.01) / 0.045) ** 2),
    );
    y += cornerSmile * 0.012;
    z += cornerSmile * 0.008;

    const cupid = Math.exp(-((x / 0.06) ** 2 + ((y - 0.045) / 0.025) ** 2));
    y += cupid * 0.008;
  }
  return { point: [x, y, z], normal: unit(...normal) };
}

function facialPigment(
  point: Point,
  mode: "female" | "male",
  variation: number,
): Point {
  const [x, y, z] = point;
  if (z < 0.4) return [variation * 0.9, variation * 0.96, variation];
  const lipY = mode === "female" ? 0.005 : -0.085;
  const lips = Math.exp(-((x / 0.21) ** 6 + ((y - lipY) / 0.055) ** 2));
  const browY =
    mode === "female"
      ? 0.81 + 0.04 * Math.exp(-(((Math.abs(x) - 0.28) / 0.12) ** 2))
      : 0.8 + 0.035 * Math.exp(-(((Math.abs(x) - 0.26) / 0.13) ** 2));
  const brows = Math.exp(
    -(((Math.abs(x) - 0.28) / 0.17) ** 6 + ((y - browY) / 0.028) ** 2),
  );
  const shade = 1 - lips * 0.52 - brows * 0.65;
  return [variation * 0.9 * shade, variation * 0.96 * shade, variation * shade];
}

/** Cached local CC0 surface data is sampled into points; no solid model is rendered. */
export function createParticleShape(
  mode: VisualMode,
  count: number,
): ParticleShape {
  if (!Number.isSafeInteger(count) || count < 0)
    throw new RangeError("Particle count must be a non-negative safe integer");
  const positions = new Float32Array(count * 3);
  const normals = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);
  const regions = new Float32Array(count);
  const sizes = new Float32Array(count);
  const surfaces = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const random = randomAt(i);
    const u = random();
    const v = random();
    const w = random();
    const selector = fract((i + 0.5) * 0.618033988749895);
    let point: Point;
    let normal: Point;
    if (mode === "core") {
      point = corePoint(selector, u, v, w);
      normal = unit(...point);
      colors.set([0.12 + random() * 0.2, 0.65 + random() * 0.2, 1], i * 3);
    } else {
      const hair = selector < 0.29;
      const eye = !hair && selector < 0.307;
      let sample = hair
        ? sampleHair(mode, u, v, w)
        : eye
          ? eyePoint(u, v, mode)
          : surfacePoint(mode === "female" ? FEMALE_BUST : MALE_BUST, u, v, w);
      if (mode === "female" && !hair && !eye) {
        sample = applyFemaleIdentity(sample.point, sample.normal);
      }
      ({ point, normal } = sample);
      surfaces[i] = hair ? 1 : 0;
      const variation = 0.82 + random() * 0.18;
      colors.set(
        hair
          ? [variation * 0.9, variation * 0.96, variation]
          : facialPigment(point, mode, variation),
        i * 3,
      );
      if (eye) colors.set(eyePoint(u, v, mode).pigment, i * 3);
      // Broad, smoothly tapered amplitude response on existing facial surface particles.
      if (!hair && point[2] > 0.48)
        regions[i] = Math.max(
          0,
          1 - (point[0] / 0.3) ** 2 - ((point[1] + 0.07) / 0.18) ** 2,
        );
    }
    positions.set(point, i * 3);
    normals.set(normal, i * 3);
    sizes[i] = 0.84 + random() * 0.26;
  }
  return { positions, normals, colors, regions, sizes, surfaces };
}
