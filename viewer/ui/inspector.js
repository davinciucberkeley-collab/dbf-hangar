// Inspector (right column of Designs mode): facts about the selected part(s).
import { h, fmt, jointsOf, claimNumbers, claimStatus } from '../lib.js';
import { partChecks } from '../vp/status.js';
import { showSideTab } from './sidetabs.js';

const cur = { ctx: null, parts: null, mass: null, vp: null, scorecard: null, bom: null, claims: null };

export function renderInspector(ctx, d, parts, mass, extras = {}) {
  Object.assign(cur, { ctx, parts, mass, vp: ctx.vp.main, scorecard: null, bom: extras.bom ?? null, claims: extras.claims ?? null });
  refreshInspector();
}

// The scorecard arrives after the first render (and again after a re-check): the part's check list follows it.
export function setInspectorScorecard(sc) { cur.scorecard = sc; refreshInspector(); }

function checksList(ctx, sc, parts, id) {
  const rows = partChecks(sc, parts, id);
  const find = (cid) => { const all = [...ctx.el.querySelectorAll('#scorecard [data-check-id]')].filter((x) => x.dataset.checkId === cid);
    return all.find((x) => (x.dataset.parts || '').split('|').includes(id)) || all[0]; }; // prefer the row naming this part
  return h('section', { class: 'part-checks' }, h('h4', {}, 'Checks ', h('span', { class: 'ds-meta' }, String(rows.length))),
    h('ul', { 'data-testid': 'part-checks' }, rows.map((r) => { const text = r.text; const jump = () => {
      showSideTab('checks'); // the scorecard has to be visible to scroll to its row
      let sel = find(r.check_id);
      if (!sel) { ctx.el.querySelector('#scorecard [data-testid="group-tier"]')?.click(); sel = find(r.check_id); } // the row is not in this view (a PASS row under Part): show every row
      if (!sel) return;
      ctx.el.querySelectorAll('#scorecard .result.active').forEach((x) => x.classList.remove('active'));
      for (let det = sel.closest('details'); det; det = det.parentElement?.closest('details')) det.open = true;
      sel.classList.add('active'); sel.scrollIntoView({ block: 'nearest' });
    }; return h('li', { class: 'pc v-claim', tabindex: 0, role: 'button', 'data-for': r.check_id, title: r.check_id, onclick: jump,
      onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); jump(); } } }, h('div', { class: 'pc-top' }, h('span', { class: 'ds-badge', 'data-check': r.status }, r.status), ' ', h('span', { class: 'ds-source cid' }, r.check_id)),
    text && !text.fallback ? [h('div', { class: 'title val' }, text.title), h('div', { class: 'msg how' }, text.sentence)] : h('div', { class: 'msg val' }, r.message)); })));
}

