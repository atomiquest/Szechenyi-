// Loads models and textures and builds the courtyard. What the surfaces look like is in surfaces.js.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { patchMaterial, SHADOW_LAYER } from './lighting.js';
import { buildMaterials, describeWindows, marbleScan, lensGlare, DOORWAYS } from './surfaces.js';
import { insideOf, polyEdge } from './poolmap.js';
import { fetchAgain } from './frame.js';
export { buildSky } from './surfaces.js';

export const PROP_LAYER = 0;

// ------------------------------------------------------------------ loading
export class Loader {
  // manifest: { path: bytes }. maxSize: longest texture side in pixels (phones), aniso: default anisotropy.
  // phone: { path: bytes, 0 = comes after the start } of the light files that build/phone/pack.py makes. Models then come from assets/ph_*, pictures from
  // tex/ph_first.json and ph_later.json, see light(). renderer: needed for that.
  constructor(manifest, onProgress, { maxSize = Infinity, aniso = 8, phone = null, renderer = null } = {}) {
    this.maxSize = maxSize; this.aniso = aniso; this.phone = phone; this.renderer = renderer; this.line = Promise.resolve();
    this.m = manifest = phone || manifest; this.total = Object.values(manifest).reduce((a, b) => a + b, 0); this.got = 0; this.cb = onProgress; this.cache = new Map(); this.rest = []; this.sharp = [];
  }
  async bytes(path) {
    const r = await fetchAgain(path);
    if (!r.ok) throw new Error(path + ' ' + r.status);
    if (!r.body) { const b = await r.arrayBuffer(); this.add(b.byteLength); return b; }
    const rd = r.body.getReader(), parts = []; let n = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; this.add(value.length); }
    const out = new Uint8Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; }
    return out.buffer;
  }
  // Binary data packed as JSON text { format, data: base64 }, so that every host serves it as an ordinary page file.
  async packed(path) {
    return unbase64(JSON.parse(new TextDecoder().decode(await this.bytes(path))).data).buffer;
  }
  add(n) { this.got += n; this.cb?.(Math.min(this.got, this.total), this.total); }
  // Image texture. glTF UVs run top-down, so nothing is flipped.
  tex(path, { srgb = false, aniso = this.aniso, repeat = true, mip = true } = {}) {
    if (!this.cache.has(path)) this.cache.set(path, this.phone && !path.endsWith('png') ? this.light(path, { srgb, aniso, repeat, mip }) : (async () => {
      const small = (await this.small())[path], img = small ? await picture(new Blob([unbase64(small)], { type: 'image/webp' })) : await this.image(path);
      const t = new THREE.Texture(img); if (small) this.rest.push({ path, t }); t.flipY = false; t.wrapS = t.wrapT = repeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = aniso;
      if (!mip) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
      t.needsUpdate = true; return t;
    })());
    return this.cache.get(path);
  }
  async image(path) { if (this.phone && !path.endsWith('png')) { const a = await this.small(), d = a[path] || (a.later?.includes(path) && (await this.later())[path]); if (d) return this.open(d); } const im = await picture(new Blob([await this.bytes(path)], { type: path.endsWith('png') ? 'image/png' : path.endsWith('webp') ? 'image/webp' : 'image/jpeg' })); return /surf_layers/.test(path) ? im : shrink(im, this.maxSize); }       // surf_layers: a stack of small tiles, needed as it is
  // On a phone: pictures are unpacked one after the other, each goes to the graphics card at once and its unpacked copy is thrown away. Browsers on
  // phones end pages that hold on to them. Occlusion maps need one byte per texel only.
  light(path, { srgb, aniso, repeat, mip }) {
    const job = async () => {
      const t = new THREE.Texture(), a = await this.small(), wait = a.later?.includes(path); t.name = path; t.flipY = false; t.wrapS = t.wrapT = repeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = aniso;
      if (/_ao\.jpg$/.test(path)) t.format = THREE.RedFormat; if (!mip || /lm4?_/.test(path)) {      // light changes slowly from texel to texel: lightmaps do without smaller copies
        t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
      this.show(t, a[path] ? await this.open(a[path]) : wait && this.cb ? await createImageBitmap(new ImageData(new Uint8ClampedArray([128, 128, 255, 255]), 1, 1)) : await this.image(path), /surf_layers/.test(path));      // surf_layers: is cut up first
      if (wait && (a[path] || this.cb)) this.rest.push({ path, t }); return t;
    };
    return this.line = this.line.then(job, job);
  }
  open(data) { return picture(new Blob([unbase64(data)], { type: 'image/webp' })); }
  show(t, img, keep) { const { width, height } = img; t.image = img; t.needsUpdate = true; if (keep) return; this.renderer.initTexture(t); if (img.close) img.close(); else img.width = img.height = 0; t.source.data = { width, height }; }      // the size stays known
  later() { return this._later ||= this.bytes('tex/ph_later.json').then(b => JSON.parse(new TextDecoder().decode(b))); }
  // On a phone, after the graphics card was taken away and given back: all pictures once more.
  async revive() {
    if (!this.phone) return; const a = await this.small(), b = this._later ? await this._later.catch(() => ({})) : {};
    for (const [path, p] of this.cache) { const t = await p; if (!t?.isTexture || path.endsWith('png') || /surf_layers/.test(path)) continue; const data = this.rest.some(q => q.t === t) ? a[path] : b[path] || a[path]; this.show(t, data ? await this.open(data) : await this.image(path)); }
  }
  // Small versions of the pictures, all in one file. The courtyard opens with them; the full ones follow while the visitor looks around.
  small() { return this._small ||= this.phone ? this.bytes('tex/ph_first.json').then(b => JSON.parse(new TextDecoder().decode(b))) : !this.m['tex/small.json'] ? Promise.resolve({}) : this.bytes('tex/small.json').then(b => JSON.parse(new TextDecoder().decode(b))).catch(() => ({})); }
  // Fetches the full versions, two at a time. They are put in place one by one by sharpen(), between two pictures.
  async fetchFull(models = null, first = /lm4|pave|plas|lime|gran|leda/) {
    this.cb = null;
    if (this.phone) {
      const all = await this.later().catch(e => { console.warn('pictures:', e); return {}; }), list = this.rest.filter(q => all[q.path]).sort((a, b) => first.test(b.path) - first.test(a.path));
      for (const q of list) { while (this.sharp.length) await new Promise(f => setTimeout(f, 60)); q.img = await this.open(all[q.path]); this.rest.splice(this.rest.indexOf(q), 1); this.sharp.push(q); } return;
    }
    const list = this.rest.splice(0).sort((a, b) => first.test(b.path) - first.test(a.path));
    const work = async () => { for (let q; (q = list.shift());) try { q.img = await this.image(q.path); this.sharp.push(q); while (this.sharp.length > 3) await new Promise(f => setTimeout(f, 200)); } catch (e) { console.warn('picture:', q.path, e); } };
    await Promise.all([work(), Promise.resolve(models).then(work)]);       // the second one waits for the models
  }
  // Puts one finished picture in place. Returns false when there is nothing to do.
  sharpen(renderer) { const q = this.sharp.shift(); if (!q) return false; if (q.t.userData.full) { q.t.userData.full(q.img); return true; } q.t.dispose(); if (this.phone) { this.show(q.t, q.img); return true; } q.t.image = q.img; q.t.needsUpdate = true; renderer.initTexture(q.t); return true; }
  // The same, or numbers kept as the brightness of a WebP picture: { format, picture: [width, height], data }.
  async numbers(path) { const j = JSON.parse(new TextDecoder().decode(await this.bytes(path))), b = unbase64(j.data); return j.picture ? { ...j, grey: await greys(b, ...j.picture) } : { ...j, buffer: b.buffer }; }
  async volume(path, n, channels) {
    const q = await this.numbers(path), d = q.grey ? new Uint8Array(n * n * n * channels) : new Uint8Array(q.buffer);
    if (q.grey) { const W = q.picture[0], row = W / n; for (let c = 0, i = 0; c < channels; c++) for (let z = 0; z < n; z++, i++) { const X = (i % row) * n, Y = Math.floor(i / row) * n; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) d[(x + n * (y + n * z)) * channels + c] = q.grey[(Y + y) * W + X + x]; } }
    const t = new THREE.Data3DTexture(d, n, n, n);
    t.format = channels === 4 ? THREE.RGBAFormat : THREE.RedFormat; t.minFilter = t.magFilter = THREE.LinearFilter;
    t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t;
  }
  async glb(path) {
    const light = path.replace(/([^/]+)$/, 'ph_$1'); if (this.phone && light in this.phone) path = light;
    const l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder);
    const { scene } = await l.parseAsync(await this.packed(path), '');
    scene.traverse(o => {                          // texture coordinates in metres, packed by build/uvpack.mjs
      const q = o.geometry?.userData.uv0, a = q && o.geometry.attributes.uv; if (!a) return; const f = new Float32Array(a.count * 2);
      for (let i = 0; i < a.count; i++) { f[i * 2] = a.getX(i) * q[2] + q[0]; f[i * 2 + 1] = a.getY(i) * q[3] + q[1]; } o.geometry.setAttribute('uv', new THREE.BufferAttribute(f, 2)); delete o.geometry.userData.uv0; });
    return scene;
  }
}

