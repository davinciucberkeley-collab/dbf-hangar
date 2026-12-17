// T-209: live 3-D shots for the reel, drawn from the same exported model the Explorer shows (assets/concept-a.opt.glb).
// Shots are chosen by the slide's data-shot: hero (line drawing, then the solid model), fly (take-off, pitch-over, cruise: an
// illustration with hand-set timing, not a simulation), xray (one subsystem lit inside a see-through airframe), lines (closing card).
// If the model or WebGL is not available, the slides keep their still pictures (.fb) and nothing here runs.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const cv = document.getElementById('stage3d');
const rm = window.matchMedia('(prefers-reduced-motion: reduce)');
const ACCENT = 0xff8a6b, LINE = 0xc9d2de;
// subsystem keys are the model's own (node extras.subsystem); labels are plain words for the chips
const SUBS = [['harness', 'Wiring'], ['mechanisms', 'Linkages'], ['propulsion', 'Propulsion'], ['avionics', 'Avionics'], ['power', 'Battery'], ['cage', 'Motor frame'], ['landing', 'Landing feet']];

let renderer, scene, camera, pivot, root, size = 1, meshes = [], trail, mode = null, t0 = 0, sub = 0, subT = 0, xrayT = 0, raf = 0, userPicked = false;
let ext = new THREE.Vector3(1, 1, 1), props = [], world = null, shadow = null, path = null, fog = null;
const camTgt = new THREE.Vector3();

function init() {
  renderer = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.AgXToneMapping; renderer.toneMappingExposure = 1.15;
  scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x4a5260, 0.35));
  const key = new THREE.DirectionalLight(0xfff6ea, 1.6); key.position.set(-2, 4, 3); scene.add(key);
  camera = new THREE.PerspectiveCamera(26, 1, 0.01, 100);
  pivot = new THREE.Group(); root = new THREE.Group(); root.rotation.order = 'ZYX'; pivot.add(root); scene.add(pivot);
  resize(); window.addEventListener('resize', resize);
}
function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
}

function build(gltf) {
  const m = gltf.scene, box = new THREE.Box3().setFromObject(m), c = box.getCenter(new THREE.Vector3());
  box.getSize(ext); size = ext.length();
  m.position.sub(c); root.add(m);
  m.traverse(o => {
    if (!o.isMesh) return;
    let p = o, s = null; while (p && !s) { s = p.userData && p.userData.subsystem; p = p.parent; }
    o.material = o.material.clone(); o.material.transparent = true;
    let q = o, pid = ''; while (q && !pid) { pid = (q.userData && q.userData.part_id) || ''; q = q.parent; }
    o.userData.prop = pid.startsWith('PRP-002'); if (o.userData.prop) o.renderOrder = 2;   // see-through blades are drawn after the airframe, so the draw order cannot flip in a turn
    o.userData.sub = s || 'other'; o.userData.col = o.material.color ? o.material.color.clone() : new THREE.Color(0x999999);
    const e = new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 30), new THREE.LineBasicMaterial({ color: LINE, transparent: true, opacity: 0, depthWrite: false }));
    o.add(e); o.userData.edge = e; meshes.push(o);
  });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(400 * 3), 3)); g.setDrawRange(0, 0);
  trail = new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0xf3f4f6, transparent: true, opacity: 0.55 })); trail.visible = false; trail.frustumCulled = false; scene.add(trail);
  flightSet(m);
}

