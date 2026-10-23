import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type {
  BufferAttribute,
  BufferGeometry,
  PerspectiveCamera,
  Points,
  Scene,
  ShaderMaterial,
} from "three";
import { ParticleScene } from "../src/visualization/ParticleScene";

// JSDOM cannot create a GPU context. Keep Three geometry/materials and the full
// scene/morph implementation real; replace only the native renderer boundary.
const gpu = vi.hoisted(() => ({ renderers: [] as NativeRenderer[] }));
type NativeRenderer = {
  domElement: HTMLCanvasElement;
  debug: { onShaderError?: () => void };
  setClearColor: ReturnType<typeof vi.fn>;
  setPixelRatio: ReturnType<typeof vi.fn>;
  setSize: ReturnType<typeof vi.fn>;
  render: ReturnType<typeof vi.fn>;
  dispose: ReturnType<typeof vi.fn>;
  forceContextLoss: ReturnType<typeof vi.fn>;
};
vi.mock("three", async (importOriginal) => {
  const original = await importOriginal<typeof import("three")>();
  return {
    ...original,
    WebGLRenderer: class implements NativeRenderer {
      domElement = document.createElement("canvas");
      debug: NativeRenderer["debug"] = {};
      setClearColor = vi.fn();
      setPixelRatio = vi.fn();
      setSize = vi.fn();
      render = vi.fn();
      dispose = vi.fn();
      forceContextLoss = vi.fn();
      constructor() {
        gpu.renderers.push(this);
      }
    },
  };
});

let frames: Map<number, FrameRequestCallback>;
let nextFrame: number;
let now: number;
const scenes: ParticleScene[] = [];
const hosts: HTMLElement[] = [];

function host(width = 800, height = 440) {
  const element = document.createElement("div");
  Object.defineProperties(element, {
    clientWidth: { value: width, configurable: true },
    clientHeight: { value: height, configurable: true },
  });
  document.body.appendChild(element);
  hosts.push(element);
  return element;
}

function frame(time: number) {
  now = time;
  const pending = [...frames.values()];
  frames.clear();
  pending.forEach((callback) => callback(time));
}

function points() {
  const [scene] = gpu.renderers[0].render.mock.lastCall as [
    Scene,
    PerspectiveCamera,
  ];
  return scene.children[0] as Points<BufferGeometry, ShaderMaterial>;
}

beforeEach(() => {
  gpu.renderers.length = 0;
  frames = new Map();
  nextFrame = 0;
  now = 0;
  vi.spyOn(performance, "now").mockImplementation(() => now);
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  vi.stubGlobal("ResizeObserver", undefined);
  vi.stubGlobal("IntersectionObserver", undefined);
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
    frames.set(++nextFrame, callback);
    return nextFrame;
  });
  vi.stubGlobal("cancelAnimationFrame", (id: number) => frames.delete(id));
});