function unbase64(s) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(s);
  const b = atob(s), out = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) out[i] = b.charCodeAt(i); return out;
}
// Decoded beside the page's own work, also while the tab is in the background (Image.decode() waits there until somebody looks).
async function picture(blob) {
  if (globalThis.createImageBitmap) try { return await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }); } catch { /* the old way, then */ }
  const url = URL.createObjectURL(blob), im = new Image(); im.src = url; await im.decode(); URL.revokeObjectURL(url); return im;
}
// Brightness of every pixel of a grey picture.
async function greys(bytes, w, h) {
  const im = await picture(new Blob([bytes], { type: 'image/webp' })), cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); im.close?.();
  const d = g.getImageData(0, 0, w, h).data, out = new Uint8Array(w * h); for (let i = 0; i < out.length; i++) out[i] = d[i * 4 + 1]; cv.width = cv.height = 0; return out;      // picture and canvas are given back at once: several megabytes each
}
function shrink(img, max) {
  const k = max / Math.max(img.width, img.height); if (k >= 1) return img;
  const cv = document.createElement('canvas'); cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
  const g = cv.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, cv.width, cv.height); return cv;
}

// ------------------------------------------------------------------ scene
export async function buildWorld(ld, lighting, layout, opts) {
  const root = new THREE.Group();
  const [arch, props, material] = await Promise.all([ld.glb(layout.files?.arch || 'assets/arch.glb.json'), ld.glb(layout.files?.props || 'assets/props.glb.json'), buildMaterials(ld, lighting, { ...opts, layout })]);

  const building = (arch, far) => {
    arch.updateMatrixWorld(true);
    const meshes = []; arch.traverse(o => o.isMesh && meshes.push(o));
    for (const o of meshes) {
      const isGround = nameUp(o, 'ground');
      if (o.material.name === 'glass_window') describeWindows(o, layout.walk ? 0.24 : 0);
      const wood = o.material.name === 'wood_door' && nameUp(o, 'facade_czigler');                 // frames of the cellar windows: iron, painted green
      o.material = material(wood ? 'iron_green' : o.material.name, isGround ? 'ground' : 'walls', o.material);
      o.layers.enable(SHADOW_LAYER);
      if (/glass_clear|flood_lens/.test(o.material.name)) o.layers.disable(SHADOW_LAYER);
      o.userData.arch = true; if (far) o.userData.mirrorFar = far;
      if (isGround && /cobble|tile_blue/.test(o.material.name)) o.userData.mirrorFar = 0;   // flat and seen from below by the mirror camera: never visible there
      split(o);
    }
    const g = lensGlare(arch, lighting); if (g) arch.add(g);
    return arch;
  };
  root.add(building(arch));
  if (layout.walk) for (const [x, y, z, w, h] of DOORWAYS) { const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h)); o.position.set(x, y, z); o.updateMatrixWorld(true); describeWindows(o); o.material = material('glass_window', 'walls'); o.userData.arch = true; root.add(o); }

  // statues with their own scanned normal and occlusion maps
  const scans = {};
  for (const n of opts.scans) scans[n] = Promise.all([ld.tex(`assets/statues/${n}_normal.jpg`, { repeat: false }), ld.tex(`assets/statues/${n}_ao.jpg`, { repeat: false })]);
  const scanMat = {}, marbled = (normalMap, aoMap) => { const m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, vertexColors: true, normalMap, aoMap, roughness: 0.42, specularIntensity: 0.8 }); m.normalScale.set(1, -1); return marbleScan(m, lighting, material); };
  for (const n of opts.scans) {
    const [nm, ao] = await scans[n];
    scanMat[n] = marbled(nm, ao);
  }
  // The same stone without maps, for the rocks and waves that the statues stand on.
  let rough; const pixel = (...c) => { const q = new THREE.DataTexture(new Uint8Array(c), 1, 1); q.needsUpdate = true; return q; }, rock = () => { if (!rough) { rough = marbled(pixel(128, 128, 255, 255), pixel(255, 255, 255, 255)); rough.name = 'prop:marble'; } return rough; };

  const protos = {}, waiting = [];                // waiting: things whose model comes after the start
  const learn = props => {
    props.updateMatrixWorld(true);
    for (const node of [...props.children]) {
      const parts = [];
      node.traverse(o => { if (!o.isMesh) return;
        const g = unpack(o.geometry).applyMatrix4(o.matrixWorld);   // prototypes sit at the origin
        const nm = o.material.name, scan = opts.scans.find(s => nm === 'marble_' + s);
        parts.push({ g, name: nm, m: scan ? scanMat[scan] : nm === 'marble' && /^(statue|venus|triton)/.test(node.name) ? rock() : material(nm === 'roof_zinc' && node.name === 'pavilion' ? 'roof_green' : nm === 'paint' && node.name === 'oleander' ? 'terracotta' : nm, 'prop', { color: g.attributes.color, clone: () => o.material.clone() }) }); });
      protos[node.name] = parts;
      const st = layout.statues.findIndex(s => s.node === node.name), foot = material.feet?.value[st];      // a single figure: its stains reach half its height (surfaces.js, marbleScan)
      if (foot && !/group/.test(node.name)) { let top = 0; for (const p of parts) { p.g.computeBoundingBox(); top = Math.max(top, p.g.boundingBox.max.y); } if (top > 0.5) foot.w = 0.51 * top; }
    }
  };
  learn(props);
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), UP = new THREE.Vector3(0, 1, 0);
  let group = root;
  const place = (name, all) => {                  // all: [x, y, z, rotY, scale, extra stretch along x]
    if (!protos[name]) { waiting.push([name, all]); return; }
    const parts = new Map(), many = all.length * protos[name].reduce((a, p) => a + (p.g.index?.count || 0) / 3, 0) > (ld.phone ? 1200 : 12000);
    // heavy groups: one batch per 30 m of the courtyard, so that whatever is behind the camera is skipped
    for (const it of all) { const k = many ? Math.floor(it[0] / 30) : 0; parts.has(k) ? parts.get(k).push(it) : parts.set(k, [it]); }
    for (const list of parts.values()) batch(name, list);
  };
  const batch = (name, list) => {
    for (const p of protos[name]) {
      const im = new THREE.InstancedMesh(p.g, p.m, list.length);
      list.forEach(([x, y, z, r = 0, s = 1, sx = 1], i) => im.setMatrixAt(i, M.compose(new THREE.Vector3(x, y, z), Q.setFromAxisAngle(UP, r), new THREE.Vector3(s * sx, s, s))));
      im.computeBoundingSphere(); im.name = name; im.userData.prop = name;
      const far = p.name === 'foliage' && name === 'urn' ? 25 : MIRROR_FAR[name]; if (far !== undefined) im.userData.mirrorFar = far;
      if (!/glass_clear|flood_lens/.test(p.name)) im.layers.enable(SHADOW_LAYER);
      group.add(im);
    }
  };
  for (const s of layout.statues) place(s.node, [[s.x, s.pedestal_h, s.z, s.rotY]]);
  // Not every globe burns: three of the twin lamps have a dead bulb, as in his photographs. lamp_half has its dark globe at -x; third number: how it is turned.
  const dead = ([x, z]) => protos.lamp_half && layout.walk && [[12, -9, 0], [-12, -9, 0], [-28.75, -15.3, -Math.PI / 2]].find(d => Math.hypot(d[0] - x, d[1] - z) < 1);
  place('lamp', layout.lamps.filter(l => !dead(l)).map(([x, z, r]) => [x, 0, z, r])); const half = layout.lamps.filter(dead).map(l => [l[0], 0, l[1], dead(l)[2]]); if (half.length) place('lamp_half', half);
  if (layout.lamp_bases) place('lamp_base', layout.lamp_bases.map(([x, z, r]) => [x, 0, z, r]));      // stone pedestals of the lamps that the model has none for
  place('urn', layout.urns.map(([x, z, r]) => [x, 0.16, z, r]));
  place('pavilion', layout.pavilions.map(([x, z, r]) => [x, 0, z, r]));
  // Railings run along the rims of the pools. One unit is fence_unit metres long; it is stretched a little so that whole units fill each run, with a post
  // at every joint. A piece with the mark 0 belongs to a curve: it only stops the walker, the model of the whole curve comes from fence_curves.
  const bars = [], posts = [], unit = layout.fence_unit || 1.1, every = layout.fence_unit ? 1 : 2;
  for (const [x0, z0, x1, z1, y = 0, units = 1] of layout.fence) {
    if (!units) continue;
    const dx = x1 - x0, dz = z1 - z0, len = Math.hypot(dx, dz), n = Math.max(1, Math.round(len / unit)), turn = Math.atan2(-dz, dx);
    for (let i = 0; i < n; i++) bars.push([x0 + dx * (i + 0.5) / n, y, z0 + dz * (i + 0.5) / n, turn, 1, len / n / unit]);
    for (let i = 0; i <= n; i++) if (i === n || i % every === 0 && n - i > every - 1) { const x = x0 + dx * i / n, z = z0 + dz * i / n; if (!posts.some(p => Math.hypot(p[0] - x, p[2] - z) < 0.05)) posts.push([x, y, z, turn]); }
  }
  place('fence_bar_unit', bars); place('fence_post', posts);
  { const curves = {}; for (const [name, ...at] of layout.fence_curves || []) (curves[name] ||= []).push(at); for (const name in curves) place(name, curves[name]); }
  place('flood_ground', layout.spots.filter(s => s.id === 'fence' || s.id === 'leda').map(s => [s.pos[0], s.pos[1] - 0.45, s.pos[2], Math.atan2(s.tgt[0] - s.pos[0], s.tgt[2] - s.pos[2])]));
  { const s = layout.spots.find(q => q.id === 'leda'), h = s.pos[1] - 0.5, pole = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.03, h, 10), material('iron_black', 'prop'));   // stand of the floodlight behind Leda
    pole.position.set(s.pos[0] - 0.12, h / 2, s.pos[2]); pole.updateMatrix(); pole.layers.enable(SHADOW_LAYER); root.add(pole); }
  if (opts.extra) for (const [name, list] of Object.entries(opts.extra)) place(name, list);
  for (const [name, list] of Object.entries(opts.bathers)) if (protos[name]) place(name, list.map(([x, z, r, dy = 0, s = 1]) => [x, layout.water_y + dy, z, r, s]));

  root.add(fallenLeaves(layout, opts.extra, material('foliage', 'prop'), !!ld.phone));

  { const g = new THREE.Group(); root.traverse(o => { if (o.isInstancedMesh && /flood_lens/.test(o.material.name)) g.children.push(o); }); const l = lensGlare(g, lighting); if (l) root.add(l); }      // floodlights among the props
  root.traverse(o => { if (o.isMesh) { o.matrixAutoUpdate = false; } });
  // After the start: the rest of the furniture, and the fine ornaments. One can walk around without them for a few seconds.
  // attach: puts what has arrived into the courtyard at once; the page first compiles its shaders.
  const still = g => { g.traverse(o => { if (o.isMesh) o.matrixAutoUpdate = false; }); g.updateMatrixWorld(true); return g; };
  const more = async ({ attach = true } = {}) => { if (!layout.files?.fine) return null; const g = still(building(await ld.glb(layout.files.fine), 40)); if (attach) root.add(g); return g; };
  const things = async ({ attach = true } = {}) => {
    if (layout.files?.propsMore) learn(await ld.glb(layout.files.propsMore)); const list = waiting.splice(0); if (!list.length) return null;
    group = new THREE.Group(); for (const [name, all] of list) protos[name] ? place(name, all) : console.warn('missing prop', name); const g = still(group); group = root; if (attach) root.add(g); return g;
  };
  if (!layout.files?.propsMore) for (const [name] of waiting.splice(0)) console.warn('missing prop', name);
  return { root, material, more, things };
}
// Beyond this distance (metres) a small prop is thinner than a pixel of the mirror image and is left out of it.
const MIRROR_FAR = { fence_bar_unit: 25, fence_post: 40, fence_half: 25, fence_swim_r: 25, fence_swim_l: 25, handrail: 25, slippers: 0, towel: 15, bench_towels: 20, robe_rack: 30 };

