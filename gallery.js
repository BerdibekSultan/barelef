/* gallery/manifest.json ішіндегі жаңа сурет пен видеоларды сайтқа қосады */
(function () {
  var SEC = {
    barelief: { root: '#barelief', g: 'bar' },
    rospis: { root: '#rospis', g: 'ros' }
  };
  function url(p) { return encodeURI(p); }
  function caption(c) {
    var el = document.createElement('figcaption');
    if (c && typeof c === 'object') {
      var kk = c.kk || c.ru || '', ru = c.ru || c.kk || '';
      [['kk', kk], ['ru', ru]].forEach(function (p) {
        var s = document.createElement('span'); s.className = p[0]; s.textContent = p[1]; el.appendChild(s);
      });
    } else { el.textContent = c || ''; }
    return el;
  }
  function plain(c) { return (c && typeof c === 'object') ? (c.kk || c.ru || '') : (c || ''); }

  function addImage(sec, it) {
    var host = document.querySelector(SEC[sec].root + ' .bento');
    if (!host) return;
    var f = document.createElement('figure');
    f.className = 'zoom'; f.dataset.g = SEC[sec].g; f.tabIndex = 0;
    var im = new Image();
    im.loading = 'lazy'; im.alt = plain(it.caption); im.src = url(it.src);
    var first = !host.children.length;
    if (first) f.classList.add('big');
    im.addEventListener('load', function () {
      if (first) return;
      var r = im.naturalWidth / im.naturalHeight;
      if (r > 1.35) f.classList.add('w'); else if (r < 0.8) f.classList.add('t');
    });
    f.appendChild(im);
    if (it.caption) f.appendChild(caption(it.caption));
    host.appendChild(f);
  }

  function addVideo(sec, it) {
    var host = document.querySelector(SEC[sec].root + ' .reels');
    if (!host) return;
    var f = document.createElement('figure'); f.className = 'reel';
    var v = document.createElement('video');
    v.controls = true; v.muted = true; v.setAttribute('playsinline', ''); v.preload = 'metadata';
    v.src = url(it.src) + '#t=0.1';
    v.addEventListener('loadedmetadata', function () {
      if (v.videoWidth > v.videoHeight) f.classList.add('land');
    });
    f.appendChild(v);
    if (it.caption) f.appendChild(caption(it.caption));
    host.appendChild(f);
  }

  fetch('gallery/manifest.json', { cache: 'no-cache' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (m) {
      if (!m) return;
      (m.barelief || []).forEach(function (it) { addImage('barelief', it); });
      (m.rospis || []).forEach(function (it) { addImage('rospis', it); });
      (m.barelief_video || []).forEach(function (it) { addVideo('barelief', it); });
      (m.rospis_video || []).forEach(function (it) { addVideo('rospis', it); });
      document.querySelectorAll('.sub[data-hide]').forEach(function (sub) {
        var box = sub.querySelector('.bento, .reels');
        sub.hidden = !(box && box.children.length);
      });
      [['barelief', m.barelief], ['rospis', m.rospis]].forEach(function (p) {
        var list = p[1] || [], img = document.querySelector('.door[href="#' + p[0] + '"] img');
        if (img && list.length) { img.src = url(list[list.length - 1].src); img.hidden = false; }
      });
    })
    .catch(function () {});
})();
