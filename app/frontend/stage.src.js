// The 3D stage: waving flags on columns whose height is a number from the forecast,
// or two flags facing each other. Built into stage.js with esbuild (see README).
import {
  AmbientLight, BoxGeometry, CanvasTexture, CircleGeometry, Color, CylinderGeometry, DirectionalLight, DoubleSide, Group,
  IcosahedronGeometry, Mesh, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, PCFSoftShadowMap, Scene, ShadowMaterial,
  SphereGeometry, SpotLight, SRGBColorSpace, TextureLoader, Vector3, WebGLRenderer,
} from "three";

const loader = new TextureLoader();

// A football: twelve dark patches at the corners of an icosahedron, pale ones between them, with seams.
let ballSkin;
function football() {
  if (!ballSkin) {
    const p = new IcosahedronGeometry(1, 0).getAttribute("position"), dark = [], pale = [];
    const add = (list, v) => { v.normalize(); if (!list.some((o) => o.distanceTo(v) < 0.01)) list.push(v); };
    for (let i = 0; i < p.count; i += 3) {
      const t = [0, 1, 2].map((k) => new Vector3().fromBufferAttribute(p, i + k));
      add(pale, t[0].clone().add(t[1]).add(t[2]));
      t.forEach((v) => add(dark, v));
    }
    const w = 512, h = 256, c = document.createElement("canvas"), x = c.getContext("2d");
    c.width = w; c.height = h;
    const img = x.createImageData(w, h), v = new Vector3();
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      v.setFromSphericalCoords(1, Math.PI * (j + 0.5) / h, 2 * Math.PI * (i + 0.5) / w - Math.PI / 2);
      let a = -2, b = -2, black = false;
      for (const d of dark) { const s = d.dot(v) - 0.012; if (s > a) { b = a; a = s; black = true; } else if (s > b) b = s; }
      for (const d of pale) { const s = d.dot(v); if (s > a) { b = a; a = s; black = false; } else if (s > b) b = s; }
      const shade = a - b < 0.012 ? 120 : black ? 24 : 240;
      img.data.set([shade, shade, shade, 255], 4 * (j * w + i));
    }
    x.putImageData(img, 0, 0);
    ballSkin = new CanvasTexture(c);
    ballSkin.colorSpace = SRGBColorSpace;
  }
  const ball = new Mesh(new SphereGeometry(0.42, 48, 32), new MeshStandardMaterial({ map: ballSkin, roughness: 0.42 }));
  ball.castShadow = true;
  return ball;
}

function flag(url, size, redraw) {
  const g = new Group();
  const pole = new Mesh(new CylinderGeometry(0.022 * size, 0.028 * size, 2.1 * size, 16), new MeshStandardMaterial({ color: "#c9ced0", metalness: 0.85, roughness: 0.3 }));
  pole.position.y = 1.05 * size;
  const knob = new Mesh(new SphereGeometry(0.05 * size, 20, 14), new MeshStandardMaterial({ color: "#d9a93b", metalness: 0.9, roughness: 0.25 }));
  knob.position.y = 2.12 * size;
  const shape = new PlaneGeometry(1.24 * size, 0.93 * size, 30, 12);
  const cloth = new Mesh(shape, new MeshStandardMaterial({ side: DoubleSide, roughness: 0.72 }));
  loader.load(url, (t) => { t.colorSpace = SRGBColorSpace; t.anisotropy = 8; cloth.material.map = t; cloth.material.needsUpdate = true; redraw(); });
  cloth.position.set(0.645 * size, 1.6 * size, 0);
  [pole, cloth].forEach((m) => { m.castShadow = true; });
  g.add(pole, knob, cloth);
  const rest = shape.getAttribute("position").array.slice(), at = shape.getAttribute("position"), half = 0.62 * size, seed = url.length * 1.7 + url.charCodeAt(url.length - 7);
  g.wave = (time) => {
    for (let i = 0; i < at.count; i++) {
      const x = rest[3 * i], y = rest[3 * i + 1], free = (x + half) / (2 * half);
      const s = 5.4 * free - 2.6 * time + seed;
      at.setZ(i, free * size * (0.15 * Math.sin(s) + 0.045 * Math.sin(2.3 * s + 3 * y)));
      at.setX(i, x - 0.05 * free * size);
      at.setY(i, y - 0.05 * free * free * size + 0.025 * free * size * Math.sin(s + 1));
    }
    at.needsUpdate = true;
    shape.computeVertexNormals();
  };
  return g;
}

