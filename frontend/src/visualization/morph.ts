/** The CPU sampler and the vertex shader use the same path, including its swirl. */
export const DEFAULT_MORPH_DURATION_MS = 1200;

export interface MorphField {
  scatter: Float32Array;
  twist: Float32Array;
}

export interface ParticleMorph {
  from: Float32Array;
  to: Float32Array;
  field: MorphField;
  startedAt: number;
  durationMs: number;
}

export function normalizeMorphDuration(
  value = DEFAULT_MORPH_DURATION_MS,
): number {
  return Number.isFinite(value)
    ? Math.max(0, Math.min(10000, value))
    : DEFAULT_MORPH_DURATION_MS;
}

export function morphProgress(
  now: number,
  startedAt: number,
  durationMs: number,
): number {
  if (durationMs <= 0) return 1;
  return Math.max(0, Math.min(1, (now - startedAt) / durationMs));
}

export function easeMorph(progress: number): number {
  const value = Math.max(0, Math.min(1, progress));
  return value * value * (3 - 2 * value);
}

/** Generated once; there is no random work, allocation, or particle upload per frame. */
export function createMorphField(count: number): MorphField {
  const scatter = new Float32Array(count * 3);
  const twist = new Float32Array(count);
  let seed = 0x41d17;
  const random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let index = 0; index < count; index++) {
    const angle = random() * Math.PI * 2;
    const vertical = random() * 2 - 1;
    const radius = 0.45 + random() * 0.85;
    const planar = Math.sqrt(1 - vertical * vertical) * radius;
    scatter[index * 3] = Math.cos(angle) * planar;
    scatter[index * 3 + 1] = vertical * radius * 0.65;
    scatter[index * 3 + 2] = Math.sin(angle) * planar;
    twist[index] = (0.7 + random() * 1.15) * (index % 2 ? 1 : -1);
  }
  return { scatter, twist };
}

/** Writes into a caller-owned buffer. Used at retarget time, never in the frame loop. */
export function sampleParticleMorph(
  from: Float32Array,
  to: Float32Array,
  field: MorphField,
  progress: number,
  output: Float32Array,
  motion = true,
): void {
  if (
    from.length !== to.length ||
    output.length !== from.length ||
    field.scatter.length !== from.length ||
    field.twist.length * 3 !== from.length
  ) {
    throw new RangeError("Particle morph buffers must have matching lengths.");
  }
  if (progress <= 0) {
    output.set(from);
    return;
  }
  if (progress >= 1) {
    output.set(to);
    return;
  }
  const eased = easeMorph(progress);
  const envelope = motion ? Math.sin(Math.PI * progress) : 0;
  for (let index = 0; index < field.twist.length; index++) {
    const offset = index * 3;
    const x = from[offset] + (to[offset] - from[offset]) * eased;
    const y = from[offset + 1] + (to[offset + 1] - from[offset + 1]) * eased;
    const z = from[offset + 2] + (to[offset + 2] - from[offset + 2]) * eased;
    const angle = envelope * (1.6 + 0.55 * y + 0.15 * field.twist[index]);
    const cosine = Math.cos(angle);
    const sine = Math.sin(angle);
    output[offset] =
      x * cosine -
      z * sine +
      envelope *
        (0.35 * field.scatter[offset] +
          0.35 * Math.sin(2.4 * y + Math.PI * progress));
    output[offset + 1] =
      y +
      envelope *
        (0.35 * field.scatter[offset + 1] +
          0.12 * Math.sin(2 * x + Math.PI * progress));
    output[offset + 2] =
      x * sine +
      z * cosine +
      envelope *
        (0.35 * field.scatter[offset + 2] +
          0.35 * Math.cos(2.4 * y + Math.PI * progress));
  }
}

/** Snapshot the same interpolated, twisted surface normals before a rapid retarget. */
export function sampleParticleNormals(
  from: Float32Array,
  to: Float32Array,
  fromPositions: Float32Array,
  toPositions: Float32Array,
  field: MorphField,
  progress: number,
  output: Float32Array,
  motion = true,
): void {
  if (
    from.length !== to.length ||
    output.length !== from.length ||
    fromPositions.length !== from.length ||
    toPositions.length !== from.length ||
    field.twist.length * 3 !== from.length
  )
    throw new RangeError("Normal morph buffers must have matching lengths.");
  const eased = easeMorph(progress);
  const envelope =
    motion && progress > 0 && progress < 1 ? Math.sin(Math.PI * progress) : 0;
  for (let index = 0; index < field.twist.length; index++) {
    const offset = index * 3;
    const yPosition =
      fromPositions[offset + 1] +
      (toPositions[offset + 1] - fromPositions[offset + 1]) * eased;
    const angle =
      envelope * (1.6 + 0.55 * yPosition + 0.15 * field.twist[index]);
    let x = from[offset] + (to[offset] - from[offset]) * eased;
    let y = from[offset + 1] + (to[offset + 1] - from[offset + 1]) * eased;
    let z = from[offset + 2] + (to[offset + 2] - from[offset + 2]) * eased;
    let length = Math.hypot(x, y, z);
    if (length < 1e-5) {
      const fallback = eased < 0.5 ? from : to;
      x = fallback[offset];
      y = fallback[offset + 1];
      z = fallback[offset + 2];
      length = Math.hypot(x, y, z) || 1;
    }
    const cosine = Math.cos(angle);
    const sine = Math.sin(angle);
    output[offset] = (x * cosine - z * sine) / length;
    output[offset + 1] = y / length;
    output[offset + 2] = (x * sine + z * cosine) / length;
  }
}

/** A rapid switch starts at the evaluated position, even in the middle of dispersion. */
export function retargetParticleMorph(
  transition: ParticleMorph,
  target: Float32Array,
  now: number,
  currentBuffer: Float32Array,
  motion = true,
): ParticleMorph {
  sampleParticleMorph(
    transition.from,
    transition.to,
    transition.field,
    morphProgress(now, transition.startedAt, transition.durationMs),
    currentBuffer,
    motion,
  );
  return { ...transition, from: currentBuffer, to: target, startedAt: now };
}
