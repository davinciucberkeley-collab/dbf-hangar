// Build guide: pick a stage of assembly; later parts are hidden, the stage's parts highlighted (data: <id>.build.json).
// Stages are grouped in ranges of ten steps for the contents list; the stage order and the viewport reveal are the data's order.
const RANGE = 10;
export default async function render({ state, el, h, getJSON, byId, vp }) {
  const d = byId(state.selected);
  await vp.build.show(d);
  const box = el.querySelector('#build-view'); box.replaceChildren();
  const sum = el.querySelector('#build-summary-line'); sum.textContent = '';
  const data = d && !d.pending && !d.error && d.build ? await getJSON(d.build).catch(() => null) : null;
  if (state.selected !== d?.id) return;
  if (!data) { box.append(h('p', { class: 'ds-note', 'data-testid': 'build-empty' }, 'No build stages for this design.')); el.dataset.ready = '1'; return; }
  const v = vp.build, st = data.stages, all = [...new Set(st.flatMap((s) => s.parts))];
  sum.textContent = `${st.length} stages, ${all.length} parts`;
  let k = 0;
  const prev = h('button', { class: 'ds-btn', type: 'button', 'data-testid': 'build-prev', onclick: () => go(k - 1) }, 'Prev');
  const slider = h('input', { type: 'range', min: 0, max: st.length - 1, value: 0, 'data-testid': 'build-slider', 'aria-label': 'Build stage', oninput: () => go(+slider.value) });
  const next = h('button', { class: 'ds-btn', type: 'button', 'data-testid': 'build-next', onclick: () => go(k + 1) }, 'Next');
  const label = h('b', { 'data-testid': 'build-current' });
  const controls = h('div', { class: 'v-build-controls ds-row' }, prev, slider, next, label);
  const items = st.map((s, i) => h('li', { class: 'v-step', 'data-testid': 'build-stage', 'data-step': String(s.step), tabindex: 0, onclick: () => go(i), onkeydown: (e) => { if (e.target !== e.currentTarget) return; if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(i); } } },  // keys from the Parts summary belong to it
    h('h3', { class: 'md-h3' }, h('b', {}, (s.id ?? s.step) + ' '), s.title),
    s.line ? h('p', {}, s.line) : null,
    s.check ? h('p', { class: 'md-meta' }, 'Check: ' + s.check) : null,
    s.tool ? h('p', { class: 'md-meta' }, 'Tools: ' + s.tool) : null,
    // a click or key on the part ids is not a stage change; the summary row is (it is most of a short card)
    h('details', { class: 'md-step' },
      h('summary', {}, `Parts (${s.parts.length})`), h('p', { onclick: (e) => e.stopPropagation(), onkeydown: (e) => e.stopPropagation() }, s.parts.flatMap((p) => [h('code', {}, p), ' ']))) ));
  const ranges = [];
  for (let r = 0; r * RANGE < st.length; r++) {
    const from = r * RANGE, part = st.slice(from, from + RANGE);
    ranges.push({ label: `Steps ${part[0].step}-${part[part.length - 1].step}`, lis: items.slice(from, from + RANGE) });
  }
  const sections = ranges.map((rg, r) => h('section', { class: 'md-sec', id: `build-range-${r}` }, h('h2', { class: 'md-h2' }, `Steps ${rg.label.slice(6).replace('-', ' to ')}`), h('ol', { class: 'v-steps' }, rg.lis)));
  const tocLinks = ranges.map((rg, r) => h('a', { href: `#build-range-${r}`, onclick: (e) => { e.preventDefault(); sections[r].scrollIntoView({ block: 'start' }); } }, rg.label));
  box.append(controls, h('div', { class: 'md-wrap' },
    h('nav', { class: 'md-toc', 'aria-label': 'Build guide sections' }, h('p', { class: 'md-toc-h' }, 'Steps'), tocLinks),
    h('article', { class: 'md' }, sections)));
  function go(i, reveal = true) {
    k = Math.max(0, Math.min(st.length - 1, i)); slider.value = k;
    const shown = new Set(st.slice(0, k + 1).flatMap((s) => s.parts));
    v.setHidden(all.filter((p) => !shown.has(p)), true); v.setHidden([...shown], false); v.select(st[k].parts);
    items.forEach((li, j) => { li.classList.toggle('active', j === k); if (j === k) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current'); });
    tocLinks.forEach((a, r) => { if (r === Math.floor(k / RANGE)) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    label.textContent = 'Stage ' + (k + 1) + ' of ' + st.length;
    if (reveal) items[k].scrollIntoView?.({ block: 'nearest' }); // the first stage does not scroll the page down past the viewport
  }
  go(0, false); el.dataset.ready = '1';
}
