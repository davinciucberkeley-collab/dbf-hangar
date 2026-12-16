// Hangar framed page: shows a page from the tool list (an entry with `frame`) under the hangar header, so moving between tools stays in one place.
import { TOOLS, toolsFor, icon } from './tools.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v); n.append(...kids.flat().filter((k) => k != null && k !== false)); return n; };
// Only addresses written in tools.js are ever framed: the fragment picks an entry, it is never used as an address.
// The framed Explorer takes the hangar's look and theme: ?skin=hangar&theme=... goes before the fragment (the Explorer ignores it when it has no skin).
export const skinned = (url, theme) => { const i = url.indexOf('#'), base = i < 0 ? url : url.slice(0, i), frag = i < 0 ? '' : url.slice(i); return base + (base.includes('?') ? '&' : '?') + 'skin=hangar&theme=' + (theme === 'light' ? 'light' : 'dark') + frag; };
export const framed = (hash, tools = TOOLS) => tools.find((t) => t.frame && t.href === 'frame.html' + hash) || tools.find((t) => t.frame) || null;

function init() {
  const root = document.documentElement, design = 'concept-a-reborn';
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  const theme = () => root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  $('theme-toggle').onclick = () => { const next = theme() === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ }
    try { $('frame').contentWindow.postMessage({ hangarTheme: next }, new URL($('frame').src).origin); } catch { /* frame not loaded yet */ } };
  const show = () => {
    const t = framed(location.hash); if (!t) return;
    $('here').textContent = t.label; document.title = `${t.label} · Hangar`; $('frame').title = t.label; $('pop').href = t.frame;
    const src = skinned(t.frame, theme()); if ($('frame').dataset.for !== t.frame) { $('frame').dataset.for = t.frame; $('frame').setAttribute('src', src); }
    $('tools-list').replaceChildren(el('a', { href: 'home.html#d=' + design }, icon('M3 20V10l9-6 9 6v10M7 20v-7h10v7'), 'Home'),
      ...toolsFor(design).map((x) => el('a', { href: x.href, 'aria-current': x.id === t.id ? 'page' : null, target: x.external ? '_blank' : null, rel: x.external ? 'noopener' : null }, icon(x.icon), x.label)));
  };
  addEventListener('hashchange', () => { show(); document.querySelector('.tools').open = false; }); show(); document.body.dataset.ready = '1';
}
if (typeof document !== 'undefined') init();
