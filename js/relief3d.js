/* Relief3D: turns a photo of a plaster relief into a lit 3D panel (Three.js r128).
   Height comes from a high-passed luminance map, so highlights rise and shadows sink. */
(function () {
  function lumField(img, cols, rows, blurPx) {
    var c = document.createElement('canvas');
    c.width = cols; c.height = rows;
    var x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(img, 0, 0, cols, rows);
    if (blurPx > 0) { x.filter = 'blur(' + blurPx + 'px)'; x.drawImage(img, 0, 0, cols, rows); }
    var d = x.getImageData(0, 0, cols, rows).data, out = new Float32Array(cols * rows);
    for (var i = 0; i < out.length; i++) out[i] = (0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]) / 255;
    return out;
  }

  function create(THREE, canvas, opts) {
    opts = opts || {};
    var renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, preserveDrawingBuffer: !!opts.preserve, alpha: false });
    renderer.setPixelRatio(opts.pixelRatio || Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputEncoding = THREE.sRGBEncoding;
    var scene = new THREE.Scene();
    scene.background = new THREE.Color(opts.bg || 0x0a0909);
    var camera = new THREE.PerspectiveCamera(30, 1, 0.01, 50);

    scene.add(new THREE.AmbientLight(0xffffff, 0.58));
    var key = new THREE.DirectionalLight(0xfff4ea, 0.6);
    scene.add(key); scene.add(key.target);
    var rim = new THREE.PointLight(0xd469be, 0.14, 6);
    scene.add(rim);

    var group = new THREE.Group();
    scene.add(group);
    var panel = { w: 1, h: 1 };
    var aspect = 1;

    function clear() {
      while (group.children.length) {
        var m = group.children.pop();
        m.geometry.dispose();
        if (m.material.map) m.material.map.dispose();
        m.material.dispose();
      }
    }

    function load(src) {
      return new Promise(function (resolve, reject) {
        var img = new Image();
        img.onload = function () {
          clear();
          var ratio = img.naturalWidth / img.naturalHeight;
          var h = 1.6, w = h * ratio;
          panel = { w: w, h: h };
          var rows = 520, cols = Math.max(80, Math.round(rows * ratio));
          var fine = lumField(img, cols, rows, 2);
          var coarse = lumField(img, cols, rows, Math.max(6, Math.round(cols / 10)));
          var geo = new THREE.PlaneGeometry(w, h, cols - 1, rows - 1);
          var pos = geo.attributes.position, depth = 0.045;
          for (var i = 0; i < pos.count; i++) {
            var v = (fine[i] - coarse[i]) * 2.4;
            v = Math.max(-1, Math.min(1, v));
            var ix = i % cols, iy = Math.floor(i / cols);
            var edge = Math.min(ix, cols - 1 - ix, iy, rows - 1 - iy);
            var fall = Math.min(1, edge / 6);
            pos.setZ(i, (v * 0.9 + fine[i] * 0.25) * depth * fall);
          }
          geo.computeVertexNormals();
          var tex = new THREE.Texture(img);
          tex.encoding = THREE.sRGBEncoding;
          tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
          tex.needsUpdate = true;
          var mat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.92, metalness: 0 });
          var face = new THREE.Mesh(geo, mat);
          group.add(face);
          var body = new THREE.Mesh(
            new THREE.BoxGeometry(w + 0.04, h + 0.04, 0.06),
            new THREE.MeshStandardMaterial({ color: 0xe6e0d8, roughness: 0.95 })
          );
          body.position.z = -0.032;
          group.add(body);
          resolve({ w: w, h: h, ratio: ratio });
        };
        img.onerror = reject;
        img.src = src;
      });
    }

    function setSize(w, h) {
      aspect = w / h;
      renderer.setSize(w, h, false);
      camera.aspect = aspect;
      camera.updateProjectionMatrix();
    }

    /* yaw/pitch in radians, light 0..1 sweeps the key light left→right, zoom >1 moves closer */
    function render(yaw, pitch, light, zoom) {
      var fov = camera.fov * Math.PI / 180;
      var fitH = (panel.h / 2) / Math.tan(fov / 2) / 0.86;
      var fitW = (panel.w / 2) / (Math.tan(fov / 2) * aspect) / 0.82;
      var r = Math.max(fitH, fitW) / (zoom || 1) + 0.05;
      camera.position.set(Math.sin(yaw) * Math.cos(pitch) * r, Math.sin(pitch) * r, Math.cos(yaw) * Math.cos(pitch) * r);
      camera.lookAt(0, 0, 0);
      var lx = -1.6 + 3.2 * light;
      key.position.set(lx, 1.3, 1.1);
      rim.position.set(-lx * 0.8, -0.6, 0.9);
      renderer.render(scene, camera);
    }

    return { load: load, setSize: setSize, render: render, renderer: renderer };
  }

  window.Relief3D = { create: create };
})();
