import { useEffect, useRef } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { Mode } from "../types";

const INK = 0x141414;
const LIME = 0xb6e36b;
const BLUE = 0x4b4bf5;
const PINK = 0xe5489a;
const WHITE = 0xf4f5ff;

const glossy = (color: number, extra: Partial<THREE.MeshPhysicalMaterialParameters> = {}) =>
  new THREE.MeshPhysicalMaterial({ color, roughness: 0.28, metalness: 0.05, clearcoat: 1, clearcoatRoughness: 0.12, ...extra });

/** Analyst: a stack of database discs. Each disc can lift apart. */
function buildDatabase() {
  const group = new THREE.Group();
  const parts: { mesh: THREE.Object3D; base: THREE.Vector3; spread: THREE.Vector3; spin: number }[] = [];
  const colors = [INK, WHITE, INK, LIME];
  colors.forEach((c, i) => {
    const disc = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 0.42, 72, 1), glossy(c));
    disc.add(body);
    // a thin rim line, like the outlined illustrations
    const rim = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.018, 8, 96), glossy(c === INK ? LIME : INK, { roughness: 0.4 }));
    rim.rotation.x = Math.PI / 2;
    rim.position.y = 0.21;
    disc.add(rim);
    if (i === colors.length - 1) {
      // bar chart growing out of the top disc
      [0.55, 0.9, 1.25].forEach((h, j) => {
        const bar = new THREE.Mesh(new RoundedBoxGeometry(0.22, h, 0.22, 3, 0.06), glossy(j === 2 ? BLUE : INK));
        bar.position.set(-0.36 + j * 0.36, 0.21 + h / 2, 0);
        disc.add(bar);
      });
    }
    const base = new THREE.Vector3(0, -0.75 + i * 0.5, 0);
    disc.position.copy(base);
    group.add(disc);
    parts.push({ mesh: disc, base, spread: new THREE.Vector3(0, (i - 1.5) * 0.42, 0), spin: (i % 2 ? 1 : -1) * 0.6 });
  });
  // orbiting chips: query results flying around
  const chipGeo = new RoundedBoxGeometry(0.34, 0.2, 0.06, 3, 0.05);
  [PINK, BLUE, LIME, WHITE].forEach((c, i) => {
    const chip = new THREE.Mesh(chipGeo, glossy(c));
    const a = (i / 4) * Math.PI * 2;
    const base = new THREE.Vector3(Math.cos(a) * 1.85, -0.2 + i * 0.28, Math.sin(a) * 1.85);
    chip.position.copy(base);
    group.add(chip);
    parts.push({ mesh: chip, base, spread: base.clone().multiplyScalar(0.35), spin: 1.5 });
  });
  return { group, parts };
}

/** General: rounded cubes snapping together, like building blocks of a plan. */
function buildBlocks() {
  const group = new THREE.Group();
  const parts: { mesh: THREE.Object3D; base: THREE.Vector3; spread: THREE.Vector3; spin: number }[] = [];
  const geo = new RoundedBoxGeometry(0.78, 0.78, 0.78, 4, 0.14);
  const colors = [INK, LIME, WHITE, BLUE, WHITE, INK, PINK, WHITE];
  let k = 0;
  for (const x of [-0.42, 0.42]) for (const y of [-0.42, 0.42]) for (const z of [-0.42, 0.42]) {
    const cube = new THREE.Mesh(geo, glossy(colors[k++]));
    const base = new THREE.Vector3(x, y, z);
    cube.position.copy(base);
    group.add(cube);
    parts.push({ mesh: cube, base, spread: base.clone().multiplyScalar(0.9), spin: 0.8 });
  }
  return { group, parts };
}

/**
 * A glossy 3D object that follows the mouse, comes apart when hovered or while the
 * agent works, and spins up when busy. Transparent canvas, so it sits on the page.
 */
