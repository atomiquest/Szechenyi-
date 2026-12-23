// Step 1 of the ray tracing scene (all steps: build.sh): runs the page's own buildWorld() in node, so everything stands exactly where the page
// puts it (statues, lamps, stretched railings, people ...), thins every prototype out, places the copies in world space
// and writes one triangle soup for bvh.c.  usage: node scene.mjs OUTDIR
import fs from 'node:fs';
import { createRequire } from 'node:module';
const R = new URL('../../', import.meta.url).pathname, OUT = process.argv[2] || R + 'build/rt/cache/';
globalThis.self = globalThis;
{ const g = new Proxy({ getImageData: (x, y, w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }) }, { get: (o, k) => o[k] ?? (() => {}), set: () => true }); globalThis.document = { createElement: () => ({ width: 1, height: 1, style: {}, getContext: () => g }) }; }   // a canvas that swallows everything
const sharp = createRequire(R + 'package.json')('sharp');
const THREE = await import(R + 'node_modules/three/build/three.module.js');
const { GLTFLoader } = await import(R + 'node_modules/three/examples/jsm/loaders/GLTFLoader.js');
const { MeshoptDecoder } = await import(R + 'node_modules/three/examples/jsm/libs/meshopt_decoder.module.js');
const { MeshoptSimplifier: S } = await import(R + 'node_modules/meshoptimizer/index.js'); await S.ready;
const { GRID } = await import(R + 'site/js/rt/unpack.js');
const t0 = Date.now(), log = (...a) => console.log(((Date.now() - t0) / 1000).toFixed(1) + 's', ...a);

// ------------------------------------------------------------------ the page's scene graph, without a GPU
const fakeTexture = p => { const t = new THREE.Texture({ width: 1, height: 1 }); t.name = p; return t; };
// Where a prop X has a simpler twin X_rt, the twin takes its place. The page loads the building in two files: from the second one
// (layout.files.fine, carving) only pieces of FINE metres and more are taken, and everything that gives light.
const FINE = +process.env.FINE || 0.8;
function forRays(scene, fine) {
  if (fine) scene.traverse(o => { o.userData.fine = true; });
  for (const o of [...scene.children]) { if (!fine && /_fine(_\d+)?$/.test(o.name)) o.removeFromParent();
    else if (/_rt$/.test(o.name)) { const name = o.name.slice(0, -3); scene.children.find(c => c.name === name)?.removeFromParent(); o.name = name; } }
  return scene;
}
if (process.env.PLAN) globalThis.BATH_PLAN = process.env.PLAN;                                   // PLAN=4: the plan of layout_v4.js
const layout = (await import(R + 'site/js/layout.js')).default, D = await import(R + 'site/js/' + (process.env.DATA || 'scene_data.js')), W = await import(R + 'site/js/world.js');
const PEOPLE_LIST = D.PEOPLE || D.BATHERS, OLD = Object.keys(D.BATHERS).some(k => k.startsWith('bather')) || /buildPeople/.test(String(W.buildWorld));     // does buildWorld() place the people itself?
// The page's own loader (it knows how the models are packed), only the files come from the disk and pictures are left out. ARCH=file.glb: a model that is not in site/assets yet
class NodeLoader extends W.Loader {
  async bytes(p) { const b = fs.readFileSync(R + 'site/' + p); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); }
  async packed(p) { if (!process.env.ARCH || !/arch/.test(p)) return super.packed(p); const b = fs.readFileSync(process.env.ARCH); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); }
  async tex(p) { return fakeTexture(p); }
  async image() { return { width: 1, height: 1 }; }
  async volume() { return new THREE.Data3DTexture(new Uint8Array(4), 1, 1, 1); }
  async glb(p) { return forRays(await super.glb(p), p === layout.files?.fine); }
}
const loader = new NodeLoader({}, null);
const LIGHTS = { uniforms: {}, spots: layout.spots, layout };                                 // stands in for the page's Lighting
const world = await W.buildWorld(loader, LIGHTS, layout, { ground: () => ({}), lightmaps: D.LIGHTMAPS, scans: D.SCANS, bathers: OLD ? D.BATHERS : {}, extra: D.EXTRA });
await world.things?.(); await world.more?.(); const { root } = world;                                                    // what the page loads after the start
{ // The people of people.js. buildWorld() may already have brought them; if not, they are placed here from the same list.
  let there = false; root.traverse(o => { there ||= o.userData.prop === 'person'; }); const list = PEOPLE_LIST;
  if (!there && Object.keys(list).length && fs.existsSync(R + 'site/assets/people.glb.json')) try { const P = await import(R + 'site/js/people.js'), g = await P.buildPeople(loader, LIGHTS, list, layout.water_y); root.add(g.group); } catch (e) { console.warn('no people:', e.message); } }
