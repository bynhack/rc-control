// The shop in the browser: light baked in Blender, cars that drive, screens that show what the cars see.
// Coordinates inside `root` are the plan's: x east, y north, z up, metres.
import * as THREE from "three";
import { OrbitControls } from "orbit";
import { Race, draw } from "board";

const $ = id => document.getElementById(id), { clamp, lerp } = THREE.MathUtils, V3 = THREE.Vector3;
const fail = m => { $("load").hidden = false; $("load").textContent = m; };
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
// All data is one text, 13 bits in two signs, see as_text() in page.py: length of the list, list, pictures, geometry.
const store = () => {
  const s = $("DATA").textContent.trim(), cut = s.indexOf(" "), size = +s.slice(0, cut), out = new Uint8Array(size + 2), val = new Uint8Array(127);
  for (let c = 33, i = 0; c < 127; c++) if (c !== 60 && c !== 38 && c !== 45) val[c] = i++;
  for (let i = cut + 1, at = 0, acc = 0, n = 0; at < size; i += 2) { acc = (acc << 13 | val[s.charCodeAt(i)] * 91 + val[s.charCodeAt(i + 1)]) & 0xfffff; n += 13; while (n >= 8) { n -= 8; out[at++] = acc >> n & 255; } }
  $("DATA").remove(); return out;
};
const unzip = b => new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
const load = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });
const picture = async b => {
  const f = new Blob([b], { type: "image/webp" }), url = URL.createObjectURL(f);
  try { return await load(url); } catch { return load(await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(f); })); } // some hosts refuse blob: pictures
  finally { URL.revokeObjectURL(url); }
};

// AgX with Blender's "medium high contrast" look, roughly: three.js only has the plain curve.
THREE.ShaderChunk.tonemapping_pars_fragment = THREE.ShaderChunk.tonemapping_pars_fragment.replace(/color\s*=\s*agxDefaultContrastApprox\(\s*color\s*\);/, m => m + `
  color = pow(max(color, vec3(0.)), vec3(1.32)); color = max(vec3(0.), mix(vec3(dot(color, vec3(.2126, .7152, .0722))), color, 1.32));`);

