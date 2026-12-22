// Hangar home: the aircraft on a turntable, the tools around it, the claims closest to their limits. Reads the same data/ files as the viewer.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { toolsFor, icon, defaultDesign, shortTitle, tightest } from './tools.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v); n.append(...kids.flat().filter((k) => k != null && k !== false)); return n; };
const json = async (f) => { const r = await fetch('data/' + f, { cache: 'no-cache' }); if (!r.ok) throw new Error(f + ': ' + r.status); return r.json(); };
const num = (v, d = 0) => Number(v).toLocaleString('en-US', { maximumFractionDigits: d, minimumFractionDigits: 0 });
const sig = (v) => { const a = Math.abs(v); return num(v, a >= 1000 ? 0 : a >= 100 ? 1 : a >= 10 ? 2 : 3); };
// A model with real materials, where one is shipped; otherwise the design's own GLB from data/.
// Concept A extra: a DBF-Combined export with materials (D173); other designs use the PDL GLB
const HERO = { 'concept-a-reborn': 'reel/assets/concept-a.opt.glb', 'concept-a': 'reel/assets/concept-a.opt.glb' };
const A_LEDE = 'Takes off on its fins, flies on its wing. Designed by an AI, to be built by four students. Every number behind it is here to check.';
const LEDE = { 'concept-a-reborn': A_LEDE, 'concept-a': A_LEDE };
const COUNT = { 2: 'twin', 3: 'tri', 4: 'quad', 6: 'hex', 8: 'octo' };
// The line under the name: what kind of aircraft it is, from the design's own morphology; else the rest of its name.
const kind = (d) => { const m = d.morphology || {}; if (m.vtol_method && m.vtol_method !== 'none') return [COUNT[m.propulsion_count], m.vtol_method].filter(Boolean).join(' '); return (d.name || '').split(',').slice(1).join(',').split(' (')[0].trim(); };
const MODEL_MSG = 'The 3-D model could not be loaded. The tools below still work.';   // the same words as in home.html, put back if a note replaced them
const IDLE_MS = 5000;   // how long the model is left alone before it goes back to its starting view
const SQUIG = '<svg class="squig" viewBox="0 0 440 22" preserveAspectRatio="none" aria-hidden="true"><path d="M4 14 C70 4 120 20 190 11 S320 5 436 12"/></svg>';

// Value against limit on one scale: the fill is the value, the tick is the limit.
function gauge(c) {
  const top = Math.max(c.value, c.limit.value) * 1.08, pct = (v) => (100 * Math.max(0, v) / top).toFixed(1) + '%';
  const g = el('span', { class: 'g', role: 'img', 'aria-label': `${sig(c.value)} ${c.unit || ''}, limit ${c.limit.op} ${sig(c.limit.value)}` }, el('span', { class: 'g-fill' }), el('span', { class: 'g-tick' }));
  g.firstChild.style.width = pct(c.value); g.lastChild.style.left = pct(c.limit.value); return g;
}
const STATE = { STALE: 'inputs changed, re-check', PROPOSED: 'proposed, not run' };
const SHORT = { STALE: 're-check', PROPOSED: 'not run' };   // the figures row has room for a word; the Limits page gives the full state
const unit = (c) => (c.unit && c.unit !== '-' ? ' ' + c.unit : '');
function factCard(c, href, more) {
  const fails = c.margin < 0, state = SHORT[c.computed_status || c.status];
  return el('a', { class: 'fact' + (fails ? ' fails' : '') + (more ? ' more' : ''), href, title: `${c.id}: ${c.title}`, 'data-testid': 'home-fact' },
    el('span', { class: 'l' }, el('span', {}, shortTitle(c.title))),
    el('span', { class: 'v' }, sig(c.value), unit(c) ? el('small', {}, unit(c).trim()) : null), gauge(c),
    el('span', { class: 'lim' }, el('span', {}, `${fails ? 'fails, ' : ''}${c.limit.op === '>=' ? 'needs' : 'limit'} ${sig(c.limit.value)}${unit(c)}` + (state ? `, ${state}` : '')), el('b', {}, `${c.margin >= 0 ? '+' : ''}${(c.margin * 100).toFixed(1)} %`)));
}
const figure = (label, value, small, href) => el(href ? 'a' : 'div', { class: 'fact', href, 'data-testid': 'home-figure' }, el('span', { class: 'l' }, el('span', {}, label)), el('span', { class: 'v' }, value, small ? el('small', {}, small) : null));

