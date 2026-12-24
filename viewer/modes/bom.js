// BOM/Budget mode in Dillon's BOM page: priced BOM rows tied to the parts, totals against the program cap (all numbers come from <id>.bom.json).
import { verifiedMark } from '../lib.js';
export default async function render({ state, el, h, fmt, getJSON, byId, vp, setHighlight }) {
  const d = byId(state.selected);
  setHighlight([]);
  await vp.bom.show(d);
  const box = el.querySelector('#bom-view'); box.replaceChildren();
  const line = el.querySelector('#bom-summary-line'); line.textContent = '';
  const data = d && !d.pending && !d.error && d.bom ? await getJSON(d.bom).catch(() => null) : null;
  if (state.selected !== d?.id) return;
  if (!data) { box.append(h('p', { class: 'ds-note', 'data-testid': 'bom-empty' }, 'No priced BOM for this design.')); el.dataset.ready = '1'; return; }
  const usd = (v) => v == null ? '-' : '$' + Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const share = (v) => data.cap_usd ? fmt(v / data.cap_usd * 100, 1) + ' %' : '-';
  const verifiedCount = data.verified_count ?? data.rows.filter((r) => r.verified).length;
  const unverified = data.unverified_count ?? data.rows.length - verifiedCount;
  const card = (k, id, value, lim) => h('div', { class: 'ds-metric' }, h('span', { class: 'k' }, k), h('span', { class: 'v', 'data-testid': id }, value), lim == null ? null : h('span', { class: 'lim' }, lim));
  line.textContent = `${d.name ?? d.id}: ${usd(data.total_usd)} of ${usd(data.cap_usd)}`;
  box.append(h('div', { class: 'ds-metrics', 'data-testid': 'bom-summary' },
    card('Total', 'bom-total', usd(data.total_usd)),
    card('Cap', 'bom-cap', usd(data.cap_usd), data.cap_usd ? `${share(data.total_usd)} used` : null),
    card('One build (MVP)', 'bom-mvp', usd(data.mvp_usd), `re-used ${usd(data.reusable_usd)}, re-made ${usd(data.consumable_usd)}`),
    card('Left under cap', 'bom-remaining', usd(data.remaining_usd)),
    card('Build attempts', 'bom-attempts', data.attempts == null ? '-' : String(data.attempts)),
    card('Verified', 'bom-verified-count', `${verifiedCount} of ${data.rows.length}`, `lines verified, ${unverified} unverified`)));
  const labelOf = Object.fromEntries(data.subsystems.map((s) => [s.key, s.label]));
  box.append(h('h2', { class: 'ds-h1' }, 'Where the money goes'),
    h('div', { class: 'bom-bars' }, data.subsystems.map((s) => {
      const pct = data.cap_usd ? s.cost_usd / data.cap_usd * 100 : 0;
      return h('div', { class: 'bom-bar', 'data-testid': 'bom-subsystem', 'data-key': s.key },
        h('span', {}, s.label), h('i', { style: `--v: ${pct}%` }), h('b', {}, `${usd(s.cost_usd)} · ${share(s.cost_usd)} of cap`));
    })));
  const search = h('input', { type: 'search', placeholder: 'Search lines', 'aria-label': 'Search BOM lines', 'data-testid': 'bom-search' });
  const searchBox = h('label', { class: 'ds-search' }, search);
  const group = h('select', { 'aria-label': 'Group', 'data-testid': 'bom-group' }, h('option', { value: '' }, 'All groups'), data.subsystems.map((s) => h('option', { value: s.key }, s.label)));
  const count = h('span', { class: 'ds-meta', 'data-testid': 'bom-count' });
  box.append(h('div', { class: 'bom-filters' }, searchBox, group, count));
  const verifiedCell = (r) => {
    const m = verifiedMark(r.verified);
    return h('span', { class: 'ds-badge', 'data-testid': 'bom-verified', 'data-status': m.verified ? 'VERIFIED' : 'UNVERIFIED', title: m.title }, m.verified ? 'Verified' : 'Unverified');
  };
  const vendorCell = (r) => /^https:\/\//.test(r.url ?? '')
    ? h('a', { class: 'ds-link', href: r.url, target: '_blank', rel: 'noopener noreferrer', 'data-testid': 'bom-vendor' }, r.supplier ?? '-')
    : (r.supplier ?? '-');
  const pick = (r) => setHighlight(r.component_ids);
  const items = data.rows.map((r) => {
    const pn = r.part_number == null ? '-' : String(r.part_number);
    const attrs = { 'data-testid': 'bom-row', 'data-id': r.id };
    if (r.component_ids.length) Object.assign(attrs, { 'data-parts': r.component_ids.join('|'), tabindex: 0, onclick: () => pick(r), onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(r); } } });
    const tr = h('tr', attrs, h('td', { class: 'mono' }, r.id), h('td', { title: pn }, h('span', { class: 'bom-item' }, pn)),
      h('td', {}, h('span', { class: 'bom-group', title: labelOf[r.subsystem] ?? '' }, labelOf[r.subsystem] ?? '-')), h('td', {}, vendorCell(r)), h('td', { class: 'num' }, String(r.qty)),
      h('td', { class: 'num' }, usd(r.unit_cost_usd)), h('td', { class: 'num' }, usd(r.cost_usd)),
      h('td', {}, r.reusable ? 're-used' : 're-made'), h('td', {}, verifiedCell(r)));
    return { tr, r };
  });
  const original = new Map(items.map((x, k) => [x.tr, k]));
  const tbody = h('tbody', {}, items.map((x) => x.tr));
  const numeric = new Set([4, 5, 6]);
  const num = (s) => { const v = parseFloat(String(s).replace(/[$,]/g, '')); return Number.isNaN(v) ? -Infinity : v; };
  let sort = null;
  const headers = ['Line', 'Item', 'Group', 'Vendor', 'Qty', 'Unit', 'Cost', 'Use', 'Verified'];
  const thead = h('thead', {}, h('tr', {}, headers.map((t, i) => h('th', {}, h('button', { type: 'button', onclick: () => sortBy(i) }, t)))));
  const sortBy = (i) => {
    const dir = sort?.i === i && sort.dir === 'ascending' ? 'descending' : 'ascending';
    sort = { i, dir };
    thead.querySelectorAll('th').forEach((t, j) => { if (j === i) t.setAttribute('aria-sort', dir); else t.removeAttribute('aria-sort'); });
    const trs = [...tbody.querySelectorAll(':scope > tr')];
    trs.sort((a, b) => {
      const x = a.children[i].textContent, y = b.children[i].textContent;
      const c = numeric.has(i) ? num(x) - num(y) : x.localeCompare(y);
      const v = dir === 'ascending' ? c : -c;
      return v || original.get(a) - original.get(b);
    });
    tbody.append(...trs);
  };
  const table = h('table', { id: 'bom-table', class: 'ds-table sortable' }, thead, tbody,
    h('tfoot', {}, h('tr', { class: 'total' }, h('td', {}), h('td', {}, 'Total'), h('td', {}), h('td', {}), h('td', {}), h('td', {}), h('td', { class: 'num' }, usd(data.total_usd)), h('td', {}), h('td', {}))));
  const apply = () => {
    const q = search.value.trim().toLowerCase(), g = group.value;
    let shown = 0, subtotal = 0;
    for (const { tr, r } of items) {
      const hay = [r.id, r.part_number, r.supplier].join(' ').toLowerCase();
      const on = (!g || r.subsystem === g) && (!q || hay.includes(q));
      tr.hidden = !on;
      if (on) { shown++; subtotal += r.cost_usd ?? 0; }
    }
    count.textContent = `${shown} of ${data.rows.length} lines, ${usd(Math.round(subtotal * 100) / 100)} shown`;
  };
  search.oninput = apply; group.onchange = apply;
  apply();
  box.append(h('div', { class: 'v-scroll' }, table));
  box.append(h('p', { class: 'ds-source', 'data-testid': 'bom-rule' }, data.rule));
  if (data.unpriced.length) box.append(h('div', { class: 'ds-callout caution' }, h('span', { 'aria-hidden': 'true' }, '!'), h('span', {}, 'No unit cost for: ' + data.unpriced.join(', '))));
  el.dataset.ready = '1';
}
