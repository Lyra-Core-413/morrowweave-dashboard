// The second brain, drawn in 3D with Three.js (saved in vendor/, nothing loaded from outside).
// A brain-shaped cloud of faint dust traces the folds; each note is a cool point of light and each approved
// memory a warm one, placed in the region of its tag. Where WebGL is not available, a 2D canvas draws the
// same points. It turns slowly, holds still with reduced motion, and stops drawing when out of sight.
import * as THREE from '/vendor/three.module.min.js';
import { reducedMotion } from './lib.js';

const GROUP_COLORS = ['#6ee7f0', '#b9a7f5', '#8fd6a8', '#f29bb8', '#9ec1ff', '#f0a3c4', '#c4f6fa', '#d8f08f'];

function rng(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

function hash(str) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}

// A point on the brain's surface, from a direction (theta around, phi up-down) and a hemisphere.
function surface(theta, phi, side) {
  const fold = 1 + 0.055 * Math.sin(9 * theta + 3.2 * Math.sin(4 * phi)) + 0.03 * Math.sin(14 * phi + theta);
  const x = Math.cos(phi) * Math.cos(theta), z = Math.cos(phi) * Math.sin(theta);
  let y = Math.sin(phi) * 0.68 * fold;
  if (y < -0.3) y = -0.3 + (y + 0.3) * 0.55; // a flatter underside
  // two hemispheres side by side, longer front to back, with a narrow gap between them
  return [side * 0.32 + x * 0.36 * fold, y + 0.04 * Math.cos(theta), z * 0.98 * fold, fold];
}

function dust(count) {
  const r = rng(7), pts = [];
  while (pts.length < count * 3) {
    const side = r() < 0.5 ? -1 : 1;
    const theta = r() * Math.PI * 2;
    const phi = Math.asin(r() * 2 - 1);
    const [x, y, z, fold] = surface(theta, phi, side);
    if (fold < 1.02 && r() > 0.25) continue; // keep the crests brighter: more points along the folds
    pts.push(x, y, z);
  }
  return new Float32Array(pts);
}

// Each tag group gets a region; a node is placed in its group's region, the same place every time.
function place(nodes, groups) {
  return nodes.map((n) => {
    const gi = Math.max(0, groups.indexOf(n.group));
    const r = rng(hash(n.id));
    const side = gi % 2 ? 1 : -1;
    const center = (Math.floor(gi / 2) / Math.max(1, Math.ceil(groups.length / 2))) * Math.PI * 2 + 0.4;
    const theta = center + (r() - 0.5) * 0.8;
    const phi = (r() - 0.5) * 1.1;
    const [x, y, z] = surface(theta, phi, side);
    const depth = 0.86 + r() * 0.1, cx = side * 0.32;
    return { ...n, pos: [cx + (x - cx) * depth, y * depth, z * depth], color: n.heard ? '#b6d7cd' : n.kind === 'memory' ? '#f3c77a' : GROUP_COLORS[gi % GROUP_COLORS.length] };
  });
}

function glowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.25, 'rgba(255,255,255,0.75)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

export function groupColor(groups, group) {
  return GROUP_COLORS[Math.max(0, groups.indexOf(group)) % GROUP_COLORS.length];
}

function webglOK() {
  try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) { return false; }
}

// mount(container, data, { onPick, interactive }) -> { update(data), destroy() }
export function mountBrain(container, data, opts = {}) {
  return webglOK() ? mount3d(container, data, opts) : mount2d(container, data, opts);
}

