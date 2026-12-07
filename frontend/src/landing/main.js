import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import Lenis from 'lenis';

const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const mouse = { x: 0, y: 0, sx: 0, sy: 0 };
addEventListener('pointermove', (e) => { mouse.x = e.clientX / innerWidth * 2 - 1; mouse.y = e.clientY / innerHeight * 2 - 1; });

/* =========================================================
   Smooth inertial scrolling (falls back to native)
   ========================================================= */
history.scrollRestoration = 'manual';
scrollTo(0, 0);
let lenis = null;
if (!reduce) {
  lenis = new Lenis({ lerp: 0.085, smoothWheel: true, wheelMultiplier: 0.9 });
  document.documentElement.style.scrollBehavior = 'auto';
  window.lenis = lenis;
}
document.querySelectorAll('a[href^="#"]').forEach((a) => a.addEventListener('click', (e) => {
  const el = document.querySelector(a.getAttribute('href'));
  if (!el) return;
  e.preventDefault();
  if (lenis) lenis.scrollTo(el, { offset: 0, duration: 1.6 });
  else el.scrollIntoView({ behavior: 'smooth' });
}));

/* =========================================================
   Shared helpers
   ========================================================= */
function sectionProgress(el) {
  const r = el.getBoundingClientRect();
  return clamp(-r.top / (r.height - innerHeight), 0, 1);
}
function onScreen(el, margin = 200) {
  const r = el.getBoundingClientRect();
  return r.bottom > -margin && r.top < innerHeight + margin;
}
function discStack(material, topMaterial, spacing = 0.78) {
  const g = new THREE.Group();
  const discs = [];
  for (let i = 0; i < 3; i++) {
    const d = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.5, 0.62, 72, 1), i === 0 && topMaterial ? topMaterial : material);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.06, 12, 96), i === 0 && topMaterial ? topMaterial : material);
    rim.rotation.x = Math.PI / 2; rim.position.y = 0.31;
    const rim2 = rim.clone(); rim2.position.y = -0.31;
    d.add(body, rim, rim2);
    d.userData.base = (1 - i) * spacing;
    d.position.y = d.userData.base;
    g.add(d);
    discs.push(d);
  }
  return { group: g, discs };
}

/* =========================================================
   1. HERO: database drawn in code characters
   ========================================================= */
const hero = document.querySelector('.hero');
const heroCopy = document.querySelector('.hero-copy');
const stage = document.getElementById('asciiStage');
const labels = [...document.querySelectorAll('.layer-label')];
const annotation = document.querySelector('.annotation');
const bubble = document.querySelector('.bubble');
const tokens = [...document.querySelectorAll('.tok')];

const aRenderer = new THREE.WebGLRenderer({ antialias: false });
const aScene = new THREE.Scene();
aRenderer.setClearColor(0xffffff, 0); // transparent: alpha tells object from background
const aCam = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
aCam.position.set(0, 0, 11.5);
aScene.add(new THREE.AmbientLight(0xffffff, 0.55));
const key = new THREE.DirectionalLight(0xffffff, 2.4); key.position.set(-5, 7, 6); aScene.add(key);
const fill = new THREE.PointLight(0xffffff, 6, 30); fill.position.set(5, -2, 6); aScene.add(fill);
const aMat = new THREE.MeshStandardMaterial({ color: 0xeeeeee, roughness: 0.6, metalness: 0.0 });
const heroDb = discStack(aMat, new THREE.MeshStandardMaterial({ color: 0x9a9aff, roughness: 0.45 }), 1.12);
// middle disc gets a lime tint so the three layers read apart
heroDb.discs[1].children.forEach((m) => { m.material = new THREE.MeshStandardMaterial({ color: 0xd2f0a0, roughness: 0.55 }); });
aScene.add(heroDb.group);
// a few "data points" orbiting the stack
const pinkMat = new THREE.MeshStandardMaterial({ color: 0xff9ccc, roughness: 0.5 });
const orbit = new THREE.Group();
for (let i = 0; i < 9; i++) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(0.13 + (i % 3) * 0.05, 16, 16), i % 3 === 0 ? pinkMat : aMat);
  const a = (i / 9) * Math.PI * 2;
  m.position.set(Math.cos(a) * 2.6, Math.sin(a * 2) * 0.5, Math.sin(a) * 2.6);
  orbit.add(m);
}
aScene.add(orbit);