root.updateMatrixWorld(true); log('world built');

// ------------------------------------------------------------------ what becomes of each part
// err: largest deviation in metres. max: triangles per copy (the error may then grow to 'far'). thin: share of loose leaves to keep (they grow to cover the same area).
const PEOPLE = /^(bather|person|people|guest|man|woman|child|walker|visitor)/;
function rule(prop, mat, label) {
  if (/glass_clear/.test(mat) || label === 'leaves') return null;                           // light passes; dead leaves on the ground do not matter
  if (prop === 'skyline_dome') return null;                                                  // 79 m behind the wing, outside of the grid: only seen directly
  if (!prop) return /^prop/.test(mat) ? { err: 0.004 } : { err: 0.008 };                       // architecture: see pieces()
  if (/^prop:fairy/.test(mat)) return { err: 0, keep: true };
  if (/person_hair/.test(mat)) return null;                                                 // loose locks: a cut-out texture
  if (/person/.test(mat)) return { err: 0.006, max: +process.env.PERSON || 450, far: 0.02 };              // measured: with 450 no more skin lies under the thinned shape than with 800, and the crowd costs what half as many people did
  if (PEOPLE.test(prop)) return /hair/.test(mat) ? { err: 0.008, max: 220, far: 0.03 } : /cloth/.test(mat) ? { err: 0.007, max: 260, far: 0.03 } : { err: 0.006, max: 520, far: 0.02 };
  if (/^scan:/.test(mat)) return { err: 0.005, max: 4600, far: 0.02 };
  if (/statue|venus|triton/.test(prop)) return { err: 0.012, max: 2600, far: 0.03 };           // the rocks they stand on
  switch (prop) {
    case 'lamp': return /glass/.test(mat) ? { err: 0.012, max: 160, far: 0.03 } : /iron/.test(mat) ? { err: 0.008, max: 900, far: 0.03 } : { err: 0.01, max: 160, far: 0.03 };
    case 'urn': return /foliage/.test(mat) ? { err: 0.01, thin: 0.6 } : { err: 0.012, max: 900, far: 0.03 };
    case 'pavilion': return { err: 0.012, max: /iron/.test(mat) ? 1500 : 500, far: 0.03 };
    case 'fence_bar_unit': return { err: 0.006, max: 250, far: 0.012 };
    case 'fence_half': case 'fence_swim_r': case 'fence_swim_l': return { err: 0.006, max: 2000, far: 0.012 };      // whole curves of railing
    case 'lamp_base': return { err: 0.006, max: 300, far: 0.02 };
    case 'whirl_walls': return { err: 0.008, max: 900, far: 0.02 };                                 // two rings of wall in the leisure pool
    case 'fence_post': return { err: 0.006, max: 60, far: 0.015 };
    case 'handrail': return { err: 0.004, max: 220, far: 0.01 };
    case 'oleander': return { err: 0.012, max: 1900, far: 0.03, thin: 0.55 };
    case 'conifer': return /foliage/.test(mat) ? { err: 0.01, thin: 0.35 } : { err: 0.01, max: 60, far: 0.05 };
    case 'tree_bare': return { err: 0.012, max: 3000, far: 0.05, thin: 0.6 };
    case 'robe_rack': return { err: 0.012, max: 500, far: 0.05 };
    case 'wall_lantern': return { err: 0.006, max: 140, far: 0.03 };
    default: return /foliage/.test(mat) ? { err: 0.012, max: 900, far: 0.04 } : /bark/.test(mat) ? { err: 0.012, max: 2200, far: 0.05 } : { err: 0.006, max: 150, far: 0.03 };
  }
}
// Where the visitor can be: the walkable outline and the pools of the plan (plan 1: boxes [x0, z0, x1, z1] and round ends). A piece of
// the building may deviate more the farther it is from there. Rays start 12 mm + 0.12 % of the viewing distance off the drawn surface
// (lift() in rays.glsl.js), so the limit stays below that.
const POLYS = [layout.walk, ...Object.values(layout.pools).map(p => p.pts)].filter(p => p?.length > 2).flatMap(p => [p, p.map(q => [-q[0], q[1]])]);
const DECK = [[-30, -14, 30, 21], [16, -26.5, 30, -14], [-30, -26.5, -16, -14], [11.5, 21, 30, 28], [-30, 21, -11.5, 28]];
const within = (P, x, z) => { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) if ((P[i][1] > z) !== (P[j][1] > z) && x < (P[j][0] - P[i][0]) * (z - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) c = !c; return c; };
const edge = (P, x, z) => { let d = 1e9; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const dx = P[i][0] - P[j][0], dz = P[i][1] - P[j][1], t = Math.min(1, Math.max(0, ((x - P[j][0]) * dx + (z - P[j][1]) * dz) / (dx * dx + dz * dz || 1e-9))); d = Math.min(d, (x - P[j][0] - dx * t) ** 2 + (z - P[j][1] - dz * t) ** 2); } return Math.sqrt(d); };
function onDeck(x, z) { if (POLYS.length) return POLYS.some(P => within(P, x, z)) ? 0 : Math.min(...POLYS.map(P => edge(P, x, z)));
  let d = 1e9; for (const [a, b, c, e] of DECK) d = Math.min(d, Math.hypot(Math.max(a - x, x - c, 0), Math.max(b - z, z - e, 0))); return Math.abs(x) > 30 ? Math.min(d, Math.max(0, Math.hypot(Math.abs(x) - 30, z) - 26.5)) : d; }
