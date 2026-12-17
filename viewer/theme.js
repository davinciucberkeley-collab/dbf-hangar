// Loaded in <head> as a plain (blocking) script on every hangar page, before the stylesheets: it applies the saved light / dark choice before the
// first paint. The page programs are modules and run after that paint, so without this a page drawn for a dark choice on a light system (or the
// other way round) flashed in the wrong colours on every page change.
(function () {
  try { var t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t); } catch (e) { /* storage blocked: the system setting applies */ }
})();
