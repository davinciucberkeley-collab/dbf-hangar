(function () {
  'use strict';
  var reel = document.getElementById('reel');
  var slides = Array.prototype.slice.call(document.querySelectorAll('.slide'));
  var bar = document.getElementById('bar'), count = document.getElementById('count');
  var prev = document.getElementById('prev'), next = document.getElementById('next'), auto = document.getElementById('auto');
  var rm = window.matchMedia('(prefers-reduced-motion: reduce)');
  var cur = 0, timer = null;

  function go(i) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    slides[i].scrollIntoView({ behavior: rm.matches ? 'auto' : 'smooth', block: 'start' });
  }
  function setCur(i) {
    cur = i;
    bar.style.width = ((i + 1) / slides.length * 100) + '%';
    count.textContent = (i + 1) + ' / ' + slides.length;
    prev.disabled = i === 0; next.disabled = i === slides.length - 1;
    if (auto.getAttribute('aria-pressed') === 'true') schedule();
    // reel3d.js picks the live 3-D shot for this slide (data-shot), or none
    document.dispatchEvent(new CustomEvent('reel:slide', { detail: { shot: slides[i].dataset.shot || null } }));
  }
  // Using Prev, Next or the keyboard hands control to the presenter: autoplay stops (it is off until pressed again).
  function manual(i) { if (auto.getAttribute('aria-pressed') === 'true') toggleAuto(false); go(i); }
  prev.addEventListener('click', function () { manual(cur - 1); });
  next.addEventListener('click', function () { manual(cur + 1); });
  document.addEventListener('keydown', function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target && e.target.tagName;
    if ((e.key === ' ' || e.key === 'Enter') && (t === 'BUTTON' || t === 'A')) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown' || e.key === 'PageDown' || (e.key === ' ' && !e.shiftKey)) { e.preventDefault(); manual(cur + 1); }
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp' || e.key === 'PageUp' || (e.key === ' ' && e.shiftKey)) { e.preventDefault(); manual(cur - 1); }
    else if (e.key === 'Home') { e.preventDefault(); manual(0); }
    else if (e.key === 'End') { e.preventDefault(); manual(slides.length - 1); }
  });

  // Headline words light up one after another (CSS, .on .h .w); the text itself is unchanged for screen readers.
  Array.prototype.forEach.call(document.querySelectorAll('.h'), function (h) {
    var words = h.textContent.trim().split(/\s+/); h.setAttribute('aria-label', words.join(' ')); h.textContent = '';
    words.forEach(function (w, i) {
      var sp = document.createElement('span'); sp.className = 'w'; sp.style.setProperty('--i', i); sp.setAttribute('aria-hidden', 'true'); sp.textContent = w;
      h.appendChild(sp); if (i < words.length - 1) h.appendChild(document.createTextNode(' '));
    });
  });
  // Large numbers count up to the value written in the page (data-count); the final text is exactly the written value.
  function countUp(s) {
    if (rm.matches) return;
    Array.prototype.forEach.call(s.querySelectorAll('[data-count]'), function (el) {
      var end = parseFloat(el.dataset.count), dec = parseInt(el.dataset.dec || '0', 10), fin = el.dataset.fin || (el.dataset.fin = el.textContent), t0 = null;
      if (!end) return;
      function fmt(x) { return x.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }); }
      el.textContent = fmt(0);
      function step(t) {
        if (t0 === null) t0 = t + 700;
        var k = Math.max(0, Math.min(1, (t - t0) / 1300)); k = 1 - Math.pow(1 - k, 3);
        el.textContent = k >= 1 ? fin : fmt(end * k);
        if (k < 1 && s.classList.contains('on')) requestAnimationFrame(step); else el.textContent = fin;
      }
      requestAnimationFrame(step);
    });
  }

  function startVideo(v) {
    if ((document.documentElement.classList.contains('has3d') || document.documentElement.classList.contains('try3d')) && v.closest('.fb')) return;   // replaced by a live 3-D shot
    if (!v.getAttribute('src') && v.dataset.src) v.src = v.dataset.src;
    if (!v.getAttribute('src')) return;   // nothing to play (build stage 1 shows its still picture)
    if (rm.matches) { v.controls = true; return; }
    var p = v.play(); if (p && p.catch) p.catch(function () {});
  }
  // 3-D turned out to be unavailable (load failed or took too long): start the fallback clips of the slide on screen now, not at its next visit
  document.addEventListener('reel:no3d', function () { var s = slides[cur]; if (s) Array.prototype.forEach.call(s.querySelectorAll('video'), startVideo); });
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      var s = en.target, vids = s.querySelectorAll('video');
      s.classList.toggle('on', en.isIntersecting);
      if (en.isIntersecting) {
        setCur(slides.indexOf(s)); countUp(s);
        Array.prototype.forEach.call(vids, startVideo);
      } else {
        Array.prototype.forEach.call(vids, function (v) { v.pause(); });
      }
    });
  }, { root: reel, threshold: 0.6 });
  slides.forEach(function (s) { io.observe(s); });

  // stage names, in build order
  var stages = [['Wing core and spar'], ['Cage frame, motors, props'], ['Raceways, pack tray, dampers'], ['Fin ribs and fairings'], ['Elevons and balance strips'], ['Fins: fairings, blocks, tubes'], ['Landing feet'], ['Servos, pushrods, horns'], ['Avionics: pitot, ESC, FC'], ['Pack, strap, bay cover']];
  var bv = document.getElementById('buildvid'), sc = document.getElementById('stagechips'), cap = document.getElementById('stagecap'), st = 1;
  // each stage plays a short cut of its build-film clip holding only the stretches where parts move (clips/cuts.json); stage 1 has almost none and shows its still picture
  var bvErr = 0;
  function nextStage() { sc.children[st + 1 > 9 ? 1 : st + 1].click(); }
  bv.addEventListener('ended', nextStage);   // when a cut ends the next stage plays, so the picture never stands still
  bv.addEventListener('playing', function () { bvErr = 0; });
  // a cut that fails to load: go on to the next stage; give up after three in a row so a broken connection does not spin
  bv.addEventListener('error', function () { if (bv.getAttribute('src') && ++bvErr <= 3) nextStage(); });
  stages.forEach(function (info, i) {
    var name = info[0], n = String(i + 1), b = document.createElement('button');
    b.type = 'button'; b.className = 'chip'; b.textContent = n; b.setAttribute('aria-label', 'Stage ' + n + ': ' + name);
    b.setAttribute('aria-pressed', i === 1 ? 'true' : 'false');
    b.addEventListener('click', function () {
      Array.prototype.forEach.call(sc.children, function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
      st = i;   // data-src follows the chosen stage, so coming back to the slide restarts that stage, not stage 2
      var f = 'clips/stage-' + (i < 9 ? '0' : '') + n;
      bv.poster = 'img/stage-' + (i < 9 ? '0' : '') + n + '.webp'; if (i === 0) { bv.pause(); bv.removeAttribute('src'); bv.dataset.src = ''; } else { bv.src = f + '.mp4'; bv.dataset.src = f + '.mp4'; } cap.textContent = 'Stage ' + n + ': ' + name.toLowerCase();
      bv.load(); if (i > 0) startVideo(bv);
    });
    sc.appendChild(b);
  });

  function schedule() {
    clearTimeout(timer);
    var d = parseFloat(slides[cur].dataset.dur || '14') * 1000;
    timer = setTimeout(function () {
      if (cur < slides.length - 1) go(cur + 1); else toggleAuto(false);
    }, d);
  }
  function toggleAuto(on) {
    auto.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (on) schedule(); else clearTimeout(timer);
  }
  if (rm.matches) { auto.disabled = true; auto.title = 'Autoplay is off because the system asks for reduced motion'; }
  auto.addEventListener('click', function () { toggleAuto(auto.getAttribute('aria-pressed') !== 'true'); });
  setCur(0);
  reel.focus({ preventScroll: true });
})();