// ---- flight shot: propellers that turn, a ground to fly over, and a hand-set path (an illustration, not a simulation) ----
function flightSet(m) {
  const byId = {}; m.traverse(o => { const id = o.userData && o.userData.part_id; if (id) byId[id] = o; });
  for (const c of ['UR', 'UL', 'LR', 'LL']) {
    const pr = byId['PRP-002-' + c], mo = byId['PRP-001-' + c]; if (!pr || !mo || pr.parent !== mo.parent) continue;
    const axis = pr.position.clone().sub(mo.position).normalize();   // motor shaft: from the motor to the prop hub
    const disc = new THREE.Mesh(new THREE.CircleGeometry(0.1143, 48), new THREE.MeshBasicMaterial({ color: 0xdfe6ee, transparent: true, opacity: 0.13, side: THREE.DoubleSide, depthWrite: false }));
    disc.position.copy(pr.position); disc.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), axis); disc.visible = false; disc.renderOrder = 3; pr.parent.add(disc);   // 0.1143 m = half of the 9 in prop
    props.push({ node: pr, q0: pr.quaternion.clone(), axis, dir: (c === 'UR' || c === 'LL') ? -1 : 1, disc });
  }
  const s = size;
  world = new THREE.Group(); world.visible = false; scene.add(world);
  const ground = new THREE.Mesh(new THREE.CircleGeometry(40 * s, 64), new THREE.MeshBasicMaterial({ color: 0x15181d })); ground.rotation.x = -Math.PI / 2; ground.position.y = -0.004 * s; world.add(ground);
  // the ground, grid, pad ring and shadow lie millimetres apart: drawn in a fixed order without writing depth, so they cannot flicker against each other far from the camera
  const grid = new THREE.GridHelper(80 * s, 80, 0x39404b, 0x272c35); world.add(grid);
  const pad = new THREE.Mesh(new THREE.RingGeometry(0.62 * s, 0.66 * s, 64), new THREE.MeshBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.8, side: THREE.DoubleSide })); pad.rotation.x = -Math.PI / 2; pad.position.y = 0.002 * s; world.add(pad);
  shadow = new THREE.Mesh(new THREE.CircleGeometry(0.42 * s, 40), new THREE.MeshBasicMaterial({ color: 0x050608, transparent: true, opacity: 0.7, depthWrite: false })); shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.004 * s; world.add(shadow);
  [ground, grid, pad, shadow].forEach((o, i) => { o.renderOrder = -4 + i; for (const mt of [].concat(o.material)) { mt.depthWrite = false; mt.depthTest = false; } });
  fog = new THREE.Fog(0x0b0d10, 7 * s, 26 * s);
  // path table: straight up from the pad, pitch over while it gathers speed, then a banked left-hand circuit around the camera
  const N = 600, L = 1.3 * s, R = 3.7 * s, y0 = ext.x / 2, h = 1.9 * s, D = L + 2 * Math.PI * R * 0.82, sp = [], P = [];
  let tot = 0; for (let i = 0; i <= N; i++) { const u = i / N; tot += ease((u - 0.2) / 0.26); sp.push(tot); }
  for (let i = 0; i <= N; i++) {
    const u = i / N, d = D * sp[i] / tot, b = ease((u - 0.2) / 0.22);
    let x, z, psi;
    if (d < L) { x = -d; z = 0; psi = 0; } else { const f = (d - L) / R; x = -L - R * Math.sin(f); z = -R * (1 - Math.cos(f)); psi = -f; }
    const y = y0 + (h - y0) * ease(u / 0.25) - 0.16 * s * Math.sin(Math.PI * Math.max(0, Math.min(1, (u - 0.2) / 0.24))) + 0.35 * s * ease((u - 0.45) / 0.5);
    P.push({ x, y, z, psi, b, bank: 0.62 * ease((d - 0.5 * L) / (1.3 * s)) });
  }
  path = { P, N, cam: new THREE.Vector3(-L + 0.8 * s, 3.8 * s, -0.55 * R) };
}
function flightOn(on) {
  if (!world) return;
  world.visible = on; scene.fog = on ? fog : null;
  for (const p of props) { p.disc.visible = on && !rm.matches; if (!on) p.node.quaternion.copy(p.q0); }
  if (!on) { camera.fov = 26; camera.updateProjectionMatrix(); }
}
let flyT = 0;
const qSpin = new THREE.Quaternion(), OUTLINE = new THREE.Color(0x23262b);
let flyFading = false;
const depthOnly = new THREE.MeshBasicMaterial({ colorWrite: false, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 2 });

const ACCENT_C = new THREE.Color(ACCENT);
function paint(fn) {   // fn(mesh) -> [solid opacity, edge opacity, lit]; lit is false / true or a level from 0 to 1 (part-way while a group fades)
  for (const o of meshes) {
    const [s, e, lit] = fn(o), w = Number(lit) || 0, mat = o.material;
    mat.opacity = s; mat.depthWrite = s > 0.98; mat.colorWrite = s > 0.004;
    mat.color.copy(o.userData.col).lerp(ACCENT_C, w);
    if (mat.emissive) { mat.emissive.set(w > 0 ? ACCENT : 0x000000); mat.emissiveIntensity = 0.55 * w; }
    o.userData.edge.material.opacity = e; o.userData.edge.visible = e > 0.004;
    o.userData.edge.material.color.set(LINE).lerp(ACCENT_C, w);
  }
}
const ease = k => { k = Math.max(0, Math.min(1, k)); return k * k * (3 - 2 * k); };
function look(dir, dist, up, offX) {
  const d = new THREE.Vector3(...dir).normalize().multiplyScalar(size * dist), tgt = new THREE.Vector3(0, size * up, 0);
  camera.position.copy(tgt).add(d); camera.lookAt(tgt);
  const w = window.innerWidth, h = window.innerHeight;
  if (offX) camera.setViewOffset(w, h, -w * offX, 0, w, h); else camera.clearViewOffset();
}