const deckCells = new Map(), deckAt = (x, z) => { const k = Math.round(x * 2) * 4096 + Math.round(z * 2); let d = deckCells.get(k); if (d === undefined) deckCells.set(k, d = onDeck(Math.round(x * 2) / 2, Math.round(z * 2) / 2)); return d; };      // half-metre raster: many vertices ask
const deckDistance = (x, y, z) => Math.hypot(deckAt(x, z), Math.max(0, y - 1.9));
const BUDGET = +process.env.BUDGET || 480000;                                                  // triangles of the building after thinning; when it needs more, all limits grow together
let loose = 1;
const LIMITS = [0.008, 0.010, 0.0125, 0.016, 0.020, 0.026, 0.034, 0.045], limit = (d, size) => Math.min(0.045 * loose, loose * (0.0075 + 0.0008 * d) * (size < 1.2 ? 1.5 : 1));
// Connected pieces of a facade (walls, sills, balusters ...), grouped by the error they may have.
function largePieces(ix, pos, min) {
  const n = pos.length / 3, rm = S.generatePositionRemap(pos, 3), par = Int32Array.from({ length: n }, (_, i) => i), find = a => { while (par[a] !== a) a = par[a] = par[par[a]]; return a; };
  for (let t = 0; t < ix.length; t += 3) { const a = find(rm[ix[t]]); par[find(rm[ix[t + 1]])] = a; par[find(rm[ix[t + 2]])] = a; }
  const box = new Map(); for (const i of ix) { const c = find(rm[i]); let b = box.get(c); if (!b) box.set(c, b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]); for (let j = 0; j < 3; j++) { const x = pos[i * 3 + j]; if (x < b[j]) b[j] = x; if (x > b[j + 3]) b[j + 3] = x; } }
  return ix.filter((_, k) => { const b = box.get(find(rm[ix[k - k % 3]])); return Math.max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) >= min; });
}
const LIT = /glass|flood/, carving = (p, ix, pos) => p.fine && !LIT.test(p.name) ? largePieces(ix, pos, FINE) : ix;
function pieces(ix, pos) {
  const n = pos.length / 3, rm = S.generatePositionRemap(pos, 3), par = Int32Array.from({ length: n }, (_, i) => i), find = a => { while (par[a] !== a) a = par[a] = par[par[a]]; return a; };
  for (let t = 0; t < ix.length; t += 3) { const a = find(rm[ix[t]]); par[find(rm[ix[t + 1]])] = a; par[find(rm[ix[t + 2]])] = a; }
  const box = new Map(), of = i => find(rm[i]), groups = LIMITS.map(() => []);
  for (const i of ix) { const c = of(i); let b = box.get(c); if (!b) box.set(c, b = { d: 1e9, lo: [1e9, 1e9, 1e9], hi: [-1e9, -1e9, -1e9] }); const x = pos[i * 3], y = pos[i * 3 + 1], z = pos[i * 3 + 2]; b.d = Math.min(b.d, deckDistance(x, y, z)); for (let j = 0; j < 3; j++) { b.lo[j] = Math.min(b.lo[j], pos[i * 3 + j]); b.hi[j] = Math.max(b.hi[j], pos[i * 3 + j]); } }
  for (const b of box.values()) { const e = limit(b.d, Math.max(b.hi[0] - b.lo[0], b.hi[1] - b.lo[1], b.hi[2] - b.lo[2])); let k = 0; while (k < LIMITS.length - 1 && LIMITS[k + 1] * loose <= e) k++; b.g = groups[k]; }
  for (let t = 0; t < ix.length; t += 3) box.get(of(ix[t])).g.push(ix[t], ix[t + 1], ix[t + 2]);
  return groups;
}

