type Point = [number, number, number];
type HairSample = { point: Point; normal: Point };
const TAU = Math.PI * 2;

function unit(x: number, y: number, z: number): Point {
  const length = Math.hypot(x, y, z);
  return [x / length, y / length, z / length];
}

function smooth(value: number) {
  const t = Math.min(1, Math.max(0, value));
  return t * t * (3 - 2 * t);
}

/**
 * Sample coherent 3D hair strands around the anatomical bust. Inputs are unit
 * interval coordinates, independent of point count or time. A strand's path is
 * fixed by u; v follows its length and w samples its small volume/family.
 */
export function sampleHair(
  mode: "female" | "male",
  u: number,
  v: number,
  w: number,
): HairSample {
  u = Math.min(1 - Number.EPSILON, Math.max(0, u));
  v = Math.min(1, Math.max(0, v));
  w = Math.min(1, Math.max(0, w));

  if (mode === "female" && w < 0.48) {
    const side = u < 0.5 ? -1 : 1;
    const strandCoordinate = (u * 2) % 1;
    const strand = Math.floor(strandCoordinate * 88);
    const s = (strand + 0.5) / 88;
    const theta = (strandCoordinate * 88 - strand) * TAU;
    const radius = Math.sqrt(w / 0.48) * 0.022;
    const fall = smooth(v / 0.5);
    const fan = smooth(v / 0.22);
    // A narrow crown part fans into a broad ribbon on each side. The larger
    // waves start below the forehead, keeping the eyes and nose uncovered.
    const wave =
      Math.sin(v * 11 + s * 6.2) *
      Math.sin(v * Math.PI) *
      smooth((v - 0.22) / 0.4);
    const x =
      side *
      (0.08 + 0.1 * s + (0.28 + 0.19 * s) * fan + 0.265 * fall + 0.095 * wave);
    const y = 1.71 + 0.055 * Math.sin(s * Math.PI) - (2.96 + 0.12 * s) * v;
    const z =
      0.12 +
      0.37 * Math.sin(Math.min(1, v / 0.34) * Math.PI * 0.5) +
      (s - 0.5) * 0.16 +
      0.075 * Math.sin(v * 10.2 + s * 5) * fall;
    return {
      point: [x + radius * Math.cos(theta), y, z + radius * Math.sin(theta)],
      normal: unit(
        side * (0.65 + Math.cos(theta) * 0.25),
        0.08,
        0.7 + Math.sin(theta) * 0.22,
      ),
    };
  }

  if (mode === "female" && w < 0.8) {
    const strand = Math.floor(u * 190);
    const angle = 1.22 + ((TAU - 2.44) * (strand + 0.5)) / 190;
    const theta = (u * 190 - strand) * TAU;
    const thickness = Math.sqrt((w - 0.48) / 0.32) * 0.028;
    const wave =
      Math.sin(v * 10.5 + strand * 0.18) * 0.05 * Math.sin(v * Math.PI);
    const width = 0.65 + 0.13 * Math.sin(v * Math.PI * 0.8) + wave;
    const depth =
      0.6 +
      0.08 * Math.sin(v * Math.PI) +
      0.035 * Math.sin(v * 11 + strand * 0.13);
    return {
      point: [
        width * Math.sin(angle) + thickness * Math.cos(theta),
        1.32 - 2.7 * v,
        -0.07 + depth * Math.cos(angle) + thickness * Math.sin(theta),
      ],
      normal: unit(Math.sin(angle), 0.05, Math.cos(angle)),
    };
  }

  if (mode === "male" && w < 0.5) {
    const strand = Math.floor(u * 110);
    const s = (strand + 0.5) / 110;
    const theta = (u * 110 - strand) * TAU;
    const thickness = Math.sqrt(w / 0.5) * 0.024;
    const middle = 1 - (2 * s - 1) ** 2;
    const sweep = Math.sin(v * Math.PI);
    const x = (s - 0.5) * 1.1 + 0.18 * sweep;
    const y =
      1.09 +
      0.15 * middle +
      (0.4 + middle * 0.14) * Math.sin(v * Math.PI * 0.87) +
      0.045 * v;
    const z =
      0.46 + 0.15 * middle - 1.01 * smooth(v) + 0.025 * Math.sin(v * 6 + s * 4);
    return {
      point: [
        x + thickness * Math.cos(theta),
        y + thickness * Math.sin(theta),
        z,
      ],
      normal: unit(
        x / 0.72,
        0.5 + 0.5 * sweep,
        0.25 + 0.4 * Math.cos(v * Math.PI),
      ),
    };
  }

  // The cap joins strand roots and covers side/back scalp without a flat fringe.
  // The high front hairline preserves the forehead and both orbital surfaces.
  const angle = TAU * u;
  const front = Math.max(0, Math.cos(angle));
  const back = Math.max(0, -Math.cos(angle));
  const male = mode === "male";
  const line = male
    ? 0.73 + 0.42 * front - 0.24 * back
    : 1.03 + 0.19 * front - 0.52 * back;
  const verticalRadius = male ? 1.025 : 1.075;
  const phi = Math.acos((line - 0.68) / verticalRadius) * Math.sqrt(v);
  const groove = 0.012 * Math.sin(Math.floor(u * 180) * 0.8 + phi * 18);
  const layer = 0.018 * (male ? (w - 0.5) * 2 : (w - 0.8) * 5);
  // Elegant gathered updo bun elevation at crown for female mode
  const updoBun = !male ? 0.045 * Math.exp(-(((phi - 0.2) / 0.55) ** 2)) : 0;
  const rx = 0.66 + groove + layer;
  const rz = (male ? 0.665 : 0.8) + groove + layer;
  const centerZ = male ? -0.035 : 0.035;
  const point: Point = [
    rx * Math.sin(phi) * Math.sin(angle),
    0.68 + (verticalRadius + layer + updoBun) * Math.cos(phi),
    centerZ + rz * Math.sin(phi) * Math.cos(angle),
  ];
  return {
    point,
    normal: unit(
      point[0] / (rx * rx),
      (point[1] - 0.68) / ((verticalRadius + updoBun) * (verticalRadius + updoBun)),
      (point[2] - centerZ) / (rz * rz),
    ),
  };
}
