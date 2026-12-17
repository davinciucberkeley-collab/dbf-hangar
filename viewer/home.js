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
const HERO = { 'concept-a-reborn': 'reel/assets/concept-a.opt.glb', 'concept-a': 'reel/assets/concept-a.opt.glb' };
const LEDE = { tailsitter: 'Takes off on its fins. Flies on its wing.' };
const POSTER = { 'concept-a-reborn': 'reel/assets/a-poster.webp', 'concept-a': 'reel/assets/a-poster.webp' };

// Value against limit on one scale: the fill is the value, the tick is the limit.
function gauge(c) {
  const top = Math.max(c.value, c.limit.value) * 1.08, pct = (v) => (100 * Math.max(0, v) / top).toFixed(1) + '%';
  const g = el('span', { class: 'g', role: 'img', 'aria-label': `${sig(c.value)} ${c.unit || ''}, limit ${c.limit.op} ${sig(c.limit.value)}` }, el('span', { class: 'g-fill' }), el('span', { class: 'g-tick' }));
  g.firstChild.style.width = pct(c.value); g.lastChild.style.left = pct(c.limit.value); return g;
}
const STATE = { STALE: 'inputs changed, re-check', PROPOSED: 'proposed, not run' };
const unit = (c) => (c.unit && c.unit !== '-' ? ' ' + c.unit : '');
function factCard(c, href) {
  const fails = c.margin < 0;
  return el('a', { class: 'fact' + (fails ? ' fails' : ''), href, title: `${c.id}: ${c.title}`, 'data-testid': 'home-fact' },
    el('span', { class: 'l' }, shortTitle(c.title)), el('span', { class: 'v' }, sig(c.value) + unit(c)), gauge(c),
    el('span', { class: 'lim' }, `${c.limit.op === '>=' ? 'needs' : 'limit'} ${sig(c.limit.value)}${unit(c)}`, el('b', {}, `${c.margin >= 0 ? '+' : ''}${(c.margin * 100).toFixed(1)} %`)),
    STATE[c.computed_status || c.status] ? el('span', { class: 'tag' }, STATE[c.computed_status || c.status]) : null);
}

function stage(host, file) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.AgXToneMapping;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; host.append(renderer.domElement);
  const scene = new THREE.Scene(), pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x4a5260, 0.35));
  const key = new THREE.DirectionalLight(0xfff6ea, 1.7); key.position.set(-2, 4, 3); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 6; key.shadow.bias = -0.0004; scene.add(key);
  const floorMat = new THREE.ShadowMaterial({ opacity: 0.3 }), floor = new THREE.Mesh(new THREE.CircleGeometry(40, 64), floorMat); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const camera = new THREE.PerspectiveCamera(26, 1, 0.01, 500), controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.enablePan = false; controls.enableZoom = false; controls.autoRotateSpeed = 0.6;
  controls.autoRotate = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  renderer.domElement.addEventListener('pointerdown', () => { controls.autoRotate = false; }, { once: true });
  const theme = () => { const dark = getComputedStyle(document.documentElement).getPropertyValue('--is-dark').trim() === '1'; renderer.toneMappingExposure = dark ? 0.85 : 1.25; floorMat.opacity = dark ? 0.55 : 0.3; };
  const size = () => { const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); const off = w > 900 ? 0.05 : 0; if (off) camera.setViewOffset(w, h, -w * off, 0, w, h); else camera.clearViewOffset(); };
  new ResizeObserver(size).observe(host); size(); theme();
  new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).load(file, (gltf) => {
    const m = gltf.scene; m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    const box = new THREE.Box3().setFromObject(m), c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3()), r = Math.max(s.x, s.y, s.z) * 0.5;
    m.position.sub(c); m.position.y += s.y / 2 + r * 0.25; scene.add(m);
    const d = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.12, az = THREE.MathUtils.degToRad(30), elv = THREE.MathUtils.degToRad(16);
    key.position.set(-2 * r * 2, 4 * r * 2, 3 * r * 2); const sc = key.shadow.camera; sc.left = sc.bottom = -r * 2.4; sc.right = sc.top = r * 2.4; sc.far = r * 30; sc.updateProjectionMatrix();
    controls.target.set(0, s.y / 2 + r * 0.25, 0); camera.near = r / 50; camera.far = r * 100; camera.updateProjectionMatrix();
    camera.position.set(d * Math.cos(elv) * Math.sin(az), controls.target.y + d * Math.sin(elv), d * Math.cos(elv) * Math.cos(az));
    host.dataset.ready = '1';
  }, undefined, () => { host.dataset.ready = 'error'; $('stage-msg').hidden = false; });
  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
  return { theme };
}