async function main() {
  const all = store(), n0 = 4 + (all[0] | all[1] << 8 | all[2] << 16), head = JSON.parse(new TextDecoder().decode(await unzip(all.subarray(4, n0)))), part = ([a, n]) => all.subarray(n0 + a, n0 + a + n);
  const blob = await unzip(part(head.geo)), pics = head.pics;
  const small = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height, innerWidth || 9999, innerHeight || 9999) < 600; // a phone
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.toneMapping = THREE.AgXToneMapping; renderer.toneMappingExposure = 1.6;
  renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.75 : 2));
  $("stage").prepend(renderer.domElement);
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x07090c);
  const root = new THREE.Group(); root.rotation.x = -Math.PI / 2; scene.add(root); root.updateMatrixWorld(true);
  const world = (x, y, z) => new V3(x, z, -y);

  // ---- pictures
  const tex = {}, maxA = renderer.capabilities.getMaxAnisotropy();
  await Promise.all(Object.entries(pics).map(async ([k, src]) => {
    const img = await picture(part(src));
    if (k.startsWith("env")) { // log-coded surroundings -> float -> blurred for reflections
      const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
      const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data, out = new Uint16Array(d.length), top = Math.log2(1 + 32 * 40);
      const lut = Array.from({ length: 256 }, (_, i) => THREE.DataUtils.toHalfFloat((2 ** (i / 255 * top) - 1) / 32));
      for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) { const a = (y * c.width + x) * 4, b = ((c.height - 1 - y) * c.width + x) * 4; for (let j = 0; j < 3; j++) out[b + j] = lut[d[a + j]]; out[b + 3] = 15360; }
      const t = new THREE.DataTexture(out, c.width, c.height, THREE.RGBAFormat, THREE.HalfFloatType);
      t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.LinearSRGBColorSpace; t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true;
      const pm = new THREE.PMREMGenerator(renderer); tex[k] = pm.fromEquirectangular(t).texture; pm.dispose(); t.dispose(); return;
    }
    let pic = img; if (small && /^(scan(_n)?\.|ph_.*_n\.)/.test(k)) { pic = document.createElement("canvas"); pic.width = img.width >> 1; pic.height = img.height >> 1; pic.getContext("2d").drawImage(img, 0, 0, pic.width, pic.height); } // a phone has less memory
    const t = new THREE.Texture(pic); t.colorSpace = k.endsWith("_relief.png") || /_[nm]\.png$/.test(k) ? THREE.NoColorSpace : THREE.SRGBColorSpace; t.needsUpdate = true;
    if (k.startsWith("lm_")) { t.channel = 1; t.anisotropy = 4; t.flipY = true; }
    else if (k === "pal.png") { t.generateMipmaps = false; t.minFilter = t.magFilter = THREE.NearestFilter; }
    else { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = maxA; }
    tex[k] = t;
  }));

  // ---- the ranking screens
  const boards = {}, crews = { race: ["竞速区", 1, ["小明", "阿杰", "Lily", "老王"], [2.52, 0]], drift: ["漂移区", 5, ["小美", "大卫", "思思", "Kevin"], [.4, -1.75]] };
  await Promise.all(['italic 800 40px "RC Num"', 'italic 600 20px "RC Num"'].map(f => document.fonts.load(f))).catch(() => {});
  for (const k in crews) {
    const c = document.createElement("canvas"); c.width = small ? 960 : 1536; c.height = c.width * 9 / 16; const g = c.getContext("2d"); g.scale(c.width / 1920, c.width / 1920);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxA;
    boards[k] = { g, t, race: new Race(crews[k][0], crews[k][2].map((driver, i) => ({ n: crews[k][1] + i, driver })), 15), next: 0, x: k === "race" ? 6.7 : 22.4 };
  }

  // ---- what the cars see
  const feeds = {};
  for (const k of ["race", "drift"]) feeds[k] = new THREE.WebGLRenderTarget(small ? 480 : 768, small ? 270 : 432, { type: THREE.HalfFloatType, samples: 2 });

  // ---- materials: all light is baked, so only reflections are computed
  const cache = {};
  function light(m, mode, uniform) {
    const { photo = 0, macro = 0, avg = 1, uneven = false } = m.userData, sheet = !!m.roughnessMap && photo;
    m.onBeforeCompile = s => {
      if (uniform) s.uniforms.uL = uniform;
      s.vertexShader = s.vertexShader.replace("#include <common>", `#include <common>
        varying vec3 vL; ${mode === "vertex" ? "attribute vec3 light;" : mode === "inst" ? "attribute vec3 il; attribute vec3 light;" : mode === "car" || mode === "wheel" ? "uniform vec3 uL;" : ""}`)
        .replace("#include <begin_vertex>", `#include <begin_vertex>
        ${mode === "vertex" ? "vL = light * light * " + head.lightScale.toFixed(4) + ";" : mode === "inst" ? "vL = il * light.x * light.x * 1.5;" : mode === "car" ? "vL = uL * (.6 + .4 * normal.z);" : mode === "wheel" ? "vL = uL * .72;" : "vL = vec3(0.);"}`);
      if (uneven) s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vP;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvP = position;");
      s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>
        varying vec3 vL; ${uneven ? `varying vec3 vP;
        float h31(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
        float vn(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); vec2 e = vec2(0., 1.);
          return mix(mix(mix(h31(i), h31(i + e.yxx), f.x), mix(h31(i + e.xyx), h31(i + e.yyx), f.x), f.y), mix(mix(h31(i + e.xxy), h31(i + e.yxy), f.x), mix(h31(i + e.xyy), h31(i + e.yyy), f.x), f.y), f.z); }` : ""}`)
        .replace("#include <map_fragment>", `#include <map_fragment>
        ${macro ? `{ mat2 q = mat2(.825, .565, -.565, .825); vec3 b = texture2D(map, q * vMapUv * .173).rgb; diffuseColor.rgb *= mix(1., dot(b, vec3(.2126, .7152, .0722)) / ${avg.toFixed(4)}, ${macro.toFixed(3)}); }` : ""}
        ${uneven ? "float un = .6 * vn(vP * 22.) + .4 * vn(vP * 90.); diffuseColor.rgb *= .80 + .36 * un;" : ""}`)
        .replace("#include <roughnessmap_fragment>", sheet ? "float roughnessFactor = clamp(roughness * texture2D(roughnessMap, vRoughnessMapUv).b, .04, 1.);" : uneven ? "#include <roughnessmap_fragment>\nroughnessFactor = clamp(roughnessFactor + .3 * (un - .5), .05, 1.);" : "#include <roughnessmap_fragment>")
        .replace("#include <normal_fragment_maps>", sheet ? `#ifdef USE_NORMALMAP_TANGENTSPACE
        { vec3 q; q.xy = texture2D(normalMap, vNormalMapUv).xy * 2. - 1.; q.z = sqrt(max(.05, 1. - dot(q.xy, q.xy))); q.xy *= normalScale; normal = normalize(tbn * q); }
        #endif` : "#include <normal_fragment_maps>")
        .replace("#include <lights_fragment_maps>", `#include <lights_fragment_maps>
        irradiance += vL * PI; iblIrradiance = vec3(0.);
        float dim = clamp(.12 + 1.1 * dot(irradiance, vec3(.33)), 0., 1.); radiance *= dim;
        #ifdef USE_CLEARCOAT
        clearcoatRadiance *= dim;
        #endif`);
    };
    m.customProgramCacheKey = () => [mode, sheet, macro, avg, uneven].join(); return m;
  }
  function material(name, zone, mode, page, feed) {
    const key = [name, zone, mode, page, feed].join("|"); if (cache[key]) return cache[key];
    const d = head.mats[name], color = new THREE.Color().setRGB(...d.c); let m;
    if (name.startsWith("tv_rank_")) m = new THREE.MeshBasicMaterial({ map: boards[name.slice(8)].t, toneMapped: false });
    else if (name === "tv_race" || name === "tv_drift" || name === "track") {
      m = new THREE.MeshBasicMaterial({ map: feeds[feed || name.slice(3)].texture, color: new THREE.Color(1.25, 1.25, 1.25) });
    } else if (name === "dash") m = new THREE.MeshBasicMaterial({ map: tex.dash });
    else if (d.e) m = new THREE.MeshBasicMaterial({ color: color.multiplyScalar(Math.min(d.e, 6)), map: d.tex ? tex[d.tex] : null });
    else {
      m = new THREE[d.coat && !small ? "MeshPhysicalMaterial" : "MeshStandardMaterial"]({ color, metalness: d.m, roughness: d.r, envMap: tex["env" + Math.max(0, zone)], side: THREE.DoubleSide });
      if (d.coat && !small) { m.clearcoat = d.coat; m.clearcoatRoughness = .05; }
      if (d.relief) { m.roughnessMap = tex[d.relief]; m.roughness = 1; if (!small) { m.bumpMap = tex[d.relief]; m.bumpScale = 1.6; } }
      if (d.leaf) { m.alphaTest = .4; m.alphaToCoverage = true; }
      if (d.tex) { m.map = tex[d.tex]; if (d.bump && !small) { m.bumpMap = tex[d.tex]; m.bumpScale = d.bump * 3; } }
      if (d.nor) { m.roughnessMap = tex[d.nor]; m.roughness = d.rk; if (!small) { m.normalMap = tex[d.nor]; m.normalScale.setScalar(d.nk); } if (d.mtex) { m.metalnessMap = tex[d.mtex]; m.metalness = 1; } m.userData = { photo: 1, macro: d.macro, avg: d.avg[0] * .2126 + d.avg[1] * .7152 + d.avg[2] * .0722 }; }
      if (name === "pal") m.userData = { uneven: true };
      if (d.a < 1) { m.transparent = true; m.opacity = d.a; m.depthWrite = false; }
      if (name === "mesh") { m.transparent = true; m.depthWrite = false; }
      if (page) { m.lightMap = tex["lm_" + page]; m.lightMapIntensity = head.pages[page] * Math.PI; }
      light(m, mode);
    }
    if (name.startsWith("tv_")) { m.polygonOffset = true; m.polygonOffsetFactor = -2; m.polygonOffsetUnits = -4; }
    if (name === "paint" || name === "line" || name === "skid") { m.polygonOffset = true; m.polygonOffsetFactor = -1; m.polygonOffsetUnits = -2; }
    return cache[key] = m;
  }

  // ---- meshes
  const cut = [], doors = [], screens = [], bits = [];
  // numbers are stored as steps from one vertex to the next, see page.py
  const raw = new Uint8Array(blob), read = ([at, len, wide], n, Kind) => { const o = new Kind(len), m = len / n; for (let c = 0, q = 0; c < n; c++) for (let i = 0, v = 0; i < m; i++, q++) { v += raw[at + q] + (wide ? raw[at + len + q] << 8 : 0); o[i * n + c] = v; } return o; };
  const geometry = h => {
    const g = new THREE.BufferGeometry(), A = (name, a, n, norm) => g.setAttribute(name, new THREE.BufferAttribute(a, n, norm)), wideOut = (k, lo, sc, n) => Float32Array.from(read(h[k], n, Uint16Array), (v, i) => lo[i % n] + v * sc);
    A("position", wideOut("p", h.lo, h.sc, 3), 3); A("normal", read(h.n, 3, Int8Array), 3, true);
    if (h.uv) A("uv", wideOut("uv", h.ulo, h.usc, 2), 2); if (h.uv2) A("uv1", read(h.uv2, 2, Uint16Array), 2, true); if (h.l) { const l = read(h.l, 3, Uint8Array); for (let i = 0; i < l.length; i += 3) { l[i] += l[i + 1]; l[i + 2] += l[i + 1]; } A("light", l, 3, true); }
    const [at, len] = h.i, ix = new (h.p[1] / 3 > 65535 ? Uint32Array : Uint16Array)(len); for (let i = 0, next = 0; i < len; i++) { const c = raw[at + i] | raw[at + len + i] << 8 | raw[at + 2 * len + i] << 16; ix[i] = next - c; if (!c) next++; }
    g.setIndex(new THREE.BufferAttribute(ix, 1)); return g;
  };
  // a copy with fewer triangles for looking from afar: corners that share a cell, a colour and a side become one
  const thin = (g, cell) => {
    const p = g.attributes.position, n = g.attributes.normal, u = g.attributes.uv, ix = g.index.array, seen = new Map(), to = new Uint32Array(p.count), out = [];
    for (let i = 0; i < p.count; i++) {
      const side = [n.getX(i), n.getY(i), n.getZ(i)].map(c => c > .6 ? 2 : c < -.6 ? 0 : 1).join(""), k = [p.getX(i), p.getY(i), p.getZ(i)].map(c => Math.round(c / cell)).join() + "|" + (u ? Math.floor(u.getX(i) * 8) + "," + Math.floor(u.getY(i) * 8) : "") + (u && u.count > 900 ? side : "");
      if (!seen.has(k)) seen.set(k, i); to[i] = seen.get(k);
    }
    for (let i = 0; i < ix.length; i += 3) { const a = to[ix[i]], b = to[ix[i + 1]], c = to[ix[i + 2]]; if (a !== b && b !== c && a !== c) out.push(a, b, c); }
    const o = new THREE.BufferGeometry(); for (const k in g.attributes) o.setAttribute(k, g.attributes[k]); o.setIndex(out); return o;
  };
  const zoneAt = x => x < 4 ? 0 : x < 12 ? 1 : x < 20 ? 2 : x < 28 ? 3 : 4, m4 = new THREE.Matrix4(), carParts = {}, plain = {};
  for (const h of head.meshes) {
    const g = geometry(h);
    if (h.kind === "car") { (carParts[h.part] ??= []).push([g, h.mat]); continue; }
    if (h.kind === "pod") {
      head.pods.forEach && ["race", "drift"].forEach((z, j) => {
        const at = head.pods.slice(j * 4, j * 4 + 4), im = new THREE.InstancedMesh(g, material(h.mat, j ? 3 : 1, h.l ? "vertex" : "none", "", h.mat === "track" ? z : ""), at.length);
        at.forEach(([x, y], i) => im.setMatrixAt(i, m4.makeTranslation(x, y, 0))); im.computeBoundingSphere(); root.add(im);
        if (h.mat === "track") screens.push(im);
      }); continue;
    }
    if (h.kind === "inst") {
      if (h.part.startsWith("sold_")) (plain[h.part.slice(5)] ??= []).push([g, h.mat]);
      const all = head.inst[h.part], by = {}, far = /^(fan_|crew_)/.test(h.part) ? [thin(g, .0026), small ? .9 : 1.6] : /^sold_/.test(h.part) ? [thin(g, .0050), small ? 1.4 : 2.6] : h.part === "tyres" ? [thin(g, .0055), small ? .35 : .8] : null;
      all.m.forEach((m, i) => (by[zoneAt(m[9])] ??= []).push(i));
      for (const [z, ids] of Object.entries(by)) {
        const gg = g.clone(), im = new THREE.InstancedMesh(gg, material(h.mat, +z, "inst"), ids.length), il = new Float32Array(ids.length * 3);
        ids.forEach((id, i) => { const m = all.m[id]; im.setMatrixAt(i, m4.set(m[0], m[3], m[6], m[9], m[1], m[4], m[7], m[10], m[2], m[5], m[8], m[11], 0, 0, 0, 1)); const k = h.mat === "foliage" ? .82 + .34 * ((id * .618034) % 1) : 1; il.set(all.l[id].map(v => v * k), i * 3); });
        gg.setAttribute("il", new THREE.InstancedBufferAttribute(il, 3)); im.computeBoundingSphere(); root.add(im);
        if (far) { const lo = far[0].clone(); lo.setAttribute("il", gg.attributes.il); im.userData.lod = [gg, lo, far[1]]; }
        if (/^(tuft|fern|herb|seat|fan_|reeds|cone)/.test(h.part)) im.userData.near = small ? 4 : 9; else if (/^(sold_|carton)/.test(h.part)) { im.userData.near = small ? 9 : 16; im.userData.shelf = true; }
      } continue;
    }
    const mode = h.l ? "vertex" : "none", o = new THREE.Mesh(g, material(h.mat, h.zone, mode, h.page));
    o.matrixAutoUpdate = false; root.add(o);
    if (h.mat === "glass" || h.mat === "mesh" || h.mat === "blueglass") o.renderOrder = 2;
    if (h.show === "doors") doors.push(o); else if (h.show !== "always") cut.push(o);
    if (h.mat.startsWith("tv_")) screens.push(o);
    if (small && /^(pal|scan|chrome|china|clear|ledgreen|ledred|gloss_|rubber|alloy)/.test(h.mat) && h.zone >= 0) bits.push([o, h.zone, h.show !== "always"]);
  }
  scene.updateMatrixWorld(true);

  // ---- cars
  const tables = head.tables, shadowTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const x = c.getContext("2d"), g = x.createRadialGradient(32, 32, 6, 32, 32, 32); g.addColorStop(0, "rgba(0,0,0,.75)"); g.addColorStop(1, "rgba(0,0,0,0)"); x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  const lanes = {};
  for (const [k, r] of Object.entries(head.roads)) {
    const [ox, oy, oz] = tables[k.slice(0, -1)], n = r.p.length, P = r.p.map(p => new V3(p[0] + ox, p[1] + oy, p[2] + oz));
    let L = 0; const s = P.map((p, i) => { const a = L; L += p.distanceTo(P[(i + 1) % n]); return a; });
    const ds = L / n, K = P.map((_, i) => { const a = P[(i + n - 6) % n], b = P[i], c = P[(i + 6) % n]; let d = Math.atan2(c.y - b.y, c.x - b.x) - Math.atan2(b.y - a.y, b.x - a.x); d = Math.atan2(Math.sin(d), Math.cos(d)); return d / (6 * ds); });
    const big = k === "big0", grip = big ? 2.2 : 1.5, v = K.map(x => Math.min(big ? 2.2 : k === "big1" ? 1.6 : 1.7, Math.sqrt(grip / Math.max(Math.abs(x), .05))));
    for (let q = 0; q < 2; q++) { for (let i = 0; i < n; i++) v[(i + 1) % n] = Math.min(v[(i + 1) % n], Math.sqrt(v[i] ** 2 + 2 * 1.2 * ds)); for (let i = n; i > 0; i--) v[i - 1] = Math.min(v[i - 1], Math.sqrt(v[i % n] ** 2 + 2 * 2.2 * ds)); }
    lanes[k] = { P, L, n, ds, v, K, w: r.p[0][3], l: r.l };
  }
  const at = (ln, s, out) => { const f = ((s / ln.ds) % ln.n + ln.n) % ln.n, i = Math.floor(f); return out.lerpVectors(ln.P[i], ln.P[(i + 1) % ln.n], f - i); };
  const cars = [];
  const addCar = (lane, colour, size, frac, off) => {
    const g = new THREE.Group(), body = new THREE.Group(), uL = { value: new THREE.Color(1, 1, 1) }, z = zoneAt(lanes[lane].P[0].x);
    for (const [geo, mat] of carParts["car_" + colour]) { const base = material(mat, z, "none"); body.add(new THREE.Mesh(geo, base.isMeshStandardMaterial ? light(base.clone(), "car", uL) : base)); }
    body.scale.setScalar(size); g.add(body);
    const far = new THREE.Group(); far.scale.setScalar(size); g.add(far); // seen from more than a few metres: the simple one from the shelf
    for (const [geo, mat] of plain[colour]) far.add(new THREE.Mesh(geo, light(material(mat, z, "none").clone(), "car", uL)));
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(.27 * size, .16 * size), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, toneMapped: false })); sh.position.z = .003; sh.renderOrder = 1; g.add(sh);
    const spin = [];
    for (const [x, y, zz] of head.wheels) { const w = new THREE.Group(); w.position.set(x, y, zz); w.rotation.order = "ZYX"; w.userData = { side: Math.sign(y), front: x > 0 }; for (const [geo, mat] of carParts.car_wheel) w.add(new THREE.Mesh(geo, light(material(mat, z, "none").clone(), "wheel", uL))); body.add(w); spin.push(w); }
    root.add(g); cars.push({ lane: lanes[lane], name: lane, g, body, far, uL, size, spin, turn: 0, s: frac * lanes[lane].L, off, v: 1, drift: lane.startsWith("drift") });
  };
  addCar("race0", "M1", 1, .05, .03); addCar("race0", "G1", 1, .38, -.03); addCar("race0", "B2", 1, .71, .02); addCar("race0", "F1", 1, .55, 0);
  addCar("drift0", "F2", 1, .10, 0); addCar("drift0", "M2", 1, .16, 0); addCar("drift0", "F1", 1, .6, 0); addCar("drift0", "B1", 1, .8, 0);
  addCar("big0", "B1", 1, .03, .1); addCar("big0", "G1", 1, .20, -.1); addCar("big0", "M1", 1, .40, .06); addCar("big0", "F2", 1, .60, -.05); addCar("big0", "M2", 1, .80, .08);
  addCar("big1", "G2", 1, .2, .03); addCar("big1", "B2", 1, .7, -.03);
  let clock = 0; // the arch over the road counts the laps
  for (const k in boards) {
    const mine = cars.filter(c => c.name === k + "0"), ln = lanes[k + "0"], [ox, oy] = tables[k], [x, y] = crews[k][3]; let i = 0, d = 9e9;
    ln.P.forEach((p, j) => { const q = (p.x - ox - x) ** 2 + (p.y - oy - y) ** 2; if (q < d) { d = q; i = j; } });
    mine.forEach((c, j) => { c.board = boards[k].race; c.n = crews[k][1] + j; c.line = (i + 8) * ln.ds; });
  }
  const pa = new V3(), pb = new V3(), pc = new V3(), X = new V3(), Y = new V3(), Z = new V3(), basis = new THREE.Matrix4();
  function drive(dt) {
    clock += dt;
    for (const c of cars) {
      const ln = c.lane, i = Math.floor(((c.s / ln.ds) % ln.n + ln.n) % ln.n), ahead = cars.filter(o => o !== c && o.lane === ln).map(o => ((o.s - c.s) % ln.L + ln.L) % ln.L);
      let goal = ln.v[i] * (c.drift ? .92 : 1) * (.94 + .06 * Math.sin(c.off * 90 + c.s * .4)); const gap = Math.min(...ahead, 99); if (gap < .9 * c.size) goal *= .75;
      c.v += clamp(goal - c.v, -3 * dt, 1.6 * dt); const s0 = c.s; c.s += c.v * dt;
      if (c.board && Math.floor((c.s - c.line) / ln.L) > Math.floor((s0 - c.line) / ln.L)) c.board.cross(c.n, clock - ((c.s - c.line) % ln.L) / c.v);
      at(ln, c.s, pa); at(ln, c.s + .06, pb); at(ln, c.s - .06, pc);
      X.subVectors(pb, pc).normalize(); Y.set(-X.y, X.x, 0).normalize(); Z.crossVectors(X, Y);
      c.g.position.copy(pa).addScaledVector(Y, c.off).addScaledVector(Z, .001); c.g.quaternion.setFromRotationMatrix(basis.makeBasis(X, Y, Z));
      const slip = c.drift ? clamp(ln.K[i] * .45, -.6, .6) : clamp(ln.K[i] * .05, -.08, .08); c.slip = lerp(c.slip || 0, slip, Math.min(1, dt * 5));
      c.turn = (c.turn + c.v * dt / .0215) % (2 * Math.PI);
      for (const w of c.spin) { const u = w.userData; w.rotation.set(0, u.side * c.turn, (u.side > 0 ? 0 : Math.PI) + (u.front ? clamp((c.k || 0) * .16 - c.slip * .9, -.5, .5) : 0)); }
      c.body.rotation.z = c.far.rotation.z = c.slip; c.k = lerp(c.k || 0, ln.K[i], Math.min(1, dt * 4));
      const q = ln.l[Math.min(ln.l.length - 1, i >> 3)]; c.uL.value.setRGB(...q);
    }
  }
  const fpv = new THREE.PerspectiveCamera(88, 16 / 9, .012, 60), up = new V3();
  function ride(cam, c) { // the camera on the roof
    root.updateMatrixWorld(); c.g.getWorldPosition(pa); const q = c.g.getWorldQuaternion(new THREE.Quaternion());
    X.set(1, 0, 0).applyQuaternion(q); up.set(0, 0, 1).applyQuaternion(q); Y.set(0, 1, 0).applyQuaternion(q);
    cam.position.copy(pa).addScaledVector(up, .108 * c.size).addScaledVector(X, -.01 * c.size);
    cam.up.copy(up).lerp(new V3(0, 1, 0), .6).normalize();
    cam.lookAt(pb.copy(cam.position).addScaledVector(X, 1).addScaledVector(up, -.13).addScaledVector(Y, clamp((c.k || 0) * .22, -.45, .45)));
  }

  // ---- views
  const camera = new THREE.PerspectiveCamera(50, 1, .05, 260), orbit = new OrbitControls(camera, renderer.domElement);
  orbit.enableDamping = true; orbit.dampingFactor = .07; orbit.maxPolarAngle = 1.48; orbit.zoomToCursor = false; orbit.rotateSpeed = .6;
  const stage = $("stage"), foot = document.querySelector("footer"), touch = () => matchMedia("(pointer: coarse)").matches, press = (q, on) => document.querySelectorAll(q).forEach(b => b.setAttribute("aria-pressed", String(on(b))));
  let W = 1, H = 1; const tall = () => W < H * .85, wide = () => W > H * 1.2;
  const VIEWS = { // what must be in the picture (x, y, z from and to), and the side it is seen from; upright screens look down more
    all: [[0, 48, 0, 8, 0, 3.6], [0, -.78, .82]], mod: [[0, 4, .6, 8, 0, 1.9], [.30, -1, .82]], race: [[4.4, 11.9, .9, 8, 0, 2.5], [0, -1, .85]], sale: [[12.3, 19.7, 1.8, 8, 0, 2.5], [0, -1, .62]],
    drift: [[20.3, 27.8, .9, 8, 0, 2.5], [0, -1, .85]], arena: [[29.4, 46.6, .8, 8, 0, 1.3], [0, -1, .85]] };
  const START = { mod: [3.0, 3.9, 2.6], race: [4.7, 2.6, .75], sale: [13.9, 1.3, 1.2], drift: [20.65, 2.6, .75], arena: [29.9, 3.4, .1] };
  let mode = "all", zone = "all", ridden = 0, fly = null; const keys = {}, me = { x: 13.9, y: 1.3, yaw: 1.2, pitch: -.06, goal: null, zoom: 1 }, turn = { yaw: 0, pitch: 0 };
  const look = new V3();
  // The nearest place on a given side from which a whole box shows between the controls.
  function frame3(box, d, fov) {
    const B = new V3(d[0], d[2], -d[1]).normalize(), R = new V3(0, 1, 0).cross(B).normalize(), U = B.clone().cross(R), f = foot.getBoundingClientRect(), low = foot.offsetHeight ? H - f.top : 0;
    const ty = Math.tan(fov * Math.PI / 360), tx = ty * W / H, m = W < 700 ? 10 : 24, tr = tx * (1 - 2 * m / W), tl = tr, tu = ty * (1 - 2 * (mode === "all" ? 50 : 14) / H), td = ty * (1 - 2 * Math.min(low + 6, H * .42) / H);
    let xa = -1e9, xb = 1e9, ya = -1e9, yb = 1e9, zc = 0;
    for (let i = 0; i < 8; i++) { const p = world(box[i & 1], box[2 + (i >> 1 & 1)], box[4 + (i >> 2)]), x = p.dot(R), y = p.dot(U), z = p.dot(B); xa = Math.max(xa, x + tr * z); xb = Math.min(xb, x - tl * z); ya = Math.max(ya, y + tu * z); yb = Math.min(yb, y - td * z); zc += z / 8; }
    const D = Math.max((xa - xb) / (tr + tl), (ya - yb) / (tu + td)), cx = (xa - tr * D + tl * D + xb) / 2, cy = (ya - tu * D + td * D + yb) / 2;
    const pos = R.multiplyScalar(cx).addScaledVector(U, cy).addScaledVector(B, D); return { pos, target: pos.clone().addScaledVector(B, zc - D), dist: D - zc };
  }
  const fovs = () => mode === "walk" ? (wide() ? 62 : tall() ? 80 : 70) / me.zoom : mode === "ride" ? (tall() ? 100 : 84) : mode === "all" && !tall() ? 18 : 42;
  let quiet = 0; const hint = t => { $("hint").textContent = t; $("hint").classList.remove("off"); clearTimeout(quiet); quiet = setTimeout(() => $("hint").classList.add("off"), 6000); };
  function go(name, quick) {
    const before = mode; mode = name; const inside = name === "walk" || name === "ride"; if (!inside) zone = name;
    press("[data-mode]", b => b.dataset.mode === (inside ? name : "look")); press("[data-go]", b => b.dataset.go === zone); press("[data-ride]", b => +b.dataset.ride === ridden);
    $("stick").hidden = name !== "walk"; $("rides").hidden = name !== "ride"; $("zones").hidden = name === "ride"; document.querySelector('[data-go="all"]').hidden = name === "walk";
    hint(name === "walk" ? (touch() ? "左手摇杆走路，拖动画面转头，点地面走过去" : "拖动转头，点地面或按 W A S D 走动，滚轮拉近") : name === "ride" ? "车载第一视角，拖动可以转头看" : touch() ? "单指旋转，双指缩放和平移" : "拖动旋转，滚轮缩放，右键平移");
    turn.yaw = turn.pitch = 0;
    if (inside) {
      orbit.enabled = false; fly = null; camera.near = name === "ride" ? .012 : .05; me.zoom = 1;
      if (name === "walk" && before !== "walk" && before !== "ride" && START[before]) stand(before);
      me.goal = null; camera.fov = fovs(); camera.updateProjectionMatrix(); return;
    }
    camera.fov = fovs(); camera.near = .1; camera.up.set(0, 1, 0); camera.updateProjectionMatrix();
    const end = tall() && (name === "all" || name === "arena"), [box, d] = end && name === "arena" ? [[31.2, 45.2, .6, 7.4, 0, 1]] : VIEWS[name], { pos, target, dist } = frame3(box, end ? (name === "all" ? [-33, -5, 34] : [-30, -5, 40]) : tall() ? [d[0], d[1], d[2] * 1.45] : d, camera.fov); // on a phone the long shop is seen from its end
    orbit.minDistance = 1.2; orbit.maxDistance = Math.max(dist * 1.35, 12); orbit.enabled = false;
    if (quick || still || before === "ride" || before === "walk") { camera.position.copy(pos); orbit.target.copy(target); orbit.enabled = true; fly = null; orbit.update(); }
    else fly = { t: 0, p0: camera.position.clone(), p1: pos, q0: orbit.target.clone(), q1: target };
  }
  function stand(z) { [me.x, me.y, me.yaw] = tall() && z === "race" ? [6.8, 2.35, Math.PI / 2] : tall() && z === "drift" ? [22.6, 2.35, Math.PI / 2] : START[z]; me.pitch = tall() ? -.2 : -.08; me.goal = null; }
  document.querySelectorAll("[data-go]").forEach(b => b.onclick = () => { if (mode === "walk") { stand(b.dataset.go); me.zoom = 1; size(); } else go(b.dataset.go); });
  document.querySelectorAll("[data-mode]").forEach(b => b.onclick = () => go(b.dataset.mode === "look" ? zone : b.dataset.mode));
  document.querySelectorAll("[data-ride]").forEach(b => b.onclick = () => { ridden = +b.dataset.ride; turn.yaw = turn.pitch = 0; press("[data-ride]", x => x === b); });
  const RIDES = [0, 4, 8, 13];

  // walking: what is in the way, x0 x1 y0 y1
  const solid = [[0, 1, 1.9, 6.3], [.2, 1.6, .2, .85], [0, .7, 1.1, 1.75], [1.45, 2.65, 6.15, 6.9], [2.65, 3.45, 6.75, 7.35], [2.65, 3.15, 1.5, 2], [2, 2.95, 3.5, 4.8], ...["race", "drift"].map(k => [tables[k][0] - 3.03, tables[k][0] + 3.03, tables[k][1] - 2.03, tables[k][1] + 2.03]), [14.5, 17.5, 5.15, 5.95], [12.4, 19.6, 7.3, 8], [12, 12.62, .7, 2.7], [12, 12.62, 4.9, 6.25], [19.38, 20, .7, 2.7], [19.38, 20, 4.9, 6.25], [15, 17, 2.4, 3.4],
    [33.25, 43.35, 1.05, 6.2], [35.75, 36.25, 6.2, 6.8], [37, 39.6, 6.7, 8], [30.2, 32.6, 6.9, 8], [30.2, 32.6, 0, 1.15], [44.4, 46.8, 6.9, 8], [44.4, 46.8, 0, 1.15], [28.3, 29.3, 1.3, 3], [28.3, 29.3, 5.2, 7.4], [46.7, 48, 3.3, 5.9], [46.7, 48, 6.6, 7.4],
    ...[4, 12, 20, 28].flatMap(x => [[x - .1, x + .1, 0, 3.25], [x - .1, x + .1, 4.6, 8]]), ...head.pods.map(([x, y]) => [x - .34, x + .34, y - .85, y + .82])];
  const open = (x, y) => (y > .3 ? x > .3 && x < 47.7 && y < 7.75 : (y > -6 && x > -2 && x < 50 && (y < -.3 || [16, 38.3].some(d => Math.abs(x - d) < .75)))) && !solid.some(r => x > r[0] - .2 && x < r[1] + .2 && y > r[2] - .2 && y < r[3] + .2);
  const step = (dx, dy) => { let ok = false; if (open(me.x + dx, me.y)) { me.x += dx; ok = Math.abs(dx) > 1e-5; } if (open(me.x, me.y + dy)) { me.y += dy; ok ||= Math.abs(dy) > 1e-5; } return ok; };
  addEventListener("keydown", e => { keys[e.key.toLowerCase()] = 1; if (mode === "walk" && e.key.startsWith("Arrow")) e.preventDefault(); }); addEventListener("keyup", e => delete keys[e.key.toLowerCase()]); addEventListener("blur", () => { for (const k in keys) delete keys[k]; });
  // the thumb stick: how far it is pushed is how fast you walk
  const stick = { x: 0, y: 0, id: null }, pad = $("stick"), knob = pad.firstElementChild;
  const push = e => { const r = pad.getBoundingClientRect(), k = r.width / 2 - 14; let x = (e.clientX - r.left - r.width / 2) / k, y = (e.clientY - r.top - r.height / 2) / k; const n = Math.max(1, Math.hypot(x, y)); x /= n; y /= n; const free = Math.hypot(x, y) < .14; stick.x = free ? 0 : x; stick.y = free ? 0 : -y; knob.style.transform = `translate(${x * k * .8}px,${y * k * .8}px)`; };
  const rest = e => { if (e && e.pointerId !== stick.id) return; stick.x = stick.y = 0; stick.id = null; knob.style.transform = ""; pad.classList.remove("on"); };
  pad.onpointerdown = e => { if (stick.id !== null) return; stick.id = e.pointerId; try { pad.setPointerCapture(e.pointerId); } catch {} pad.classList.add("on"); push(e); };
  pad.onpointermove = e => { if (e.pointerId === stick.id) push(e); }; pad.onpointerup = pad.onpointercancel = pad.onlostpointercapture = rest; pad.oncontextmenu = e => e.preventDefault(); addEventListener("blur", () => rest());

  // on the picture: one finger looks around, two come closer, a tap on the floor walks there
  const dom = renderer.domElement, ray = new THREE.Raycaster(), fingers = new Map(); let far = 0, gap = 0;
  const ring = new THREE.Mesh(new THREE.RingGeometry(.13, .19, 40), new THREE.MeshBasicMaterial({ color: 0xffab52, transparent: true, opacity: .85, depthWrite: false, toneMapped: false })); ring.visible = false; ring.renderOrder = 3; root.add(ring);
  const inside = () => mode === "walk" || mode === "ride", spread = () => { const [a, b] = [...fingers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const closer = k => { if (mode !== "walk") return; me.zoom = clamp(me.zoom * k, 1, 3); camera.fov = fovs(); camera.updateProjectionMatrix(); };
  dom.addEventListener("pointerdown", e => { if (fly) { fly = null; orbit.enabled = mode in VIEWS; } if (!inside() || e.button > 0) return; if (!fingers.size) far = 0; fingers.set(e.pointerId, { x: e.clientX, y: e.clientY }); try { dom.setPointerCapture(e.pointerId); } catch {} if (fingers.size === 2) { gap = spread(); far = 99; } });
  dom.addEventListener("pointermove", e => {
    const f = fingers.get(e.pointerId); if (!f) return; const dx = e.clientX - f.x, dy = e.clientY - f.y; f.x = e.clientX; f.y = e.clientY; far += Math.abs(dx) + Math.abs(dy);
    if (fingers.size === 2) { const g = spread(); closer(g / Math.max(gap, 1)); gap = g; return; } if (fingers.size > 2) return;
    const k = camera.fov / 62 * (touch() ? 2.3 / Math.min(W, H) : .0042); // a swipe over the short side of a phone is a good quarter turn
    if (mode === "ride") { turn.yaw = clamp(turn.yaw + dx * k, -2.6, 2.6); turn.pitch = clamp(turn.pitch + dy * k * .8, -.6, .8); } else { me.yaw += dx * k; me.pitch = clamp(me.pitch + dy * k * .86, -1.2, 1.1); }
  });
  const lift = e => {
    if (!fingers.delete(e.pointerId) || fingers.size) return;
    if (e.type === "pointerup" && mode === "walk" && far < (touch() ? 14 : 8)) { ray.setFromCamera(new THREE.Vector2(e.clientX / W * 2 - 1, 1 - e.clientY / H * 2), camera); const p = ray.ray.intersectPlane(new THREE.Plane(new V3(0, 1, 0), 0), new V3()); if (p && p.distanceTo(camera.position) < 25) { me.goal = [p.x, -p.z]; ring.position.set(p.x, -p.z, .012); } }
  };
  dom.addEventListener("pointerup", lift); dom.addEventListener("pointercancel", lift);
  dom.addEventListener("wheel", e => { if (mode === "walk") { e.preventDefault(); closer(Math.exp(-e.deltaY * .0015)); } }, { passive: false });
  for (const t of ["gesturestart", "dblclick"]) stage.addEventListener(t, e => e.preventDefault());
  function walk(dt) {
    const f = (keys.w || keys.arrowup ? 1 : 0) - (keys.s || keys.arrowdown ? 1 : 0), r = (keys.d ? 1 : 0) - (keys.a ? 1 : 0); me.yaw -= ((keys.arrowright || keys.e ? 1 : 0) - (keys.arrowleft || keys.q ? 1 : 0)) * 1.6 * dt;
    const v = 1.9 * dt;
    if (stick.x || stick.y) { me.goal = null; const c = Math.cos(me.yaw), s = Math.sin(me.yaw); step((c * stick.y + s * stick.x) * v * 1.15, (s * stick.y - c * stick.x) * v * 1.15); }
    else if (f || r) { me.goal = null; const n = Math.hypot(f, r), c = Math.cos(me.yaw), s = Math.sin(me.yaw); step((c * f + s * r) / n * v, (s * f - c * r) / n * v); }
    else if (me.goal) { const dx = me.goal[0] - me.x, dy = me.goal[1] - me.y, d = Math.hypot(dx, dy); if (d < .06 || !step(dx / d * Math.min(v, d), dy / d * Math.min(v, d))) me.goal = null; }
    ring.visible = !!me.goal; const here = zoneAt(clamp(me.x, 0, 47)), z = ["mod", "race", "sale", "drift", "arena"][here]; if (z !== zone) { zone = z; press("[data-go]", b => b.dataset.go === z); }
    camera.up.set(0, 1, 0); camera.position.copy(world(me.x, me.y, 1.62 + (me.y < -.2 ? -.15 : 0)));
    camera.lookAt(look.copy(camera.position).add(world(Math.cos(me.yaw) * Math.cos(me.pitch), Math.sin(me.yaw) * Math.cos(me.pitch), Math.sin(me.pitch))));
  }

  // names over the plan
  const tags = [["改造区", "4 × 8 m", 2, 5.8], ["竞速区", "8 × 8 m", 8, 5.8], ["销售区", "8 × 8 m", 16, 5.8], ["漂移区", "8 × 8 m", 24, 5.8], ["大型地面遥控车沙盘", "20 × 8 m", 38.3, 7.0]].map(([a, b, x, y]) => { const e = document.createElement("button"); e.onclick = () => go(x < 4 ? "mod" : x < 12 ? "race" : x < 20 ? "sale" : x < 28 ? "drift" : "arena"); e.innerHTML = `<b>${a}</b><span>${b}</span>`; $("tags").append(e); return { e, p: world(x, 8.2, 4.6) }; });
  function size() {
    const w = stage.clientWidth, h = stage.clientHeight, turned = Math.abs(w - W) > 2 || Math.abs(h - H) > 130; if (!w || !h) return; W = w; H = h; // the address bar of a phone coming and going is no reason to move the camera
    renderer.setSize(W, H, false); camera.aspect = W / H; if (turned && !inside()) go(mode, true); camera.fov = fovs(); camera.updateProjectionMatrix();
    document.documentElement.style.setProperty("--foot", foot.offsetHeight + "px");
  }
  new ResizeObserver(size).observe(stage); new ResizeObserver(() => document.documentElement.style.setProperty("--foot", foot.offsetHeight + "px")).observe(foot);
  if (document.fullscreenEnabled) { $("full").hidden = false; $("full").onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {}); document.addEventListener("fullscreenchange", () => { $("full").textContent = document.fullscreenElement ? "退出全屏" : "全屏"; }); }
  dom.addEventListener("webglcontextlost", e => { e.preventDefault(); $("load").onclick = () => location.reload(); fail("画面断开了，点一下重新打开"); });
  size(); go(location.hash.slice(1) in VIEWS || ["walk", "ride"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "all", true);

  for (let i = 0; i < 5400; i++) drive(1 / 25); // the race is under way when the page opens
  let last = performance.now(), frame = 0; const from = { race: cars[1], drift: cars[5] };
  let opened = false;
  const night = scene.background, dusk = new THREE.Color(0x202f3e), show = open => { opened = open; scene.background = open ? night : dusk; for (const o of cut) o.visible = !open; for (const o of doors) o.visible = !open || mode === "all"; };
  const nearby = cam => {
    const inside = mode === "walk" || mode === "ride", here = zoneAt(camera.position.x);
    for (const o of root.children) if (o.userData.near || o.userData.lod) {
      const s = o.boundingSphere, d = cam.position.distanceTo(look.copy(s.center).applyMatrix4(root.matrixWorld)) - s.radius, { near, shelf, lod } = o.userData;
      if (near) o.visible = d < (cam === fpv ? 1.5 : mode === "ride" ? (shelf ? 1 : 3) : near);
      if (lod) o.geometry = cam !== fpv && d < lod[2] * (mode === "walk" ? me.zoom : 1) ? lod[0] : lod[1];
    }
    for (const [o, z, roof] of bits) o.visible = !(roof && opened) && (!inside || Math.abs(z - here) < 2); // a phone leaves out small things two rooms away
  };
  const detail = cam => { for (const c of cars) { const near = cam.position.distanceTo(c.g.getWorldPosition(pa)) < (small ? 1.6 : 3.2); c.body.visible = near; c.far.visible = !near; } };
  function feed(k) {
    const c = from[k]; ride(fpv, c); c.g.visible = false; show(false); screens.forEach(o => o.visible = false); detail(fpv); nearby(fpv);
    renderer.setRenderTarget(feeds[k]); renderer.render(scene, fpv); renderer.setRenderTarget(null); c.g.visible = true; screens.forEach(o => o.visible = true);
  }
  // Sharpness follows the device: when frames take too long, fewer pixels; when that does not help, back again.
  const sharp = { now: renderer.getPixelRatio(), least: small ? 1 : 1.25, n: 0, t: 0, was: 0, from: 0, done: false };
  function pace(ms) {
    if (sharp.done || ms > 200) { sharp.n = sharp.t = 0; return; } sharp.t += ms; if (++sharp.n < 60) return;
    const mean = sharp.t / sharp.n; sharp.n = sharp.t = 0;
    if (sharp.was && mean > sharp.was * .93) { sharp.now = sharp.from; sharp.done = true; }
    else if (mean > 23 && sharp.now > sharp.least) { sharp.was = mean; sharp.from = sharp.now; sharp.now = Math.max(sharp.least, sharp.now * .8); }
    else { sharp.was = 0; return; }
    renderer.setPixelRatio(sharp.now); renderer.setSize(W, H, false);
  }
  function tick(now) {
    pace(now - last);
    const real = Math.min(.4, (now - last) / 1000), dt = Math.min(.05, real); last = now; frame++;
    drive(still ? 0 : dt);
    for (const k in boards) { const b = boards[k]; b.race.step(clock); if (now > b.next) { b.next = now + (camera.position.distanceTo(look.set(b.x, 1.95, -7.9)) < 11 ? 100 : 900); draw(b.g, b.race, clock); b.t.needsUpdate = true; } }
    if (fly) { fly.t = Math.min(1, fly.t + real / 1.1); const e = fly.t * fly.t * (3 - 2 * fly.t); camera.position.lerpVectors(fly.p0, fly.p1, e); orbit.target.lerpVectors(fly.q0, fly.q1, e); camera.lookAt(orbit.target); if (fly.t === 1) { fly = null; orbit.enabled = true; } }
    else if (mode === "walk") walk(dt); else if (mode !== "ride") {
      orbit.update(); const t = orbit.target; look.set(clamp(t.x, -1, 49), clamp(t.y, -.5, 3), clamp(t.z, -8.5, 1.5)).sub(t); if (look.lengthSq() > 1e-8) { t.add(look); camera.position.add(look); } // the shop cannot be pushed off the screen
    }
    if (mode !== "walk") ring.visible = false;
    const rider = cars[RIDES[ridden]];
    if (frame < 3 || frame % (mode === "ride" ? 9 : small ? 4 : 3) === 0) feed(frame % 2 ? "race" : "drift");
    if (mode === "ride") { ride(camera, rider); if (!fingers.size) { const k = Math.exp(-real * 4); turn.yaw *= k; turn.pitch *= k; } camera.rotateOnWorldAxis(camera.up, turn.yaw); camera.rotateX(turn.pitch); rider.g.visible = false; }
    show(camera.position.y > 3.0 && mode !== "walk" && mode !== "ride");
    detail(camera); nearby(camera);
    renderer.render(scene, camera); rider.g.visible = true;
    $("tags").hidden = mode !== "all";
    if (mode === "all") for (const { e, p } of tags) { look.copy(p).project(camera); const w = e.offsetWidth / 2 + 4; e.style.transform = `translate(${clamp((look.x + 1) / 2 * W, w, W - w).toFixed(1)}px,${Math.max((1 - look.y) / 2 * H, 40).toFixed(1)}px) translate(-50%,-100%)`; }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick); $("load").hidden = true;
  window.venue = { stick, sharp, turn, go, me, renderer, camera, orbit, cars, stats: () => renderer.info.render };
}
main().catch(e => { console.error(e); fail("这个浏览器打不开 3D 画面，请换新版 Chrome 或 Safari"); });
