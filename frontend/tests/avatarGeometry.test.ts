import { describe, expect, it } from "vitest";
import {
  createParticleShape,
  type ParticleShape,
  type VisualMode,
} from "../src/visualization/avatarGeometry";

function points(shape: ParticleShape) {
  return Array.from({ length: shape.sizes.length }, (_, i) => ({
    x: shape.positions[i * 3],
    y: shape.positions[i * 3 + 1],
    z: shape.positions[i * 3 + 2],
    region: shape.regions[i],
    surface: shape.surfaces[i],
  }));
}

describe("surface-sampled particle avatars", () => {
  it.each<VisualMode>(["core", "female", "male"])(
    "returns finite, bounded buffers for %s",
    (mode) => {
      const shape = createParticleShape(mode, 12000);
      expect(shape.positions).toHaveLength(36000);
      expect(shape.colors).toHaveLength(36000);
      expect(shape.normals).toHaveLength(36000);
      expect(shape.regions).toHaveLength(12000);
      expect(shape.sizes).toHaveLength(12000);
      expect(Array.from(shape.positions).every(Number.isFinite)).toBe(true);
      for (let i = 0; i < shape.normals.length; i += 51) {
        expect(Math.hypot(...shape.normals.slice(i, i + 3))).toBeCloseTo(1, 5);
      }
      expect(Array.from(shape.colors).every((v) => v >= 0 && v <= 1)).toBe(
        true,
      );
      expect(Array.from(shape.sizes).every((v) => v >= 0.7 && v <= 1.6)).toBe(
        true,
      );
      const vertices = points(shape);
      expect(Math.max(...vertices.map((p) => p.x))).toBeLessThan(1.65);
      expect(Math.min(...vertices.map((p) => p.x))).toBeGreaterThan(-1.65);
      expect(Math.max(...vertices.map((p) => p.y))).toBeLessThan(1.86);
      expect(Math.min(...vertices.map((p) => p.y))).toBeGreaterThan(-1.68);
      expect(Math.max(...vertices.map((p) => p.z))).toBeLessThan(1.3);
      expect(Math.min(...vertices.map((p) => p.z))).toBeGreaterThan(-1.3);
    },
  );

  it("is repeatable and preserves anatomical indices when drawing a shorter prefix", () => {
    for (const mode of ["core", "female", "male"] as const) {
      const full = createParticleShape(mode, 12000);
      const again = createParticleShape(mode, 12000);
      const shorter = createParticleShape(mode, 6000);
      expect(again).toEqual(full);
      expect(shorter.positions).toEqual(full.positions.slice(0, 18000));
      expect(shorter.normals).toEqual(full.normals.slice(0, 18000));
      expect(shorter.regions).toEqual(full.regions.slice(0, 6000));
      if (mode !== "core") {
        const subset = points(shorter);
        expect(subset.filter((p) => p.region > 0.15).length).toBeGreaterThan(
          25,
        );
        expect(subset.filter((p) => p.y < -0.9).length).toBeGreaterThan(200);
        expect(subset.filter((p) => p.y > 1.3).length).toBeGreaterThan(100);
      }
    }
  });

  it.each<VisualMode>(["female", "male"])(
    "samples a projecting nose, paired orbital surfaces, mouth and shoulders for %s",
    (mode) => {
      const shape = createParticleShape(mode, 12000);
      const vertices = points(shape);
      const mouth = vertices.filter((p) => p.region > 0);
      expect(mouth.length).toBeGreaterThan(50);
      expect(mouth.length).toBeLessThan(1000);
      expect(
        mouth.every(
          (p) => Math.abs(p.x) < 0.3 && p.y > -0.25 && p.y < 0.12 && p.z > 0.48,
        ),
      ).toBe(true);
      expect(
        vertices.filter(
          (p) => Math.abs(p.x) < 0.12 && p.y > 0.16 && p.y < 0.65 && p.z > 0.8,
        ).length,
      ).toBeGreaterThan(100);
      for (const side of [-1, 1]) {
        expect(
          vertices.filter(
            (p) =>
              p.x * side > 0.18 &&
              p.x * side < 0.4 &&
              p.y > 0.55 &&
              p.y < 0.77 &&
              p.z > 0.4,
          ).length,
        ).toBeGreaterThan(40);
        expect(
          vertices.filter((p) => p.x * side > 1.05 && p.y < -1.1).length,
        ).toBeGreaterThan(20);
      }
    },
  );

  it("keeps distinct human forms with long female hair and cropped male hair", () => {
    const female = points(createParticleShape("female", 12000));
    const male = points(createParticleShape("male", 12000));
    const longHair = (p: (typeof female)[number]) =>
      p.surface === 1 && p.y < -0.25 && p.y > -0.8 && Math.abs(p.x) > 0.53;
    expect(female.filter(longHair).length).toBeGreaterThan(
      male.filter(longHair).length + 200,
    );
    const correspondingDifferences = female.filter(
      (p, i) =>
        Math.hypot(p.x - male[i].x, p.y - male[i].y, p.z - male[i].z) > 0.05,
    );
    expect(correspondingDifferences.length).toBeGreaterThan(2500);
    expect(female.some((p) => p.z < -0.55 && p.y < 0)).toBe(true);
    expect(male.some((p) => p.z < -0.55 && p.y > 0.3)).toBe(true);
  });

  it("keeps the core as a connected halo with spherical depth", () => {
    const shape = createParticleShape("core", 12000);
    const vertices = points(shape);
    const annulus = vertices.filter(
      (p) => Math.hypot(p.x, p.y) > 1 && Math.hypot(p.x, p.y) < 1.23,
    );
    expect(annulus.length).toBeGreaterThan(7000);
    expect(vertices.filter((p) => Math.abs(p.z) > 0.3).length).toBeGreaterThan(
      1500,
    );
    expect(Array.from(shape.regions).every((v) => v === 0)).toBe(true);
  });

  it("accepts an empty shape and rejects invalid counts before allocation", () => {
    expect(createParticleShape("core", 0).positions).toHaveLength(0);
    for (const count of [-1, 1.5, NaN, Infinity]) {
      expect(() => createParticleShape("male", count)).toThrow(RangeError);
    }
  });
});