// ------------------------------------------------------------------ prototypes: one per vertex buffer and material
const protos = new Map(), M = new THREE.Matrix4(), v = new THREE.Vector3(), n3 = new THREE.Matrix3();
root.traverse(o => {
  if (!o.isMesh || o.isInstancedMesh && !o.count) return;                                       // (people: detail levels that are filled later; the shape that throws the shadow holds everybody)
  const m = o.material, ao = m.aoMap?.name || '', name = m.name || (/statues\/(\w+)_ao/.test(ao) ? 'scan:' + /statues\/(\w+)_ao/.exec(ao)[1] : 'prop:unknown');
  const id = o.geometry.attributes.position.uuid ?? (o.geometry.attributes.position.uuid = THREE.MathUtils.generateUUID()), key = id + name;
  let p = protos.get(key);
  if (!p) protos.set(key, p = { name, prop: o.userData.prop || '', label: o.userData.prop || o.name, geo: o.geometry, index: [], mats: [], first: null, fine: !!o.userData.fine });
  const mats = []; if (o.isInstancedMesh) for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, M); mats.push(M.clone().premultiply(o.matrixWorld)); } else mats.push(o.matrixWorld.clone());
  const ix = o.geometry.index ? o.geometry.index.array : Uint32Array.from({ length: o.geometry.attributes.position.count }, (_, i) => i);
  if (!p.first) { p.first = ix; p.index.push(ix); p.mats = mats; }
  else if (o.isInstancedMesh || p.prop) { p.mats.push(...mats); if (ix !== p.first && ix.length !== p.first.length) console.warn('different index for', p.label); }   // more copies of the same thing
  else p.index.push(ix);                                                                        // cells of one facade that share a vertex buffer
});
log('prototypes', protos.size);

