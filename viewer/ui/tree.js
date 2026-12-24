// Part tree (left column of Designs mode): built from parts.json, kept in step with the viewport selection.
import { h } from '../lib.js';
import { showSideTab } from './sidetabs.js';

const cur = { ctx: null, vp: null, root: null };

// His search icon (redesign/site/app.html line 157): a lens and a handle.
const searchIcon = () => {
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
  for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.75', 'stroke-linecap': 'round', 'aria-hidden': 'true' })) svg.setAttribute(k, v);
  const c = document.createElementNS(ns, 'circle'), l = document.createElementNS(ns, 'path');
  c.setAttribute('cx', '11'); c.setAttribute('cy', '11'); c.setAttribute('r', '6'); l.setAttribute('d', 'm20 20-4-4');
  svg.append(c, l);
  return svg;
};

// Eye and ghost glyphs, drawn in the style of his symbols (24 grid, 1.75 stroke, currentColor).
const icon = (shapes, dashed = false) => {
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
  for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.75', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) svg.setAttribute(k, v);
  for (const [tag, attrs] of shapes) {
    const el = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    if (dashed) el.setAttribute('stroke-dasharray', '3 3');
    svg.append(el);
  }
  return svg;
};
const eyeIcon = () => { const s = icon([['path', { d: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z' }], ['circle', { cx: 12, cy: 12, r: 3 }]]); s.dataset.state = 'on'; return s; };
const eyeOffIcon = () => { const s = icon([['path', { d: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z' }], ['circle', { cx: 12, cy: 12, r: 3 }], ['line', { x1: 3, y1: 3, x2: 21, y2: 21 }]]); s.dataset.state = 'off'; return s; };
const ghostIcon = () => icon([['circle', { cx: 12, cy: 12, r: 8 }]], true);

export function renderTree(ctx, d, parts) {
  const box = ctx.el.querySelector('#parts-tree'); box.replaceChildren();
  cur.ctx = ctx; cur.vp = null; cur.root = box;
  if (!parts?.parts) { box.append(h('p', { class: 'muted' }, 'No part list for this design.')); return; }
  const vp = cur.vp = ctx.vp.main;
  const mesh = new Set(vp.state().all);
  const byParent = new Map();
  for (const p of parts.parts) {
    if (p.visual_only || p.parent == null) continue;
    if (!byParent.has(p.parent)) byParent.set(p.parent, []);
    byParent.get(p.parent).push(p);
  }
  const placed = new Set();
  const row = (p) => {
    placed.add(p.id);
    const kids = (byParent.get(p.id) || []).filter((k) => !placed.has(k.id));
    const li = h('li', { class: 'part-row' + (mesh.has(p.id) ? '' : ' no-mesh'), 'data-id': p.id, 'data-type': p.type ?? '', role: 'treeitem', 'aria-selected': 'false', 'data-hidden': '0', 'data-ghost': '0', 'data-moved': '0', 'data-status': '' });
    const ul = h('ul', { role: 'group' });
    const caret = kids.length
      ? h('button', { class: 'caret', type: 'button', 'aria-label': 'Expand or collapse', 'aria-expanded': 'true', onclick: (e) => { e.stopPropagation(); ul.hidden = !ul.hidden; caret.textContent = ul.hidden ? '▸' : '▾'; caret.setAttribute('aria-expanded', String(!ul.hidden)); li.setAttribute('aria-expanded', String(!ul.hidden)); } })
      : h('span', { class: 'caret-gap' });
    const eye = h('button', { class: 'ds-iconbtn v-icon eye', type: 'button', 'aria-pressed': 'false', 'data-testid': 'eye-' + p.id, title: 'Hide or show', 'aria-label': 'Hide or show', disabled: mesh.has(p.id) ? null : true,
      onclick: (e) => { e.stopPropagation(); vp.setHidden([p.id], !vp.hidden.has(p.id)); } }, eyeIcon());
    const ghost = h('button', { class: 'ds-iconbtn v-icon ghost', type: 'button', 'aria-pressed': 'false', 'data-testid': 'ghost-' + p.id, title: 'Ghost or solid', 'aria-label': 'Ghost or solid', disabled: mesh.has(p.id) ? null : true,
      onclick: (e) => { e.stopPropagation(); vp.setGhost([p.id], !vp.state().ghosted.includes(p.id)); } }, ghostIcon());
    const pick = (e) => {
        const sel = vp.state().selection;
        if (e.ctrlKey || e.metaKey) ctx.setHighlight(sel.includes(p.id) ? sel.filter((i) => i !== p.id) : [...sel, p.id]);
        else ctx.setHighlight([p.id]);
        if (vp.state().selection.length) showSideTab('part'); // D177: a hand pick always shows Part
    };
    const main = h('div', { class: 'row-main v-row', tabindex: 0,
      onclick: pick,
      onkeydown: (e) => { if (e.target === main && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(e); } },
      ondblclick: () => { ctx.setHighlight([p.id]); vp.fitTo([p.id]); } },
    caret, eye, ghost, h('span', { class: 'status-dot', 'data-status': '' }), h('span', { class: 'pid id', title: p.id }, p.id), h('span', { class: 'ptype muted small' }, p.type ?? ''), h('span', { class: 'ds-badge outline moved-tag', 'data-status': 'UNVERIFIED' }, 'moved'));
    li.append(main);
    if (kids.length) {
      ul.append(...kids.map(row));
      const open = p.depth < 2;
      ul.hidden = !open; caret.textContent = open ? '▾' : '▸'; caret.setAttribute('aria-expanded', String(open)); li.setAttribute('aria-expanded', String(open));
      li.append(ul);
    }
    return li;
  };
  const top = h('ul', { class: 'tree-top', role: 'tree', 'aria-label': 'Parts' });
  // ARIA tree keys on the focused row (each row keeps its own tab stop, decision D-X)
  top.addEventListener('keydown', (e) => {
    const rm = e.target; if (!rm.classList?.contains('row-main') || e.ctrlKey || e.metaKey || e.altKey) return;
    const li = rm.parentElement, rows = [...top.querySelectorAll('li.part-row')].filter((x) => x.offsetParent !== null), i = rows.indexOf(li);
    const focus = (x) => x?.querySelector(':scope > .row-main')?.focus();
    const caret = li.querySelector(':scope > .row-main > .caret'), open = li.getAttribute('aria-expanded') === 'true';
    let handled = true;
    if (e.key === 'ArrowDown') focus(rows[Math.min(i + 1, rows.length - 1)]);
    else if (e.key === 'ArrowUp') focus(rows[Math.max(i - 1, 0)]);
    else if (e.key === 'Home') focus(rows[0]);
    else if (e.key === 'End') focus(rows[rows.length - 1]);
    else if (e.key === 'ArrowRight') { if (caret && !open) caret.click(); else if (caret && open) focus(rows[i + 1]); else handled = false; }
    else if (e.key === 'ArrowLeft') { if (caret && open) caret.click(); else focus(li.parentElement.closest('li.part-row')); }
    else handled = false;
    if (handled) e.preventDefault();
  });
  const rootPart = parts.parts.find((p) => p.id === parts.root);
  if (rootPart) top.append(row(rootPart));
  const group = (name, items) => h('li', { class: 'part-group', role: 'presentation', 'data-group': name },
    h('div', { class: 'group-head' }, name, h('span', { class: 'muted small' }, ` ${items.length}`)), h('ul', { role: 'group' }, items));
  const unattached = parts.parts.filter((p) => !p.visual_only && !placed.has(p.id) && p.parent == null).map(row);
  const orphans = parts.parts.filter((p) => !p.visual_only && !placed.has(p.id)).map(row); // children of a skipped parent
  if (unattached.length || orphans.length) top.append(group('Unattached', [...unattached, ...orphans]));
  const visual = parts.parts.filter((p) => p.visual_only);
  const kindGroup = { clevis: 'Clevises', screw: 'Screws' }; // every other visual-only type (wire, a visual_only component) stays in Wiring
  for (const name of ['Wiring', 'Clevises', 'Screws']) {
    const items = visual.filter((p) => (kindGroup[p.type] ?? 'Wiring') === name).map(row);
    if (items.length) top.append(group(name, items));
  }
  const filter = h('input', { type: 'search', placeholder: 'Filter parts', 'aria-label': 'Filter parts', 'data-testid': 'tree-filter', oninput: (e) => applyFilter(box, e.target.value.trim().toLowerCase()) });
  const search = h('label', { class: 'ds-search v-search' }, searchIcon(), filter);
  const showAll = h('button', { class: 'ds-btn v-small', type: 'button', 'data-testid': 'tree-show-all', onclick: () => vp.showAll() }, 'Show all');
  box.append(h('div', { class: 'tree-head' }, search, showAll), h('div', { class: 'v-tree' }, top), h('div', { class: 'v-foot ds-meta', 'data-testid': 'tree-counts' }));
  syncTree();
}

function applyFilter(box, q) {
  const rows = [...box.querySelectorAll('li.part-row')].reverse(); // descendants before ancestors
  for (const li of rows) {
    const self = !q || li.dataset.id.toLowerCase().includes(q) || li.dataset.type.toLowerCase().includes(q);
    li.hidden = !(self || li.querySelector('li.part-row:not([hidden])'));
  }
  for (const g of box.querySelectorAll('li.part-group')) g.hidden = !g.querySelector('li.part-row:not([hidden])');
  updateCounts(box);
}

function updateCounts(root) {
  const foot = root.querySelector('.v-foot'); if (!foot) return;
  const all = root.querySelectorAll('li.part-row').length, shown = root.querySelectorAll('li.part-row:not([hidden])').length, hid = cur.vp?.hidden?.size ?? 0;
  foot.textContent = `${shown} of ${all} parts shown` + (hid ? `, ${hid} hidden` : '');
}

export function syncTree() {
  const { vp, root } = cur;
  if (!vp || !root?.isConnected) return;
  const st = vp.state(), sel = new Set(st.selection), hid = new Set(st.hidden), gh = new Set(st.ghosted), stat = st.status, mv = new Set(vp.pending().map((p) => p.id));
  let first = null;
  for (const li of root.querySelectorAll('li.part-row')) {
    const on = sel.has(li.dataset.id);
    li.setAttribute('aria-selected', on ? 'true' : 'false');
    const rm = li.querySelector(':scope > .row-main'); if (on) rm.setAttribute('aria-current', 'true'); else rm.removeAttribute('aria-current');
    li.dataset.hidden = hid.has(li.dataset.id) ? '1' : '0';
    li.dataset.ghost = gh.has(li.dataset.id) ? '1' : '0';
    li.dataset.moved = mv.has(li.dataset.id) ? '1' : '0';
    const eb = li.querySelector(':scope > .row-main > .eye'), gb = li.querySelector(':scope > .row-main > .ghost');
    if (eb) { const off = hid.has(li.dataset.id); eb.setAttribute('aria-pressed', String(off)); if ((eb.firstElementChild?.dataset.state === 'off') !== off) eb.replaceChildren(off ? eyeOffIcon() : eyeIcon()); } if (gb) gb.setAttribute('aria-pressed', String(gh.has(li.dataset.id)));
    const ps = stat[li.dataset.id] ?? '';
    li.dataset.status = ps;
    const dot = li.querySelector(':scope > .row-main > .status-dot'); if (dot) dot.dataset.status = ps;
    if (on && !first) first = li;
  }
  updateCounts(root);
  if (first) {
    for (let u = first.parentElement; u && u !== root; u = u.parentElement) if (u.tagName === 'UL' && u.hidden) u.hidden = false;
    first.querySelector(':scope > .row-main')?.scrollIntoView({ block: 'nearest' });
  }
}