const shots = {
  hero(t) {   // the edges come first, then the solid model fills in and the edges stay as its outline
    t = Math.max(0, t);
    const still = rm.matches, k = still ? 1 : ease((t - 1.2) / 2.6), l = still ? 0.6 : ease(t / 1.2) * (1 - 0.4 * k);
    paint(() => [k, l, false]);
    for (const o of meshes) { o.userData.edge.material.color.set(LINE).lerp(OUTLINE, k); o.material.depthWrite = false; }   // depth comes from the depth-first pass only: if the faces wrote their own depth near full opacity, the outlines lying on them would drop out in one frame. The outline stays: light lines on the dark page turn into dark outlines on the solid model
    pivot.position.set(0, 0, 0); pivot.scale.setScalar(1); root.rotation.z = 0;
    pivot.rotation.y = still ? 0 : -0.5 * Math.exp(-t / 1.7) + 0.18 * Math.sin(t * 0.22) * ease((t - 1.5) / 5);   // one continuous turn: settles, then sways
    look([-0.95, 0.85, 1.25], 2.55, 0.04, 0);
  },
  lines(t) {
    paint(() => [0, rm.matches ? 0.32 : 0.32 * ease(t / 1.5), false]);
    pivot.position.set(0, 0, 0); pivot.scale.setScalar(1); root.rotation.z = 0; pivot.rotation.y = rm.matches ? 0.4 : t * 0.12;
    look([-0.95, 0.85, 1.25], 2.9, -0.02, 0.27);
  },
  xray(t) {
    if (!userPicked && !rm.matches && t - subT > 2.6) { subT = t; sub = (sub + 1) % SUBS.length; chipState(); }
    const key = SUBS[sub][0], f = rm.matches ? 1 : ease(t / 1.2);
    // each part keeps a lit level that moves to its target over FADE seconds, so changing the group cross-fades (no fade with reduced motion)
    const FADE = 0.45, dt = Math.min(0.1, Math.max(0, t - xrayT)), step = rm.matches || t < xrayT ? 1 : dt / FADE; xrayT = t;
    paint(o => {
      const to = o.userData.sub === key ? 1 : 0, lv = o.userData.lit ?? to;
      const w = o.userData.lit = lv + Math.max(-step, Math.min(step, to - lv)), k = ease(w), dim = 0.05 * f + (1 - f);
      return [dim + (1 - dim) * k, 0.22 * f * (1 - k), k];
    });
    pivot.position.set(0, 0, 0); pivot.scale.setScalar(1); root.rotation.z = 0; pivot.rotation.y = rm.matches ? 0 : 0.25 * Math.sin(t * 0.18);
    look([-0.75, 1.0, 1.1], 2.6, 0.05, 0);
  },
  fly(t) {   // illustration: lift off the pad nose-up on the four motors, pitch over, fly a banked circuit on the wing
    if (!path) return; t = Math.max(0, t);
    const T = 14, u = rm.matches ? 0.8 : (t % T) / T, s = size, f = u * path.N, i = Math.min(path.N - 1, Math.floor(f)), k = f - i, A = path.P[i], B = path.P[i + 1];
    const mix = (a, b) => a + (b - a) * k, b = mix(A.b, B.b), hov = 1 - b;
    const wob = rm.matches ? 0 : hov, x = mix(A.x, B.x) + wob * 0.03 * s * Math.sin(t * 1.7), y = mix(A.y, B.y), z = mix(A.z, B.z) + wob * 0.03 * s * Math.sin(t * 1.3 + 1);
    const fade = rm.matches ? 1 : ease(u / 0.03) * ease((1 - u) / 0.05);
    paint(o => [o.userData.prop && !rm.matches ? 0.28 * fade : fade, 0, false]);
    flyFading = fade < 0.999;   // while the aircraft fades in or out, frame() lays its depth down first, so the covers hide what is under them
    pivot.scale.setScalar(1); pivot.position.set(x, y, z); pivot.rotation.set(0, mix(A.psi, B.psi), 0);
    root.rotation.set(-mix(A.bank, B.bank) + wob * 0.035 * Math.sin(t * 2.1), 0, -Math.PI / 2 * hov - 0.07 * b + wob * 0.03 * Math.sin(t * 1.6));
    if (!rm.matches) for (const p of props) { p.node.quaternion.copy(qSpin.setFromAxisAngle(p.axis, p.dir * t * 47)).multiply(p.q0); p.disc.material.opacity = 0.13 * fade; }
    shadow.position.x = x; shadow.position.z = z; const hgt = Math.max(0, y - ext.x / 2) / s; shadow.scale.setScalar(1 + 0.5 * hgt); shadow.material.opacity = 0.7 * fade / (1 + 0.9 * hgt);
    // chase camera: low and close at the pad while it climbs, then behind, above and inside the turn, following with a little lag
    const psi = mix(A.psi, B.psi), cs = Math.cos(psi), sn = Math.sin(psi), sw = rm.matches ? 0 : 1, ox = (3.1 - 0.4 * b + 0.25 * sw * Math.sin(t * 0.31)) * s, oz = -(1.0 + 0.4 * b) * (1 + 0.45 * sw * b * Math.sin(t * 0.47)) * s;
    const want = new THREE.Vector3(x + ox * cs + oz * sn, Math.max(0.35 * s, 0.45 * s + 0.75 * (y - ext.x / 2) + 0.75 * s * b), z - ox * sn + oz * cs);
    const tgt = new THREE.Vector3(x - 0.25 * s * b * cs, y + 0.05 * s, z + 0.25 * s * b * sn), snap = t < 0.1 || rm.matches || u < 0.01;
    const dt = Math.min(0.1, Math.max(0, t - flyT)); flyT = t;   // follow by elapsed time, not per frame: an uneven frame no longer jerks the camera
    if (snap) { camTgt.copy(tgt); camera.position.copy(want); } else { camTgt.lerp(tgt, 1 - Math.exp(-9 * dt)); camera.position.lerp(want, 1 - Math.exp(-2.8 * dt)); }
    camera.clearViewOffset(); camera.fov = 34; camera.updateProjectionMatrix(); camera.lookAt(camTgt);
    const pos = trail.geometry.attributes.position, K = 150, n0 = Math.max(0, i - K);
    for (let q = n0; q <= i; q++) pos.setXYZ(q - n0, path.P[q].x, path.P[q].y, path.P[q].z);
    pos.setXYZ(i - n0 + 1, x, y, z); pos.needsUpdate = true; trail.geometry.setDrawRange(0, rm.matches ? 0 : i - n0 + 2); trail.material.opacity = 0.55 * fade;
    const ph = u < 0.2 ? 0 : u < 0.45 ? 1 : 2;
    if (ph !== trail.userData.ph) { trail.userData.ph = ph; phase(ph); }
  }
};

