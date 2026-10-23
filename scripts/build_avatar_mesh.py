"""Build ADIX's CC0 generic bust data from pinned MakeHuman graphical assets.

Run with the existing Python interpreter from the workspace root. Source assets are
read from .adix-runtime/avatar-research; --download explicitly fetches missing files.
No MakeHuman application code or third-party Python package is used.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
import struct
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "a8bc2d54ff0ac92e78ff71431b1023eda42bf482"
REPOSITORY = "https://github.com/makehumancommunity/makehuman"
RAW_ROOT = f"https://raw.githubusercontent.com/makehumancommunity/makehuman/{COMMIT}"
PINNED_FILES = (
    ("LICENSE.md", "edd99571ca62698f78c943fd4fffb159a413c315fa0d4819d3cec5cadaf8b4f1"),
    (
        "LICENSE.ASSETS.md",
        "f6089cba01cb570a24712b41ab8a586ccd3cc5ef53dc266ca50b95c288956d2c",
    ),
    (
        "makehuman/data/3dobjs/base.obj",
        "8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c",
    ),
    (
        "makehuman/data/targets/macrodetails/african-female-young.target",
        "92d61eeb3c164b421fd5a7c3537ee45e7e1a51de4d49bf312e19c3df2be1d8fc",
    ),
    (
        "makehuman/data/targets/macrodetails/asian-female-young.target",
        "095fe79694fa19e1fe98d93009ec116199bd524e081c640351a10eccf2cca1eb",
    ),
    (
        "makehuman/data/targets/macrodetails/caucasian-female-young.target",
        "118379f6e8ba9266247fdb8788a20e1df40a239f97ced0b9905bcbcc74f6e820",
    ),
    (
        "makehuman/data/targets/macrodetails/african-male-young.target",
        "894abc1fbb3d28543a51fef16f89d5d4bdf9aa2e1534413339811a3d47818b7d",
    ),
    (
        "makehuman/data/targets/macrodetails/asian-male-young.target",
        "ed2e8c191cb6b87b4a2d97c80486acb2604fa549316c7aa2a738a5d5a14334dc",
    ),
    (
        "makehuman/data/targets/macrodetails/caucasian-male-young.target",
        "70e228ba7164737dae664454394536fc5935fa48d333c1a97d77e2dc6eacc5f5",
    ),
)
ETHNICITIES = ("african", "asian", "caucasian")
SEXES = ("female", "male")
COMMON_SCALE = 0.9
EYE_ANCHOR = (0.0, 0.65, 0.58)
CROP_BOTTOM = -1.48
CROP_HALF_WIDTH = 1.64


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_sources(
    source_dir: Path, download: bool
) -> tuple[dict[str, bytes], list[dict]]:
    sources: dict[str, bytes] = {}
    provenance = []
    for relative, expected_hash in PINNED_FILES:
        local = source_dir / Path(relative).name
        url = f"{RAW_ROOT}/{relative}"
        if not local.exists():
            if not download:
                raise FileNotFoundError(
                    f"Missing {local}; use --download to fetch pinned assets explicitly"
                )
            request = urllib.request.Request(
                url, headers={"User-Agent": "ADIX-avatar-asset-build"}
            )
            with urllib.request.urlopen(request, timeout=45) as response:
                data = response.read(2_000_001)
            if len(data) > 2_000_000 or sha256(data) != expected_hash:
                raise ValueError(
                    f"Downloaded asset failed its size/hash check: {relative}"
                )
            source_dir.mkdir(parents=True, exist_ok=True)
            local.write_bytes(data)
        data = local.read_bytes()
        if sha256(data) != expected_hash:
            raise ValueError(f"Pinned source hash mismatch: {local}")
        sources[Path(relative).name] = data
        provenance.append(
            {"path": relative, "url": url, "bytes": len(data), "sha256": expected_hash}
        )
    return sources, provenance


def read_mesh(text: str) -> tuple[list[list[float]], list[tuple[int, int, int]]]:
    vertices = []
    triangles = []
    group = ""
    for line in text.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "v":
            vertices.append([float(value) for value in fields[1:4]])
        elif fields[0] == "g":
            group = " ".join(fields[1:])
        elif fields[0] == "f" and group == "body":
            indices = [int(field.split("/")[0]) - 1 for field in fields[1:]]
            for index in range(1, len(indices) - 1):
                triangles.append((indices[0], indices[index], indices[index + 1]))
    if len(vertices) != 19158 or len(triangles) != 26756:
        raise ValueError("Unexpected pinned hm08 topology")
    return vertices, triangles


def cross_product(
    points: list[list[float]], face: tuple[int, int, int]
) -> tuple[float, float, float]:
    a, b, c = (points[index] for index in face)
    ab = [b[axis] - a[axis] for axis in range(3)]
    ac = [c[axis] - a[axis] for axis in range(3)]
    return (
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    )


def create_shape(
    base: list[list[float]], sources: dict[str, bytes], sex: str
) -> list[list[float]]:
    points = [point.copy() for point in base]
    for ethnicity in ETHNICITIES:
        target = sources[f"{ethnicity}-{sex}-young.target"].decode("utf-8")
        for line in target.splitlines():
            fields = line.split()
            if not fields or fields[0].startswith("#"):
                continue
            index = int(fields[0])
            for axis in range(3):
                points[index][axis] += float(fields[axis + 1]) / len(ETHNICITIES)

    # These helper-eye vertices provide a semantic head origin only. No helper
    # geometry, skeletal boxes, internal body parts or lower body is exported.
    eye_midpoint = [
        sum(point[axis] for point in points[14598:14742]) / 144 for axis in range(3)
    ]
    return [
        [
            (point[axis] - eye_midpoint[axis]) * COMMON_SCALE + EYE_ANCHOR[axis]
            for axis in range(3)
        ]
        for point in points
    ]


def smooth_normals(
    points: list[list[float]], triangles: list[tuple[int, int, int]]
) -> list[list[float]]:
    normals = [[0.0, 0.0, 0.0] for _ in points]
    for face in triangles:
        normal = cross_product(points, face)
        for index in face:
            for axis in range(3):
                normals[index][axis] += normal[axis]
    # Compute over the full body before cropping: the open shoulder edge keeps
    # the anatomical normal instead of developing an artificial rim highlight.
    for normal in normals:
        length = math.sqrt(sum(value * value for value in normal))
        if length > 1e-12:
            for axis in range(3):
                normal[axis] /= length
    return normals


def encode(values: list[float] | list[int], kind: str) -> str:
    rounded = [round(value, 5) for value in values] if kind == "f" else values
    return base64.b64encode(struct.pack(f"<{len(rounded)}{kind}", *rounded)).decode(
        "ascii"
    )


def string_literal(value: str, indent: int) -> str:
    # Compact static base64 avoids bulky numeric source while preserving a
    # deterministic, package-free and network-free browser representation.
    return ("\n" + " " * (indent + 2)).join(
        json.dumps(value[index : index + 120])
        + (" +" if index + 120 < len(value) else "")
        for index in range(0, len(value), 120)
    )


def typescript(shapes: dict[str, dict], indices: list[int]) -> str:
    header = """/** Generated by scripts/build_avatar_mesh.py. CC0 MakeHuman graphical data only.
 * Source commit: COMMIT_PLACEHOLDER. See /avatars/SOURCES.json and MAKEHUMAN-LICENSE.md.
 * Original ADIX converter; generic equal-weight adult morphs, no real-person likeness.
 */
