// Scene for the light bake. Runs the page's own buildWorld() in node (idea: build/rt/scene.mjs), so the bake sees exactly what the page
// draws: models, lightmap UVs, props, placements. usage: node export.mjs SITE OUTDIR  (SITE = folder with js/ and assets/)
// Writes OUTDIR/scene.bin (float32 / uint32 arrays) and OUTDIR/scene.json: { layout, lights, parts: [{ name, prop, vertices, index, uv1, mats }] }.
import fs from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const R = new URL('../../', import.meta.url).pathname, SITE = path.resolve(process.argv[2] || R + 'site') + '/', OUT = path.resolve(process.argv[3] || '/tmp/light/cache') + '/';
globalThis.self = globalThis; if (process.env.PLAN) globalThis.BATH_PLAN = process.env.PLAN;      // PLAN=4: the plan that layout.js shall choose
{ const g = new Proxy({ getImageData: (x, y, w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }) }, { get: (o, k) => o[k] ?? (() => {}), set: () => true });
  globalThis.document = { createElement: () => ({ width: 1, height: 1, getContext: () => g }), createElementNS: () => ({ style: {} }) }; }
const THREE = await import(R + 'node_modules/three/build/three.module.js'), { GLTFLoader } = await import(R + 'node_modules/three/examples/jsm/loaders/GLTFLoader.js'), { MeshoptDecoder } = await import(R + 'node_modules/three/examples/jsm/libs/meshopt_decoder.module.js');
const get = f => import(pathToFileURL(SITE + 'js/' + f));
const bytes = p => { const b = Buffer.from(JSON.parse(fs.readFileSync(SITE + p, 'utf8')).data, 'base64'); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); };
const raw = p => (b => b.buffer.slice(b.byteOffset, b.byteOffset + b.length))(fs.readFileSync(p)), PROPS = process.env.PROPS || '';      // PROPS=file.glb: all furniture from the modellers' file, before it is packed
const loader = { tex: async p => { const t = new THREE.Texture({ width: 1, height: 1 }); t.name = p; return t; }, volume: async () => new THREE.Data3DTexture(new Uint8Array(4), 1, 1, 1), packed: async p => bytes(p), bytes: async p => bytes(p),
  glb: async p => { const l = new GLTFLoader(), f = layout.files || {}; l.setMeshoptDecoder(MeshoptDecoder); if (PROPS && p === f.propsMore) return new THREE.Group(); if (PROPS && p === f.props) return (await l.parseAsync(raw(PROPS), '')).scene; return (await l.parseAsync(p === MODEL && RAW ? raw(RAW) : bytes(p), '')).scene; } };
const layout = (await get('layout.js')).default, D = await get('scene_data.js'), W = await get('world.js'), { localLights, allLights } = await get('local_lights.js');
// The page's copy of the model may lack the lightmap UVs or hold back its fine parts; the raw file of the modellers has everything.
const MODEL = layout.files?.arch || 'assets/arch.glb.json', RAW = process.env.ARCH ?? (process.env.PLAN === '4' && fs.existsSync(R + 'build/bake/arch_raw.glb') ? R + 'build/bake/arch_raw.glb' : '');
const world = await W.buildWorld(loader, { uniforms: {}, spots: layout.spots, layout }, layout, { ground: () => ({}), lightmaps: { ground: 'lm/ground', walls: 'lm/walls', scale: 8 }, scans: D.SCANS, bathers: D.BATHERS ?? {}, extra: D.EXTRA }), root = world.root;
await world.things?.();                       // the furniture that the page loads after its start
root.updateMatrixWorld(true);
const bin = [], parts = []; let at = 0; const put = a => { const o = at / 4; bin.push(Buffer.from(a.buffer, a.byteOffset, a.byteLength)); at += a.byteLength; return o; };
const seen = new Map(), v = new THREE.Vector3(), M = new THREE.Matrix4(), n3 = new THREE.Matrix3();
root.traverse(o => {
  if (!o.isMesh || (o.isInstancedMesh && !o.count)) return;
  const m = o.material, g = o.geometry, P = g.attributes.position, N = g.attributes.normal, U = g.attributes.uv1, n = P.count, world = !!U && !o.isInstancedMesh;
  const mats = []; if (o.isInstancedMesh) for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, M); mats.push([...M.clone().premultiply(o.matrixWorld).elements]); } else mats.push([...o.matrixWorld.elements]);
  // cells of one facade share their vertices: these are written once
  const key = P.data?.uuid ?? P.uuid ?? (P.uuid = THREE.MathUtils.generateUUID()); let s = seen.get(key + (P.offset ?? 0));
  if (!s) {
    const p = new Float32Array(n * 3), q = new Float32Array(n * 3), u = U ? new Float32Array(n * 2) : null; n3.getNormalMatrix(o.matrixWorld);
    for (let i = 0; i < n; i++) { v.fromBufferAttribute(P, i); if (world) v.applyMatrix4(o.matrixWorld); v.toArray(p, i * 3); v.fromBufferAttribute(N, i); if (world) v.applyMatrix3(n3); v.normalize().toArray(q, i * 3); if (u) { u[i * 2] = U.getX(i); u[i * 2 + 1] = U.getY(i); } }
    seen.set(key + (P.offset ?? 0), s = { n, pos: put(p), nor: put(q), uv1: u ? put(u) : -1 });
  }
  const ix = Uint32Array.from(g.index ? g.index.array : { length: n }, (x, i) => g.index ? x : i);
  parts.push({ name: m.name || 'prop:marble', prop: o.userData.prop || '', world, map: m.lightMap?.name || '', two: m.side === THREE.DoubleSide, albedo: m.map?.name || '', color: m.color ? m.color.toArray() : [1, 1, 1], ...s, ix: put(ix), ni: ix.length, mats: world ? [] : mats });
});
fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(OUT + 'scene.bin', Buffer.concat(bin)); fs.writeFileSync(OUT + 'scene.json', JSON.stringify({ layout, lights: (allLights || localLights)(layout, root), parts }));
const c = {}; for (const p of parts) { const k = (p.prop || 'arch') + '|' + p.name; c[k] = (c[k] || 0) + p.ni / 3 * Math.max(1, p.mats.length); } if (process.env.VERBOSE) console.log(c); console.log(parts.length, 'parts', Object.values(c).reduce((a, b) => a + b, 0), 'triangles');