// Own ASCII renderer: render small, read pixels, draw glyphs on a grid.
// The body of the database is "written" in the SQL it runs; a scan line sweeps
// down like a query, and characters near the cursor flip to bits.
const CELL_W = 7, CELL_H = 11;
const EDGE = ' .:-=+';
const SQL = "SELECT city, SUM(net_paise)/100 AS revenue FROM orders_v2 WHERE status='delivered' GROUP BY city ORDER BY 2 DESC; ";
const asciiCanvas = document.createElement('canvas');
stage.appendChild(asciiCanvas);
const actx = asciiCanvas.getContext('2d');
let cols = 0, rows = 0, rt = null, pixels = null;
const effect = { domElement: asciiCanvas };
const pointer = { x: -9999, y: -9999 };
addEventListener('pointermove', (e) => { pointer.x = e.clientX; pointer.y = e.clientY; });
function sizeAscii() {
  const w = stage.clientWidth, h = stage.clientHeight, dpr = Math.min(devicePixelRatio, 2);
  cols = Math.floor(w / CELL_W); rows = Math.floor(h / CELL_H);
  asciiCanvas.width = cols * CELL_W * dpr; asciiCanvas.height = rows * CELL_H * dpr;
  asciiCanvas.style.width = cols * CELL_W + 'px'; asciiCanvas.style.height = rows * CELL_H + 'px';
  actx.setTransform(dpr, 0, 0, dpr, 0, 0);
  aRenderer.setSize(cols, rows, false);
  rt?.dispose();
  rt = new THREE.WebGLRenderTarget(cols, rows);
  pixels = new Uint8Array(cols * rows * 4);
  aCam.aspect = (cols * CELL_W) / (rows * CELL_H); aCam.updateProjectionMatrix();
}
// colour by surface hue and shade (ink, blue, lime-ish, pink), 4 strengths each
const PALETTE = {
  ink: ['rgba(20,20,20,.28)', 'rgba(20,20,20,.5)', 'rgba(20,20,20,.75)', '#141414'],
  blue: ['rgba(75,75,245,.35)', 'rgba(75,75,245,.6)', 'rgba(75,75,245,.85)', '#3434d8'],
  lime: ['rgba(95,143,30,.4)', 'rgba(95,143,30,.65)', 'rgba(95,143,30,.85)', '#4a7a12'],
  pink: ['rgba(229,72,154,.45)', 'rgba(229,72,154,.7)', 'rgba(229,72,154,.9)', '#c42d7d'],
};
function renderAscii(t = 0) {
  aRenderer.setRenderTarget(rt);
  aRenderer.render(aScene, aCam);
  aRenderer.readRenderTargetPixels(rt, 0, 0, cols, rows, pixels);
  aRenderer.setRenderTarget(null);
  actx.clearRect(0, 0, cols * CELL_W, rows * CELL_H);
  actx.font = `700 ${CELL_H}px "JetBrains Mono", monospace`;
  actx.textBaseline = 'top';
  const scan = ((t * 0.28) % 1.25) * rows - rows * 0.1;
  const r0 = asciiCanvas.getBoundingClientRect();
  const sx = r0.width ? cols / r0.width : 0;
  const px = (pointer.x - r0.left) * sx, py = (pointer.y - r0.top) * (rows / (r0.height || 1));
  const shift = Math.floor(t * 9);
  let color = '';
  for (let y = 0; y < rows; y++) {
    const row = (rows - 1 - y) * cols; // WebGL rows are bottom-up
    const nearScan = Math.abs(y - scan);
    for (let x = 0; x < cols; x++) {
      const i = (row + x) * 4;
      if (pixels[i + 3] < 40) continue; // background
      const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2];
      const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
      const dark = 1 - lum;
      const hue = b > r + 25 && b > g ? 'blue' : g > b + 20 && g > r - 10 ? 'lime' : r > b + 30 && r > g + 30 ? 'pink' : 'ink';
      const level = Math.min(3, 1 + Math.floor(dark * 4.5));
      const edge = pixels[i + 3] < 200;
      let ch = edge ? EDGE[2 + (x + y) % 4] : SQL[(x + y * 13 + shift) % SQL.length];
      if (ch === ' ') ch = '·';
      let c = PALETTE[hue][level];
      const dx = x - px, dy = (y - py) * 1.6, near = dx * dx + dy * dy;
      if (near < 60) { ch = ((x * 7 + y * 3 + shift) & 1) ? '1' : '0'; c = PALETTE.pink[3]; }
      else if (nearScan < 1.2) { c = PALETTE.blue[3]; ch = edge ? '=' : '#'; }
      if (c !== color) { actx.fillStyle = color = c; }
      actx.fillText(ch, x * CELL_W, y * CELL_H);
    }
  }
}
sizeAscii();
addEventListener('resize', sizeAscii);

