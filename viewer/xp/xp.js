// Hangar header on the copied Explorer sections (written by DBF-Combined redesign/site/make_hangar_sections.py; do not edit here).
import { toolsFor, icon } from '../tools.js';
const D = 'concept-a-reborn', root = document.documentElement, NAME = { sims: 'Simulations', proof: 'Proof chain', decision: 'Decision story' }, ID = { sims: 'sims', proof: 'proof', decision: 'story' };
const el = (tag, attrs, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs || {})) if (v != null) n.setAttribute(k, v); n.append(...kids); return n; };
const up = (h) => (/^(https?:|\/)/.test(h) ? h : h.startsWith('xp/') ? h.slice(3) : '../' + h);
function here() {
  const v = (location.hash || '').slice(1).split(/[\/?&]/)[0];
  const name = NAME[v] || 'Proof chain';   // the proof chain keeps its own place in the address after the first step
  document.getElementById('xp-here').textContent = name; document.title = name + ' · Concept A · Hangar';
  document.getElementById('xp-tools').replaceChildren(el('a', { href: '../home.html#d=' + D }, icon('M3 20V10l9-6 9 6v10M7 20v-7h10v7'), 'Home'),
    ...toolsFor(D).filter((t) => t.id !== ID[v]).map((t) => el('a', { href: up(t.href), target: t.external ? '_blank' : null, rel: t.external ? 'noopener' : null }, icon(t.icon), t.label)));
}
document.getElementById('xp-theme').onclick = () => { const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; root.setAttribute('data-theme', next); try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } };
document.addEventListener('click', (e) => { const d = document.querySelector('.xp-tools'); if (d.open && !e.target.closest('.xp-tools')) d.open = false; });
root.removeAttribute('data-v');   // the page program has shown the right section by now
addEventListener('hashchange', () => setTimeout(here)); here();   // this program is loaded after the page program, which sets its own title