export function refreshInspector() {
  const { ctx, parts, mass, vp } = cur;
  const box = ctx?.el.querySelector('#inspector');
  if (!box || !vp) return;
  box.replaceChildren();
  const sel = vp.state().selection;
  if (!sel.length) { box.removeAttribute('data-id'); box.append(h('p', { class: 'muted' }, 'Click a part, or a row in the list.')); return; }
  box.setAttribute('data-id', sel[0]);
  if (sel.length > 1) { box.append(h('h3', {}, `${sel.length} parts selected`), h('p', { class: 'small' }, sel.join(', '))); return; }
  const id = sel[0], p = parts?.parts?.find((x) => x.id === id);
  const m = (mass?.per_component || []).find((c) => c.id === id);
  const item = (cur.bom?.rows || []).find((r) => (r.component_ids || []).includes(id) && /^https?:\/\//.test(r.url || ''));
  const cl = (cur.claims?.claims || []).filter((c) => (c.parts || []).includes(id));
  box.append(h('header', {}, h('div', { class: 'id' }, p?.type ?? 'part'), h('div', { class: 'name' }, id)));
  if (!p) return;
  const joints = jointsOf(parts, id);
  const parent = p.parent
    ? h('a', { href: '#', class: 'plink', 'data-testid': 'inspector-parent', onclick: (e) => { e.preventDefault(); ctx.setHighlight([p.parent]); } }, p.parent)
    : '-';
  const pend = vp.pending().find((x) => x.id === id), lock = vp.state().explode?.t > 0;
  box.append(h('section', {}, h('dl', { class: 'ds-kv' },
    h('dt', {}, 'type'), h('dd', {}, p.type ?? '-'),
    h('dt', { title: 'Sum of the drawn parts, with no allowance for glue, paint or build overrun' }, 'parts mass'), h('dd', {}, m ? `${fmt(m.mass_g, 1)} g` : '-'),
    h('dt', {}, 'position (mm)'), h('dd', {}, p.position_mm.map((v) => fmt(v, 1)).join(', ')),
    h('dt', {}, 'parent'), h('dd', {}, parent),
    h('dt', {}, 'attachment'), h('dd', {}, p.attachment ?? '-'),
    h('dt', {}, 'depth'), h('dd', {}, String(p.depth)),
    h('dt', {}, 'articulated'), h('dd', {}, p.articulated ? 'yes' : 'no'),
    ...(item ? [h('dt', {}, 'vendor'), h('dd', {}, h('a', { href: item.url, target: '_blank', rel: 'noopener', 'data-testid': 'inspector-vendor' }, item.supplier || 'vendor page'))] : [])),
  ...(p.local_only ? [h('span', { class: 'ds-badge outline', 'data-status': 'PROPOSED', 'data-testid': 'tag-local-cad' }, 'local CAD')] : []),
  ...(pend ? [h('span', { class: 'ds-badge outline', 'data-status': 'UNVERIFIED', 'data-testid': 'tag-moved' }, 'moved')] : [])),
  ...(p.visual_only ? [] : [h('section', {}, nudge(vp, id, pend?.delta_mm ?? [0, 0, 0], lock))]),
  ...(cur.scorecard ? [checksList(ctx, cur.scorecard, parts, id)] : []),
  ...(joints.length ? [jointRows(joints)] : []),
  ...(cl.length ? [h('section', { class: 'part-claims' }, h('h4', {}, 'Claims ', h('span', { class: 'ds-meta' }, String(cl.length))), h('ul', { 'data-testid': 'part-claims' }, cl.map((c) => h('li', { 'data-testid': 'part-claim', title: c.id }, h('span', { class: 'cid' }, c.id), ' ', c.title, claimStatusText(c), claimCells(c)))))] : []));
}

// Numeric nudge: the three inputs show the part's pending offset (mm); typing one moves the part to that offset.
function nudge(vp, id, delta, lock) {
  return h('div', { class: 'nudge', title: lock ? 'Set explode to 0 to move parts' : 'Move by (mm), 0.1 mm steps' }, h('span', { class: 'muted' }, 'move (mm)'),
    ['x', 'y', 'z'].map((axis, k) => h('input', { type: 'number', step: '0.1', value: String(delta[k]), disabled: lock ? '' : null, 'aria-label': 'Move ' + axis, 'data-testid': 'nudge-' + axis,
      onchange: (e) => {
        const v = Math.round(Number(e.target.value) * 10) / 10;
        if (e.target.value === '' || Number.isNaN(v)) { e.target.value = String(delta[k]); return; }
        const d = [0, 0, 0]; d[k] = v - delta[k];
        if (d[k] !== 0) vp.moveBy(id, d);
      } })));
}

// One row per joint the part sits in: the label the inspector already shows, then method, rating (N), connection and seat where the design records them.
function jointRows(joints) {
  return h('section', { class: 'part-claims part-joints' }, h('h4', {}, 'Joints ', h('span', { class: 'ds-meta' }, String(joints.length))), h('ul', { 'data-testid': 'part-joints' }, joints.map((j) => {
    const cell = (id, name, v) => v == null ? null : h('span', { 'data-testid': 'joint-' + id }, `${name} ${v}`);
    const bits = [cell('method', 'method', j.method), cell('rating', 'rating', j.rating), cell('connection', 'connection', j.connection), cell('seat', 'seat', j.seat)].filter(Boolean);
    return h('li', { 'data-testid': 'part-joint', title: `${j.label} (${j.role} of ${j.other})` }, h('span', { class: 'cid', 'data-testid': 'joint-label' }, j.label), ' ',
      h('span', { class: 'small muted' }, `${j.role === 'child' ? 'to' : 'from'} ${j.other}`),
      bits.length ? h('div', { class: 'small muted' }, bits.flatMap((b, i) => (i ? [' | ', b] : [b]))) : h('div', { class: 'small muted', 'data-testid': 'joint-none' }, 'no joint data recorded'));
  })));
}

// Claim status text: the computed status (same run as the numbers below it), plus 'stored: X' only when a stored status differs; '' when neither exists.
function claimStatusText(c) {
  const s = claimStatus(c);
  return (s.status ? ` (${s.status})` : '') + (s.stored ? ` [${s.stored}]` : '');
}

// Value, limit and margin of a claim as the claims graph holds them (formatted in lib.js claimNumbers); nothing when it has none.
function claimCells(c) {
  const n = claimNumbers(c), bits = [n.value && `value ${n.value}`, n.limit && `limit ${n.limit}`, n.margin && `margin ${n.margin}`].filter(Boolean);
  return bits.length ? h('div', { class: 'small muted', 'data-testid': 'part-claim-numbers' }, `computed: ${bits.join(' | ')}`) : null;
}