let spin = 0;
document.getElementById('spinBtn').addEventListener('click', () => { spin = 14; });
const bubbleLines = ["Hi, I'm your analyst", 'Ask me about revenue', 'I only run SELECT', 'Want the SQL? Always.', 'Paise, not rupees. Noted.'];
let bi = 0;
const bubbleText = document.getElementById('bubbleText');
document.getElementById('bubbleBtn').addEventListener('click', () => {
  bubbleText.classList.add('swap');
  setTimeout(() => { bi = (bi + 1) % bubbleLines.length; bubbleText.textContent = bubbleLines[bi]; bubbleText.classList.remove('swap'); }, 200);
});
setInterval(() => { if (!document.hidden && sectionProgress(hero) < 0.05) document.getElementById('bubbleBtn').click(); }, 4200);

const tmpV = new THREE.Vector3();
function heroFrame(t, dt) {
  if (!onScreen(hero, 0)) return;
  const p = sectionProgress(hero);
  const sep = smooth(0.12, 0.62, p);

  // copy lifts away, object grows and splits
  heroCopy.style.transform = `translateY(${-p * 220}px)`;
  heroCopy.style.opacity = String(1 - smooth(0.05, 0.3, p));
  annotation.style.opacity = bubble.style.opacity = String(1 - smooth(0.04, 0.2, p));
  effect.domElement.style.transform = `translateY(${-sep * 60}px) scale(${1 + sep * 0.18})`;
  tokens.forEach((el, i) => {
    const d = parseFloat(el.style.getPropertyValue('--d')) || 0.5;
    el.style.transform = `translate(${mouse.sx * d * -30}px, ${mouse.sy * d * -20 - p * 400 * d}px)`;
  });

  spin *= Math.pow(0.04, dt);
  const g = heroDb.group;
  g.rotation.y += dt * (0.35 + spin) ;
  g.rotation.x = lerp(g.rotation.x, 0.42 + mouse.sy * 0.25 - sep * 0.15, 0.08);
  g.rotation.z = lerp(g.rotation.z, -mouse.sx * 0.18, 0.08);
  g.position.x = lerp(g.position.x, mouse.sx * 0.35, 0.06);
  heroDb.discs.forEach((d, i) => {
    const target = d.userData.base * (1 + sep * 1.85) + Math.sin(t * 1.4 + i) * 0.04;
    d.position.y = lerp(d.position.y, target, 0.2);
    d.rotation.y = sep * (i - 1) * 0.6;
  });
  orbit.rotation.y = -t * 0.5;
  orbit.rotation.x = 0.4 + g.rotation.x * 0.3;
  orbit.scale.setScalar(1 + sep * 0.4);

  renderAscii(t);

  // labels follow each layer
  const sw = stage.clientWidth, sh = stage.clientHeight;
  const sr = stage.getBoundingClientRect(), wr = stage.parentElement.getBoundingClientRect();
  const scale = 1 + sep * 0.18;
  labels.forEach((el, i) => {
    tmpV.set(1.7, 0, 0);
    heroDb.discs[i].localToWorld(tmpV.set(0, 0, 0));
    tmpV.x = 1.8;
    tmpV.project(aCam);
    const x = (tmpV.x * 0.5 + 0.5) * sw, y = (-tmpV.y * 0.5 + 0.5) * sh;
    const cx = sr.left - wr.left + sw / 2 + (x - sw / 2) * scale + 40;
    const cy = sr.top - wr.top + sh / 2 + (y - sh / 2) * scale - sep * 60;
    const show = smooth(0.32 + i * 0.05, 0.5 + i * 0.05, p);
    el.style.opacity = String(show);
    el.style.transform = `translate(${cx}px, ${cy}px) translate(-0%, -50%) translateX(${(1 - show) * 30}px)`;
    el.style.left = '0'; el.style.top = '0';
  });
}

