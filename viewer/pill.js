// Sliding pill for a row of tabs (std/dillon-ui): one marker slides to the current tab and stretches a little on the way
// (0.32 s, no bounce). It only reads which child is current; the tabs keep their own markup, roles and handlers.
// With reduced motion, or without the Web Animations API, the marker jumps.
// Frames are transforms only (origin at the left edge), so the move keeps running on the compositor while a mode change keeps the page busy.
export const pillFrames = (from, to, lag = 0.5, lead = 0.78, squish = 0.08) => {
  const dir = to.l >= from.l ? 1 : -1, fr = from.l + from.w, tr = to.l + to.w;
  const ml = from.l + (to.l - from.l) * (dir > 0 ? lag : lead), mr = fr + (tr - fr) * (dir > 0 ? lead : lag);
  // the corner radius is divided by the same scale, so the ends stay round while the pill is stretched
  const r = (to.h || 30) / 2, at = (l, w, sy) => ({ transform: `translateX(${+(l - to.l).toFixed(2)}px) scale(${+(w / to.w).toFixed(4)}, ${sy})`, borderRadius: `${+(r * to.w / w).toFixed(2)}px / ${+(r / sy).toFixed(2)}px` });
  return [
    { ...at(from.l, from.w, 1), offset: 0, easing: 'cubic-bezier(.4,0,.6,1)' },
    { ...at(ml, mr - ml, 1 - squish), offset: 0.5, easing: 'cubic-bezier(.2,.7,.2,1)' },
    { ...at(to.l, to.w, 1), offset: 1 },
  ];
};

export function slidePill(seg, isCurrent) {
  if (!seg || seg.dataset.pill) return;
  seg.dataset.pill = '1'; seg.classList.add('has-pill');
  const pill = document.createElement('span'); pill.className = 'pill-ind'; pill.setAttribute('aria-hidden', 'true'); seg.prepend(pill);
  // Each label sits in a span that takes the opposite tone of whatever is behind it (CSS: mix-blend-mode), so a label is dark exactly where
  // the pill covers it and light elsewhere, at every moment of the slide.
  const wrap = () => { for (const c of seg.children) { if (c === pill || c.querySelector('.pill-t')) continue; const t = document.createElement('span'); t.className = 'pill-t'; t.append(...c.childNodes); c.append(t); } };
  wrap();
  const still = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  let last = null;
  const sync = (animate) => {
    const b = [...seg.children].find((c) => c !== pill && isCurrent(c));
    if (!b || !b.offsetWidth) { pill.hidden = true; last = null; return; }
    const to = { l: b.offsetLeft, w: b.offsetWidth, h: b.offsetHeight };
    pill.hidden = false; pill.style.left = to.l + 'px'; pill.style.width = to.w + 'px'; pill.style.top = b.offsetTop + 'px'; pill.style.height = b.offsetHeight + 'px';
    if (animate && last && last.l !== to.l && !still() && pill.animate) pill.animate(pillFrames(last, to), { duration: 320 });
    last = to;
  };
  new MutationObserver(() => { wrap(); sync(true); }).observe(seg, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'aria-current', 'aria-selected', 'aria-pressed'] });
  if (typeof ResizeObserver === 'function') new ResizeObserver(() => sync(false)).observe(seg);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => sync(false));
  sync(false);
}