function build(root, data) {
  const box = root.querySelector(".stage"), labels = root.querySelector(".labels");
  const renderer = new WebGLRenderer({ antialias: true, alpha: true });      // throws where WebGL is off
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFSoftShadowMap;
  box.prepend(renderer.domElement);
  const scene = new Scene(), camera = new PerspectiveCamera(30, 1, 0.1, 60);
  const dark = data.dark, duel = data.mode === "duel";
  scene.add(new AmbientLight("#ffffff", dark ? 1.15 : 1.7));
  const key = new DirectionalLight("#fff6e6", dark ? 2.3 : 2.1);
  key.position.set(3.5, 7, 6);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -7, right: 7, top: 6, bottom: -4 });
  key.shadow.radius = 5;
  scene.add(key);
  if (dark) {
    const spot = new SpotLight(data.accent, 60, 18, 0.6, 0.9);
    spot.position.set(0, 7.5, -3.5);
    scene.add(spot, spot.target);
  }
  const floor = new Mesh(new CircleGeometry(9, 64), new ShadowMaterial({ opacity: dark ? 0.42 : 0.16 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const world = new Group(), flags = [], tags = [];
  scene.add(world);
  const small = box.clientWidth < 640, items = duel ? data.items : data.items.slice(0, small ? 3 : 7);
  let still = matchMedia("(prefers-reduced-motion: reduce)").matches, clock = 1.3, seen = true, frame = 0, last = 0;
  const redraw = () => { if (still) draw(clock); };
  const top = Math.max(...items.map((i) => i.value || 0), 0.001);
  items.forEach((item, i) => {
    const g = new Group(), side = i % 2 ? -1 : 1, step = Math.ceil(i / 2);
    let height = 0, size = duel ? 1.35 : 0.92;
    if (duel) {
      g.position.set(i ? 2.2 : -2.2, 0, 0);
      if (i) g.scale.x = 1;
      height = 0.16;
    } else {
      g.position.set(side * step * 1.62, 0, -0.42 * step);
      height = 0.18 + 1.9 * (item.value / top);
    }
    const block = new Mesh(new BoxGeometry(duel ? 1.9 : 1.3, height, duel ? 1.1 : 1.0), new MeshStandardMaterial({
      color: new Color(i === 0 && !duel ? data.accent : dark ? "#2a3a33" : "#cfd8d2"), roughness: 0.38, metalness: i === 0 && !duel ? 0.45 : 0.15 }));
    block.position.y = height / 2;
    block.castShadow = block.receiveShadow = true;
    const f = flag(item.flag, size, redraw);
    f.position.set(duel ? -0.86 : -0.52, height, 0);
    g.add(block, f);
    flags.push(f);
    world.add(g);
    const tag = document.createElement("div");
    tag.className = "tag" + (i === 0 && !duel ? " first" : "");
    const name = document.createElement("span"), value = document.createElement("b");
    name.textContent = item.name; value.textContent = item.label;
    tag.append(value, name);
    labels.append(tag);
    tags.push([tag, new Vector3(g.position.x, 0, g.position.z + 0.62)]);
  });
  const ball = football(), spin = duel ? 1 : 0.8;
  ball.scale.setScalar(duel ? 1.25 : small ? 0.6 : 0.8);
  const ballAt = duel ? new Vector3(0, 0.525, 0.7) : new Vector3(small ? 2.55 : 5.95, small ? 0.25 : 0.336, 0.1);
  ball.position.copy(ballAt);
  world.add(ball);

  let turn = 0, want = 0, down = null;
  function size() {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h);
    camera.aspect = w / h;
    const wide = duel ? 7.4 : small ? 5.7 : 12.7, tall = duel ? 4.3 : 5.0;
    const need = Math.max(wide / camera.aspect, tall) / 2 / Math.tan(Math.PI * 15 / 180);
    camera.position.set(0, duel ? 2.1 : 2.7, need + 1);
    camera.lookAt(0, duel ? 1.45 : 1.72, 0);
    camera.updateProjectionMatrix();
    draw(clock);
  }
  function draw(time) {
    flags.forEach((f) => f.wave(time));
    world.rotation.y = turn;
    ball.rotation.set(0.35, time * 0.5 * spin, 0.2);
    ball.position.y = ballAt.y + (still ? 0 : Math.abs(Math.sin(time * 1.5)) * (duel ? 0.32 : 0.1));
    renderer.render(scene, camera);
    const w = box.clientWidth, h = box.clientHeight, v = new Vector3();
    tags.forEach(([tag, at]) => {
      v.copy(at).applyAxisAngle(new Vector3(0, 1, 0), turn).project(camera);
      tag.style.transform = `translate(-50%, 0) translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h + 6}px)`;
    });
  }
  function tick(now) {
    frame = requestAnimationFrame(tick);
    const step = Math.min((now - last) / 1000, 0.05);
    last = now;
    if (!seen || document.hidden) return;
    clock += step;
    turn += (want - turn) * Math.min(step * 5, 1);
    draw(clock);
  }
  const move = (e) => {
    if (down !== null) want = Math.max(-0.55, Math.min(0.55, down.turn + (e.clientX - down.x) / 420));
    else if (e.pointerType === "mouse") want = ((e.clientX - box.getBoundingClientRect().left) / box.clientWidth - 0.5) * 0.24;
    if (still) { turn = want; draw(clock); }
  };
  const press = (e) => { down = { x: e.clientX, turn: want }; }, release = () => { down = null; }, leave = () => { down = null; want = 0; };
  box.addEventListener("pointermove", move);
  box.addEventListener("pointerdown", press);
  box.addEventListener("pointerup", release);
  box.addEventListener("pointerleave", leave);
  const watch = new ResizeObserver(size), look = new IntersectionObserver((e) => { seen = e[0].isIntersecting; });
  watch.observe(box);
  look.observe(box);
  size();
  if (!still) frame = requestAnimationFrame(tick);
  return () => {
    cancelAnimationFrame(frame);
    watch.disconnect(); look.disconnect();
    box.removeEventListener("pointermove", move);
    box.removeEventListener("pointerdown", press);
    box.removeEventListener("pointerup", release);
    box.removeEventListener("pointerleave", leave);
    scene.traverse((o) => { o.geometry?.dispose(); if (o.material) { if (o.material.map !== ballSkin) o.material.map?.dispose(); o.material.dispose(); } });
    renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove();
    labels.replaceChildren();
  };
}

function flat(root, data) {
  // No WebGL: the same facts with the drawn flags.
  const labels = root.querySelector(".labels");
  labels.classList.add("flat");
  data.items.slice(0, 5).forEach((item) => {
    const tag = document.createElement("div"), img = new Image(), name = document.createElement("span"), value = document.createElement("b");
    tag.className = "tag"; img.src = item.flag.replace("-flat", ""); img.alt = "";
    name.textContent = item.name; value.textContent = item.label;
    tag.append(img, value, name);
    labels.append(tag);
  });
  return () => { labels.classList.remove("flat"); labels.replaceChildren(); };
}

export default function ({ data, parentElement }) {
  const key = JSON.stringify(data);
  if (parentElement._key === key) return parentElement._end;
  parentElement._stop?.();
  parentElement._key = key;
  try { parentElement._stop = build(parentElement, data); }
  catch (e) { console.warn("3D is not available here:", e.message); parentElement._stop = flat(parentElement, data); }
  parentElement._end = () => { parentElement._stop?.(); parentElement._stop = null; parentElement._key = null; };
  return parentElement._end;
}