// hero headline: split into words for the entrance
(() => {
  const h = document.querySelector('.hero-copy .display');
  let i = 0;
  const walk = (node) => {
    [...node.childNodes].forEach((n) => {
      if (n.nodeType === 3) {
        const frag = document.createDocumentFragment();
        n.textContent.split(/(\s+)/).forEach((w) => {
          if (!w) return;
          if (/^\s+$/.test(w)) return frag.append(' ');
          const s = document.createElement('span'); s.className = 'w'; s.textContent = w; s.style.setProperty('--i', i++); frag.append(s);
        });
        n.replaceWith(frag);
      } else if (n.nodeType === 1 && n.tagName !== 'BR') walk(n);
    });
  };
  walk(h);
})();

/* =========================================================
   2. Glossy 3D objects (real lighting + reflections)
   ========================================================= */
function glossyStage(canvas, { fov = 30, z = 9 } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const cam = new THREE.PerspectiveCamera(fov, 1, 0.1, 100);
  cam.position.set(0, 0, z);
  const key = new THREE.DirectionalLight(0xffffff, 1.2); key.position.set(-3, 5, 4); scene.add(key);
  const size = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
  };
  new ResizeObserver(size).observe(canvas); size();
  return { renderer, scene, cam, render: () => renderer.render(scene, cam) };
}
const inkGloss = new THREE.MeshPhysicalMaterial({ color: 0x17171c, roughness: 0.25, clearcoat: 1, clearcoatRoughness: 0.08, metalness: 0.1 });
const limeGloss = new THREE.MeshPhysicalMaterial({ color: 0xb6e36b, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.1 });
const blueGloss = new THREE.MeshPhysicalMaterial({ color: 0x4b4bf5, roughness: 0.22, clearcoat: 1, clearcoatRoughness: 0.06 });
const whiteGloss = new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.35, clearcoat: 1, clearcoatRoughness: 0.15 });

// 2a. mini database in the process header
const miniCanvas = document.getElementById('miniDb');
const mini = glossyStage(miniCanvas, { fov: 30, z: 10 });
const miniDb = discStack(inkGloss, limeGloss);
miniDb.group.rotation.x = 0.5;
mini.scene.add(miniDb.group);

// 2b. read-only switch you can't flip
const swCanvas = document.getElementById('switchCanvas');
const sw = glossyStage(swCanvas, { fov: 26, z: 11 });
const swGroup = new THREE.Group();
const track = new THREE.Mesh(new RoundedBoxGeometry(5.2, 2.2, 1.1, 8, 1.08), whiteGloss);
const groove = new THREE.Mesh(new RoundedBoxGeometry(4.6, 1.6, 0.4, 8, 0.78), new THREE.MeshPhysicalMaterial({ color: 0xdfe1f0, roughness: 0.6 }));
groove.position.z = 0.42;
const knob = new THREE.Mesh(new THREE.SphereGeometry(0.86, 48, 48), blueGloss);
knob.position.set(-1.35, 0, 0.72);
swGroup.add(track, groove, knob);
swGroup.rotation.set(0.45, -0.25, 0);
sw.scene.add(swGroup);
const knobS = { x: -1.35, v: 0, target: -1.35, wob: 0 };
const switchWrap = document.querySelector('.switch3d');
document.getElementById('switchBtn').addEventListener('click', () => {
  knobS.target = 0.9;           // it tries...
  switchWrap.classList.add('nope');
  setTimeout(() => { knobS.target = -1.35; knobS.wob = 1; }, 260); // ...and snaps back
  setTimeout(() => switchWrap.classList.remove('nope'), 900);
  addTermLine('PRAGMA query_only = OFF;', false);
});

// 2c. big database at the end that tilts with your cursor
const ctaCanvas = document.getElementById('ctaDb');
const cta = glossyStage(ctaCanvas, { fov: 30, z: 10.5 });
const ctaDb = discStack(inkGloss, limeGloss);
cta.scene.add(ctaDb.group);
const ctaGem = new THREE.Mesh(new THREE.IcosahedronGeometry(0.42, 0), blueGloss);
cta.scene.add(ctaGem);
let ctaHover = 0;
ctaCanvas.addEventListener('pointerenter', () => { ctaHover = 1; });
ctaCanvas.addEventListener('pointerleave', () => { ctaHover = 0; });