// ------------------------------------------------------------------ thinning
const pictures = {}, linear = x => x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
async function picture(file) { return pictures[file] ??= await sharp(R + 'site/' + file).blur(3).raw().toBuffer({ resolveWithObject: true }); }
const rnd = (() => { let s = 12345; return () => (s = Math.imul(s ^ s >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0, (s >>> 0) / 4294967296); })();

const names = [], rows = [], GAP = process.env.GAP ? [] : null, labels = [];                     // GAP=1: also writes points of the drawn surfaces, to measure how far the thinned ones are off
function sample(ix, pos, nor, Mx, label) {
  const li = labels.push(label) - 1, a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), N = new THREE.Matrix3().getNormalMatrix(Mx), ar = []; let sum = 0;
  for (let t = 0; t < ix.length; t += 3) { a.fromArray(pos, ix[t] * 3); b.fromArray(pos, ix[t + 1] * 3); c.fromArray(pos, ix[t + 2] * 3); ar.push(sum += b.sub(a).cross(c.sub(a)).length() / 2); }
  const n = Math.min(60000, Math.max(3000, sum * 60 | 0)); let t = 0;
  for (let i = 0; i < n; i++) { const x = (i + rnd()) / n * sum; while (ar[t] < x && t < ar.length - 1) t++; let u = rnd(), v = rnd(); if (u + v > 1) { u = 1 - u; v = 1 - v; }
    a.fromArray(pos, ix[t * 3] * 3); b.fromArray(pos, ix[t * 3 + 1] * 3).sub(a); c.fromArray(pos, ix[t * 3 + 2] * 3).sub(a); const g = b.clone().cross(c).normalize(); a.addScaledVector(b, u).addScaledVector(c, v).applyMatrix4(Mx); g.applyMatrix3(N).normalize(); GAP.push(a.x, a.y, a.z, g.x, g.y, g.z, li); }
}
const V = { pos: [], nor: [], uv: [], ext: [] }, T = { ix: [], mat: [] };                         // vertices: grid position, normal, uv in metres, lightmap uv or colour
let nv = 0;
{ // how much looser must the limits be? A quick look at the largest parts of the building
  const big = [...protos.values()].filter(p => !p.prop && p.geo.attributes.uv1).map(p => ({ p, n: p.index.reduce((a, b) => a + b.length, 0) / 3 })).sort((a, b) => b.n - a.n), all = big.reduce((a, b) => a + b.n, 0), some = []; let part = 0; for (const b of big) { if (part > all * 0.6) break; some.push(b.p); part += b.n; }
  if (!all) throw new Error('no building with lightmap coordinates in the scene: ' + [...protos.values()].slice(0, 6).map(p => `${p.label} ${p.name} [${Object.keys(p.geo.attributes)}]`).join('; '));
  const cases = some.map(p => { const P = p.geo.attributes.position, pos = new Float32Array(P.count * 3), ix = new Uint32Array(p.index.reduce((a, b) => a + b.length, 0)); let o = 0; for (const i of p.index) { ix.set(i, o); o += i.length; } for (let i = 0; i < P.count; i++) v.fromBufferAttribute(P, i).applyMatrix4(p.mats[0]).toArray(pos, i * 3); return [carving(p, ix, pos), pos]; });
  for (;;) { let n = 0; for (const [ix, pos] of cases) pieces(ix, pos).forEach((g, k) => { if (g.length) n += S.simplify(new Uint32Array(g), pos, 3, 0, LIMITS[k] * loose, ['ErrorAbsolute', 'Sparse'])[0].length / 3; });
    const guess = Math.round(n * all / part); log('building: limits x', loose.toFixed(2), 'give about', guess, 'of', all, 'triangles'); if (!(guess > BUDGET) || loose > 3) break; loose *= Math.min(1.6, Math.max(1.15, Math.sqrt(guess / BUDGET) * 1.1)); }
}
for (const p of protos.values()) {
  const r = rule(p.prop, p.name, p.label), g = p.geo, P = g.attributes.position, N = g.attributes.normal, n = P.count; if (!r) continue;
  let ix = new Uint32Array(p.index.reduce((a, b) => a + b.length, 0)); { let o = 0; for (const i of p.index) { ix.set(i, o); o += i.length; } }
  const raw = ix.length / 3, arch = !p.prop && g.attributes.uv1, m0 = p.mats[0], scale0 = arch ? m0 : new THREE.Matrix4();   // the architecture stands where its node says; props are thinned in their own space
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3); n3.getNormalMatrix(scale0);
  for (let i = 0; i < n; i++) { v.fromBufferAttribute(P, i).applyMatrix4(scale0).toArray(pos, i * 3); v.fromBufferAttribute(N, i).applyMatrix3(n3).normalize().toArray(nor, i * 3); }
  if (arch) ix = carving(p, ix, pos);
  // gutter bars, 9 mm high: gone. Only the long channel edges stay.
  if (p.name === 'ground:iron_black') ix = ix.filter((_, i) => { const t = i - i % 3, d = (a, b) => Math.hypot(pos[ix[a] * 3] - pos[ix[b] * 3], pos[ix[a] * 3 + 2] - pos[ix[b] * 3 + 2]); return Math.max(d(t, t + 1), d(t + 1, t + 2), d(t, t + 2)) > 0.6; });
  if (GAP && !r.thin) sample(ix, pos, nor, arch ? new THREE.Matrix4() : p.mats[0], (p.prop || 'arch') + ' ' + p.name);
  if (r.thin) ix = thinLeaves(ix, pos, r.thin);
  if (!r.keep) {
    const f = arch ? ['ErrorAbsolute'] : ['ErrorAbsolute', 'Permissive', 'Prune'], go = (i, e, max = 0, more = []) => S.simplify(i, pos, 3, max * 3, e, [...f, ...more])[0];
    if (arch) { const q = pieces(ix, pos).map((g, k) => g.length ? go(new Uint32Array(g), LIMITS[k] * loose, 0, ['Sparse']) : []); ix = new Uint32Array(q.reduce((a, b) => a + b.length, 0)); let o = 0; for (const g of q) { ix.set(g, o); o += g.length; } }
    else { ix = go(ix, r.err); if (r.max && ix.length / 3 > r.max) ix = go(ix, r.far, r.max); if (r.max && ix.length / 3 > r.max * 1.25) ix = thinLeaves(ix, pos, r.max * 3 / ix.length); }     // leaves cannot be merged, only left out
  }
  // attributes
  const uv = g.attributes.uv, uv1 = g.attributes.uv1, col = g.attributes.color, scan = p.name.startsWith('scan:'), person = p.name === 'prop:person_skin' ? await picture('tex/people_a.webp') : null;
  const mat = matId(p.name), used = new Map(), one = [];
  for (const i of ix) if (!used.has(i)) { used.set(i, one.length); one.push(i); }
  for (const Mx of arch ? [new THREE.Matrix4()] : p.mats) {
    const base = nv; n3.getNormalMatrix(Mx);
    for (const i of one) {
      v.fromArray(pos, i * 3).applyMatrix4(Mx); V.pos.push(Math.round((v.x - GRID.min[0]) / GRID.unit), Math.round((v.y - GRID.min[1]) / GRID.unit), Math.round((v.z - GRID.min[2]) / GRID.unit));
      v.fromArray(nor, i * 3).applyMatrix3(n3).normalize(); V.nor.push(v.x, v.y, v.z);
      if (arch) V.uv.push(0, 0); else if (scan || person) V.uv.push(...[uv.getX(i), uv.getY(i)].map(x => (x - Math.floor(x)) * 65535 / 256 - 128)); else V.uv.push(uv ? uv.getX(i) : 0, uv ? uv.getY(i) : 0);
      if (arch) V.ext.push(Math.round(Math.min(Math.max(uv1.getX(i), 0), 1) * 65535) | Math.round(Math.min(Math.max(uv1.getY(i), 0), 1) * 65535) << 16);
      else { let c = col ? [col.getX(i), col.getY(i), col.getZ(i)] : [1, 1, 1];
        if (person) { const w = person.info.width, h = person.info.height, k = (Math.min(h - 1, Math.max(0, uv.getY(i)) * h | 0) * w + Math.min(w - 1, Math.max(0, uv.getX(i)) * w | 0)) * person.info.channels; c = c.map((x, j) => x * linear(person.data[k + j] / 255)); }
        const q = c.map(x => Math.round(Math.sqrt(Math.min(Math.max(x, 0), 1)) * 255)); V.ext.push(q[0] | q[1] << 8 | q[2] << 16 | 255 << 24); }
      nv++;
    }
    const flip = Mx.determinant() < 0;
    for (let t = 0; t < ix.length; t += 3) { const a = base + used.get(ix[t]), b = base + used.get(ix[t + 1]), c = base + used.get(ix[t + 2]); flip ? T.ix.push(a, c, b) : T.ix.push(a, b, c); T.mat.push(mat); }
  }
  const c = arch ? 1 : p.mats.length; rows.push([(p.prop || 'arch') + ' ' + p.name, raw, ix.length / 3, c, ix.length / 3 * c]);
}
function matId(k) { let i = names.indexOf(k); if (i < 0) i = names.push(k) - 1; return i; }

