// Hangar films page: the build film with its stages on one time line, and the flight film. Clips are streamed from the address in film/<design>.json.
import { toolsFor, icon } from './tools.js';
import { slidePill } from './pill.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v); n.append(...kids.flat().filter((k) => k != null && k !== false)); return n; };
export const clock = (s) => { const t = Math.max(0, Math.round(s)); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`; };
// The stage playing at time t (seconds): the last one that has started.
export const stageAt = (stages, t) => { let cur = stages[0] || null; for (const s of stages) if (t >= s.start - 0.05) cur = s; return cur; };
const FILMS = { 'concept-a-reborn': 'film/concept-a.json', 'concept-a': 'film/concept-a.json' };

async function init() {
  const root = document.documentElement;
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  $('theme-toggle').onclick = () => { const cur = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), next = cur === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } };
  const q = new URLSearchParams(location.search), design = FILMS[q.get('d')] ? q.get('d') : 'concept-a-reborn';
  $('tools-list').replaceChildren(el('a', { href: 'home.html#d=' + design }, icon('M3 20V10l9-6 9 6v10M7 20v-7h10v7'), 'Home'),
    ...toolsFor(design).filter((t) => t.id !== 'film' && t.id !== 'fly').map((t) => el('a', { href: t.href, target: t.external ? '_blank' : null, rel: t.external ? 'noopener' : null }, icon(t.icon), t.label)));
  let idx;
  try { const r = await fetch(FILMS[design], { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status); idx = await r.json(); } catch (e) { $('film-msg').textContent = `Could not load the film list (${e.message}).`; $('film-msg').hidden = false; return; }
  const v = $('player'), url = (p) => (q.get('base') || idx.base) + p, stages = idx.build.stages || [];
  v.addEventListener('error', () => { if (v.getAttribute('src')) { $('film-msg').textContent = 'The film could not be loaded. Check the connection and reload.'; $('film-msg').hidden = false; } });
  v.addEventListener('playing', () => { $('film-msg').hidden = true; });
  // stages: a time line whose segments are as wide as each stage is long, and a card per stage
  const total = idx.build.seconds || stages.reduce((a, s) => a + s.seconds, 0), track = $('track'), list = $('stages');
  const go = (s) => { const play = () => { v.currentTime = s.start; v.play().catch(() => {}); }; if (v.readyState >= 1) play(); else { v.addEventListener('loadedmetadata', play, { once: true }); v.load(); } };
  for (const s of stages) {
    const b = el('button', { type: 'button', 'data-n': s.n, title: `${s.n}. ${s.title}, ${clock(s.seconds)}`, 'aria-label': `Stage ${s.n}: ${s.title}, ${clock(s.seconds)}` }, el('i'), String(s.n));
    b.style.width = `calc(${(100 * s.seconds / total).toFixed(3)}% - 3px)`; b.onclick = () => go(s); track.append(b);
    const c = el('button', { type: 'button', 'data-n': s.n, title: s.detail }, el('img', { src: url(s.poster), alt: '', loading: 'lazy', width: 320, height: 180 }), el('span', { class: 't' }, `${s.n}. ${s.title}`), el('span', { class: 'n' }, `${s.steps} ${s.steps === 1 ? 'step' : 'steps'} · ${clock(s.seconds)}`));
    c.onclick = () => { go(s); v.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }; list.append(el('li', {}, c));
  }
  let which = '';
  const mark = () => {
    if (which !== 'build') return; const cur = stageAt(stages, v.currentTime);
    for (const b of document.querySelectorAll('#track button, #stages button')) { const on = cur && Number(b.dataset.n) === cur.n; if (on) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); }
    for (const b of track.children) { const s = stages[Number(b.dataset.n) - 1], f = Math.min(1, Math.max(0, (v.currentTime - s.start) / s.seconds)); b.firstChild.style.width = (cur && s.n === cur.n ? f * 100 : s.start < v.currentTime ? 100 : 0) + '%'; }
  };
  v.addEventListener('timeupdate', mark); v.addEventListener('seeked', mark);
  const show = () => {
    const want = location.hash === '#flight' ? 'flight' : 'build'; if (want === which) return; which = want;
    const f = idx[which]; v.pause(); v.poster = url(f.poster); v.src = url(f.clip); v.load();
    $('film-title').textContent = f.title; document.title = `${f.title} · Hangar`;
    $('film-sub').textContent = which === 'build' ? `${f.steps} steps in ${stages.length} stages · ${clock(f.seconds)}` : (f.note || '');
    $('stages-wrap').hidden = which !== 'build';
    for (const a of document.querySelectorAll('.seg a')) { if (a.dataset.film === which) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }
    slidePill(document.querySelector('.seg'), (c) => c.hasAttribute('aria-current'));
    mark();
  };
  addEventListener('hashchange', show); show(); document.body.dataset.ready = '1';
}
if (typeof document !== 'undefined') await init().finally(() => document.body.classList.add('filled'));   // film.css keeps the unfilled page unseen until now
