// Fills Dillon's status bar (index.html #statusbar) from JSON designs.js already holds: no fetch of its own.
export function renderStatusbar({ el, fmt }, d, parts, claims) {
  const set = (t, v) => { el.ownerDocument.querySelector(`[data-testid="${t}"]`).textContent = v; };
  const usable = d && !d.pending && !d.error;
  const cl = claims?.claims || [], fail = cl.filter((c) => (c.computed_status || c.status) === 'FAIL').length;
  set('sb-mass', usable && d.mass_g != null ? `${fmt(d.mass_g, 0)} g` : '-');
  set('sb-cg', usable && d.cg_mm ? `${fmt(d.cg_mm[0], 0)} mm` : '-');
  set('sb-claims', !usable ? '-' : cl.length ? `${fail} of ${cl.length} failing` : d.claims ? '0 claims' : 'no claims file');
  set('sb-parts', parts?.parts ? String(parts.parts.length) : '-');
  set('sb-checks', !d ? '-' : d.pending ? 'checking' : d.error ? 'error' : d.accepted ? 'accepted' : 'rejected');
}
