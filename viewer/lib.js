// Helpers shared by app.js, every mode and modes/edit.js.
export const TIERS = [0, 1, 2, 3, 4, 5];
export const STATUS_ORDER = { FAIL: 0, WARN: 1, 'NOT CHECKED': 1, PASS: 2, SKIP: 3 };
export const cache = { json: new Map(), glb: new Map() };

export function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'value') el.value = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  return el;
}
// BOM price marker from a bom row's `verified` record ({by, date, method, evidence}); null record = no marker text ('-').
export function verifiedMark(v) {
  if (!v || typeof v !== 'object') return { label: '-', verified: false, title: 'No verification record' };
  const bits = [v.date && 'verified ' + v.date, v.method && 'by ' + v.method, v.by && 'checked by ' + v.by].filter(Boolean);
  return { label: 'verified', verified: true, title: bits.join(', ') || 'verified' };
}
export const $ = (id) => document.getElementById(id);
export const fmt = (v, n = 1) => (v == null || Number.isNaN(v) ? '–' : Number(v).toFixed(n));
export function getJSON(path) {
  if (!cache.json.has(path)) {
    cache.json.set(path, fetch('data/' + path).then((r) => { if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`); return r.json(); }));
  }
  return cache.json.get(path);
}
export async function api(path, body) {
  const r = await fetch('api/' + path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok || data.error) throw new Error(data.error || `HTTP ${r.status}`);
  return data;
}
export async function opRaw(name, params = {}) {
  const r = await fetch('api/op/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params) });
  const body = await r.json().catch(() => null);
  if (!body) throw new Error(`HTTP ${r.status}`);
  return { ...body, httpStatus: r.status };
}
export async function opCall(name, params = {}) {
  const body = await opRaw(name, params);
  if (!body.ok) throw new Error((body.messages || []).join('; ') || `HTTP ${body.httpStatus}`);
  return body.data;
}

// The joints (attachments) a part sits in, from parts.json: the label, the part at the other end and the fields the design holds
// for the joint (method, rating in N with its basis, connection id, seat). A field the design lacks is null; nothing is computed.
export function jointsOf(parts, id) {
  return (parts?.attachments || []).filter((a) => a.parent === id || a.child === id).map((a) => ({
    label: a.label, other: a.parent === id ? a.child : a.parent, role: a.parent === id ? 'parent' : 'child',
    method: a.method ?? null,
    rating: a.rated_load_n == null ? null : `${a.rated_load_n} N${a.rating_basis ? ` (${a.rating_basis})` : ''}`,
    connection: a.connection ?? null, seat: a.seat ?? null,
  }));
}
