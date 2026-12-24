// Part | Checks tabs of the right column. Hangar-written; the look is his ds-seg.
const $ = (id) => document.getElementById(id);
const NAMES = ['part', 'checks'];
let prev = 0, held = false;

export function showSideTab(name, focus = false) {
  const on = name === 'part' ? 'part' : 'checks';
  for (const n of NAMES) {
    const tab = $('tab-' + n), panel = $(n === 'part' ? 'inspector' : 'scorecard');
    if (!tab || !panel) return;
    tab.setAttribute('aria-selected', String(n === on)); tab.tabIndex = n === on ? 0 : -1;
    panel.hidden = n !== on;
    if (n === on && focus) tab.focus();
  }
}

export function initSideTabs() {
  const tabs = $('side-tabs'); if (!tabs) return;
  tabs.addEventListener('click', (e) => { const b = e.target.closest('[role="tab"]'); if (b) showSideTab(b.id.replace('tab-', '')); });
  tabs.addEventListener('keydown', (e) => {
    const i = NAMES.indexOf(e.target.id?.replace('tab-', ''));
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: NAMES.length - 1 }[e.key];
    if (i < 0 || to === undefined) return;
    e.preventDefault(); showSideTab(NAMES[(to + NAMES.length) % NAMES.length], true);
  });
}

// Called on every selection change: a first selection shows Part, clearing it shows Checks.
export function syncSideTab(selection) {
  const n = [...selection].length, was = prev; prev = n;
  if (held) return;
  if (!was && n) showSideTab('part'); else if (was && !n) showSideTab('checks');
}

// Runs fn (a click inside Checks that selects parts) without the tab following the selection.
export function holdTab(name, fn) {
  held = true;
  try { fn(); } finally { held = false; showSideTab(name); }
}

export function setChecksCount(n) {
  const t = $('tab-checks'); if (!t) return;
  t.replaceChildren('Checks', ...(n ? [Object.assign(document.createElement('span'), { className: 'ds-meta', textContent: `${n} failing` })] : []));
  t.setAttribute('aria-label', n ? `Checks, ${n} failing` : 'Checks, none failing');
  if (n) t.title = `${n} failing checks`; else t.removeAttribute('title');
}
