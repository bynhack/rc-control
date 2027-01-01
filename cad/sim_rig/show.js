// The rig as a full-screen, hands-off show for a phone: drag to look, tap to get in and out of the seat.
// The monitor runs a live lap; the wheel and the cluster follow it. Bundled into show.html by page.py.
import * as THREE from "three";

const $ = id => document.getElementById(id), rad = Math.PI / 180, { clamp, lerp, smoothstep } = THREE.MathUtils;
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const fail = m => { $("hint").textContent = m; $("hint").className = ""; };
addEventListener("error", () => fail("这台手机打不开 3D 画面，请换个浏览器试试"));
addEventListener("unhandledrejection", () => fail("这台手机打不开 3D 画面，请换个浏览器试试"));
// Plain inflate for the page's own gzip data: iPhones before iOS 16.4 have no DecompressionStream.
function gunzip(src) {
  const size = new DataView(src.buffer, src.byteOffset + src.length - 4, 4).getUint32(0, true), out = new Uint8Array(size);
  let at = 10, buf = 0, have = 0, o = 0; // page.py writes the bare 10-byte header
  const bits = n => { while (have < n) { buf |= src[at++] << have; have += 8; } const v = buf & ((1 << n) - 1); buf >>>= n; have -= n; return v; };
  const tree = lens => {
    const count = new Uint16Array(16), first = new Uint16Array(16), sym = new Uint16Array(lens.length);
    for (const l of lens) if (l) count[l]++;
    for (let i = 1; i < 16; i++) first[i] = first[i - 1] + count[i - 1];
    lens.forEach((l, i) => { if (l) sym[first[l]++] = i; });
    return { count, sym };
  };
  const read = t => { let code = 0, start = 0, index = 0; for (let l = 1; l < 16; l++) { code |= bits(1); const c = t.count[l]; if (code - c < start) return t.sym[index + code - start]; index += c; start = (start + c) << 1; code <<= 1; } throw Error("data"); };
  const LB = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258], LX = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
  const DB = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577], DX = DB.map((_, i) => Math.max(0, (i >> 1) - 1));
  for (let end = 0; !end;) {
    end = bits(1); const type = bits(2);
    if (type === 0) { buf = have = 0; const n = src[at] | src[at + 1] << 8; at += 4; out.set(src.subarray(at, at + n), o); at += n; o += n; continue; }
    let lit, dist;
    if (type === 1) { lit = tree(Array.from({ length: 288 }, (_, i) => i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8)); dist = tree(Array(30).fill(5)); }
    else {
      const nl = bits(5) + 257, nd = bits(5) + 1, nc = bits(4) + 4, cl = Array(19).fill(0), lens = [];
      for (let i = 0; i < nc; i++) cl[[16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15][i]] = bits(3);
      const ct = tree(cl);
      while (lens.length < nl + nd) { const s = read(ct); if (s < 16) lens.push(s); else { const v = s === 16 ? lens[lens.length - 1] : 0; for (let n = s === 16 ? 3 + bits(2) : s === 17 ? 3 + bits(3) : 11 + bits(7); n--;) lens.push(v); } }
      lit = tree(lens.slice(0, nl)); dist = tree(lens.slice(nl));
    }
    for (let s; (s = read(lit)) !== 256;) {
      if (s < 256) { out[o++] = s; continue; }
      let n = LB[s - 257] + bits(LX[s - 257]); const d = read(dist), far = DB[d] + bits(DX[d]);
      for (; n--; o++) out[o] = out[o - far];
    }
  }
  return out;
}
const unzip = id => gunzip(Uint8Array.from(atob($(id).textContent.trim()), c => c.charCodeAt(0)));