export interface BustMeshData {
  positions: Float32Array;
  normals: Float32Array;
  triangles: Uint16Array;
}

function floats(encoded: string): Float32Array {
  const bytes = Uint8Array.from(atob(encoded), (value) => value.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  const output = new Float32Array(bytes.length / 4);
  for (let index = 0; index < output.length; index += 1) {
    output[index] = view.getFloat32(index * 4, true);
  }
  return output;
}

function indices(encoded: string): Uint16Array {
  const bytes = Uint8Array.from(atob(encoded), (value) => value.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  const output = new Uint16Array(bytes.length / 2);
  for (let index = 0; index < output.length; index += 1) {
    output[index] = view.getUint16(index * 2, true);
  }
  return output;
}

""".replace("COMMIT_PLACEHOLDER", COMMIT)
    output = (
        header
        + "const sharedTriangles = indices(\n  "
        + string_literal(encode(indices, "H"), 2)
        + ",\n);\n\n"
    )
    for sex in SEXES:
        shape = shapes[sex]
        output += f"export const {sex.upper()}_BUST: BustMeshData = {{\n"
        for key in ("positions", "normals"):
            output += (
                f"  {key}: floats(\n    "
                + string_literal(encode(shape[key], "f"), 4)
                + ",\n  ),\n"
            )
        output += "  triangles: sharedTriangles,\n};\n\n"
    return output.rstrip() + "\n"


def manifest_json(manifest: dict) -> str:
    text = json.dumps(manifest, indent=2)
    # Keep short numeric coordinate/bounds arrays on one line, like the
    # repository formatter, without requiring Node or any installed packages.
    return re.sub(
        r"\[\n[^\[\]{}]*?\n\s*\]",
        lambda match: json.dumps(json.loads(match.group())),
        text,
    ) + "\n"


def build(source_dir: Path, download: bool) -> dict[Path, str]:
    sources, source_provenance = load_sources(source_dir, download)
    base, all_triangles = read_mesh(sources["base.obj"].decode("utf-8"))
    shapes = {sex: create_shape(base, sources, sex) for sex in SEXES}

    def in_crop(index: int) -> bool:
        return all(
            points[index][1] >= CROP_BOTTOM and abs(points[index][0]) <= CROP_HALF_WIDTH
            for points in shapes.values()
        )

    selected = [
        face
        for face in all_triangles
        if all(in_crop(index) for index in face)
        and all(
            sum(value * value for value in cross_product(points, face)) > 1e-16
            for points in shapes.values()
        )
    ]
    original_indices = sorted({index for face in selected for index in face})
    if len(original_indices) > 65535 or not selected:
        raise ValueError("Cropped topology cannot be represented as Uint16 triangles")
    remap = {old: new for new, old in enumerate(original_indices)}
    indices = [remap[index] for face in selected for index in face]
    cropped = {}
    for sex, points in shapes.items():
        normals = smooth_normals(points, all_triangles)
        cropped[sex] = {
            "positions": [
                value for index in original_indices for value in points[index]
            ],
            "normals": [
                value for index in original_indices for value in normals[index]
            ],
        }

    mesh_text = typescript(cropped, indices)
    mesh_path = ROOT / "frontend/src/visualization/data/humanBust.ts"
    manifest = {
        "asset": "ADIX generic adult female/male upper busts",
        "license": "CC0-1.0",
        "repository": REPOSITORY,
        "commit": COMMIT,
        "licenseScope": "Graphical basemesh and targets only; no upstream AGPL application code copied",
        "sources": source_provenance,
        "conversion": {
            "script": "scripts/build_avatar_mesh.py",
            "morphWeights": {
                ethnicity: 1 / len(ETHNICITIES) for ethnicity in ETHNICITIES
            },
            "age": "young adult",
            "exportedGroup": "body",
            "excluded": "All helper and joint geometry, lower body, internal/genital helper parts",
            "coordinates": "Y-up, facing +Z; original winding retained",
            "headOrigin": "Mean of both source helper-eye vertex sets, indices 14598..14741, used for alignment only",
            "commonScale": COMMON_SCALE,
            "eyeMidpoint": EYE_ANCHOR,
            "crop": {
                "minY": CROP_BOTTOM,
                "maxAbsX": CROP_HALF_WIDTH,
                "rule": "Shared original body triangles; every vertex inside both normalized morph crops",
            },
            "normals": "Unit area-weighted smooth normals computed on full body before cropping",
            "encoding": "Base64 little-endian float32 rounded to 5 decimal places; shared uint16 triangles",
            "networkAtRuntime": False,
        },
        "output": {
            "path": "frontend/src/visualization/data/humanBust.ts",
            "bytes": len(mesh_text.encode("utf-8")),
            "sha256": sha256(mesh_text.encode("utf-8")),
            "verticesPerShape": len(original_indices),
            "trianglesPerShape": len(selected),
            "bounds": {
                sex: [
                    [
                        round(min(cropped[sex]["positions"][axis::3]), 5),
                        round(max(cropped[sex]["positions"][axis::3]), 5),
                    ]
                    for axis in range(3)
                ]
                for sex in SEXES
            },
        },
    }
    if manifest["output"]["bytes"] >= 500_000:
        raise ValueError("Generated mesh source exceeds the 500KB source budget")
    return {
        mesh_path: mesh_text,
        ROOT / "frontend/public/avatars/MAKEHUMAN-LICENSE.md": sources[
            "LICENSE.ASSETS.md"
        ].decode("utf-8"),
        ROOT / "frontend/public/avatars/SOURCES.json": manifest_json(manifest),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir", type=Path, default=ROOT / ".adix-runtime/avatar-research"
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Explicitly download missing pinned CC0 source assets",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify committed/generated outputs without changing them",
    )
    args = parser.parse_args()
    for path, content in build(args.source_dir, args.download).items():
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Generated output is missing/stale: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        print(
            f"{'Verified' if args.check else 'Wrote'} {path.relative_to(ROOT)} ({len(content.encode('utf-8')):,} bytes)"
        )


if __name__ == "__main__":
    main()