export function Hero3D({ mode, busy = false, small = false, className }: { mode: Mode; busy?: boolean; small?: boolean; className?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const busyRef = useRef(busy);
  busyRef.current = busy;

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 2 : 1.75));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    const key = new THREE.DirectionalLight(0xffffff, 1.4);
    key.position.set(3, 5, 4);
    scene.add(key, new THREE.AmbientLight(0xffffff, 0.35));

    const camera = new THREE.PerspectiveCamera(small ? 34 : 30, 1, 0.1, 50);
    camera.position.set(0, small ? 1.6 : 1.2, small ? 6.6 : 7.2);
    camera.lookAt(0, 0, 0);

    const { group, parts } = mode === "analyst" ? buildDatabase() : buildBlocks();
    const pivot = new THREE.Group();
    pivot.add(group);
    pivot.rotation.x = 0.35;
    scene.add(pivot);

    // soft contact shadow
    const shadow = new THREE.Mesh(
      new THREE.CircleGeometry(1.5, 48),
      new THREE.MeshBasicMaterial({ color: 0x1a1d40, transparent: true, opacity: 0.12, depthWrite: false }),
    );
    shadow.rotation.x = -Math.PI / 2;
    shadow.position.y = -1.55;
    shadow.scale.set(1.3, 1, 1);
    if (!small) scene.add(shadow);

    const resize = () => {
      const w = el.clientWidth || 1, h = el.clientHeight || 1;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    const mouse = { x: 0, y: 0 };
    let hover = 0, hoverTarget = 0, open = 0, speed = 0.25, intro = 0, visible = true;
    const onMove = (e: PointerEvent) => { mouse.x = (e.clientX / innerWidth) * 2 - 1; mouse.y = (e.clientY / innerHeight) * 2 - 1; };
    const enter = () => { hoverTarget = 1; };
    const leave = () => { hoverTarget = 0; };
    let kick = 0;
    const click = () => { kick = 1; };
    addEventListener("pointermove", onMove);
    el.addEventListener("pointerenter", enter);
    el.addEventListener("pointerleave", leave);
    el.addEventListener("click", click);
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; });
    io.observe(el);

    const clock = new THREE.Clock();
    let frame = 0;
    const loop = () => {
      frame = requestAnimationFrame(loop);
      const dt = Math.min(clock.getDelta(), 0.05);
      if (!visible) return;
      const t = clock.elapsedTime;
      intro = Math.min(1, intro + dt * 0.9);
      const e = 1 - Math.pow(1 - intro, 3);
      hover += (hoverTarget - hover) * 0.08;
      const target = Math.max(hover, busyRef.current ? 0.55 + Math.sin(t * 2.2) * 0.25 : 0, kick);
      open += (target - open) * 0.07;
      kick *= 0.94;
      speed += ((busyRef.current ? 1.8 : 0.25) + kick * 6 - speed) * 0.04;

      if (!reduce) group.rotation.y += dt * speed;
      pivot.rotation.x += (0.35 + mouse.y * 0.25 - pivot.rotation.x) * 0.06;
      pivot.rotation.z += (-mouse.x * 0.18 - pivot.rotation.z) * 0.06;
      pivot.position.y = Math.sin(t * 1.1) * 0.08;
      pivot.scale.setScalar(0.6 + 0.4 * e);

      parts.forEach((p, i) => {
        const o = open + (1 - e) * 1.4; // starts exploded, assembles in
        p.mesh.position.set(p.base.x + p.spread.x * o, p.base.y + p.spread.y * o, p.base.z + p.spread.z * o);
        p.mesh.rotation.y = o * p.spin + (reduce ? 0 : Math.sin(t + i) * 0.04 * open);
      });
      shadow.scale.setScalar(1.15 - (pivot.position.y + 0.08) * 0.6 + open * 0.15);
      renderer.render(scene, camera);
    };
    loop();

    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      io.disconnect();
      removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerenter", enter);
      el.removeEventListener("pointerleave", leave);
      el.removeEventListener("click", click);
      scene.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        (Array.isArray(m.material) ? m.material : m.material ? [m.material] : []).forEach((x) => x.dispose());
      });
      scene.environment?.dispose();
      pmrem.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [mode, small]);

  return <div ref={host} className={className} aria-hidden style={{ cursor: small ? "default" : "grab" }} />;
}
