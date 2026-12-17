// Loaded in <head> as a plain (blocking) script on every hangar page, before the stylesheets.
// 1. It applies the theme before the first paint: dark by default, light only when that was chosen with the switch. The page programs are modules and run after that paint, so without this a
//    page drawn for a dark choice on a light system (or the other way round) flashed in the wrong colours on every page change.
// 2. It asks the browser to get the next hangar page ready while the pointer rests on its link (speculation rules, Chrome and Edge): the page is
//    then already loaded and filled in when it is opened, so nothing half-drawn shows. The reel is left out (it plays by itself). Other browsers
//    ignore the rule.
(function () {
  // dark unless the visitor chose light with the switch; the system setting is not followed
  var t = null; try { t = localStorage.getItem('plane-theme'); } catch (e) { /* storage blocked: dark */ }
  document.documentElement.setAttribute('data-theme', t === 'light' ? 'light' : 'dark');
  try {
    var r = document.createElement('script'); r.type = 'speculationrules';
    r.textContent = JSON.stringify({ prerender: [{ where: { and: [{ href_matches: '/*' }, { not: { href_matches: '*/reel/*' } }] }, eagerness: 'moderate' }] });
    document.head.appendChild(r);
  } catch (e) { /* no speculation rules here */ }
  // a cross-fade the browser gives up on (the other page has not opted in yet, say) is not an error worth reporting
  var quiet = function (e) { if (e.viewTransition) { e.viewTransition.ready.catch(function () {}); e.viewTransition.finished.catch(function () {}); } };
  addEventListener('pagereveal', quiet); addEventListener('pageswap', quiet);
})();