// A facade runs around half the courtyard, so as a single mesh it would always be in view. Large meshes are cut into cells of
// 20 to 40 m that share the vertex buffers; each cell is culled on its own and nearer cells are drawn first.
function split(mesh) {
  const g = mesh.geometry, ix = g.index?.array, P = g.attributes.position; if (!ix || ix.length < 3 * 4000) return;
  const n = ix.length / 3, cell = n > 50000 ? 20 : 40, of = new Int32Array(n), cells = new Map(), v = new THREE.Vector3();
  for (let t = 0; t < n; t++) {
    v.fromBufferAttribute(P, ix[t * 3]).applyMatrix4(mesh.matrixWorld);
    const k = Math.floor(v.x / cell) * 64 + Math.floor(v.z / cell); let c = cells.get(k);
    if (!c) cells.set(k, c = { id: cells.size, n: 0, box: new THREE.Box3() });
    of[t] = c.id; c.n += 3;
  }
  if (cells.size < 2) return;
  const list = [...cells.values()]; for (const c of list) { c.ix = new ix.constructor(c.n); c.n = 0; }
  for (let t = 0; t < n; t++) { const c = list[of[t]]; for (let i = 0; i < 3; i++) { const q = ix[t * 3 + i]; c.ix[c.n++] = q; c.box.expandByPoint(v.fromBufferAttribute(P, q)); } }
  for (const c of list) {
    const part = new THREE.BufferGeometry(); for (const k in g.attributes) part.setAttribute(k, g.attributes[k]);
    part.setIndex(new THREE.BufferAttribute(c.ix, 1)); part.boundingBox = c.box; part.boundingSphere = c.box.getBoundingSphere(new THREE.Sphere());
    const o = mesh.clone(false); o.geometry = part; o.matrixWorld.copy(mesh.matrixWorld); mesh.parent.add(o);
  }
  mesh.removeFromParent();
}