// Loose leaves (connected pieces): keep a share of them, enlarged so that the plant stays as dense.
function thinLeaves(ix, pos, keep) {
  const n = pos.length / 3, rm = S.generatePositionRemap(pos, 3), par = Int32Array.from({ length: n }, (_, i) => i), find = a => { while (par[a] !== a) a = par[a] = par[par[a]]; return a; };
  for (let t = 0; t < ix.length; t += 3) { const a = find(rm[ix[t]]); par[find(rm[ix[t + 1]])] = a; par[find(rm[ix[t + 2]])] = a; }
  const pick = new Map(), out = [], done = new Uint8Array(n), k = 1 / Math.sqrt(keep);
  for (const i of ix) { const c = find(rm[i]); let e = pick.get(c); if (!e) pick.set(c, e = { on: rnd() < keep, s: [0, 0, 0], n: 0 }); for (let j = 0; j < 3; j++) e.s[j] += pos[i * 3 + j]; e.n++; }
  if (pick.size < 40) return ix;
  for (let t = 0; t < ix.length; t += 3) { const e = pick.get(find(rm[ix[t]])); if (e.on) out.push(ix[t], ix[t + 1], ix[t + 2]); }
  for (const i of out) if (!done[i]) { done[i] = 1; const e = pick.get(find(rm[i])); for (let j = 0; j < 3; j++) { const c = e.s[j] / e.n; pos[i * 3 + j] = c + (pos[i * 3 + j] - c) * k; } }
  return new Uint32Array(out);
}
log('thinned', T.mat.length, 'triangles', nv, 'vertices');

