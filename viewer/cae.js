// Hangar page kept for OpenCAE Studio (the team's stress program), which is not in the hangar yet. It only fills the header; there is no data to load.
import { toolsFor, icon } from './tools.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v); n.append(...kids); return n; };
async function init() {
  const root = document.documentElement;
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  $('theme-toggle').onclick = () => { const cur = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), next = cur === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } };
  const design = new URLSearchParams(location.hash.slice(1)).get('d') || 'concept-a-reborn';
  $('tools-list').replaceChildren(el('a', { href: 'home.html#d=' + encodeURIComponent(design) }, icon('M3 20V10l9-6 9 6v10M7 20v-7h10v7'), 'Home'),
    ...toolsFor(design).filter((t) => t.id !== 'stress').map((t) => el('a', { href: t.href, target: t.external ? '_blank' : null, rel: t.external ? 'noopener' : null }, icon(t.icon), t.label)));
}
if (typeof document !== 'undefined') await init().finally(() => document.body.classList.add('filled'));