function phase(i) {
  document.querySelectorAll('#flyphases li').forEach((li, k) => li.classList.toggle('cur', k === i));
}
function chipState() {
  document.querySelectorAll('#insidechips .chip').forEach((b, k) => b.setAttribute('aria-pressed', k === sub ? 'true' : 'false'));
  const cap = document.getElementById('insidecap'); if (cap) cap.textContent = SUBS[sub][1] + ' lit; the rest of the airframe is drawn see-through.';
}
function chips() {
  const box = document.getElementById('insidechips'); if (!box) return;
  SUBS.forEach((sx, i) => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.textContent = sx[1];
    b.addEventListener('click', () => { userPicked = true; sub = i; chipState(); });
    box.appendChild(b);
  });
  chipState();
}

function frame(now) {
  raf = 0; if (!mode) return;
  shots[mode]((now - t0) / 1000);
  if (mode === 'hero') {   // depth first, then colour: the solid model fades in as one body, with no part showing through another
    renderer.autoClear = false; renderer.clear(); scene.overrideMaterial = depthOnly; renderer.render(scene, camera); scene.overrideMaterial = null; renderer.render(scene, camera); renderer.autoClear = true;
  } else if (mode === 'fly' && flyFading) {   // same idea for the airframe alone: without it every part is see-through during the fade and the wiring shows through the covers
    const hid = [world, trail, ...props.map(p => p.disc), ...meshes.filter(o => o.userData.prop)].filter(o => o && o.visible);
    for (const o of hid) o.visible = false;
    renderer.autoClear = false; renderer.clear(); scene.overrideMaterial = depthOnly; renderer.render(scene, camera); scene.overrideMaterial = null;
    for (const o of hid) o.visible = true;
    renderer.render(scene, camera); renderer.autoClear = true;
  } else renderer.render(scene, camera);
  raf = requestAnimationFrame(frame);
}
function setMode(m) {
  if (m === mode) return;
  mode = shots[m] ? m : null; t0 = performance.now(); subT = 0; userPicked = false;
  if (trail) { trail.visible = mode === 'fly'; trail.userData.ph = -1; }
  if (root) { root.rotation.set(0, 0, 0); pivot.rotation.set(0, 0, 0); }
  flightOn(mode === 'fly');
  cv.classList.toggle('show', !!mode);
  if (mode && !raf) raf = requestAnimationFrame(frame);
}

(async () => {
  try {
    init();
    const gltf = await new Promise((res, rej) => new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).load('assets/concept-a.opt.glb', res, undefined, rej));
    build(gltf); chips();
    document.documentElement.classList.add('has3d');
    document.addEventListener('reel:slide', e => setMode(e.detail.shot || null));
    const on = document.querySelector('.slide.on'); setMode(on ? on.dataset.shot || null : null);
  } catch (err) {
    document.documentElement.classList.remove('try3d');
    document.dispatchEvent(new CustomEvent('reel:no3d'));
    console.warn('reel 3-D shots unavailable, still pictures stay:', err && err.message);
  }
})();
