// Build mode: pick a stage of assembly.sequence; later parts are hidden, the stage's parts highlighted (data: <id>.build.json).
export default async function render({ state, el, h, getJSON, byId, vp }) {
  const d = byId(state.selected);
  await vp.build.show(d);
  const box = el.querySelector('#build-view'); box.replaceChildren();
  const data = d && !d.pending && !d.error && d.build ? await getJSON(d.build).catch(() => null) : null;
  if (state.selected !== d?.id) return;
  if (!data) { box.append(h('p', { class: 'muted' }, 'No build stages for this design.')); el.dataset.ready = '1'; return; }
  const v = vp.build, st = data.stages, all = [...new Set(st.flatMap((s) => s.parts))];
  let k = 0;
  const prev = h('button', { class: 'btn', type: 'button', 'data-testid': 'build-prev', onclick: () => go(k - 1) }, 'Prev');
  const slider = h('input', { type: 'range', min: 0, max: st.length - 1, value: 0, 'data-testid': 'build-slider', 'aria-label': 'Build stage', oninput: () => go(+slider.value) });
  const next = h('button', { class: 'btn', type: 'button', 'data-testid': 'build-next', onclick: () => go(k + 1) }, 'Next');
  const label = h('b', { 'data-testid': 'build-current' });
  const items = st.map((s, i) => h('li', { 'data-testid': 'build-stage', 'data-step': String(s.step), tabindex: 0, onclick: () => go(i), onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(i); } } },
    h('b', {}, (s.id ?? s.step) + ' '), s.title,
    s.line ? h('div', { class: 'small' }, s.line) : '',
    s.check ? h('div', { class: 'muted small' }, 'Check: ' + s.check) : '',
    s.tool ? h('div', { class: 'muted small' }, 'Tools: ' + s.tool) : ''));
  box.append(h('div', { class: 'kv' }, prev, slider, next, label), h('ol', { class: 'build-stages' }, items));
  function go(i) {
    k = Math.max(0, Math.min(st.length - 1, i)); slider.value = k;
    const shown = new Set(st.slice(0, k + 1).flatMap((s) => s.parts));
    v.setHidden(all.filter((p) => !shown.has(p)), true); v.setHidden([...shown], false); v.select(st[k].parts);
    items.forEach((li, j) => li.classList.toggle('active', j === k));
    label.textContent = 'Stage ' + (k + 1) + ' of ' + st.length;
    items[k].scrollIntoView?.({ block: 'nearest' });
  }
  go(0); el.dataset.ready = '1';
}