function objectsFrame(t, dt) {
  if (onScreen(miniCanvas)) {
    miniDb.group.rotation.y += dt * 0.8;
    miniDb.discs.forEach((d, i) => { d.position.y = d.userData.base * (1.08 + 0.18 * Math.max(0, Math.sin(t * 2.2 - i * 0.6))); });
    mini.render();
  }
  if (onScreen(swCanvas)) {
    // spring physics for the knob
    knobS.v += (knobS.target - knobS.x) * 0.16;
    knobS.v *= 0.78;
    knobS.x += knobS.v;
    knobS.wob *= 0.93;
    knob.position.x = knobS.x;
    knob.scale.set(1 + Math.abs(knobS.v) * 0.25, 1 - Math.abs(knobS.v) * 0.18, 1);
    swGroup.rotation.z = Math.sin(t * 28) * 0.05 * knobS.wob;
    swGroup.rotation.y = lerp(swGroup.rotation.y, -0.25 + mouse.sx * 0.2, 0.06);
    swGroup.rotation.x = lerp(swGroup.rotation.x, 0.45 + mouse.sy * 0.15, 0.06);
    sw.render();
  }
  if (onScreen(ctaCanvas)) {
    const g = ctaDb.group;
    g.rotation.y += dt * (0.45 + ctaHover * 1.4);
    g.rotation.x = lerp(g.rotation.x, 0.45 + mouse.sy * 0.35, 0.07);
    g.rotation.z = lerp(g.rotation.z, -mouse.sx * 0.3, 0.07);
    ctaDb.discs.forEach((d, i) => { d.position.y = lerp(d.position.y, d.userData.base * (1 + ctaHover * 0.9) + Math.sin(t * 1.6 + i) * 0.05, 0.12); });
    ctaGem.position.set(Math.cos(t * 1.1) * 2.4, 0.4 + Math.sin(t * 2) * 0.4, Math.sin(t * 1.1) * 2.4);
    ctaGem.rotation.set(t, t * 1.3, 0);
    cta.render();
  }
}

/* =========================================================
   3. Statement pills, reveals
   ========================================================= */
const io = new IntersectionObserver((es) => es.forEach((e) => {
  if (!e.isIntersecting) return;
  e.target.classList.add('in');
  io.unobserve(e.target);
}), { threshold: 0.2 });
document.querySelectorAll('.reveal').forEach((el) => io.observe(el));
const pills = [...document.querySelectorAll('[data-pop]')];
new IntersectionObserver((es, obs) => es.forEach((e) => {
  if (!e.isIntersecting) return;
  pills.forEach((p, i) => setTimeout(() => p.classList.add('in'), i * 260));
  obs.disconnect();
}), { threshold: 0.4 }).observe(document.querySelector('.statement-big'));

/* =========================================================
   4. Process: sticky mock that moves through five steps
   ========================================================= */
const steps = document.getElementById('steps');
const mock = document.getElementById('mock');
const stepperItems = [...document.querySelectorAll('#stepper li')];
const caption = document.getElementById('stepsCaption');
const chip = document.getElementById('mockChip');
const notesEl = document.getElementById('notes');
const askTyped = document.getElementById('askTyped');