// ------------------------------------------------------------------ no edge longer than the triangle record can hold
// Every long edge is cut at the same grid point whichever triangle it belongs to, so no gap opens.
{ const X = V.pos, cut = new Map(), LIM = GRID.edge, ix = [], mt = []; const todo = [];
  for (let t = 0; t < T.mat.length; t++) { todo.push([T.ix[t * 3], T.ix[t * 3 + 1], T.ix[t * 3 + 2]]);
    while (todo.length) { const q = todo.pop(); let k = -1, best = LIM * LIM;
      for (let i = 0; i < 3; i++) { const a = q[i] * 3, b = q[(i + 1) % 3] * 3, l = (X[a] - X[b]) ** 2 + (X[a + 1] - X[b + 1]) ** 2 + (X[a + 2] - X[b + 2]) ** 2; if (l > best) { best = l; k = i; } }
      if (k < 0) { ix.push(...q); mt.push(T.mat[t]); continue; }
      const a = q[k], b = q[(k + 1) % 3], c = q[(k + 2) % 3], key = Math.min(a, b) * 4194304 + Math.max(a, b); let m = cut.get(key);
      if (m === undefined) { cut.set(key, m = nv++); for (let j = 0; j < 3; j++) { X.push(X[a * 3 + j] + X[b * 3 + j] >> 1); V.nor.push((V.nor[a * 3 + j] + V.nor[b * 3 + j]) / 2); }
        for (let j = 0; j < 2; j++) V.uv.push((V.uv[a * 2 + j] + V.uv[b * 2 + j]) / 2);
        const e = V.ext[a], g = V.ext[b]; V.ext.push(names[T.mat[t]].startsWith('prop') || names[T.mat[t]].startsWith('scan') ? e : ((e & 65535) + (g & 65535) >> 1) | ((e >>> 16) + (g >>> 16) >> 1) << 16); }
      todo.push([a, m, c], [m, b, c]); } }
  T.ix = ix; T.mat = mt; }
log('after cutting long edges', T.mat.length, 'triangles');

