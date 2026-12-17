// Hangar pictures page: the current renders in a grid, each opening full screen with its caption. Files are streamed from the address in pictures/<design>.json.
import { toolsFor, icon } from './tools.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v); n.append(...kids.flat().filter((k) => k != null && k !== false)); return n; };
const LISTS = { 'concept-a-reborn': 'pictures/concept-a.json', 'concept-a': 'pictures/concept-a.json' };

async function init() {
  const root = document.documentElement;
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  $('theme-toggle').onclick = () => { const cur = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), next = cur === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } };
  const q = new URLSearchParams(location.search), design = LISTS[q.get('d')] ? q.get('d') : 'concept-a-reborn';
  $('tools-list').replaceChildren(el('a', { href: 'home.html#d=' + design }, icon('M3 20V10l9-6 9 6v10M7 20v-7h10v7'), 'Home'),
    ...toolsFor(design).filter((t) => t.id !== 'pictures').map((t) => el('a', { href: t.href, target: t.external ? '_blank' : null, rel: t.external ? 'noopener' : null }, icon(t.icon), t.label)));
  let list;
  try { const r = await fetch(LISTS[design], { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status); list = await r.json(); } catch (e) { $('pic-msg').textContent = `Could not load the picture list (${e.message}).`; $('pic-msg').hidden = false; return; }
  const pics = list.pictures || [], url = (p) => (q.get('base') || list.base) + p.src, dlg = $('viewer'); let at = 0;
  const show = (i) => { at = (i + pics.length) % pics.length; const p = pics[at]; $('lb-img').src = url(p); $('lb-img').alt = p.title; $('lb-cap').textContent = p.caption; const s = new URLSearchParams(location.hash.slice(1)); s.set('p', String(at + 1)); history.replaceState(null, '', '#' + s); };
  const open = (i) => { show(i); if (!dlg.open) dlg.showModal(); };
  $('lb-close').onclick = () => dlg.close(); $('lb-prev').onclick = () => show(at - 1); $('lb-next').onclick = () => show(at + 1);
  dlg.addEventListener('close', () => history.replaceState(null, '', location.pathname + location.search));
  dlg.addEventListener('click', (e) => { if (e.target === dlg || e.target.tagName === 'FIGURE') dlg.close(); });
  dlg.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft') show(at - 1); else if (e.key === 'ArrowRight') show(at + 1); });
  const gallery = $('gallery'); let group = '', grid = null;
  pics.forEach((p, i) => {
    if (p.group !== group) { group = p.group; grid = el('div', { class: 'pics' }); gallery.append(el('h2', {}, group), grid); }
    const b = el('button', { type: 'button', class: grid.children.length === 0 ? 'lead' : null, 'aria-label': `${p.title}. Open full screen.` }, el('img', { src: url(p), alt: '', loading: i < 4 ? 'eager' : 'lazy', width: 640, height: 360 }), el('span', {}, p.title));
    b.onclick = () => open(i); grid.append(b);
  });
  for (const g of gallery.querySelectorAll('.pics')) { const rest = g.children.length - 1; const over = rest > 4 ? (rest - 4) % 4 : 0; if (over === 2) { g.lastElementChild.classList.add('wide'); g.lastElementChild.previousElementSibling.classList.add('wide'); } else if (over === 3) g.lastElementChild.classList.add('wide'); }
  const want = Number(new URLSearchParams(location.hash.slice(1)).get('p')); if (want >= 1 && want <= pics.length) open(want - 1);
  document.body.dataset.ready = '1';
}
if (typeof document !== 'undefined') await init().finally(() => document.body.classList.add('filled'));   // film.css keeps the unfilled page unseen until now