const notes = [
  { who: 'CFO', q: 'Revenue looks 100× bigger than last year. Is that real?', a: 'paise → ₹', s: 'unit bug caught', type: 'keep' },
  { who: 'Finance', q: 'What was net revenue last financial year?', a: '₹5.52 Cr', s: 'FY 2025/26, verified', type: 'keep' },
  { who: 'Growth', q: 'Which city has the most active customers?', a: 'Mumbai', s: '312 active on 31 Aug', type: 'keep' },
  { who: 'Ops', q: 'How many orders were actually delivered in Diwali week?', a: '4,816', s: 'delivered, not placed', type: 'keep' },
  { who: 'Founder', q: 'Are the QA test accounts skewing our numbers?', a: '40', s: 'accounts excluded', type: 'keep' },
  { who: 'Category lead', q: 'Which category grew fastest this year?', a: 'Dairy +23.7%', s: 'vs FY 24/25', type: 'keep' },
  { who: 'Investor', q: 'Can it predict next year\'s stock price too?', type: 'noise' },
  { who: 'Sales', q: 'Just change the refund numbers so the chart looks better.', type: 'noise write' },
  { who: 'Eng', q: 'Delete the old orders table, nobody uses it.', type: 'noise write' },
  { who: 'Marketing', q: 'Make one dashboard with every metric. All of them.', type: 'noise' },
];
const scatter = [[3, 8], [24, 4], [46, 9], [70, 5], [80, 30], [5, 40], [30, 58], [56, 62], [76, 64], [14, 74]];
const tidy = [[56, 12], [77, 12], [56, 40], [77, 40], [56, 68], [77, 68]];
let ki = 0;
notes.forEach((n, i) => {
  const el = document.createElement('div');
  el.className = 'note ' + n.type;
  const [x, y] = scatter[i];
  const k = n.type === 'keep' ? tidy[ki++] : [x, y];
  el.style.cssText = `--x:${x}%;--y:${y}%;--kx:${k[0]}%;--ky:${k[1]}%;--r:${(i % 2 ? 1 : -1) * (1 + (i * 7) % 4)}deg;--fx:${(i % 3 - 1) * 260}px;--fy:${(i % 2 ? -1 : 1) * 220}px;--delay:${i * 70}ms`;
  el.innerHTML = `<div class="front"><small>${n.who}</small>${n.q}</div>${n.a ? `<div class="back"><small>${n.who}</small><b>${n.a}</b><span>${n.s}</span></div>` : ''}`;
  notesEl.append(el);
});

const months = ['A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D', 'J', 'F', 'M'];
const monthVals = [41.3, 39.8, 40.5, 43.2, 44.7, 47.9, 58.3, 52.7, 46.2, 45.0, 43.7, 48.4];
const barsEl = document.getElementById('verifyBars');
months.forEach((m, i) => { const b = document.createElement('i'); b.innerHTML = `<span>${m}</span>`; if (i === 6) b.className = 'hi'; barsEl.append(b); });

const captions = [
  '<b>Ask.</b> Questions arrive from everywhere, in plain English.',
  '<b>Plan.</b> Cut the noise, refuse anything that writes, answer what moves the business.',
  '<b>Query.</b> Read-only SQL on the real tables, one statement at a time.',
  '<b>Verify.</b> Objective checks, then a second model. Only then you see a number.',
  '<b>Learn.</b> Corrections become rules, so the same mistake never comes back.',
];
const chips = ['10 new questions', '6 worth answering', 'running · 0.41s', '3 / 3 checks', '5 rules saved'];
const question = 'What was net revenue last financial year?';
let curStep = -1, typer = null;

function setStep(s) {
  if (s === curStep) return;
  curStep = s;
  mock.dataset.step = s;
  stepperItems.forEach((li, i) => { li.classList.toggle('on', i === s); li.classList.toggle('done', i < s); });
  caption.innerHTML = captions[s];
  chip.textContent = chips[s];
  notesEl.className = 'notes' + (s <= 1 ? ' show' : ' away') + (s === 1 ? ' planning' : '');
  const bars = [...barsEl.children];
  bars.forEach((b, i) => { b.style.height = s === 3 ? `${(monthVals[i] / 60) * 100}%` : '0%'; b.style.transitionDelay = `${i * 40}ms`; });
  clearInterval(typer);
  if (s === 0) {
    let n = 0; askTyped.textContent = '';
    typer = setInterval(() => { askTyped.textContent = question.slice(0, ++n); if (n >= question.length) clearInterval(typer); }, 38);
  } else askTyped.textContent = question;
}
stepperItems.forEach((li, i) => li.addEventListener('click', () => {
  const top = steps.offsetTop + (steps.offsetHeight - innerHeight) * ((i + 0.5) / 5);
  lenis ? lenis.scrollTo(top, { duration: 1.2 }) : scrollTo({ top, behavior: 'smooth' });
}));
function stepsFrame() {
  if (!onScreen(steps, 0)) return;
  const p = sectionProgress(steps);
  setStep(Math.min(4, Math.floor(p * 5)));
  mock.style.transform = `perspective(1600px) rotateX(${(1 - smooth(0, 0.08, p)) * 12}deg) scale(${0.94 + smooth(0, 0.08, p) * 0.06})`;
}

/* =========================================================
   5. Safety terminal
   ========================================================= */
