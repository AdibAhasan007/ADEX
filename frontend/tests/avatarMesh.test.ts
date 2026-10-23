import { describe, expect, it } from "vitest";
import {
  FEMALE_BUST,
  MALE_BUST,
  type BustMeshData,
} from "../src/visualization/data/humanBust";

function coordinate(mesh: BustMeshData, axis: number) {
  return Array.from(mesh.positions).filter((_, index) => index % 3 === axis);
}

describe("licensed human bust meshes", () => {
  it.each([
    ["female", FEMALE_BUST],
    ["male", MALE_BUST],
  ] as const)(
    "keeps %s geometry finite and cropped to the upper bust",
    (_, mesh) => {
      const count = mesh.positions.length / 3;
      expect(count).toBeGreaterThan(3000);
      expect(count).toBeLessThan(6500);
      expect(mesh.normals).toHaveLength(mesh.positions.length);
      expect(mesh.triangles.length).toBeGreaterThan(count * 3);
      expect(mesh.triangles.length % 3).toBe(0);
      expect(Array.from(mesh.positions).every(Number.isFinite)).toBe(true);
      expect(Array.from(mesh.normals).every(Number.isFinite)).toBe(true);
      expect(Array.from(mesh.triangles).every((value) => value < count)).toBe(
        true,
      );

      const x = coordinate(mesh, 0);
      const y = coordinate(mesh, 1);
      const z = coordinate(mesh, 2);
      expect(Math.max(...x)).toBeLessThanOrEqual(1.65);
      expect(Math.min(...x)).toBeGreaterThanOrEqual(-1.65);
      expect(Math.max(...y)).toBeGreaterThan(1.5);
      expect(Math.max(...y)).toBeLessThan(1.7);
      expect(Math.min(...y)).toBeGreaterThanOrEqual(-1.5);
      expect(Math.min(...y)).toBeLessThan(-1.3);
      expect(Math.max(...z)).toBeGreaterThan(0.85);
      expect(Math.max(...z)).toBeLessThan(1.3);
      expect(Math.min(...z)).toBeGreaterThan(-1.3);

      let frontalNose = false;
      for (let index = 0; index < count; index += 1) {
        const offset = index * 3;
        const normal = Math.hypot(...mesh.normals.slice(offset, offset + 3));
        expect(normal).toBeCloseTo(1, 4);
        if (
          Math.abs(mesh.positions[offset]) < 0.12 &&
          mesh.positions[offset + 1] > 0 &&
          mesh.positions[offset + 1] < 0.6 &&
          mesh.positions[offset + 2] > 0.85 &&
          mesh.normals[offset + 2] > 0.15
        ) {
          frontalNose = true;
        }
      }
      expect(frontalNose).toBe(true);
    },
  );

  it("uses shared topology while preserving distinct female and male forms", () => {
    expect(FEMALE_BUST.triangles).toEqual(MALE_BUST.triangles);
    expect(FEMALE_BUST.positions.length).toBe(MALE_BUST.positions.length);
    let changed = 0;
    let squaredDistance = 0;
    for (let index = 0; index < FEMALE_BUST.positions.length; index += 1) {
      const delta = FEMALE_BUST.positions[index] - MALE_BUST.positions[index];
      if (Math.abs(delta) > 0.01) changed += 1;
      squaredDistance += delta * delta;
    }
    expect(changed).toBeGreaterThan(3000);
    expect(
      Math.sqrt(squaredDistance / FEMALE_BUST.positions.length),
    ).toBeGreaterThan(0.03);
  });

  it.each([
    ["female", FEMALE_BUST],
    ["male", MALE_BUST],
  ] as const)(
    "has non-degenerate, consistently wound %s triangles",
    (_, mesh) => {
      for (let offset = 0; offset < mesh.triangles.length; offset += 3) {
        const a = mesh.triangles[offset] * 3;
        const b = mesh.triangles[offset + 1] * 3;
        const c = mesh.triangles[offset + 2] * 3;
        const ab = [0, 1, 2].map(
          (axis) => mesh.positions[b + axis] - mesh.positions[a + axis],
        );
        const ac = [0, 1, 2].map(
          (axis) => mesh.positions[c + axis] - mesh.positions[a + axis],
        );
        const cross = [
          ab[1] * ac[2] - ab[2] * ac[1],
          ab[2] * ac[0] - ab[0] * ac[2],
          ab[0] * ac[1] - ab[1] * ac[0],
        ];
        expect(Math.hypot(...cross)).toBeGreaterThan(1e-8);
        const dot = cross.reduce(
          (sum, value, axis) => sum + value * mesh.normals[a + axis],
          0,
        );
        // A small negative is possible across a sharp concave lip/ear fold.
        expect(dot / Math.hypot(...cross)).toBeGreaterThan(-0.5);
      }
    },
  );
});