async function init() {
  const root = document.documentElement;
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  let index;
  try { index = await json('index.json'); } catch (e) { $('stage-msg').textContent = `Could not load data/index.json (${e.message}). Run: plane build-index --out viewer/data`; $('stage-msg').hidden = false; return; }
  const designs = index.designs || [], want = new URLSearchParams(location.hash.slice(1)).get('d');
  const d = designs.find((x) => x.id === want && !x.error) || designs.find((x) => x.id === defaultDesign(designs));
  if (want && d && d.id !== want) { $('stage-msg').textContent = `No design "${want}" here. Showing ${d.id}.`; $('stage-msg').hidden = false; setTimeout(() => { $('stage-msg').hidden = true; }, 6000); }
  if (!d) { $('stage-msg').textContent = 'No design in data/index.json.'; $('stage-msg').hidden = false; return; }
  const name = (d.name || d.id).split(',')[0];
  document.title = `${name} · Hangar`; $('name').textContent = name; $('name').classList.toggle('long', name.length > 14); $('pick-name').textContent = name;
  $('lede').textContent = LEDE[d.morphology?.vtol_method] || (d.name || '').split(',').slice(1).join(',').trim();
  const s3d = stage($('stage'), HERO[d.id] || 'data/' + d.glb);
  $('theme-toggle').onclick = () => { const cur = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), next = cur === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } s3d.theme(); };
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => s3d.theme());
  // design picker: the other designs that load
  const others = designs.filter((x) => !x.error && !x.archived);
  $('pick-list').replaceChildren(...others.map((x) => el('a', { href: '#d=' + encodeURIComponent(x.id), 'aria-current': x.id === d.id ? 'true' : null }, (x.name || x.id).split(',')[0], el('small', {}, x.id))));
  addEventListener('hashchange', () => location.reload());
  // tool dock, grouped
  const tools = toolsFor(d.id), dock = $('dock'); let group = '', box = null;
  dock.replaceChildren();   // home-first.js may have put the last-seen copy here
  for (const t of tools) {
    if (t.group !== group) { group = t.group; box = el('div', { class: 'group' }, el('span', { class: 'grp' }, group)); dock.append(box); }
    box.append(el('a', { href: t.href, title: t.hint, 'data-testid': 'home-tool-' + t.id, target: t.external ? '_blank' : null, rel: t.external ? 'noopener' : null }, icon(t.icon), t.label, t.external ? el('span', { class: 'ext', 'aria-label': 'opens in a new tab' }, icon('M9 7h8v8M17 7L7 17', 12)) : null));
  }
  // facts: mass, parts, budget, then the claims closest to their limits
  const [mass, parts, bom, claims] = await Promise.all([d.mass && json(d.mass).catch(() => null), d.parts && json(d.parts).catch(() => null), d.bom && json(d.bom).catch(() => null), d.claims && json(d.claims).catch(() => null)]);
  const spec = $('spec'), cell = (v, l) => el('span', {}, el('b', {}, v), l);
  spec.replaceChildren(); $('facts').replaceChildren();   // the last-seen copy stays up until the fresh numbers are in hand, then is swapped in one step
  const pred = claims?.claims.find((c) => /MASS-PRED$/.test(c.id) && typeof c.value === 'number');
  if (pred) spec.append(cell(num(pred.value * (pred.unit === 'kg' ? 1000 : 1)) + ' g', 'predicted take-off' + ((pred.computed_status || pred.status) === 'PASS' ? '' : ', to re-check')));
  if (mass?.mass_g) spec.append(cell(num(mass.mass_g) + ' g', 'modelled parts'));
  if (parts?.parts) spec.append(cell(num(parts.parts.length), 'parts'));
  if (bom?.total_usd > 0 && !(bom.unpriced || []).length) spec.append(cell('$' + num(bom.total_usd), bom.cap_usd ? `priced lines, cap $${num(bom.cap_usd)}` : 'priced lines'));
  const cl = claims?.claims || [], st = (c) => c.computed_status || c.status, failing = cl.filter((c) => st(c) === 'FAIL').length;
  const unchecked = cl.filter((c) => st(c) !== 'PASS' && st(c) !== 'FAIL').length;
  if (cl.length) { const text = `${failing} of ${cl.length} claims failing` + (unchecked ? `, ${unchecked} not confirmed` : ''); $('claims-n').textContent = text; $('claims').setAttribute('aria-label', text); $('claims').classList.toggle('bad', failing > 0); $('claims').classList.toggle('open', !failing && unchecked > 0); $('claims').href = 'limits.html#d=' + encodeURIComponent(d.id); $('claims').hidden = false; }
  const tight = tightest(cl), facts = $('facts'), viewer = `limits.html#d=${encodeURIComponent(d.id)}`;
  facts.append(...tight.map((c) => factCard(c, viewer)));
  if (tight.length) $('facts-h').hidden = false;
  const film = tools.find((t) => t.id === 'film');
  if (film && POSTER[d.id]) facts.append(el('a', { class: 'film', href: film.href, 'data-testid': 'home-film' }, el('img', { src: POSTER[d.id], alt: 'Build film: the aircraft part-way through assembly', width: 480, height: 270 }), el('span', {}, icon(film.icon, 16), 'Build film')));
  document.body.dataset.ready = '1';
  // keep what was drawn, so home-first.js can show it at once the next time this page opens in this tab
  try {
    const html = {}, attrs = {};
    for (const id of ['name', 'lede', 'pick-name', 'pick-list', 'dock', 'spec', 'claims', 'facts']) html[id] = $(id).innerHTML;
    for (const id of ['name', 'claims', 'facts-h']) attrs[id] = { cls: $(id).className, hidden: $(id).hidden, href: $(id).getAttribute('href') };
    sessionStorage.setItem('hangar-home:' + (want || ''), JSON.stringify({ v: 1, title: document.title, html, attrs }));
  } catch { /* storage full or blocked: the page still works, it just fills from the files each time */ }
}
// The page ships with placeholder words ("Hangar", "Design"); home.css keeps them unseen until `filled` is set, so nobody sees them flash by.
if (typeof document !== 'undefined') await init().finally(() => document.body.classList.add('filled'));