// ------------------------------------------------------------------ pack vertices, merge equal ones, drop empty triangles
const oct = (x, y, z) => { const l = 1 / (Math.abs(x) + Math.abs(y) + Math.abs(z) || 1); x *= l; y *= l; z *= l; if (z < 0) { const a = (1 - Math.abs(y)) * (x < 0 ? -1 : 1), b = (1 - Math.abs(x)) * (y < 0 ? -1 : 1); x = a; y = b; } const q = s => Math.round((s * 0.5 + 0.5) * 254) & 255; return q(x) | q(y) << 8; };
const mv = new Uint8Array(nv); for (let t = 0; t < T.mat.length; t++) for (let k = 0; k < 3; k++) mv[T.ix[t * 3 + k]] = T.mat[t];
const Vp = new Uint16Array(nv * 8), hash = new Map(), rm = new Uint32Array(nv); let m = 0, clipped = 0;
for (let i = 0; i < nv; i++) {
  const o = m * 8; for (let j = 0; j < 3; j++) { const x = V.pos[i * 3 + j]; if (x < 0 || x > 65535) clipped++; Vp[o + j] = Math.min(Math.max(x, 0), 65535); }
  Vp[o + 3] = oct(V.nor[i * 3], V.nor[i * 3 + 1], V.nor[i * 3 + 2]);
  for (let j = 0; j < 2; j++) Vp[o + 4 + j] = Math.min(65535, Math.max(0, Math.round((V.uv[i * 2 + j] + 128) * 256)));
  Vp[o + 6] = V.ext[i] & 65535; Vp[o + 7] = V.ext[i] >>> 16;
  const k = String.fromCharCode(...Vp.subarray(o, o + 8), mv[i]); let q = hash.get(k); if (q === undefined) { hash.set(k, q = m++); } rm[i] = q;
}
const ti = [], tm = [];
for (let t = 0; t < T.mat.length; t++) { const a = rm[T.ix[t * 3]], b = rm[T.ix[t * 3 + 1]], c = rm[T.ix[t * 3 + 2]], p = [a, b, c].map(i => [Vp[i * 8], Vp[i * 8 + 1], Vp[i * 8 + 2]]);
  const e = p[1].map((x, j) => x - p[0][j]), f = p[2].map((x, j) => x - p[0][j]), n = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]];
  if (n[0] || n[1] || n[2]) { ti.push(a, b, c); tm.push(T.mat[t]); } }
if (clipped) console.warn('OUTSIDE THE GRID:', clipped, 'coordinates');

fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(OUT + 'soup.bin', Buffer.concat([Buffer.from(new Uint32Array([m, tm.length]).buffer), Buffer.from(Vp.buffer, 0, m * 16), Buffer.from(new Uint32Array(ti).buffer), Buffer.from(new Uint8Array(tm).buffer)]));
if (GAP) { fs.writeFileSync(OUT + 'gap.bin', Buffer.from(new Float32Array(GAP).buffer)); fs.writeFileSync(OUT + 'gap.txt', labels.join('\n')); }
fs.writeFileSync(OUT + 'soup.json', JSON.stringify({ materials: names }));
// for bvh.c and trace.c: grid and water level, random points in the open air (culling), view points, floodlights
{ const air = [], lim = 75; while (air.length < 3 * 32768) { const x = (rnd() - 0.5) * 2 * lim, z = (rnd() - 0.5) * 80; if (deckAt(x, z) === 0) air.push(x, -0.1 + 12.1 * rnd() * rnd(), z); }
  const eyes = D.VIEWS.map(v => [...v.pos, ...v.look]), sp = layout.spots.map(s => [...s.pos, ...s.tgt, s.half, s.near, s.far]);
  fs.writeFileSync(OUT + 'place.bin', Buffer.from(new Float32Array([...GRID.min, GRID.unit, layout.water_y, eyes.length, sp.length, air.length / 3, ...eyes.flat(), ...sp.flat(), ...air]).buffer)); }
rows.sort((a, b) => b[4] - a[4]); if (process.env.VERBOSE) for (const r of rows) console.log(r[0].padEnd(44), String(r[1]).padStart(7), '->', String(r[2]).padStart(7), 'x', String(r[3]).padStart(3), '=', String(r[4]).padStart(7));
const by = {}; for (const r of rows) { const k = r[0].split(' ')[0]; by[k] = (by[k] || 0) + r[4]; } log(JSON.stringify(by));
log('written', tm.length, 'triangles', m, 'vertices', names.length, 'materials');
