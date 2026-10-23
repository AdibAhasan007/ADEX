import { expect, it, vi } from "vitest";
import {
  Mesh,
  type BufferAttribute,
  type BufferGeometry,
  type ShaderMaterial,
} from "three";
import { SurfaceDepth } from "../src/visualization/SurfaceDepth";
import { FEMALE_BUST, MALE_BUST } from "../src/visualization/data/humanBust";

function fixture() {
  const uniforms = {
    uTime: { value: 0 },
    uMotion: { value: 1 },
    uCore: { value: 0 },
    uActivity: { value: 0 },
    uLevel: { value: 0 },
  };
  const depth = new SurfaceDepth(uniforms);
  const meshes = depth.object.children as Mesh<
    BufferGeometry,
    ShaderMaterial
  >[];
  return { depth, uniforms, meshes, material: meshes[0].material };
}

it("writes only depth before particle passes and never writes a solid color", () => {
  const { depth, meshes, material } = fixture();
  expect(depth.object.visible).toBe(false);
  expect(meshes).toHaveLength(2);
  meshes.forEach((mesh) => {
    expect(mesh.renderOrder).toBe(-1);
    expect(mesh.material).toBe(material);
    expect(mesh.material.colorWrite).toBe(false);
    expect(mesh.material.depthWrite).toBe(true);
    expect(mesh.material.depthTest).toBe(true);
    expect(mesh.material.transparent).toBe(false);
  });
  expect(material.vertexShader).toContain(
    "gl_Position.z += 0.0003 * gl_Position.w",
  );
  depth.dispose();
});

it("reuses two local mesh buffers and exposes only a stable avatar endpoint", () => {
  const { depth, meshes } = fixture();
  [FEMALE_BUST, MALE_BUST].forEach((data, index) => {
    expect(meshes[index].geometry.getAttribute("position").array).toBe(
      data.positions,
    );
    expect(meshes[index].geometry.index?.array).toBe(data.triangles);
  });
  const geometries = meshes.map((mesh) => mesh.geometry);
  depth.setMode("female", true);
  expect(depth.object.visible).toBe(true);
  expect(meshes.map((mesh) => mesh.visible)).toEqual([true, false]);
  depth.setMode("male", false);
  expect(depth.object.visible).toBe(false);
  depth.setMode("male", true);
  expect(meshes.map((mesh) => mesh.visible)).toEqual([false, true]);
  depth.setMode("core", true);
  expect(depth.object.visible).toBe(false);
  depth.setMode("female", true);
  expect(meshes.map((mesh) => mesh.geometry)).toEqual(geometries);
  depth.dispose();
});

it("shares the live activity and timing uniforms without copying their values", () => {
  const { depth, uniforms, material } = fixture();
  Object.entries(uniforms).forEach(([name, uniform]) => {
    expect(material.uniforms[name]).toBe(uniform);
    expect(material.vertexShader).toContain(name);
  });
  uniforms.uTime.value = 7;
  uniforms.uLevel.value = 0.8;
  expect(material.uniforms.uTime.value).toBe(7);
  expect(material.uniforms.uLevel.value).toBe(0.8);
  depth.dispose();
});

it("marks its existing buffers and material for upload after context recovery", () => {
  const { depth, meshes, material } = fixture();
  const materialVersion = material.version;
  const versions = meshes.map((mesh) => [
    (mesh.geometry.getAttribute("position") as BufferAttribute).version,
    mesh.geometry.index?.version ?? -1,
  ]);
  depth.restore();
  expect(material.version).toBe(materialVersion + 1);
  meshes.forEach((mesh, index) => {
    expect(
      (mesh.geometry.getAttribute("position") as BufferAttribute).version,
    ).toBe(versions[index][0] + 1);
    expect(mesh.geometry.index?.version).toBe(versions[index][1] + 1);
  });
  depth.dispose();
});

it("disposes each owned resource exactly once and remains inert afterwards", () => {
  const { depth, meshes, material } = fixture();
  const disposedGeometry = meshes.map((mesh) =>
    vi.spyOn(mesh.geometry, "dispose"),
  );
  const disposedMaterial = vi.spyOn(material, "dispose");
  depth.dispose();
  const version = material.version;
  depth.dispose();
  depth.restore();
  depth.setMode("female", true);
  disposedGeometry.forEach((dispose) =>
    expect(dispose).toHaveBeenCalledTimes(1),
  );
  expect(disposedMaterial).toHaveBeenCalledTimes(1);
  expect(depth.object.visible).toBe(false);
  expect(depth.object.children).toHaveLength(0);
  expect(material.version).toBe(version);
});