function stage(host, file) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.AgXToneMapping;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; host.append(renderer.domElement);
  const scene = new THREE.Scene(), pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x4a5260, 0.35));
  const key = new THREE.DirectionalLight(0xfff6ea, 1.7); key.position.set(-2, 4, 3); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 6; key.shadow.bias = -0.0004; scene.add(key);
  const floorMat = new THREE.ShadowMaterial({ opacity: 0.3 }), floor = new THREE.Mesh(new THREE.CircleGeometry(40, 64), floorMat); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const parts = []; let pending = 0, explode = () => {};
  const camera = new THREE.PerspectiveCamera(26, 1, 0.01, 500), controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.enablePan = false; controls.enableZoom = false; controls.autoRotateSpeed = 0.6;
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches; controls.autoRotate = !still;
  // dragging stops the turn; left alone for 5 s, the view eases back to where it started and the turn begins again
  let homeDir = null, idleSince = 0, goingHome = false, from = null, t0 = 0, dur = 0, turnFrom = 0;
  const TURN = controls.autoRotateSpeed, ease = (t) => t * t * t * (t * (t * 6 - 15) + 10), swing = new THREE.Quaternion(), none = new THREE.Quaternion();
  controls.addEventListener('start', () => { controls.autoRotate = false; goingHome = false; idleSince = 0; turnFrom = 0; });
  controls.addEventListener('end', () => { idleSince = performance.now(); });
  const goHome = () => {
    const now = performance.now();
    if (turnFrom) { const k = Math.min(1, (now - turnFrom) / 2500); controls.autoRotateSpeed = TURN * ease(k); if (k === 1) turnFrom = 0; }   // the turn picks up gently
    if (!homeDir || !idleSince || now - idleSince < IDLE_MS) return;
    const off = camera.position.clone().sub(controls.target), len = off.length();
    if (!goingHome) { goingHome = true; from = off.clone().normalize(); t0 = now; dur = 1600 + 1400 * Math.min(1, from.angleTo(homeDir) / 2); swing.setFromUnitVectors(from, homeDir); }
    const k = Math.min(1, (now - t0) / dur), dir = from.clone().applyQuaternion(none.clone().slerp(swing, ease(k)));   // one swing along the shortest arc, slow at both ends
    camera.position.copy(controls.target).addScaledVector(dir, len);
    if (k === 1) { goingHome = false; idleSince = 0; if (!still) { controls.autoRotateSpeed = 0; controls.autoRotate = true; turnFrom = now; } }
  };
  const theme = () => { const dark = getComputedStyle(document.documentElement).getPropertyValue('--is-dark').trim() === '1'; renderer.toneMappingExposure = dark ? 0.85 : 1.25; floorMat.opacity = dark ? 0.5 : 0.18; };
  const size = () => { const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); if (w > 900) camera.setViewOffset(w, h, -w * 0.03, h * 0.035, w, h); else camera.clearViewOffset(); };
  new ResizeObserver(size).observe(host); size(); theme();
  new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).load(file, (gltf) => {
    const m = gltf.scene; m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    const box = new THREE.Box3().setFromObject(m), c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3()), r = Math.max(s.x, s.y, s.z) * 0.5;
    m.position.sub(c); m.position.y += s.y / 2 + r * 0.25; scene.add(m);
    const d = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * (host.clientWidth > 900 ? 1.24 : 1.0), az = THREE.MathUtils.degToRad(30), elv = THREE.MathUtils.degToRad(16);
    key.position.set(-2 * r * 2, 4 * r * 2, 3 * r * 2); const sc = key.shadow.camera; sc.left = sc.bottom = -r * 2.4; sc.right = sc.top = r * 2.4; sc.far = r * 30; sc.updateProjectionMatrix();
    controls.target.set(0, s.y / 2 + r * 0.25, 0); camera.near = r / 50; camera.far = r * 100; camera.updateProjectionMatrix();
    camera.position.set(d * Math.cos(elv) * Math.sin(az), controls.target.y + d * Math.sin(elv), d * Math.cos(elv) * Math.cos(az));
    // exploded view: every part moves straight out from the middle of the aircraft; the camera backs off so the parts stay in the picture
    m.updateMatrixWorld(true); const mid = controls.target.clone(), d0 = d;
    m.traverse((o) => { if (o.isMesh) parts.push({ o, w0: o.getWorldPosition(new THREE.Vector3()), out: new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()).sub(mid) }); });
    explode = (x) => {
      for (const p of parts) { const w = p.w0.clone().addScaledVector(p.out, x * 0.8); p.o.parent.worldToLocal(w); p.o.position.copy(w); }
      camera.position.sub(mid).setLength(d0 * (1 + 0.12 * x)).add(mid);
    };
    homeDir = camera.position.clone().sub(mid).normalize(); explode(pending); host.dataset.ready = '1';
  }, undefined, () => { host.dataset.ready = 'error'; const m = $('stage-msg'); if (m.getAttribute('role') !== 'alert') m.textContent = MODEL_MSG; m.hidden = false; });   // a load-failure alert already up says more, so it stays
  renderer.setAnimationLoop(() => { goHome(); controls.update(); renderer.render(scene, camera); host.dataset.view = goingHome ? 'returning' : controls.autoRotate ? 'turning' : 'held'; });
  return { theme, explode: (x) => { pending = x; explode(x); } };
}

