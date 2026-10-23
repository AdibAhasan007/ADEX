import { describe, expect, it } from "vitest";
import {
  createMorphField,
  easeMorph,
  morphProgress,
  normalizeMorphDuration,
  retargetParticleMorph,
  sampleParticleMorph,
  sampleParticleNormals,
  type ParticleMorph,
} from "../src/visualization/morph";

const a = new Float32Array([1, 0, 0.5, -1, 0.5, 0]);
const b = new Float32Array([0, 1, -0.5, 1, -0.5, 1]);
const c = new Float32Array([-0.5, 2, 0, 0.25, -1, -1]);

describe("particle morph paths", () => {
  it("has exact source and destination positions, including clamped endpoints", () => {
    const field = createMorphField(2);
    const output = new Float32Array(6);
    sampleParticleMorph(a, b, field, -1, output);
    expect(output).toEqual(a);
    sampleParticleMorph(a, b, field, 1, output);
    expect(output).toEqual(b);
    sampleParticleMorph(a, b, field, 2, output);
    expect(output).toEqual(b);
    expect(morphProgress(500, 1000, 1200)).toBe(0);
    expect(morphProgress(2200, 1000, 1200)).toBe(1);
    expect(morphProgress(1000, 1000, 0)).toBe(1);
  });

  it("moves actual particle coordinates through a deterministic dispersed path", () => {
    const field = createMorphField(2);
    expect(createMorphField(2)).toEqual(field);
    const output = new Float32Array(6);
    const linear = new Float32Array(6);
    sampleParticleMorph(a, b, field, 0.5, output);
    sampleParticleMorph(a, b, field, 0.5, linear, false);
    expect(Array.from(output).every(Number.isFinite)).toBe(true);
    expect(output).not.toEqual(linear);
    expect(linear[0]).toBe(0.5);
    expect(linear[1]).toBe(0.5);
    expect(easeMorph(0.5)).toBe(0.5);
  });

  it("retargets a rapid sequence from the exact current dispersed positions", () => {
    const field = createMorphField(2);
    const initial: ParticleMorph = {
      from: a,
      to: b,
      field,
      startedAt: 0,
      durationMs: 1200,
    };
    const before = new Float32Array(6);
    sampleParticleMorph(a, b, field, 370 / 1200, before);
    const switched = retargetParticleMorph(
      initial,
      c,
      370,
      new Float32Array(6),
    );
    expect(switched.from).toEqual(before);
    const nextFrame = new Float32Array(6);
    sampleParticleMorph(switched.from, switched.to, field, 0, nextFrame);
    expect(nextFrame).toEqual(before);

    sampleParticleMorph(switched.from, switched.to, field, 80 / 1200, before);
    const third = retargetParticleMorph(switched, a, 450, new Float32Array(6));
    expect(third.from).toEqual(before);
    sampleParticleMorph(third.from, third.to, field, 1, nextFrame);
    expect(nextFrame).toEqual(a);
    expect(a).toEqual(new Float32Array([1, 0, 0.5, -1, 0.5, 0]));
  });

  it("can retarget using its existing source buffer without corrupting unread positions", () => {
    const field = createMorphField(2);
    const from = a.slice();
    const expected = new Float32Array(6);
    sampleParticleMorph(from, b, field, 0.3, expected);
    retargetParticleMorph(
      { from, to: b, field, startedAt: 0, durationMs: 1000 },
      c,
      300,
      from,
    );
    expect(from).toEqual(expected);
  });

  it("bounds configuration and rejects mismatched buffers", () => {
    expect(normalizeMorphDuration()).toBe(1200);
    expect(normalizeMorphDuration(Number.NaN)).toBe(1200);
    expect(normalizeMorphDuration(-1)).toBe(0);
    expect(normalizeMorphDuration(50000)).toBe(10000);
    expect(() =>
      sampleParticleMorph(a, b, createMorphField(1), 0.4, new Float32Array(6)),
    ).toThrow(RangeError);
  });

  it("twists normalized surface lighting continuously through interrupted morphs", () => {
    const from = new Float32Array([0, 0, 1, 1, 0, 0]);
    const to = new Float32Array([0, 1, 0, -1, 0, 0]);
    const field = createMorphField(2);
    const normals = new Float32Array(6);
    sampleParticleNormals(from, to, a, b, field, 0, normals);
    expect(normals).toEqual(from);
    sampleParticleNormals(from, to, a, b, field, 1, normals);
    expect(normals).toEqual(to);
    // Antiparallel normals at the midpoint must not create normalize(0) / black flashes.
    sampleParticleNormals(from, to, a, b, field, 0.5, normals);
    for (let offset = 0; offset < 6; offset += 3)
      expect(Math.hypot(...normals.slice(offset, offset + 3))).toBeCloseTo(
        1,
        6,
      );
    const currentPositions = new Float32Array(6);
    sampleParticleMorph(a, b, field, 0.5, currentPositions);
    const expected = normals.slice();
    sampleParticleNormals(
      normals,
      from,
      currentPositions,
      c,
      field,
      0,
      normals,
    );
    expect(normals).toEqual(expected);
    expect(() =>
      sampleParticleNormals(from, to, a, b, createMorphField(1), 0.5, normals),
    ).toThrow(RangeError);
  });
});