afterEach(() => {
  scenes.splice(0).forEach((scene) => scene.dispose());
  hosts.splice(0).forEach((element) => element.remove());
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("stops on context loss and signals readiness only after restored rendering succeeds", () => {
  const onError = vi.fn();
  const onReady = vi.fn();
  const onCoreVisibility = vi.fn();
  const scene = new ParticleScene(host(), {
    mode: "female",
    reducedMotion: false,
    onError,
    onReady,
    onCoreVisibility,
  });
  scenes.push(scene);
  expect(onReady).not.toHaveBeenCalled();
  frame(0);
  expect(onReady).toHaveBeenCalledTimes(1);
  const { domElement } = gpu.renderers[0];
  const lost = new Event("webglcontextlost", { cancelable: true });
  domElement.dispatchEvent(lost);
  expect(lost.defaultPrevented).toBe(true);
  expect(onError).toHaveBeenCalledTimes(1);
  expect(frames.size).toBe(0);
  onCoreVisibility.mockClear();
  scene.setReducedMotion(true);
  scene.setMode("male");
  expect(frames.size).toBe(0);
  expect(onCoreVisibility).not.toHaveBeenCalled();
  domElement.dispatchEvent(new Event("webglcontextrestored"));
  expect(onReady).toHaveBeenCalledTimes(1);
  expect(frames.size).toBe(1);
  frame(1500);
  expect(onReady).toHaveBeenCalledTimes(2);
  expect(onCoreVisibility.mock.lastCall?.[0]).toBe(0);
  frame(1534);
  expect(onReady).toHaveBeenCalledTimes(2);
});

it("keeps CORE visible and stops drawing when a shader fails during render", () => {
  const onError = vi.fn();
  const onReady = vi.fn();
  const onCoreVisibility = vi.fn();
  const scene = new ParticleScene(host(), {
    mode: "female",
    reducedMotion: false,
    onError,
    onReady,
    onCoreVisibility,
  });
  scenes.push(scene);
  const renderer = gpu.renderers[0];
  renderer.render.mockImplementation(() => renderer.debug.onShaderError?.());
  frame(0);
  expect(onError).toHaveBeenCalledWith(
    expect.stringMatching(/shader is unsupported/),
  );
  expect(onReady).not.toHaveBeenCalled();
  expect(onCoreVisibility).toHaveBeenLastCalledWith(1);
  expect(renderer.domElement.style.visibility).toBe("hidden");
  expect(frames.size).toBe(0);
  scene.setReducedMotion(true);
  expect(onCoreVisibility).toHaveBeenLastCalledWith(1);
  scene.setMode("male");
  frame(1500);
  expect(renderer.render).toHaveBeenCalledTimes(1);
  expect(frames.size).toBe(0);
});

it("reuses canvas, geometry and material through rapid switches and uploads new endpoints", () => {
  const container = host();
  const scene = new ParticleScene(container, {
    mode: "core",
    reducedMotion: false,
  });
  scenes.push(scene);
  frame(0);
  const originalPoints = points();
  const { geometry, material } = originalPoints;
  const [renderedScene] = gpu.renderers[0].render.mock.lastCall as [Scene];
  const glow = renderedScene.children[1] as Points<
    BufferGeometry,
    ShaderMaterial
  >;
  expect(glow.geometry).toBe(geometry);
  expect(glow.material.uniforms.uTime).toBe(material.uniforms.uTime);
  expect(glow.material.uniforms.uMorph).toBe(material.uniforms.uMorph);
  expect(Object.keys(geometry.attributes).length).toBeLessThanOrEqual(16);
  expect(geometry.getAttribute("aFromNormal").count).toBe(
    geometry.getAttribute("position").count,
  );
  const source = geometry.getAttribute("position") as BufferAttribute;
  const target = geometry.getAttribute("aTarget") as BufferAttribute;
  const sourceVersion = source.version;
  const targetVersion = target.version;
  const core = source.array.slice();
  scene.setMode("female");
  const female = target.array.slice();
  now = 370;
  scene.setMode("male");
  expect(source.array).not.toEqual(core);
  expect(source.array).not.toEqual(female);
  expect(source.version).toBeGreaterThan(sourceVersion);
  expect(target.version).toBeGreaterThan(targetVersion);
  expect(material.uniforms.uMorph.value).toBe(0);
  now = 450;
  scene.setMode("core");
  frame(2000);
  expect(points()).toBe(originalPoints);
  expect(points().geometry).toBe(geometry);
  expect(points().material).toBe(material);
  expect(material.uniforms.uMorph.value).toBe(1);
  expect(container.querySelectorAll("canvas")).toHaveLength(1);
  expect(gpu.renderers).toHaveLength(1);
  expect(gpu.renderers[0].dispose).not.toHaveBeenCalled();
});

it("uses single event-driven frames under reduced motion and applies measured activity", () => {
  const scene = new ParticleScene(host(), {
    mode: "female",
    reducedMotion: true,
  });
  scenes.push(scene);
  frame(0);
  expect(frames.size).toBe(0);
  const { material } = points();
  expect(material.uniforms.uMotion.value).toBe(0);
  scene.setActivity("speaking", 0.42);
  frame(40);
  expect(material.uniforms.uLevel.value).toBe(0.42);
  expect(material.uniforms.uActivity.value).toBe(2);
  expect(frames.size).toBe(0);
  scene.setMode("male");
  frame(80);
  expect(material.uniforms.uMorph.value).toBe(1);
  expect(frames.size).toBe(0);
  scene.setReducedMotion(false);
  frame(120);
  expect(frames.size).toBe(1);
  scene.setReducedMotion(true);
  frame(160);
  expect(frames.size).toBe(0);
});

it("uses invisible surface occlusion only after human particles settle", () => {
  const scene = new ParticleScene(host(), {
    mode: "female",
    reducedMotion: false,
  });
  scenes.push(scene);
  frame(0);
  const [renderedScene] = gpu.renderers[0].render.mock.lastCall as [Scene];
  const depth = renderedScene.getObjectByName("avatar-surface-depth")!;
  expect(depth.visible).toBe(true);
  scene.setMode("male");
  frame(300);
  expect(depth.visible).toBe(false);
  frame(1500);
  expect(depth.visible).toBe(true);
  scene.setMode("core");
  frame(3000);
  expect(depth.visible).toBe(false);
});

it.each(["core", "female", "male"] as const)(
  "routes real amplitude states without changing %s mode",
  (mode) => {
    const scene = new ParticleScene(host(), { mode, reducedMotion: true });
    scenes.push(scene);
    frame(0);
    const { material } = points();
    for (const [state, code, level] of [
      ["listening", 1, 0.65],
      ["thinking", 3, 0],
      ["speaking", 2, 0.42],
      ["mic_off", 0, 0],
    ] as const) {
      scene.setActivity(state, level);
      frame(now + 40);
      expect(material.uniforms.uActivity.value).toBe(code);
      expect(material.uniforms.uLevel.value).toBe(level);
      expect(material.uniforms.uCore.value).toBe(mode === "core" ? 1 : 0);
      expect(frames.size).toBe(0);
    }
  },
);

it("resizes within geometry capacity and suspends drawing at zero size", () => {
  const container = host();
  const scene = new ParticleScene(container, {
    mode: "female",
    reducedMotion: true,
  });
  scenes.push(scene);
  frame(0);
  const { geometry } = points();
  const desktopCount = geometry.drawRange.count;
  expect(desktopCount).toBeGreaterThan(0);
  expect(desktopCount).toBeLessThanOrEqual(
    geometry.getAttribute("position").count,
  );
  Object.defineProperty(container, "clientWidth", {
    value: 360,
    configurable: true,
  });
  window.dispatchEvent(new Event("resize"));
  frame(40);
  expect(gpu.renderers[0].setSize).toHaveBeenLastCalledWith(360, 440, false);
  expect(geometry.drawRange.count).toBeLessThanOrEqual(desktopCount);
  const calls = gpu.renderers[0].render.mock.calls.length;
  Object.defineProperty(container, "clientWidth", {
    value: 0,
    configurable: true,
  });
  window.dispatchEvent(new Event("resize"));
  expect(frames.size).toBe(0);
  scene.setActivity("speaking", 0.8);
  frame(80);
  expect(gpu.renderers[0].render).toHaveBeenCalledTimes(calls);
  Object.defineProperty(container, "clientWidth", {
    value: 500,
    configurable: true,
  });
  window.dispatchEvent(new Event("resize"));
  frame(120);
  expect(gpu.renderers[0].render).toHaveBeenCalledTimes(calls + 1);
});

it("disposes owned GPU resources once, cancels frames and removes native listeners", () => {
  const onError = vi.fn();
  const scene = new ParticleScene(host(), {
    mode: "male",
    reducedMotion: false,
    onError,
  });
  scenes.push(scene);
  frame(0);
  const { geometry, material } = points();
  const geometryDisposed = vi.fn();
  const materialDisposed = vi.fn();
  const [renderedScene] = gpu.renderers[0].render.mock.lastCall as [Scene];
  const glowMaterial = (
    renderedScene.children[1] as Points<BufferGeometry, ShaderMaterial>
  ).material;
  const glowDisposed = vi.fn();
  glowMaterial.addEventListener("dispose", glowDisposed);
  geometry.addEventListener("dispose", geometryDisposed);
  material.addEventListener("dispose", materialDisposed);
  const renderer = gpu.renderers[0];
  const staleFrame = [...frames.values()][0];
  scene.dispose();
  scene.dispose();
  expect(frames.size).toBe(0);
  expect(geometryDisposed).toHaveBeenCalledTimes(1);
  expect(materialDisposed).toHaveBeenCalledTimes(1);
  expect(glowDisposed).toHaveBeenCalledTimes(1);
  expect(renderer.dispose).toHaveBeenCalledTimes(1);
  expect(renderer.forceContextLoss).toHaveBeenCalledTimes(1);
  expect(renderer.domElement.parentNode).toBeNull();
  const renders = renderer.render.mock.calls.length;
  const sizes = renderer.setSize.mock.calls.length;
  staleFrame(100);
  window.dispatchEvent(new Event("resize"));
  renderer.domElement.dispatchEvent(
    new Event("webglcontextlost", { cancelable: true }),
  );
  expect(renderer.render).toHaveBeenCalledTimes(renders);
  expect(renderer.setSize).toHaveBeenCalledTimes(sizes);
  expect(onError).not.toHaveBeenCalled();
  expect(frames.size).toBe(0);
});

it("caps continuous drawing on high-refresh displays without delaying reduced-motion updates", () => {
  const scene = new ParticleScene(host(), {
    mode: "female",
    reducedMotion: false,
  });
  scenes.push(scene);
  frame(1);
  const renderer = gpu.renderers[0];
  expect(renderer.render).toHaveBeenCalledTimes(1);
  frame(5);
  frame(9);
  frame(13);
  expect(renderer.render).toHaveBeenCalledTimes(1);
  frame(18);
  expect(renderer.render).toHaveBeenCalledTimes(2);
  scene.setReducedMotion(true);
  frame(19);
  expect(renderer.render).toHaveBeenCalledTimes(3);
  expect(frames.size).toBe(0);
});
