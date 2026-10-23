import { describe, expect, it } from "vitest";
import { sampleHair } from "../src/visualization/hairGeometry";

function samples(mode: "female" | "male") {
  return Array.from({ length: 6000 }, (_, i) =>
    sampleHair(
      mode,
      (((i * 0.618033988749895) % 1) + 1) % 1,
      (((i * 0.414213562373095) % 1) + 1) % 1,
      (((i * 0.732050807568877) % 1) + 1) % 1,
    ),
  );
}

describe("volumetric strand hair", () => {
  it.each(["female", "male"] as const)(
    "produces finite bounded positions and unit surface normals for %s",
    (mode) => {
      const points = samples(mode);
      for (const { point, normal } of points) {
        expect(point.every(Number.isFinite)).toBe(true);
        expect(normal.every(Number.isFinite)).toBe(true);
        expect(Math.hypot(...normal)).toBeCloseTo(1, 10);
        expect(Math.abs(point[0])).toBeLessThan(1.05);
        expect(point[1]).toBeGreaterThan(-1.43);
        expect(point[1]).toBeLessThan(1.86);
        expect(Math.abs(point[2])).toBeLessThan(0.9);
        // Forehead hair is allowed; the central eyes, nose and mouth stay open.
        expect(
          point[1] < 0.9 &&
            point[1] > -0.35 &&
            Math.abs(point[0]) < 0.48 &&
            point[2] > 0.25,
        ).toBe(false);
      }
      expect(
        points.filter(({ normal }) => normal[2] > 0.45).length,
      ).toBeGreaterThan(1300);
    },
  );

  it("keeps long female side locks in front of the face perimeter and back volume", () => {
    const points = samples("female");
    for (const side of [-1, 1]) {
      const locks = points.filter(
        ({ point: [x, y, z] }) =>
          x * side > 0.55 && y < 0.45 && y > -1.2 && z > 0.3,
      );
      expect(locks.length).toBeGreaterThan(550);
    }
    expect(
      points.filter(({ point: [, y, z] }) => y < -0.7 && z < -0.3).length,
    ).toBeGreaterThan(200);
    expect(
      points.filter(({ point: [, y] }) => y < -1.1).length,
    ).toBeGreaterThan(300);
  });

  it("fans female locks into broad wavy bands and keeps the front crown outside the forehead", () => {
    const band = Array.from(
      { length: 80 },
      (_, i) => sampleHair("female", 0.5 + (i + 0.5) / 160, 0.58, 0.2).point[0],
    );
    expect(Math.max(...band) - Math.min(...band)).toBeGreaterThan(0.27);
    const frontCrown = sampleHair("female", 0, 1, 0.9).point;
    expect(frontCrown[1]).toBeGreaterThan(1.2);
    expect(frontCrown[2]).toBeGreaterThan(0.7);
  });

  it("gives male hair a raised swept quiff with cropped sides", () => {
    const points = samples("male");
    expect(points.every(({ point }) => point[1] > 0.35)).toBe(true);
    expect(
      points.filter(({ point: [, y] }) => y > 1.73).length,
    ).toBeGreaterThan(180);
    expect(
      points.filter(({ point: [, y, z] }) => y > 1.45 && z > 0.35).length,
    ).toBeGreaterThan(300);
    const root = sampleHair("male", 0.4, 0.01, 0.3).point;
    const swept = sampleHair("male", 0.4, 0.5, 0.3).point;
    expect(swept[0]).toBeGreaterThan(root[0] + 0.1);
    expect(swept[1]).toBeGreaterThan(root[1] + 0.4);
    expect(swept[2]).toBeLessThan(root[2] - 0.35);
  });

  it("samples continuous individual strands and is deterministic including interval edges", () => {
    for (const mode of ["female", "male"] as const) {
      for (const w of [0, 0.3, 0.6, 0.85, 1]) {
        const a = sampleHair(mode, 0.37, 0.4, w);
        const b = sampleHair(mode, 0.37, 0.4001, w);
        expect(a).toEqual(sampleHair(mode, 0.37, 0.4, w));
        expect(
          Math.hypot(...a.point.map((value, i) => value - b.point[i])),
        ).toBeLessThan(0.002);
      }
      for (const edge of [0, 1]) {
        const sample = sampleHair(mode, edge, edge, edge);
        expect(sample.point.every(Number.isFinite)).toBe(true);
        expect(sample.normal.every(Number.isFinite)).toBe(true);
      }
    }
  });
});
