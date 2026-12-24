// Designs mode: 3D view plus scorecard (tiers, FAIL rows first).
import { designLinks, TIERS } from '../lib.js';
import { renderTree } from '../ui/tree.js';
import { renderInspector, setInspectorScorecard } from '../ui/inspector.js';
import { rowParts, partStatus } from '../vp/status.js';
import { renderTimeline } from '../ui/timeline.js';
import { renderStatusbar } from '../ui/statusbar.js';
import { alignTexts, groupRows } from '../ui/scorecard_rows.js';
import { showSideTab, holdTab, setChecksCount } from '../ui/sidetabs.js';

const view = { mode: 'problem' }; // the group switch survives a design change

export default async function render(ctx) {
  const { state, el, byId, vp } = ctx;
  const d = byId(state.selected);
  ctx.setHighlight([]); showSideTab('checks'); setChecksCount(0);
  await vp.main.show(d);
  const usable = d && !d.pending && !d.error;
  const parts = usable && d.parts ? await ctx.getJSON(d.parts).catch(() => null) : null;
  const mass = usable && d.mass ? await ctx.getJSON(d.mass).catch(() => null) : null;
  const bom = usable && d.bom ? await ctx.getJSON(d.bom).catch(() => null) : null;
  const claims = usable && d.claims ? await ctx.getJSON(d.claims).catch(() => null) : null;
  renderTree(ctx, d, parts); renderInspector(ctx, d, parts, mass, { bom, claims });
  renderStatusbar(ctx, d, parts, claims); el.ownerDocument.getElementById('design-summary').textContent = d?.name || '';
  await renderScorecard(ctx, d, parts);
  await renderTimeline(ctx, d);
  el.dataset.ready = '1';
}

