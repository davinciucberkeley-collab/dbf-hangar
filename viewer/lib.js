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
// Inspector claim numbers from an index claim ({value, limit:{op,value}, margin, margin_abs, unit}); each is text or null.
// Margin is the claims graph's own: signed fraction of the limit (negative fails), or a plain distance when the limit is 0 (margin_abs).
export function claimNumbers(c) {
  const num = (v) => (typeof v === 'number' && Number.isFinite(v));
  const u = c && c.unit && c.unit !== '-' ? ` ${c.unit}` : '';
  const sg = (x) => (x >= 0 ? '+' : '');
  const value = c && c.value != null ? (num(c.value) ? `${Number(c.value.toPrecision(4))}${u}` : String(c.value)) : null;
  const limit = c && c.limit && c.limit.op && num(c.limit.value) ? `${c.limit.op} ${c.limit.value}${u}` : null;
  const margin = c && num(c.margin) ? (c.margin_abs ? `${sg(c.margin)}${Number(c.margin.toPrecision(3))}${u} abs` : `${sg(c.margin)}${(c.margin * 100).toFixed(1)}%`) : null;
  return { value, limit, margin };
}
// Status of a claim row (T-201): the computed status belongs to the computed numbers (same recompute run), so it is shown with them;
// the stored status is returned as a label only when it differs. With no computed status the stored one is shown alone.
export function claimStatus(c) {
  const comp = c && c.computed_status ? c.computed_status : null, st = c && c.status ? c.status : null;
  if (!comp) return { status: st, stored: null };
  return { status: comp, stored: st && st !== comp ? `stored: ${st}` : null };
}
// A design's links [{label, url}] for the header: href is set only for http(s) urls, anything else is shown as text (href null).
export function designLinks(links) {
  if (!Array.isArray(links)) return [];
  return links.filter((l) => l && typeof l === 'object' && typeof l.url === 'string' && l.url)
    .map((l) => ({ label: typeof l.label === 'string' && l.label ? l.label : l.url, href: /^https?:\/\//i.test(l.url) ? l.url : null, text: l.url }));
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
