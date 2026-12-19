// Hangar limits page: every claim of the selected design as one row, its margin to the limit drawn on a shared scale. Reads data/<design>.claims.json.
import { toolsFor, icon, defaultDesign, limitRows, CAP } from './tools.js';
import { slidePill } from './pill.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v); n.append(...kids.flat().filter((k) => k != null && k !== false)); return n; };
const sig = (v) => { const a = Math.abs(v); return Number(v).toLocaleString('en-US', { maximumFractionDigits: a >= 1000 ? 0 : a >= 100 ? 1 : a >= 10 ? 2 : 3 }); };
const unit = (u) => (u && u !== '-' ? ' ' + u : '');
const WORD = { STALE: 'inputs changed', PROPOSED: 'proposed', FAIL: 'fails', UNKNOWN: 'not run' };

async function init() {
  const root = document.documentElement;
  try { const t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') root.dataset.theme = t; } catch { /* ignore */ }
  $('theme-toggle').onclick = () => { const cur = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), next = cur === 'dark' ? 'light' : 'dark'; root.dataset.theme = next; try { localStorage.setItem('plane-theme', next); } catch { /* ignore */ } };
  const fail = (m) => { $('lim-msg').textContent = m; $('lim-msg').hidden = false; };
  let index; try { index = await (await fetch('data/index.json', { cache: 'no-cache' })).json(); } catch (e) { return fail('Could not load data/index.json. Run: plane build-index --out viewer/data'); }
  const designs = index.designs || [], want = new URLSearchParams(location.hash.slice(1)).get('d');
  const d = designs.find((x) => x.id === want && !x.error) || designs.find((x) => x.id === defaultDesign(designs));
  if (!d) return fail('No design in data/index.json.');
  $('tools-list').replaceChildren(el('a', { href: 'home.html#d=' + d.id }, icon('M3 20V10l9-6 9 6v10M7 20v-7h10v7'), 'Home'),
    ...toolsFor(d.id).filter((t) => t.id !== 'limits').map((t) => el('a', { href: t.href, target: t.external ? '_blank' : null, rel: t.external ? 'noopener' : null }, icon(t.icon), t.label)));
  const name = (d.name || d.id).split(',')[0]; document.title = `Limits · ${name} · Hangar`;
  if (!d.claims) { document.querySelector('.lim-bar').hidden = true; $('chart').hidden = true; return fail(`${name} records no claims.`); }
  let rows; try { rows = limitRows((await (await fetch('data/' + d.claims, { cache: 'no-cache' })).json()).claims); } catch (e) { return fail('Could not load the claims file.'); }
  const withM = rows.filter((r) => r.margin !== null), thin = withM.filter((r) => r.margin < 0.05), failing = rows.filter((r) => r.status === 'FAIL'), open = rows.filter((r) => !r.checked);
  $('lim-sub').textContent = `${name} · ${rows.length} claims · ${failing.length} failing · ${thin.length} under 5 % · ${open.length} not confirmed`;
  const viewer = `index.html#m=designs&d=${encodeURIComponent(d.id)}`, chart = $('chart');
  const row = (r) => {
    const tag = r.status && r.status !== 'PASS' ? el('span', { class: 'tag' }, WORD[r.status] || r.status.toLowerCase()) : null;
    const hasLimit = r.limit && typeof r.limit.value === 'number' && typeof r.value === 'number';
    const vl = hasLimit ? `${sig(r.value)}${unit(r.unit)} · ${r.limit.op === '>=' ? 'needs' : 'limit'} ${sig(r.limit.value)}${unit(r.unit)}` : typeof r.value === 'number' ? `${sig(r.value)}${unit(r.unit)}` : '';
    const label = el('a', { href: viewer, title: `${r.id}: ${r.title}` }, r.title);
    if (r.margin === null) return el('li', { 'data-thin': '0', 'data-open': r.checked ? '0' : '1' }, label, el('span', { class: 'none' }, 'no relative margin'), el('span', { class: 'm' }, tag || ''), el('span', { class: 'vl' }, vl));
    const neg = r.margin < 0, cut = Math.abs(r.margin) > CAP, bar = el('span', { class: 'bar' + (neg ? ' neg' : '') + (cut ? ' cut' : ''), role: 'img', 'aria-label': `margin ${(r.margin * 100).toFixed(1)} percent` }, el('i'));
    bar.firstChild.style.width = `calc(${(100 * Math.min(Math.abs(r.margin), CAP) / CAP).toFixed(2)}% - 2px)`;
    return el('li', { 'data-thin': r.margin < 0.05 ? '1' : '0', 'data-open': r.checked ? '0' : '1' }, el('span', { style: 'min-width:0;display:flex;align-items:center' }, label, tag), bar, el('span', { class: 'm' }, `${r.margin >= 0 ? '+' : ''}${(r.margin * 100).toFixed(1)} %`), el('span', { class: 'vl', title: vl }, vl));
  };
  chart.append(...rows.map(row));
  slidePill(document.querySelector('.seg'), (c) => c.getAttribute('aria-pressed') === 'true');
  for (const b of document.querySelectorAll('.seg button')) b.onclick = () => {
    for (const o of document.querySelectorAll('.seg button')) o.setAttribute('aria-pressed', String(o === b));
    for (const li of chart.children) li.hidden = b.dataset.f === 'thin' ? li.dataset.thin !== '1' : b.dataset.f === 'open' ? li.dataset.open !== '1' : false;
  };
  document.body.dataset.ready = '1';
}
if (typeof document !== 'undefined') await init().finally(() => document.body.classList.add('filled'));   // film.css keeps the unfilled page unseen until now