// ================= the lap on the monitor (metres, y up) =================
function makeLap(renderer) {
  const scene = new THREE.Scene(), haze = new THREE.Color(0xb9cbd8);
  scene.fog = new THREE.Fog(haze, 120, 760);
  const curve = new THREE.CatmullRomCurve3([[0, 0], [150, 0], [300, 4], [385, 50], [395, 130], [335, 180], [255, 165], [200, 110], [130, 105], [100, 165], [130, 235], [90, 290], [10, 285], [-50, 225], [-45, 150], [-100, 95], [-115, 30], [-70, 0]]
    .map(([x, z]) => new THREE.Vector3(x * 1.25, 0, z * 1.25)), true, "centripetal");
  const N = 900, LEN = curve.getLength();
  curve.arcLengthDivisions = 4000; curve.updateArcLengths();
  const P = [], T = [], K = [];
  for (let i = 0; i < N; i++) { P.push(curve.getPointAt(i / N)); T.push(curve.getTangentAt(i / N)); }
  const ds = LEN / N, at = (a, i) => a[((i % N) + N) % N];
  for (let i = 0; i < N; i++) { const a = at(T, i - 2), b = at(T, i + 2), t = T[i]; K.push(((b.x - a.x) * -t.z + (b.z - a.z) * t.x) / (4 * ds)); } // + = to the right
  const soft = K.map((_, i) => { let s = 0; for (let k = -6; k <= 6; k++) s += at(K, i + k); return s / 13; });
  // As fast as the corners allow, with braking before them.
  const v = soft.map(k => Math.min(74, Math.sqrt(15 / Math.max(Math.abs(k), 1e-4))));
  for (let r = 0; r < 2; r++) {
    for (let i = 0; i < N; i++) v[(i + 1) % N] = Math.min(v[(i + 1) % N], Math.sqrt(v[i] ** 2 + 2 * 7.5 * ds));
    for (let i = N; i > 0; i--) v[i - 1] = Math.min(v[i - 1], Math.sqrt(v[i % N] ** 2 + 2 * 15 * ds));
  }
  const look = (a, s) => { const f = (((s / ds) % N) + N) % N, i = Math.floor(f); return lerp(a[i], a[(i + 1) % N], f - i); };
  const place = (s, off, out) => {
    const f = (((s / ds) % N) + N) % N, i = Math.floor(f), j = (i + 1) % N, u = f - i;
    const tx = lerp(T[i].x, T[j].x, u), tz = lerp(T[i].z, T[j].z, u);
    out.set(lerp(P[i].x, P[j].x, u) - tz * off, 0, lerp(P[i].z, P[j].z, u) + tx * off);
    return Math.atan2(-tx, -tz);
  };
  // Ground strips along the track, coloured per piece so that speed can be seen.
  const pos = [], col = [], c = new THREE.Color();
  const strip = (a, ya, b, yb, colour) => {
    for (let i = 0; i < N; i++) {
      const hex = colour(i); if (hex == null) continue; c.set(hex);
      const q = [[i, a, ya], [i, b, yb], [i + 1, b, yb], [i, a, ya], [i + 1, b, yb], [i + 1, a, ya]];
      for (const [k, o, y] of q) { const p = at(P, k), t = at(T, k); pos.push(p.x - t.z * o, y, p.z + t.x * o); col.push(c.r, c.g, c.b); }
    }
  };
  const grey = (i, d = 0) => { const n = 92 + ((i * 7919) % 11) - d; return `rgb(${n},${n + 2},${n + 6})`; };
  const grass = i => (i >> 2) % 2 ? "#5f8f45" : "#578541", bend = i => Math.abs(at(soft, i)) > 1 / 170;
  strip(-5.1, 0, -2.6, 0, i => grey(i)); strip(-2.6, 0, -1.6, 0, i => grey(i, 10)); strip(-1.6, 0, 1.6, 0, i => grey(i)); strip(1.6, 0, 2.6, 0, i => grey(i, 10)); strip(2.6, 0, 5.1, 0, i => grey(i));
  const sponsors = ["#f2f3f4", "#d8301f", "#f2f3f4", "#1f5fbf", "#f4c21b"];
  for (const s of [-1, 1]) {
    strip(s * 5.1, 0, s * 5.4, 0, () => "#eef0f1");
    strip(s * 5.4, 0, s * 6.6, .05, i => bend(i) ? (i % 2 ? "#d42a1c" : "#f3f3f1") : grass(i));
    strip(s * 6.6, 0, s * 13, 0, grass);
    strip(s * 13, 0, s * 13, 1.05, i => sponsors[(i >> 2) % 5]);
    strip(s * 13, 1.05, s * 13.6, 1.05, () => "#8f979d");
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  const road = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide })); road.frustumCulled = false;
  const land = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x53793f })); land.position.set(150, -.35, 180);
  scene.add(road, land);
  const dome = new THREE.SphereGeometry(900, 24, 12), dc = [], top = new THREE.Color(0x3f7fc4);
  for (let i = 0; i < dome.attributes.position.count; i++) { c.lerpColors(haze, top, smoothstep(dome.attributes.position.getY(i) / 900, .0, .55)); dc.push(c.r, c.g, c.b); }
  dome.setAttribute("color", new THREE.Float32BufferAttribute(dc, 3));
  const sky = new THREE.Mesh(dome, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false })); scene.add(sky);
  scene.add(new THREE.HemisphereLight(0xdcecff, 0x55663f, 1.9));
  const sun = new THREE.DirectionalLight(0xfff3dd, 2.6); sun.position.set(-3, 5, -2); scene.add(sun);
  // Woods and hills.
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const m4 = new THREE.Matrix4(), q4 = new THREE.Quaternion(), UP = new THREE.Vector3(0, 1, 0), spots = [];
  while (spots.length < 520) {
    const x = -260 + rnd() * 880, z = -140 + rnd() * 660; let near = 1e9;
    for (let i = 0; i < N; i += 4) near = Math.min(near, (P[i].x - x) ** 2 + (P[i].z - z) ** 2);
    if (near > 19 ** 2 && near < 120 ** 2 && !(z < -12 && z > -60 && x > 20 && x < 190)) spots.push([x, z, 2.6 + rnd() * 2.4]);
  }
  const crown = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 1), new THREE.MeshLambertMaterial({ color: 0xffffff, flatShading: true }), spots.length * 2);
  const trunk = new THREE.InstancedMesh(new THREE.CylinderGeometry(.25, .35, 4, 5), new THREE.MeshLambertMaterial({ color: 0x5b4632 }), spots.length);
  spots.forEach(([x, z, r], i) => {
    q4.setFromAxisAngle(UP, rnd() * 6); const h = 3.2 + r; c.setHSL(.27 + rnd() * .06, .42, .2 + rnd() * .1);
    crown.setMatrixAt(2 * i, m4.compose(new THREE.Vector3(x, h, z), q4, new THREE.Vector3(r, r * 1.1, r))); crown.setColorAt(2 * i, c);
    crown.setMatrixAt(2 * i + 1, m4.compose(new THREE.Vector3(x + r * .5, h + r * .7, z - r * .3), q4, new THREE.Vector3(r * .65, r * .7, r * .65))); crown.setColorAt(2 * i + 1, c);
    trunk.setMatrixAt(i, m4.compose(new THREE.Vector3(x, 1.6, z), q4, new THREE.Vector3(1, 1, 1)));
  });
  crown.frustumCulled = trunk.frustumCulled = false; scene.add(crown, trunk);
  for (let i = 0; i < 18; i++) { const a = i / 18 * 6.283, h = 70 + rnd() * 80, m = new THREE.Mesh(new THREE.ConeGeometry(210 + rnd() * 90, h, 7), new THREE.MeshBasicMaterial({ color: 0x8fa8b5, fog: false })); m.position.set(150 + Math.cos(a) * 800, h / 2 - 4, 180 + Math.sin(a) * 800); scene.add(m); }
  // Grandstand and the start line.
  const paint = (w, h, f) => { const cv = document.createElement("canvas"); cv.width = w; cv.height = h; f(cv.getContext("2d")); const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t; };
  const crowd = paint(512, 128, x => { x.fillStyle = "#59626b"; x.fillRect(0, 0, 512, 128); for (let i = 0; i < 2600; i++) { x.fillStyle = ["#e8e2d6", "#d23b2c", "#2d63b4", "#efc73a", "#22282e", "#f3f3f3"][i % 6]; x.fillRect(rnd() * 512, Math.floor(rnd() * 16) * 8 + 1, 4, 5); } });
  const seats = new THREE.Mesh(new THREE.PlaneGeometry(130, 17), new THREE.MeshBasicMaterial({ map: crowd, side: THREE.DoubleSide })); seats.position.set(105, 7, -26); seats.rotation.x = -.7;
  const roof = new THREE.Mesh(new THREE.BoxGeometry(132, .6, 16), new THREE.MeshLambertMaterial({ color: 0xe9edf0 })); roof.position.set(105, 16, -27); scene.add(seats, roof);
  const flag = paint(512, 64, x => { x.fillStyle = "#15181c"; x.fillRect(0, 0, 512, 64); for (let i = 0; i < 64; i++) for (let j = 0; j < 8; j++) if ((i + j) % 2 && (i < 12 || i > 51)) { x.fillStyle = "#fff"; x.fillRect(i * 8, j * 8, 8, 8); } x.fillStyle = "#fff"; x.font = "700 44px system-ui"; x.textAlign = "center"; x.fillText("START", 256, 48); });
  const gate = new THREE.Group(), bar = new THREE.Mesh(new THREE.BoxGeometry(16, 2, .6), new THREE.MeshBasicMaterial({ map: flag })); bar.position.y = 6.4; gate.add(bar);
  for (const s of [-1, 1]) { const p = new THREE.Mesh(new THREE.BoxGeometry(.5, 7.4, .5), new THREE.MeshLambertMaterial({ color: 0x2b3036 })); p.position.set(s * 7.8, 3.7, 0); gate.add(p); }
  gate.rotation.y = place(60, 0, gate.position); scene.add(gate);
  // Cars ahead.
  const box = (w, h, d, x, y, z, m) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); return b; };
  const dark = new THREE.MeshLambertMaterial({ color: 0x14171a }), lamp = new THREE.MeshBasicMaterial({ color: 0xff2a1a });
  const rivals = [[0xf07a1a, 26, -1.8], [0xf1f2f3, 58, 1.6], [0x1f9d57, 150, -.5]].map(([hex, gap, off]) => {
    const m = new THREE.MeshLambertMaterial({ color: hex }), car = new THREE.Group();
    car.add(box(1.9, .5, 4.4, 0, .55, 0, m), box(1.5, .45, 1.9, 0, 1.02, .2, dark), box(1.45, .08, 1.5, 0, 1.28, .25, m), box(1.8, .07, .45, 0, 1.22, 2.1, dark), box(.08, .4, .3, -.7, 1, 2.1, dark), box(.08, .4, .3, .7, 1, 2.1, dark), box(1.7, .26, .1, 0, .38, 2.2, dark));
    for (const x of [-.82, .82]) { car.add(box(.36, .14, .06, x * .85, .68, 2.21, lamp)); for (const z of [-1.4, 1.4]) car.add(box(.28, .64, .64, x, .32, z, dark)); }
    scene.add(car); return { car, gap, off };
  });
  // The driver's own bonnet.
  const cam = new THREE.PerspectiveCamera(52, 16 / 9, .2, 1000); scene.add(cam);
  const hood = new THREE.PlaneGeometry(1.8, 1.5, 24, 12), hp = hood.attributes.position;
  for (let i = 0; i < hp.count; i++) { const x = hp.getX(i), w = (hp.getY(i) + .75) / 1.5, n = Math.abs(x) / .9; hp.setXYZ(i, x * (1 - .16 * w), -.44 - .15 * w * w - .09 * n * n + .05 * Math.exp(-(((n - .62) / .16) ** 2)) * (1 - w * .6), -.85 - 1.5 * w + .28 * n * n * w); }
  hood.computeVertexNormals();
  cam.add(new THREE.Mesh(hood, new THREE.MeshPhongMaterial({ color: 0x1c57b8, specular: 0x9fb4cc, shininess: 60, side: THREE.DoubleSide, fog: false })));

  const rt = new THREE.WebGLRenderTarget(1024, 576, { type: renderer.extensions.has("EXT_color_buffer_float") || renderer.extensions.has("EXT_color_buffer_half_float") ? THREE.HalfFloatType : THREE.UnsignedByteType, samples: 4 });
  const tmp = new THREE.Vector3(), ahead = new THREE.Vector3();
  const state = { s: 20, t: 0, lapT: 48.2, lap: 7, best: 102.3, kmh: 0, turn: 0, rt };
  let roll = 0;
  state.step = dt => {
    const vel = look(v, state.s);
    state.t += dt; state.lapT += dt; state.s += vel * dt;
    if (state.s > LEN) { state.s -= LEN; state.best = Math.min(state.best, state.lapT > 20 ? state.lapT : 1e9); state.lapT = 0; state.lap = state.lap % 15 + 1; }
    state.kmh = vel * 3.6; state.braking = look(v, state.s + 4) < vel - .2;
    const want = clamp(Math.atan(look(soft, state.s + 5) * 2.8) / rad * 15, -150, 150) + Math.sin(state.t * 7) * .8 + Math.sin(state.t * 2.3) * 1.2;
    state.turn += (want - state.turn) * Math.min(1, dt * 7);
    const off = clamp(look(soft, state.s + 25) * 70, -2, 2) * .8;
    place(state.s, off, tmp); place(state.s + 9, off, ahead);
    cam.position.copy(tmp); cam.position.y = 1.22 + Math.sin(state.t * 31) * .004 * vel / 40;
    cam.lookAt(ahead.x, 1.12, ahead.z); roll += (look(soft, state.s) * vel * vel * .0022 - roll) * Math.min(1, dt * 5); cam.rotateZ(roll);
    sky.position.copy(cam.position);
    rivals.forEach((r, i) => { const sr = state.s + r.gap + Math.sin(state.t * .13 + i * 2) * r.gap * .3; r.car.rotation.y = place(sr, r.off + Math.sin(state.t * .3 + i) * .7, r.car.position); });
  };
  state.draw = () => { renderer.setRenderTarget(rt); renderer.render(scene, cam); renderer.setRenderTarget(null); };
  return state;
}

