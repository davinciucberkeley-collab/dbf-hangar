// Loaded as a plain script at the end of home.html, so it runs before the first frame is drawn.
// The home page fills itself from data/ files, which takes a moment; without this, coming back to the page showed its header on an empty page
// for about a tenth of a second. home.js saves what it drew (words and cards, per design, for this browser tab); this puts that back at once.
// home.js then draws the page again from fresh data, so a saved copy is on screen only until the files are in.
(function () {
  try {
    var want = new URLSearchParams(location.hash.slice(1)).get('d') || '';
    var snap = JSON.parse(sessionStorage.getItem('hangar-home:' + want) || 'null');
    if (!snap || snap.v !== 2) return;
    Object.keys(snap.html).forEach(function (id) { var n = document.getElementById(id); if (n) n.innerHTML = snap.html[id]; });
    Object.keys(snap.attrs).forEach(function (id) {
      var n = document.getElementById(id); if (!n) return;
      n.className = snap.attrs[id].cls; n.hidden = snap.attrs[id].hidden;
      if (snap.attrs[id].href) n.setAttribute('href', snap.attrs[id].href);
    });
    document.title = snap.title; document.body.classList.add('filled'); window.homeSnap = true;
  } catch (e) { /* no storage, or a copy that does not parse: the page fills itself as before */ }
})();
// home.html notes when home.js (or a file it imports) could not be fetched; say so in the message slot instead of leaving an empty shell.
window.homeLoadFailed = function () {
  var m = document.getElementById('stage-msg'); if (!m) return;
  // home.js marks the body once it has drawn the design's name from fresh data: then only part of the page is missing.
  // Before that, what is on screen is either nothing or the copy saved on the last visit (put back above).
  var drawn = document.body.dataset.drawn === '1';
  m.setAttribute('role', 'alert'); m.hidden = false;
  m.textContent = drawn ? 'Some of this page could not load. Reload to try again.' : window.homeSnap ? 'Saved copy: parts of it do not work. Reload to try again.' : 'This page could not load. Reload to try again.';
};
if (window.homeFailed) window.homeLoadFailed();