async function renderScorecard({ state, el, h, fmt, getJSON, vp }, d, parts) {
  const box = el.querySelector('#scorecard'); box.replaceChildren();
  vp.main.setStatus(new Map());
  if (!d) { box.append(h('p', { class: 'muted' }, 'Select a design from the list.')); return; }
  box.append(h('header', { class: 'v-checks-head' }, h('h2', { class: 'v-checks-title' }, 'Design checks'), h('div', { class: 'sub ds-meta id' }, `${d.id} · ${d.status}`)));
  const links = designLinks(d.links);
  if (links.length) box.append(h('div', { class: 'small', 'data-testid': 'design-links' }, links.flatMap((l, i) => [i ? ' · ' : null,
    l.href ? h('a', { href: l.href, target: '_blank', rel: 'noopener', 'data-testid': 'design-link' }, l.label) : h('span', { 'data-testid': 'design-link-text', title: l.text }, `${l.label}: ${l.text}`)])));
  window.planeViewer?.onScorecard?.(box, d);
  if (d.pending) { box.append(h('p', { class: 'muted' }, 'Running the checks on this design. This can take up to a minute for a detailed model.')); return; }
  if (d.error) { box.append(h('div', { class: 'errbox' }, d.error)); return; }
  box.append(h('div', { class: 'v-checks-summary' },
    h('span', { class: 'ds-badge', 'data-status': d.accepted ? 'VERIFIED' : 'FAIL' }, d.accepted ? 'accepted' : 'rejected'),
    TIERS.map((t) => h('span', { class: 'ds-badge outline', 'data-check': d.tiers?.[t] ?? 'NONE' }, 'T' + t))),
    h('dl', { class: 'ds-kv v-checks-kv' }, h('dt', { title: 'Sum of the drawn parts, with no allowance for glue, paint or build overrun' }, 'parts mass'), h('dd', {}, `${fmt(d.mass_g, 0)} g`),
      h('dt', {}, 'cg'), h('dd', {}, (d.cg_mm || []).map((v) => fmt(v, 0)).join(', ') + ' mm')));
  let sc;
  try { sc = await getJSON(d.scorecard); } catch (e) { box.append(h('div', { class: 'errbox' }, 'Scorecard unavailable: ' + e.message)); return; }
  if (state.selected !== d.id) return; // user moved on
  let rowsJson = null;
  if (d.rows) try { rowsJson = await getJSON(d.rows); } catch { rowsJson = null; }
  if (state.selected !== d.id) return;
  const texts = alignTexts(sc, rowsJson);
  setChecksCount(sc.tiers.flatMap((t) => t.results).filter((r) => r.status === 'FAIL').length);
  sc.tiers.forEach((t, i) => t.results.forEach((r, j) => { r.text = texts[i][j]; }));
  vp.main.setStatus(partStatus(sc, parts)); setInspectorScorecard(sc);
  const hasRows = !!rowsJson;
  const area = h('div', { class: 'rows-area' });
  const badge = (s) => h('span', { class: 'ds-badge', 'data-check': s }, s);
  const icon = (n) => { const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), u = document.createElementNS(ns, 'use'); u.setAttribute('href', '#' + n); svg.append(u); return svg; };
  // FAIL and WARN rows are his callouts (icon, body); every other status is a compact claim row
  const shell = (r, attrs, ...body) => (r.status === 'FAIL' || r.status === 'WARN'
    ? h('div', { ...attrs, class: attrs.class + (r.status === 'FAIL' ? ' ds-callout stop' : ' ds-callout caution') }, icon(r.status === 'FAIL' ? 'i-stop' : 'i-warn'), h('div', { class: 'v-callout-body' }, body))
    : h('div', { ...attrs, class: attrs.class + ' v-claim' }, body));
  const row = (e) => {
    const r = e.row, text = e.text;
    const ids = rowParts(r, parts), has = ids.length > 0;
    const go = () => holdTab('checks', () => { const v = vp.main; if (v.focusKey === ids.join('|')) v.clearFocus(); else v.focusParts(ids); });
    const attrs = { class: `result ${r.status}` + (has ? ' has-parts' : ''), 'data-testid': 'check-row', 'data-check-id': r.check_id, 'data-parts': has ? ids.join('|') : null,
      tabindex: has ? 0 : null, role: has ? 'button' : null, title: r.check_id,
      onclick: has ? go : null, onkeydown: has ? (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { if (ev.target !== ev.currentTarget) return; ev.preventDefault(); go(); } } : null };
    if (text.fallback) {
      return shell(r, attrs,
        h('div', { class: 'top' }, badge(r.status), h('span', { class: 'cid' }, r.check_id),
          has ? h('span', { class: 'partshint' }, 'show ' + ids.slice(0, 3).join(' + ') + (ids.length > 3 ? ` + ${ids.length - 3} more` : '')) : null),
        h('div', { class: 'msg' }, r.message), r.criterion ? h('div', { class: 'crit' }, r.criterion) : null);
    }
    const chips = text.parts.map((p) => h('span', Object.assign({ class: 'chip', onclick: has ? (ev) => { ev.stopPropagation(); go(); } : null }, has ? { tabindex: 0, role: 'button', onkeydown: (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); go(); } } } : {}), p.label));
    return shell(r, attrs,
      h('div', { class: 'top' }, badge(r.status), h('span', { class: 'title' }, text.title), chips,
        text.report_only ? h('span', { class: 'rtag' }, 'report-only' + (text.would_be ? ` (would be ${text.would_be})` : '')) : null),
      h('div', { class: 'sentence' }, text.sentence), text.hint ? h('div', { class: 'hint' }, 'Fix: ' + text.hint) : null,
      h('span', { class: 'cid' }, r.check_id),
      h('details', { class: 'raw', onclick: (ev) => ev.stopPropagation(), onkeydown: (ev) => ev.stopPropagation() }, h('summary', {}, 'details'),
        text.details ? h('div', {}, text.details) : null, text.source ? h('div', {}, 'Limit source: ' + text.source) : null));
  };
  const entry = (e) => {
    if (!e.fold) return row(e);
    const first = e.rows[0];
    return h('details', { class: 'fold v-group', 'data-testid': 'check-fold' },
      h('summary', {}, badge(e.status), ' ', h('span', { class: 'title' }, e.title)),
      h('div', { class: 'sentence' }, first.text.sentence), first.text.hint ? h('div', { class: 'hint' }, 'Fix: ' + first.text.hint) : null,
      h('div', { class: 'results' }, e.rows.map(row)));
  };
  const renderRows = () => {
    area.replaceChildren();
    const mode = hasRows ? view.mode : 'tier';
    for (const g of groupRows(sc, texts, mode, parts)) {
      if (mode === 'tier') {
        const nfail = g.entries.filter((e) => e.row.status === 'FAIL').length;
        const det = h('details', { class: 'tier v-group' },
          h('summary', {}, h('span', { class: 'pill ' + g.status }, g.key), h('span', { class: 'tname', 'data-testid': 'group-title' }, g.title.replace(/^T\d+ /, '')),
            nfail ? h('span', { class: 'muted small' }, `${nfail} failing`) : h('span', { class: 'muted small' }, `${g.entries.length} ${g.entries.length === 1 ? 'check' : 'checks'}`),
            badge(g.status)),
          h('div', { class: 'results' }, g.entries.map(entry)));
        if (g.status === 'FAIL' || g.status === 'WARN' || g.entries.some((e) => e.row.status === 'FAIL' || e.row.status === 'WARN')) det.open = true;
        area.append(det);
        continue;
      }
      const open = mode === 'part' || g.key === 'fail' || g.key === 'warn' || (g.key === 'skip' && g.entries.length <= 20);
      const det = h('details', { class: 'tier group v-group', 'data-key': g.key },
        h('summary', {}, badge(g.status), h('span', { class: 'tname', 'data-testid': 'group-title' }, g.title), h('span', { class: 'muted small' }, String(g.entries.length))),
        h('div', { class: 'results' }, g.entries.map(entry)));
      det.open = open;
      area.append(det);
    }
  };
  if (hasRows) {
    box.append(h('div', { class: 'ds-seg group-by', 'data-testid': 'group-by', role: 'group', 'aria-label': 'Group checks by' },
      [['problem', 'Problem'], ['part', 'Part'], ['tier', 'Tier']].map(([m, label]) => h('button', { type: 'button', class: view.mode === m ? 'active' : '', 'aria-pressed': String(view.mode === m), 'data-testid': 'group-' + m,
        onclick: (ev) => { view.mode = m; ev.currentTarget.parentElement.querySelectorAll('button').forEach((b) => { b.classList.toggle('active', b === ev.currentTarget); b.setAttribute('aria-pressed', String(b === ev.currentTarget)); }); renderRows(); } }, label))));
  }
  renderRows();
  box.append(area);
}
