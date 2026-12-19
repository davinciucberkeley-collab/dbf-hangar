// BOM/Budget mode: priced BOM rows tied to the parts, totals against the program cap (all numbers come from <id>.bom.json).
import { verifiedMark } from '../lib.js';
export default async function render({ state, el, h, fmt, getJSON, byId, vp, setHighlight }) {
  const d = byId(state.selected);
  setHighlight([]);
  await vp.bom.show(d);
  const box = el.querySelector('#bom-view'); box.replaceChildren();
  const data = d && !d.pending && !d.error && d.bom ? await getJSON(d.bom).catch(() => null) : null;
  if (state.selected !== d?.id) return;
  if (!data) { box.append(h('p', { class: 'muted' }, 'No priced BOM for this design.')); el.dataset.ready = '1'; return; }
  const usd = (v) => v == null ? '-' : '$' + Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const stat = (label, id, value) => h('span', {}, h('b', {}, label + ' '), h('span', { 'data-testid': id }, value));
  box.append(h('div', { class: 'bom-summary', 'data-testid': 'bom-summary' },
    stat('Cap', 'bom-cap', usd(data.cap_usd)), stat('Total', 'bom-total', usd(data.total_usd)),
    stat('One build (MVP)', 'bom-mvp', usd(data.mvp_usd)), stat('Left under cap', 'bom-remaining', usd(data.remaining_usd)),
    stat('Build attempts', 'bom-attempts', data.attempts == null ? '-' : String(data.attempts)),
    stat('Prices', 'bom-verified-count', `${data.verified_count ?? data.rows.filter((r) => r.verified).length} of ${data.rows.length} lines verified`)));
  box.append(h('table', { class: 'cmp' },
    h('thead', {}, h('tr', {}, ['Subsystem', 'Cost', '% of cap'].map((t) => h('th', {}, t)))),
    h('tbody', {}, data.subsystems.map((s) => h('tr', { 'data-testid': 'bom-subsystem', 'data-key': s.key },
      h('td', {}, s.label), h('td', { class: 'num' }, usd(s.cost_usd)),
      h('td', { class: 'num' }, data.cap_usd ? fmt(s.cost_usd / data.cap_usd * 100, 1) + ' %' : '-'))))));
  const markCell = (r) => { const m = verifiedMark(r.verified); return m.verified ? h('span', { class: 'badge PASS', 'data-testid': 'bom-verified', title: m.title }, m.label) : h('span', { class: 'muted', 'data-testid': 'bom-verified', title: m.title }, m.label); };
  const pick = (r) => setHighlight(r.component_ids);
  box.append(h('table', { class: 'cmp bom' },
    h('thead', {}, h('tr', {}, ['Item', 'Description', 'Supplier', 'Qty', 'Unit', 'Cost', 'Use', 'Verified'].map((t) => h('th', {}, t)))),
    h('tbody', {}, data.rows.map((r) => {
      const pn = r.part_number == null ? '-' : String(r.part_number);
      const attrs = { 'data-testid': 'bom-row', 'data-id': r.id };
      if (r.component_ids.length) Object.assign(attrs, { 'data-parts': r.component_ids.join('|'), tabindex: 0, onclick: () => pick(r), onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(r); } } });
      return h('tr', attrs, h('td', { class: 'mono' }, r.id), h('td', { title: pn }, pn.length > 70 ? pn.slice(0, 70) + '...' : pn),
        h('td', {}, r.supplier ?? '-'), h('td', { class: 'num' }, String(r.qty)), h('td', { class: 'num' }, usd(r.unit_cost_usd)),
        h('td', { class: 'num' }, usd(r.cost_usd)), h('td', {}, r.reusable ? 're-used' : 're-made'), h('td', {}, markCell(r)));
    })),
    h('tfoot', {}, h('tr', {}, h('td', { colspan: 5 }, 'Total'), h('td', { class: 'num' }, usd(data.total_usd)), h('td', {}, ''), h('td', {}, '')))));
  box.append(h('p', { class: 'muted small', 'data-testid': 'bom-rule' }, data.rule));
  if (data.unpriced.length) box.append(h('p', { class: 'errbox' }, 'No unit cost for: ' + data.unpriced.join(', ')));
  el.dataset.ready = '1';
}