const termLog = document.getElementById('termLog');
function addTermLine(sql, ok) {
  const li = document.createElement('li');
  li.innerHTML = `<code></code><b class="${ok ? 'ok' : 'no'}">${ok ? 'allowed' : 'refused'}</b>`;
  li.querySelector('code').textContent = sql;
  termLog.append(li);
  while (termLog.children.length > 6) termLog.firstElementChild.remove();
}
document.getElementById('termForm').addEventListener('submit', (e) => {
  e.preventDefault();
  const input = document.getElementById('termIn');
  const sql = input.value.trim();
  if (!sql) return;
  const ok = /^\s*(select|with)\b/i.test(sql) && !/;\s*\S/.test(sql) && !/\b(insert|update|delete|drop|attach|pragma|alter|create)\b/i.test(sql);
  addTermLine(sql, ok);
  input.value = '';
});

/* =========================================================
   6. Nav state + access form
   ========================================================= */
const navLinks = [...document.querySelectorAll('.nav-pill a')];
['statement', 'steps', 'flow', 'safety', 'ask'].forEach((id) => {
  new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) navLinks.forEach((a) => a.classList.toggle('active', a.getAttribute('href') === '#' + id));
  }), { rootMargin: '-45% 0px -50% 0px' }).observe(document.getElementById(id));
});

const askForm = document.getElementById('askForm');
const askMsg = document.getElementById('askMsg');
askForm.addEventListener('submit', (e) => {
  e.preventDefault();
  const v = document.getElementById('askEmail').value.trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)) {
    askForm.classList.remove('err'); void askForm.offsetWidth; askForm.classList.add('err');
    askMsg.className = 'ask-msg mono err';
    askMsg.textContent = 'That email looks incomplete. Try dana@company.com';
    return;
  }
  askForm.classList.remove('err');
  askMsg.className = 'ask-msg mono ok';
  askMsg.textContent = `✓ Saved. We'll write to ${v} when your seat opens.`;
  askForm.reset();
});

/* =========================================================
   Main loop
   ========================================================= */
let last = performance.now();
function loop(now) {
  const dt = Math.min((now - last) / 1000, 0.05); last = now;
  const t = now / 1000;
  if (lenis) lenis.raf(now);
  mouse.sx = lerp(mouse.sx, mouse.x, 0.06);
  mouse.sy = lerp(mouse.sy, mouse.y, 0.06);
  heroFrame(t, dt);
  stepsFrame();
  objectsFrame(t, dt);
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
document.fonts?.ready.then(() => requestAnimationFrame(() => document.body.classList.add('ready')));
setTimeout(() => document.body.classList.add('ready'), 1200);

/* =========================================================
   Page transition: an ink curtain drops, then the app opens
   (the app lifts the same curtain on arrival)
   ========================================================= */
const curtain = document.createElement('div');
curtain.className = 'page-curtain';
const COLS = ['#4B4BF5', '#E5489A', '#B6E36B', '#4B4BF5', '#E5489A'];
curtain.innerHTML = COLS.map((c, i) => `<span class="pc-col" style="--i:${i};--c:${c}"><b></b><em></em></span>`).join('')
  + '<div class="pc-center"><div class="pc-mark"><svg viewBox="0 0 20 20" aria-hidden="true"><rect x="2" y="10" width="4" height="8" rx="2"/><rect x="8" y="5" width="4" height="13" rx="2"/><rect x="14" y="1" width="4" height="17" rx="2"/></svg>'
  + '<span class="pc-word">' + [...'EvolveAI'].map((c, i) => `<i style="--i:${i}">${c}</i>`).join('') + '</span></div>'
  + '<div class="pc-meta"><b>0</b>% · opening the analyst</div></div>';
document.body.appendChild(curtain);
document.querySelectorAll('a[href^="/app"]').forEach((a) => a.addEventListener('click', (e) => {
  if (e.metaKey || e.ctrlKey || e.shiftKey || reduce) return;
  e.preventDefault();
  curtain.classList.add('on');
  // a counter runs up while the logo builds; the app picks up from the same frame
  const out = curtain.querySelector('.pc-meta b');
  const t0 = performance.now() + 450;
  const tick = (t) => {
    const k = Math.min(1, Math.max(0, (t - t0) / 600));
    out.textContent = Math.round(100 * (1 - Math.pow(1 - k, 3)));
    if (k < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  setTimeout(() => { location.href = a.getAttribute('href'); }, 1120);
}));
addEventListener('pageshow', (e) => { if (e.persisted) curtain.classList.remove('on'); });
