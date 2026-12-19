// One list of the places a person can go from the hangar: the home page dock and the Tools menu in the viewer both read it.
// To add a tool, add one entry. `href` may use {d} for the selected design id; `only` limits an entry to the designs that have it;
// `external` opens another site in a new tab: only the two entries under Tools do. xp/ holds the Explorer sections copied into the hangar
// (simulations, proof chain, decision story; written by DBF-Combined redesign/site/make_hangar_sections.py, do not edit there).
const EXPLORER = 'https://davinciucberkeley-collab.github.io/DBF-Combined/redesign/site/';
const A = ['concept-a-reborn', 'concept-a'];
export const TOOLS = [
  { id: 'model', group: 'Design', label: '3-D model', hint: 'Parts, joints, claims', href: 'index.html#m=designs&d={d}', icon: 'M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zm0 9l8-4.5M12 12L4 7.5M12 12v9' },
  { id: 'build', group: 'Design', label: 'Build stages', hint: 'Step by step, in 3-D', href: 'index.html#m=build&d={d}', icon: 'M5 6h10M5 12h14M5 18h8M18 5l1.5 1.5L22 4' },
  { id: 'bom', group: 'Design', label: 'Budget', hint: 'Every line, with its source', href: 'index.html#m=bom&d={d}', icon: 'M5 4h14v16l-3-2-2 2-2-2-2 2-2-2-3 2zM9 9h6M9 13h6' },
  { id: 'limits', group: 'Prove', label: 'Limits', hint: 'Every claim against its limit', href: 'limits.html#d={d}', icon: 'M4 6h9M4 12h14M4 18h6M17 4v16' },
  { id: 'sims', group: 'Prove', label: 'Simulations', hint: 'Concept A: flight, landing, linkage', href: 'xp/#sims', only: A, extra: true, icon: 'M4 19V5m0 14h16M7 15l4-5 3 3 5-7' },
  { id: 'proof', group: 'Prove', label: 'Proof chain', hint: 'Concept A: every claim and its source', href: 'xp/#proof', only: A, extra: true, icon: 'M9 12l2 2 4-4M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z' },
  { id: 'stress', group: 'Prove', label: 'Stress analysis', hint: 'Stress results per part', href: 'index.html#m=stress&d={d}', icon: 'M4 18l5-9 4 6 3-4 4 7zM4 6h4M4 10h2' },
  { id: 'story', group: 'Prove', label: 'Decision story', hint: 'Concept A: why this design', href: 'xp/#decision', only: A, extra: true, icon: 'M5 4v16M5 5h11l-2 3.5 2 3.5H5' },
  { id: 'pictures', group: 'Watch', label: 'Pictures', hint: 'Concept A: renders of the current design', href: 'pictures.html', only: A, extra: true, icon: 'M4 5h16v14H4zM4 15l4.5-4.5 4 4 2.5-2.5 5 5M15.5 9.5h.01' },
  { id: 'film', group: 'Watch', label: 'Build film', hint: 'Concept A: the whole build, stage by stage', href: 'film.html#build', only: A, extra: true, icon: 'M4 5h16v14H4zM10 9.5v5l4.5-2.5z' },
  { id: 'fly', group: 'Watch', label: 'Flight film', hint: 'Concept A: illustration of a flight', href: 'film.html#flight', only: A, extra: true, icon: 'M3 14l18-7-6 13-3-6-9 0z' },
  { id: 'reel', group: 'Watch', label: 'Team reel', hint: 'Concept A: the project in slides', href: 'reel/', only: A, extra: true, icon: 'M12 4a8 8 0 100 16 8 8 0 000-16zm0 5a3 3 0 110 6 3 3 0 010-6z' },
  { id: 'explorer', group: 'Tools', label: 'Explorer', hint: 'Concept A: design record', href: EXPLORER, only: A, external: true, extra: true, icon: 'M12 3a9 9 0 100 18 9 9 0 000-18zm3.5 5.5l-2 5-5 2 2-5z' },
  { id: 'cae', group: 'Tools', label: 'OpenCAE Studio', hint: 'Stress program (desktop)', href: 'https://github.com/davinciucberkeley-collab/OpenCAEModel', external: true, icon: 'M4 18l5-9 4 6 3-4 4 7zM4 6h4M4 10h2' },
];
export const toolsFor = (designId) => TOOLS.filter((t) => !t.only || t.only.includes(designId)).map((t) => ({ ...t, href: t.href.replace('{d}', encodeURIComponent(designId || '')) }));
export function icon(d, size = 18) {
  const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path');
  for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: size, height: size, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v);
  p.setAttribute('d', d); s.append(p); return s;
}
// The design a first visit opens: the preferred one when the index has it and it loads, else the first that loads.
export const PREFERRED_DESIGN = 'concept-a-reborn';
export function defaultDesign(designs, preferred = PREFERRED_DESIGN) {
  const ok = (designs || []).filter((d) => !d.error && !d.archived);
  return (ok.find((d) => d.id === preferred) || ok[0] || (designs || [])[0] || null)?.id ?? null;
}
// Short label from a claim title: the part before the first comma or bracket, and before " at the " when what is left still says what it is.
export const shortTitle = (t) => {
  const s = String(t || '').split(/,| \(/)[0].trim(), head = s.split(/ at the | against the /)[0].trim(), pick = head.length >= 14 ? head : s;
  if (pick.length <= 40) return pick; const c = pick.slice(0, 40); return c.slice(0, c.lastIndexOf(' ')) + '…';
};
// The claims closest to their limits: smallest margin first, relative margins only, one row per title.
export function tightest(claims, n = 5) {
  const seen = new Set();
  return (claims || []).filter((c) => typeof c.margin === 'number' && Number.isFinite(c.margin) && !c.margin_abs && c.limit && typeof c.limit.value === 'number' && typeof c.value === 'number')
    .sort((a, b) => a.margin - b.margin).filter((c) => { const k = shortTitle(c.title); if (seen.has(k)) return false; seen.add(k); return true; }).slice(0, n);
}
// Sort key and display state for the limits chart. A claim counts as checked only when its computed status is PASS or FAIL.
export const CAP = 0.5;
export function limitRows(claims) {
  const st = (c) => c.computed_status || c.status || '';
  const rel = (c) => typeof c.margin === 'number' && Number.isFinite(c.margin) && !c.margin_abs;
  return (claims || []).map((c) => ({ id: c.id, title: c.title, value: c.value, unit: c.unit, limit: c.limit, status: st(c), margin: rel(c) ? c.margin : null, checked: st(c) === 'PASS' || st(c) === 'FAIL' }))
    .sort((a, b) => (a.margin === null) - (b.margin === null) || (a.margin ?? 0) - (b.margin ?? 0) || a.id.localeCompare(b.id));
}