// Compressed files store small integers; instanced copies need plain floats so the node's scale can be baked in.
function unpack(src) {
  const g = src.clone();
  for (const k of ['position', 'normal']) { const a = g.attributes[k], f = new Float32Array(a.count * 3);
    for (let i = 0; i < a.count; i++) { f[i * 3] = a.getX(i); f[i * 3 + 1] = a.getY(i); f[i * 3 + 2] = a.getZ(i); }
    g.setAttribute(k, new THREE.BufferAttribute(f, 3)); }
  return g;
}
const nameUp = (o, n) => { for (let p = o; p; p = p.parent) if (p.name === n || p.name?.startsWith(n + '_')) return true; return false; };

// Brown leaves of the plane trees, blown together along walls, pedestals and kerbs. One instanced mesh of small curled blades.
function fallenLeaves(layout, extra, material, few) {
  const outline = [[0, 0], [0.16, 0.05], [0.42, 0.02], [0.30, 0.20], [0.50, 0.36], [0.26, 0.42], [0.20, 0.72], [0, 1]], P = [], C = [], I = [], half = outline.length;
  outline.forEach(([x, y]) => { for (const s of [-1, 0, 1]) { P.push(s * x, 0.10 * Math.abs(s) * x * 2.2 + 0.16 * (y - 0.45) ** 2, y - 0.5); const k = 0.75 + 0.35 * Math.abs(s); C.push(k, k, k); } });
  for (let i = 0; i < half - 1; i++) for (const s of [0, 1]) { const a = i * 3 + s, b = a + 3; I.push(a, b, a + 1, a + 1, b, b + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(P.length / 3 * 2), 2)); g.setIndex(I); g.computeVertexNormals();
  let q = 7; const R = () => { q = (q * 16807) % 2147483647; return q / 2147483647; }, N = () => (R() + R() + R() - 1.5) / 1.5, at = [], put = (x, z, y = 0.004) => at.push([x, y, z]);
  const plan = layout.walk && layout.pools.swim.pts, c = layout.court, ped = layout.statues.slice(0, 2);
  const trees = plan ? layout.trees.concat(layout.conifers || []).map(t => [t.x, 0, t.z, t.r]) : (extra?.tree_bare || []).concat(extra?.conifer || []).map(t => [t[0], 0, t[2], 3.4]);
  for (const [x, , z, r] of trees) for (let i = 0; i < 20 + 9 * r; i++) { const a = R() * 6.283, d = 0.3 + r * 1.1 * R() ** 1.4; put(x + Math.cos(a) * d, z + Math.sin(a) * d); }
  for (const s of ped) for (let i = 0; i < 26; i++) { const a = R() * 6.283, d = (plan ? layout.platform.lip_r + 0.06 : 1.46) + Math.abs(N()) * 0.35; put(s.x + Math.cos(a) * d, s.z + Math.sin(a) * d); }
  for (const [x, , z] of extra?.oleander || []) for (let i = 0; i < 7; i++) put(x + N() * 0.6, z + N() * 0.6);
  let ok;
  if (plan) {                                                              // the true plan: walls = outline of the walkable ground, water = outlines of the pools
    const W = layout.walk, pools = Object.values(layout.pools), P0 = layout.pools.swim.pts;
    for (let i = 0; i < W.length; i++) { const [x0, z0] = W[i], [x1, z1] = W[(i + 1) % W.length], l = Math.hypot(x1 - x0, z1 - z0), nx = -(z1 - z0) / l, nz = (x1 - x0) / l;
      for (let k = 0; k < l * 1.7; k++) { const t = R(), d = 0.12 + Math.abs(N()) * 0.8; put(x0 + (x1 - x0) * t + nx * d, z0 + (z1 - z0) * t + nz * d); } }                  // blown against the walls
    for (const [x, z, r] of layout.fountains || []) for (let i = 0; i < 30; i++) { const a = R() * 6.283, d = r + 0.08 + Math.abs(N()) * 0.45; put(x + Math.cos(a) * d, z + Math.sin(a) * d); }
    for (const [x, z] of layout.showers || []) for (let i = 0; i < 9; i++) { const a = R() * 6.283, d = 0.42 + Math.abs(N()) * 0.6; put(x + Math.cos(a) * d, z + Math.sin(a) * d); }
    for (let i = 0; i < 260; i++) put((R() - 0.5) * 138, (R() - 0.5) * 54);
    const rim = (layout.rim?.coping || 0.68) + (layout.rim?.gutter || 0.85) + 0.05, low = Math.min(...P0.map(p => p[1])), wide = Math.max(...P0.filter(p => p[1] < low + 0.05).map(p => Math.abs(p[0]))) + 1;
    ok = (x, z) => insideOf(W, x, z) && !pools.some(p => { const q = polyEdge(p, x, z); return q.d < (q.kind ? rim : 0.62); }) && !ped.some(s => Math.hypot(x - s.x, z - s.z) < layout.platform.lip_r) && !(layout.fountains || []).some(f => Math.hypot(x - f[0], z - f[1]) < f[2]) && !(Math.abs(x) < wide && z < low + 0.4 && z > low - 2.6);
  } else {
    for (const s of [-1, 1]) for (let i = 0; i < 150; i++) { const a = (R() - 0.5) * 2.7, d = c.R - 0.35 - Math.abs(N()) * 0.9; put(s * (c.cx + Math.cos(a) * d), c.cz + Math.sin(a) * d); }
    for (let i = 0; i < 160; i++) put((R() - 0.5) * 112, (R() - 0.5) * 50);
    const { swim, thermal, leisure } = layout.pools, near = (x, z, p, m) => (x - p.cx) * p.side > -m && Math.hypot(x - p.cx, z - p.cz) < p.r + m;
    ok = (x, z) => { const e = Math.max(Math.abs(x) - 30, 0); return !(x > swim.x0 - 0.6 && x < swim.x1 + 0.6 && Math.abs(z) < 9.65) && !near(x, z, thermal, 1.95) && !near(x, z, leisure, 1.95) && Math.hypot(e, z - 0.5) < 28.4 && !(Math.abs(Math.abs(x) - 28.4) < 1.45 && Math.abs(z) < 1.4) && z > -27.5 && !(z < -13.4 && Math.hypot(x, z + 30) < 17) && !(Math.abs(x) < 14.2 && z < -8.3 && z > -11.8); };
  }
  const list = at.filter(([x, , z]) => ok(x, z)).filter((_, i) => !few || i % 2);
  const m = new THREE.InstancedMesh(g, material, list.length), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(), K = new THREE.Color();
  list.forEach(([x, y, z], i) => { const s = 0.055 + 0.075 * R(); M.compose(new THREE.Vector3(x, y, z), Q.setFromEuler(E.set(N() * 0.35, R() * 6.283, N() * 0.35)), new THREE.Vector3(s * (0.8 + 0.4 * R()), s * (0.6 + R()), s)); m.setMatrixAt(i, M);
    const t = R(); m.setColorAt(i, K.setRGB(0.115 + 0.11 * t, 0.060 + 0.060 * t, 0.024 + 0.014 * t).multiplyScalar(0.55 + 0.7 * R())); });
  m.computeBoundingSphere(); m.name = 'leaves'; m.userData.mirrorFar = 0; return m;
}