function mount3d(container, data, opts) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  container.append(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 50);
  camera.position.set(0, 0.15, 3.3);
  const world = new THREE.Group();
  world.rotation.y = -0.5;
  scene.add(world);
  const tex = glowTexture();

  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dust(5200), 3));
  world.add(new THREE.Points(dustGeo, new THREE.PointsMaterial({ size: 0.022, map: tex, color: 0x5fb8d6, transparent: true, opacity: 0.55, depthWrite: false, blending: THREE.AdditiveBlending })));

  const core = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, color: 0xf3c77a, transparent: true, opacity: 0.35, depthWrite: false, blending: THREE.AdditiveBlending }));
  core.scale.set(1.1, 1.1, 1);
  world.add(core);

  let nodeLayer = null, placed = [];
  function setNodes(d) {
    if (nodeLayer) { world.remove(nodeLayer); nodeLayer.geometry.dispose(); }
    placed = place(d.nodes, d.groups);
    const pos = new Float32Array(placed.length * 3), col = new Float32Array(placed.length * 3), c = new THREE.Color();
    placed.forEach((n, i) => { pos.set(n.pos, i * 3); c.set(n.color); col.set([c.r, c.g, c.b], i * 3); });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    nodeLayer = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.11, map: tex, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    world.add(nodeLayer);
  }
  setNodes(data);

  function resize() {
    const w = container.clientWidth || 1, h = container.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.position.z = w / h < 1 ? 4.4 : 3.3;
    camera.updateProjectionMatrix();
  }
  const ro = new ResizeObserver(resize);
  ro.observe(container);
  resize();

  // Dragging turns it; a click picks the nearest point.
  const ray = new THREE.Raycaster();
  ray.params.Points.threshold = 0.07;
  let drag = null, moved = 0, spin = 0;
  const canvas = renderer.domElement;
  if (opts.interactive) {
    canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY }; moved = 0; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      moved += Math.abs(dx) + Math.abs(dy);
      world.rotation.y += dx * 0.006;
      world.rotation.x = Math.max(-0.8, Math.min(0.8, world.rotation.x + dy * 0.004));
      drag = { x: e.clientX, y: e.clientY };
      draw();
    });
    canvas.addEventListener('pointerup', (e) => {
      const wasDrag = moved > 6;
      drag = null;
      if (wasDrag || !nodeLayer) return;
      const r = canvas.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera);
      const hit = ray.intersectObject(nodeLayer)[0];
      if (opts.onPick) opts.onPick(hit ? placed[hit.index] : null);
    });
  }

  function draw() { renderer.render(scene, camera); }
  let raf = 0, visible = true, last = performance.now();
  function frame(now) {
    raf = 0;
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (!drag) world.rotation.y += dt * (Math.PI * 2 / 360) * (opts.speed || 6);
    spin += dt;
    core.material.opacity = 0.3 + 0.06 * Math.sin(spin * 0.8);
    draw();
    loop();
  }
  function loop() { if (!raf && visible && !reducedMotion() && !document.hidden) raf = requestAnimationFrame(frame); }
  const io = new IntersectionObserver(([en]) => { visible = en.isIntersecting; if (visible) { last = performance.now(); loop(); } });
  io.observe(container);
  const onVis = () => { last = performance.now(); loop(); };
  document.addEventListener('visibilitychange', onVis);
  draw();
  loop();

  return {
    update(d) { setNodes(d); draw(); },
    destroy() {
      cancelAnimationFrame(raf); ro.disconnect(); io.disconnect();
      document.removeEventListener('visibilitychange', onVis);
      renderer.dispose(); canvas.remove();
    },
  };
}

function mount2d(container, data, opts) {
  const canvas = document.createElement('canvas');
  container.append(canvas);
  const g = canvas.getContext('2d');
  const d0 = dust(1800);
  let placed = place(data.nodes, data.groups), angle = -0.5, raf = 0, last = performance.now(), screen = [];
  function project([x, y, z], w, h) {
    const c = Math.cos(angle), s = Math.sin(angle), rx = x * c + z * s, rz = -x * s + z * c;
    const k = Math.min(w, h) * 0.36 / (1 + rz * 0.15);
    return [w / 2 + rx * k, h / 2 - y * k, rz];
  }
  function draw() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2), w = container.clientWidth, h = container.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr; canvas.style.width = w + 'px'; canvas.style.height = h + 'px';
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    g.fillStyle = 'rgba(95,184,214,0.45)';
    for (let i = 0; i < d0.length; i += 3) { const [px, py] = project([d0[i], d0[i + 1], d0[i + 2]], w, h); g.fillRect(px, py, 1.4, 1.4); }
    screen = placed.map((n) => { const [px, py] = project(n.pos, w, h); g.fillStyle = n.color; g.beginPath(); g.arc(px, py, 4, 0, 7); g.fill(); return [px, py, n]; });
  }
  function frame(now) { raf = 0; angle += Math.min(0.05, (now - last) / 1000) * 0.1; last = now; draw(); if (!reducedMotion()) raf = requestAnimationFrame(frame); }
  if (opts.interactive) canvas.addEventListener('click', (e) => {
    const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    let best = null, bd = 144;
    for (const [px, py, n] of screen) { const dd = (px - x) ** 2 + (py - y) ** 2; if (dd < bd) { bd = dd; best = n; } }
    if (opts.onPick) opts.onPick(best);
  });
  draw();
  if (!reducedMotion()) raf = requestAnimationFrame(frame);
  return { update(d) { placed = place(d.nodes, d.groups); draw(); }, destroy() { cancelAnimationFrame(raf); canvas.remove(); } };
}