async function init() {
  const root = document.documentElement;
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  let index;
  try { index = await json('index.json'); } catch (e) { $('stage-msg').textContent = `Could not load data/index.json (${e.message}). Run: plane build-index --out viewer/data`; $('stage-msg').hidden = false; return; }
  const designs = index.designs || [], want = new URLSearchParams(location.hash.slice(1)).get('d');
  const d = designs.find((x) => x.id === want && !x.error) || designs.find((x) => x.id === defaultDesign(designs));
  if (want && d && d.id !== want) { const note = `No design "${want}" here. Showing ${d.id}.`; $('stage-msg').textContent = note; $('stage-msg').hidden = false; setTimeout(() => { if ($('stage-msg').textContent === note) $('stage-msg').hidden = true; }, 6000); }   // only this note times out, not a failure message that replaced it
  if (!d) { $('stage-msg').textContent = 'No design in data/index.json.'; $('stage-msg').hidden = false; return; }
  const name = (d.name || d.id).split(',')[0];
  document.title = `${name} · Hangar`; const k = kind(d), em = k ? el('em', {}, k) : null; if (em) em.insertAdjacentHTML('beforeend', SQUIG);
  $('name').replaceChildren(name, em || ''); $('name').classList.toggle('long', name.length > 14); $('pick-name').textContent = name; document.body.dataset.drawn = '1';   // home-first.js reads this to word a later failure
  $('lede').textContent = LEDE[d.id] || ''; $('lede').hidden = !LEDE[d.id];
  const s3d = stage($('stage'), HERO[d.id] || 'data/' + d.glb);
  $('theme-toggle').onclick = () => { const cur = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), next = cur === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } s3d.theme(); };
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => s3d.theme());
  $('explode').value = 0; $('explode').oninput = (e) => s3d.explode(e.target.value / 100);
  // design picker: the other designs that load
  const others = designs.filter((x) => !x.error && !x.archived);
  $('pick-list').replaceChildren(...others.map((x) => el('a', { href: '#d=' + encodeURIComponent(x.id), 'aria-current': x.id === d.id ? 'true' : null }, (x.name || x.id).split(',')[0], el('small', {}, x.id))));
  addEventListener('hashchange', () => location.reload());
  // tools: numbered rounded bars; the two that leave the hangar go in the top bar
  // the core tools come first, then the Concept A extras (tagged), in the order they are listed in tools.js
  const tools = toolsFor(d.id), dock = $('dock'), inside = tools.filter((t) => !t.external).sort((a, b) => (a.extra ? 1 : 0) - (b.extra ? 1 : 0));
  dock.replaceChildren(...inside.map((t, i) => el('a', { href: t.href, title: t.hint, 'data-testid': 'home-tool-' + t.id }, el('span', { class: 'n', 'aria-hidden': 'true' }, String(i + 1).padStart(2, '0')), t.label, t.extra ? el('small', { class: 'xtag' }, 'Concept A') : null)));   // home-first.js may have put the last-seen copy here
  $('out').replaceChildren(...tools.filter((t) => t.external).map((t) => el('a', { href: t.href, title: t.hint, 'data-testid': 'home-tool-' + t.id, target: '_blank', rel: 'noopener', 'aria-label': t.label + ', opens in a new tab' }, t.label + (t.extra ? ' (Concept A)' : '') + ' ↗')));
  $('go').href = inside.find((t) => t.id === 'model')?.href || 'index.html#m=designs';
  // facts: mass, parts, budget, then the claims closest to their limits
  const [mass, parts, bom, claims] = await Promise.all([d.mass && json(d.mass).catch(() => null), d.parts && json(d.parts).catch(() => null), d.bom && json(d.bom).catch(() => null), d.claims && json(d.claims).catch(() => null)]);
  const facts = $('facts'), to = (id) => inside.find((t) => t.id === id)?.href;
  facts.replaceChildren();   // the last-seen copy stays up until the fresh numbers are in hand, then is swapped in one step
  // the claims file lists only the claims tied to parts, so the count is of those, not of every claim in the proof chain
  const cl = claims?.claims || [], st = (c) => c.computed_status || c.status, failing = cl.filter((c) => st(c) === 'FAIL').length;
  const unchecked = cl.filter((c) => st(c) !== 'PASS' && st(c) !== 'FAIL').length;
  if (cl.length) { const text = `${failing} of ${cl.length} part claims failing` + (unchecked ? `, ${unchecked} not confirmed` : ''); $('claims-n').textContent = text; $('claims').setAttribute('aria-label', text); $('claims').classList.toggle('bad', failing > 0); $('claims').classList.toggle('open', !failing && unchecked > 0); $('claims').href = to('limits'); $('claims').hidden = false; }
  if (cl.length) facts.append(figure('Part claims failing', String(failing), `of ${cl.length}` + (unchecked ? `, ${unchecked} not confirmed` : ''), to('limits')));
  facts.append(...tightest(cl, 3).map((c, i) => factCard(c, to('limits'), i === 2)));
  const pred = cl.find((c) => /MASS-PRED$/.test(c.id) && typeof c.value === 'number');
  if (pred) facts.append(figure('Predicted mass', num(pred.value * (pred.unit === 'kg' ? 1000 : 1)), 'g' + (st(pred) === 'PASS' ? '' : ', to re-check'), to('model')));
  else if (mass?.mass_g) facts.append(figure('Modelled parts', num(mass.mass_g), 'g', to('model')));
  // the hangar's total is the priced lines only: no tax, shipping or reserve, so it is not the whole budget
  if (bom?.total_usd > 0 && !(bom.unpriced || []).length) facts.append(figure('Goods, before tax', '$' + num(bom.total_usd), bom.cap_usd ? `of $${num(bom.cap_usd)}` : 'priced lines', to('bom')));
  else if (parts?.parts) facts.append(figure('Parts', num(parts.parts.length), '', to('model')));
  document.body.dataset.ready = '1';
  // keep what was drawn, so home-first.js can show it at once the next time this page opens in this tab
  try {
    const html = {}, attrs = {};
    for (const id of ['name', 'lede', 'pick-name', 'pick-list', 'dock', 'out', 'claims', 'facts']) html[id] = $(id).innerHTML;
    for (const id of ['name', 'lede', 'claims', 'go']) attrs[id] = { cls: $(id).className, hidden: $(id).hidden, href: $(id).getAttribute('href') };
    sessionStorage.setItem('hangar-home:' + (want || ''), JSON.stringify({ v: 2, title: document.title, html, attrs }));
  } catch { /* storage full or blocked: the page still works, it just fills from the files each time */ }
}
// The page ships with placeholder words ("Hangar", "Design"); home.css keeps them unseen until `filled` is set, so nobody sees them flash by.
if (typeof document !== 'undefined') await init().finally(() => document.body.classList.add('filled')).catch((e) => { if (globalThis.homeLoadFailed) globalThis.homeLoadFailed(); throw e; });   // an error while filling the page: show the load message (home-first.js), keep the error in the console