// ================= the rig (millimetres, z up) =================
async function main() {
  await new Promise(r => setTimeout(r, 30)); // lets the loading line show first
  const D = JSON.parse(new TextDecoder().decode(unzip("head"))), G = unzip("geo").buffer, V = a => new THREE.Vector3(...a);
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  let ratio = Math.min(devicePixelRatio, 2);
  renderer.setPixelRatio(ratio); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.15;
  const cv = renderer.domElement; $("stage").prepend(cv);
  cv.tabIndex = 0; cv.setAttribute("role", "img"); cv.setAttribute("aria-label", "赛车座舱的三维画面。拖动旋转，点一下或按回车进出驾驶位。");
  const lap = makeLap(renderer);

  const scene = new THREE.Scene(), back = new THREE.Color(0x14181d);
  scene.background = back; scene.fog = new THREE.Fog(back, 3400, 7800);
  { // light boxes for the black parts to reflect
    const room = new THREE.Scene(), b = new THREE.BoxGeometry();
    const add = (hex, k, p, s, side = THREE.DoubleSide) => { const m = new THREE.Mesh(b, new THREE.MeshBasicMaterial({ color: new THREE.Color(hex).multiplyScalar(k), side })); m.position.set(...p); m.scale.set(...s); room.add(m); };
    add(0x66707a, .5, [0, 0, 0], [20, 20, 20], THREE.BackSide);
    for (const x of [-6, -2, 2, 6]) add(0xffffff, 10, [x, 0, 8], [.8, 12, .2]);
    add(0xbfd8ff, 7, [9, -2, 2], [.2, 5, 5]); add(0xffd9c2, 5, [-9, 1, 2], [.2, 6, 4]); add(0xffffff, 4, [0, -9, 3], [7, .2, 3]);
    scene.environment = new THREE.PMREMGenerator(renderer).fromScene(room, .02).texture; scene.environmentIntensity = 1.25;
  }
  const key = new THREE.SpotLight(0xffffff, 5.6, 0, .5, 1, 0); key.position.set(-900, -1300, 2700); key.target.position.set(0, -150, -700); key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048); key.shadow.camera.near = 800; key.shadow.camera.far = 5000; key.shadow.bias = -.0004; key.shadow.normalBias = 1.5; key.shadow.radius = 6;
  const rim = new THREE.DirectionalLight(0xa9c8ff, 2.2); rim.position.set(1700, 1500, 1100);
  const glow = new THREE.PointLight(0x9fc4ff, .55, 1500, 0); glow.position.set(0, 120, 230);
  scene.add(key, key.target, rim, glow);
  const flat = (w, h, hex, r, m = 0) => new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ color: hex, roughness: r, metalness: m, envMapIntensity: .25 }));
  const floor = flat(16000, 16000, 0x23272c, .5); floor.position.z = D.floor; floor.receiveShadow = true;
  const wall = flat(16000, 3400, 0x3a4048, .8); wall.rotation.x = Math.PI / 2; wall.position.set(0, 1900, D.floor + 1700); scene.add(floor, wall);
  const tubes = new THREE.MeshBasicMaterial({ color: new THREE.Color(0xdfeaff).multiplyScalar(1.6), fog: false });
  const lights = new THREE.Group(); scene.add(lights);
  for (const x of [-4200, -2900, -1600, 1600, 2900, 4200]) { const t = new THREE.Mesh(new THREE.BoxGeometry(26, 12, 1900), tubes); t.position.set(x, 1888, D.floor + 1150); lights.add(t); }
  const line = new THREE.Mesh(new THREE.BoxGeometry(7000, 10, 26), new THREE.MeshBasicMaterial({ color: 0xff3b22, fog: false })); line.position.set(0, 1886, D.floor + 60); lights.add(line);

  const wheel = new THREE.Group(); wheel.position.copy(V(D.axis)); scene.add(wheel);
  const mats = {};
  for (const [k, m] of Object.entries(D.mats)) { const c = new THREE.Color().setRGB(...m.c, THREE.LinearSRGBColorSpace); mats[k] = new THREE.MeshStandardMaterial({ color: c, metalness: m.m, roughness: m.r, emissive: c, emissiveIntensity: m.e }); }
  for (const [k, hex] of [["led_green", 0x2ee86b], ["led_yellow", 0xffcc1e], ["led_red", 0xff3524]]) mats[k] = new THREE.MeshBasicMaterial({ color: hex, toneMapped: false });
  const ledHex = { led_green: 0x2ee86b, led_yellow: 0xffcc1e, led_red: 0xff3524 };
  const ink = new THREE.MeshBasicMaterial({ color: 0xd9dde1, side: THREE.DoubleSide, toneMapped: false });
  const dash = document.createElement("canvas"); dash.width = 1024; dash.height = 600;
  const dashTex = new THREE.CanvasTexture(dash); dashTex.colorSpace = THREE.SRGBColorSpace; dashTex.anisotropy = 8;
  for (const h of D.meshes) {
    const n = h.n, P = new Int16Array(G, h.p[0], n * 3), Q = new Int8Array(G, h.q[0], n * 3), I = new Int32Array(G, h.i[0], h.i[1]);
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), idx = new Uint32Array(I.length), turns = h.group === "wheel";
    for (let k = 0; k < 3; k++) for (let i = 0, a = 0; i < n; i++) { a = (a + P[k * n + i]) << 16 >> 16; pos[i * 3 + k] = (a + 32767) * h.sc + h.lo[k] - (turns ? D.axis[k] : 0); nor[i * 3 + k] = Q[k * n + i] / 127; }
    for (let i = 0, a = 0; i < I.length; i++) idx[i] = a += I[i];
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.BufferAttribute(nor, 3)); g.setIndex(new THREE.BufferAttribute(idx, 1));
    let mat = h.name.startsWith("label") ? ink : mats[h.mat];
    if (h.uv) { g.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(h.uv), 2)); mat = new THREE.MeshBasicMaterial({ map: h.name === "cluster_lcd" ? dashTex : lap.rt.texture, toneMapped: false }); }
    const mesh = new THREE.Mesh(g, mat); mesh.castShadow = !h.uv && mat !== ink; mesh.receiveShadow = !h.uv; (turns ? wheel : scene).add(mesh);
  }

  // ---- cluster ----
  const tops = [78, 118, 158, 198, 238, 276], x = dash.getContext("2d"), clock = s => Math.floor(s / 60) + ":" + (s % 60).toFixed(1).padStart(4, "0");
  let gear = 0;
  function drawDash() {
    const v = lap.kmh;
    while (gear < 5 && v > tops[gear]) gear++;
    while (gear > 0 && v < tops[gear - 1] * .93) gear--;
    const lo = gear ? tops[gear - 1] * .62 : 0, rpm = clamp((v - lo) / (tops[gear] - lo), 0, 1);
    x.fillStyle = "#08090b"; x.fillRect(0, 0, 1024, 600);
    for (let i = 0; i < 12; i++) { const on = rpm > .45 + i * .045; x.fillStyle = i < 5 ? (on ? "#2ee86b" : "#12301d") : i < 9 ? (on ? "#ffcc1e" : "#352c0c") : on ? "#ff3524" : "#3a1512"; x.beginPath(); x.arc(237 + i * 50, 44, 16, 0, 7); x.fill(); }
    const A = .8 * Math.PI, S = 1.4 * Math.PI, arc = (a, b, c) => { x.strokeStyle = c; x.beginPath(); x.arc(512, 330, 215, a, b); x.stroke(); };
    x.lineWidth = 30; arc(A, A + S, "#262b32"); arc(A + S * .88, A + S, "#7c1d12"); arc(A, A + S * (.12 + .88 * rpm), rpm > .9 ? "#ff3524" : "#ff7a3c");
    x.textAlign = "center"; x.fillStyle = "#fff"; x.font = "600 210px system-ui"; x.fillText(gear + 1, 512, 385);
    x.font = "600 58px system-ui"; x.fillText(Math.round(v), 512, 478); x.font = "26px system-ui"; x.fillStyle = "#95a0ab"; x.fillText("km/h", 512, 516);
    for (const [r, y, a, b, c] of [[0, 150, "圈数", lap.lap + " / 15"], [0, 290, "本圈", clock(lap.lapT)], [0, 430, "最快", clock(lap.best), "#c77dff"], [1, 150, "名次", "P4"], [1, 290, "差距", (-.21 + Math.sin(lap.t * .2) * .12).toFixed(2), "#2ee86b"], [1, 430, "油量", "18.4 L"]]) {
      x.textAlign = r ? "right" : "left"; const px = r ? 984 : 40;
      x.font = "28px system-ui"; x.fillStyle = "#95a0ab"; x.fillText(a, px, y); x.font = "600 52px system-ui"; x.fillStyle = c || "#fff"; x.fillText(b, px, y + 56);
    }
    dashTex.needsUpdate = true;
    for (const [k, at] of [["led_green", .5], ["led_yellow", .72], ["led_red", .9]]) mats[k].color.set(ledHex[k]).multiplyScalar(rpm > at ? 1 : .1);
  }

  // ---- looking round ----
  const cam = new THREE.PerspectiveCamera(45, 1, 15, 14000); cam.up.set(0, 0, 1);
  const eye = V(D.eye), hub = new THREE.Vector3(0, -150, -270);
  let aspect = 1, seated = false, mix = 0, az = -2.5, el = .36, az0 = az, zoom = 1, yaw = 0, pitch = 0, vAz = 0, vEl = 0, touched = false, t0 = 0;
  const homePitch = Math.atan2(70 - eye.z, 150 - eye.y), a3 = new THREE.Vector3(), b3 = new THREE.Vector3(), l0 = new THREE.Vector3(), l1 = new THREE.Vector3(), mid = new THREE.Vector3();
  const vfov = h => 2 * Math.atan(Math.tan(h * rad / 2) / aspect) / rad;
  function place() {
    const tall = aspect < 1, fo = tall ? 48 : 40, fs = clamp(Math.max(50, vfov(43)), 40, 84);
    const dist = clamp(880 / (Math.tan(fo * rad / 2) * Math.min(aspect, 1.35)), 2750, 4200) / zoom;
    a3.set(Math.cos(az) * Math.cos(el), Math.sin(az) * Math.cos(el), Math.sin(el)).multiplyScalar(dist).add(hub); a3.z = Math.max(a3.z, D.floor + 60);
    const p = clamp(homePitch + pitch, -1.35, 1.1);
    l1.set(Math.sin(yaw) * Math.cos(p), Math.cos(yaw) * Math.cos(p), Math.sin(p)).multiplyScalar(900).add(eye);
    const m = mix * mix * (3 - 2 * mix);
    mid.set(a3.x * .35 - 300, -1250, 900); // in over the seat's shoulder
    b3.copy(a3).multiplyScalar((1 - m) ** 2).addScaledVector(mid, 2 * m * (1 - m)).addScaledVector(eye, m * m);
    cam.position.copy(b3); lights.visible = b3.y < 1860; cam.lookAt(l0.lerpVectors(hub, l1, Math.min(1, m * 1.15)));
    cam.fov = lerp(fo, fs / zoomIn, m); cam.aspect = aspect; cam.updateProjectionMatrix();
  }
  let zoomIn = 1;
  const hint = $("hint"); let hintTimer;
  function say(text) { hint.textContent = text; hint.className = ""; clearTimeout(hintTimer); hintTimer = setTimeout(() => hint.className = "gone", 6000); }
  function sit(on) { seated = on; if (on) { yaw = pitch = 0; zoomIn = 1; } vAz = vEl = 0; say(on ? "拖动转头，点一下离开座位" : "拖动旋转，点一下坐进驾驶位"); }
  const pts = new Map(); let moved = 0, downAt = 0, pinch = 0, many = false;
  const spread = () => { const [p, q] = [...pts.values()]; return Math.hypot(p[0] - q[0], p[1] - q[1]); };
  cv.addEventListener("pointerdown", e => { if (!pts.size) { moved = 0; many = false; downAt = performance.now(); } pts.set(e.pointerId, [e.clientX, e.clientY]); cv.setPointerCapture(e.pointerId); if (pts.size > 1) { many = true; pinch = spread(); } vAz = vEl = 0; });
  cv.addEventListener("pointermove", e => {
    const a = pts.get(e.pointerId); if (!a) return; const dx = e.clientX - a[0], dy = e.clientY - a[1]; pts.set(e.pointerId, [e.clientX, e.clientY]); moved += Math.abs(dx) + Math.abs(dy);
    if (pts.size > 1) { const d = spread(); if (pinch) grow(d / pinch); pinch = d; return; }
    if (moved < 8) return; touched = true;
    if (seated) { const k = cam.fov * rad / innerHeight; yaw = clamp(yaw - dx * k, -2.4, 2.4); pitch = clamp(pitch + dy * k, -1, 1.3); }
    else { const k = 3.4 / Math.min(innerWidth, 700); vAz = -dx * k; vEl = dy * k * .45; az += vAz; el = clamp(el + vEl, .03, 1.35); }
  });
  const grow = k => { if (seated) zoomIn = clamp(zoomIn * k, .7, 3); else zoom = clamp(zoom * k, .75, 3.2); };
  const up = e => { pts.delete(e.pointerId); pinch = 0; if (!pts.size && e.type === "pointerup" && !many && moved < 8 && performance.now() - downAt < 450) sit(!seated); };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  cv.addEventListener("wheel", e => { e.preventDefault(); grow(Math.exp(-e.deltaY * .001)); }, { passive: false });
  document.addEventListener("touchmove", e => e.preventDefault(), { passive: false }); // no pull-down in WeChat
  for (const n of ["gesturestart", "dblclick", "contextmenu"]) document.addEventListener(n, e => e.preventDefault());
  cv.addEventListener("keydown", e => {
    const k = { ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, .08], ArrowDown: [0, -.08] }[e.key];
    if (k) { touched = true; if (seated) { yaw += k[0]; pitch += k[1]; } else { az += k[0]; el = clamp(el + k[1], .03, 1.35); } e.preventDefault(); }
    if (e.key === "Enter" || e.key === " ") { sit(!seated); e.preventDefault(); }
  });
  const fit = () => { const w = $("stage").clientWidth, h = $("stage").clientHeight; if (!w || !h) return; renderer.setPixelRatio(ratio); renderer.setSize(w, h, false); aspect = w / h; place(); };
  new ResizeObserver(fit).observe($("stage"));

  lap.step(.02); lap.draw(); drawDash(); fit();
  renderer.render(scene, cam); renderer.shadowMap.autoUpdate = false; // the rig stands still: one shadow does
  say("拖动旋转，点一下坐进驾驶位");
  let last = performance.now(), dashAt = 0, slow = 0, frames = 0;
  renderer.setAnimationLoop(now => {
    const raw = now - last, dt = Math.min(raw / 1000, .05); last = now;
    if (!still) { lap.step(dt); lap.draw(); wheel.rotation.y = lap.turn * rad; if (now - dashAt > 66) { dashAt = now; drawDash(); } }
    const goal = seated ? 1 : 0; mix = still ? goal : clamp(mix + Math.sign(goal - mix) * Math.min(Math.abs(goal - mix), dt / 1.9), 0, 1);
    if (!seated && !pts.size) { if (!touched && !still) { t0 += dt; az = az0 + Math.sin(t0 * .22) * .32; } else { az += vAz; el = clamp(el + vEl, .03, 1.35); vAz *= .93; vEl *= .9; } }
    place(); renderer.render(scene, cam);
    if (raw < 200 && ++frames > 20) { slow = slow * .95 + raw * .05; if (slow > 30 && ratio > 1) { ratio = Math.max(1, ratio - .35); slow = 0; frames = -30; fit(); } } // weak phones: fewer pixels
  });
  window.show = { sit, lap, cam, renderer, get mix() { return mix; }, look(a, e) { touched = true; az = a; el = e; } };
}
main();
