// Loaded in <head> as a plain (blocking) script on every hangar page, before the stylesheets.
// 1. It applies the saved light / dark choice before the first paint. The page programs are modules and run after that paint, so without this a
//    page drawn for a dark choice on a light system (or the other way round) flashed in the wrong colours on every page change.
// 2. It asks the browser to get the next hangar page ready while the pointer rests on its link (speculation rules, Chrome and Edge): the page is
//    then already loaded and filled in when it is opened, so nothing half-drawn shows. The reel is left out (it plays by itself). Other browsers
//    ignore the rule.
(function () {
  try { var t = localStorage.getItem('plane-theme'); if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t); } catch (e) { /* storage blocked: the system setting applies */ }
  try {
    var r = document.createElement('script'); r.type = 'speculationrules';
    r.textContent = JSON.stringify({ prerender: [{ where: { and: [{ href_matches: '/*' }, { not: { href_matches: '*/reel/*' } }] }, eagerness: 'moderate' }] });
    document.head.appendChild(r);
  } catch (e) { /* no speculation rules here */ }
  // a cross-fade the browser gives up on (the other page has not opted in yet, say) is not an error worth reporting
  var quiet = function (e) { if (e.viewTransition) { e.viewTransition.ready.catch(function () {}); e.viewTransition.finished.catch(function () {}); } };
  addEventListener('pagereveal', quiet); addEventListener('pageswap', quiet);
})();
