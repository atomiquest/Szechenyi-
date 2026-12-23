// Everything that the page draws from its model files, in world space, for coplanar.py: runs the page's own buildWorld() in node (as build/bake/export.mjs does),
// with the packed files of SITE/assets as the browser gets them (positions quantised), furniture and fine ornaments included, every copy of a prop at its place.
//   node coplanar_scene.mjs SITE OUTDIR [phone]        phone: the light files assets/ph_* that phones load
// Writes OUTDIR/scene.bin (float32 positions, uint32 indices) and OUTDIR/scene.json { layout, parts: [{ node, prop, mat, two, pos, n, ix, ni, mats }] }.
import fs from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const R = new URL('../../', import.meta.url).pathname, SITE = path.resolve(process.argv[2] || R + 'site') + '/', OUT = path.resolve(process.argv[3] || '/tmp/coplanar') + '/', PHONE = process.argv[4] === 'phone';
globalThis.self = globalThis; globalThis.BATH_PLAN = process.env.PLAN || '4';
{ const g = new Proxy({ getImageData: (x, y, w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }) }, { get: (o, k) => o[k] ?? (() => {}), set: () => true });
  globalThis.document = { createElement: () => ({ width: 1, height: 1, getContext: () => g }), createElementNS: () => ({ style: {} }) }; }
const THREE = await import(R + 'node_modules/three/build/three.module.js'), { GLTFLoader } = await import(R + 'node_modules/three/examples/jsm/loaders/GLTFLoader.js'), { MeshoptDecoder } = await import(R + 'node_modules/three/examples/jsm/libs/meshopt_decoder.module.js');
const get = f => import(pathToFileURL(SITE + 'js/' + f));
const light = p => { const q = p.replace(/([^/]+)$/, 'ph_$1'); return PHONE && fs.existsSync(SITE + q) ? q : p; }, used = [];
const bytes = p => { p = light(p); used.push(p); const b = Buffer.from(JSON.parse(fs.readFileSync(SITE + p, 'utf8')).data, 'base64'); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); };
const loader = { phone: PHONE ? {} : null, tex: async p => { const t = new THREE.Texture({ width: 1, height: 1 }); t.name = p; return t; }, volume: async () => new THREE.Data3DTexture(new Uint8Array(4), 1, 1, 1), packed: async p => bytes(p), bytes: async p => bytes(p),
  glb: async p => { const l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder); return (await l.parseAsync(bytes(p), '')).scene; } };
const layout = (await get('layout.js')).default, D = await get('scene_data.js'), W = await get('world.js');
const world = await W.buildWorld(loader, { uniforms: {}, spots: layout.spots, layout }, layout, { ground: () => ({}), lightmaps: { ground: 'lm/ground', walls: 'lm/walls', scale: 8 }, scans: D.SCANS, bathers: {}, extra: D.EXTRA }), root = world.root;
await world.things?.(); await world.more?.(); root.updateMatrixWorld(true);
const bin = [], parts = []; let at = 0; const put = a => { const o = at / 4; bin.push(Buffer.from(a.buffer, a.byteOffset, a.byteLength)); at += a.byteLength; return o; };
const seen = new Map(), v = new THREE.Vector3(), M = new THREE.Matrix4();
const nodeOf = o => { const n = []; for (let p = o; p && p !== root; p = p.parent) if (p.name) n.push(p.name); return n.reverse().join('/'); };
root.traverse(o => {
  if (!o.isMesh || (o.isInstancedMesh && !o.count)) return;
  const m = o.material, g = o.geometry, P = g.attributes.position, n = P.count, inst = o.isInstancedMesh;
  const mats = []; if (inst) for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, M); mats.push([...M.clone().premultiply(o.matrixWorld).elements]); }
  const key = (P.data?.uuid ?? P.uuid ?? (P.uuid = THREE.MathUtils.generateUUID())) + (P.offset ?? 0) + (inst ? 'i' : 'w'); let s = seen.get(key);
  if (!s) { const p = new Float32Array(n * 3); for (let i = 0; i < n; i++) { v.fromBufferAttribute(P, i); if (!inst) v.applyMatrix4(o.matrixWorld); v.toArray(p, i * 3); } seen.set(key, s = { n, pos: put(p) }); }
  const ix = Uint32Array.from(g.index ? g.index.array : { length: n }, (x, i) => g.index ? x : i);
  parts.push({ node: nodeOf(o), prop: o.userData.prop || '', mat: (m.name || 'marble_scan').replace(/^(walls|ground|prop):/, ''), kind: (m.name || '').split(':')[0], two: m.side === THREE.DoubleSide, clear: !!m.transparent, ...s, ix: put(ix), ni: ix.length, mats });
});
fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(OUT + 'scene.bin', Buffer.concat(bin)); fs.writeFileSync(OUT + 'scene.json', JSON.stringify({ layout, files: [...new Set(used)], parts }));
console.log(parts.length, 'parts,', parts.reduce((a, p) => a + p.ni / 3 * Math.max(1, p.mats.length), 0), 'triangles, files:', [...new Set(used)].join(' '));
