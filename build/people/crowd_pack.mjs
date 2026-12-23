// node crowd_pack.mjs OLD.glb NEW.glb OUT.glb [drop,drop]   joins the figures of pack.py and crowd_build.py in one model, leaves some out, and
// thins the simple shapes (_lod1: far away, and shadows) to FAR triangles each. The simple shapes shed evenly in all their parts, eyes excepted.
import { NodeIO } from '@gltf-transform/core'; import { mergeDocuments, unpartition, prune } from '@gltf-transform/functions'; import { MeshoptSimplifier as S } from 'meshoptimizer';
await S.ready; S.useExperimentalFeatures = true;
const [, , A, B, OUT, DROP = ''] = process.argv, FAR = +process.env.FAR || 900, io = new NodeIO(), d = await io.read(A), e = await io.read(B), out = new Set(DROP.split(',').filter(Boolean).flatMap(n => [n, n + '_lod1']));
const fresh = new Set(e.getRoot().listNodes().map(n => n.getName())); for (const n of d.getRoot().listNodes()) if (out.has(n.getName()) || fresh.has(n.getName())) { n.getMesh()?.dispose(); n.dispose(); }
mergeDocuments(d, e); const R = d.getRoot(), scene = R.listScenes()[0]; for (const s of R.listScenes().slice(1)) { for (const n of s.listChildren()) scene.addChild(n); s.dispose(); }
const mats = new Map(); for (const m of R.listMaterials()) { const k = mats.get(m.getName()); if (!k) { mats.set(m.getName(), m); continue; } for (const h of R.listMeshes()) for (const p of h.listPrimitives()) if (p.getMaterial() === m) p.setMaterial(k); m.dispose(); }
const size = {};
for (const n of R.listNodes()) {
  const P = n.getMesh()?.listPrimitives() || [], tri = p => p.getIndices().getCount() / 3; let sum = P.reduce((a, p) => a + tri(p), 0);
  if (/_lod1$/.test(n.getName()) && sum > FAR) {
    const eyes = P.filter(p => /eye|glow/.test(p.getMaterial().getName())), rest = P.filter(p => !eyes.includes(p)), fixed = eyes.reduce((a, p) => a + tri(p), 0), k = (FAR - fixed) / (sum - fixed);
    for (const p of rest) {
      const a = s => p.getAttribute(s), pos = a('POSITION').getArray(), nor = a('NORMAL').getArray(), uv = a('TEXCOORD_0').getArray(), u2 = a('TEXCOORD_1').getArray(), m = pos.length / 3, F = new Float32Array(m * 7), ix = Uint32Array.from(p.getIndices().getArray());
      for (let i = 0; i < m; i++) F.set([nor[i * 3], nor[i * 3 + 1], nor[i * 3 + 2], uv[i * 2] * 5, uv[i * 2 + 1] * 5.3, u2[i * 2], u2[i * 2 + 1]], i * 7);
      const [q] = S.simplifyWithAttributes(ix, pos, 3, F, 7, [0.02, 0.02, 0.02, 0.3, 0.3, 0.05, 0.05], null, Math.floor(ix.length / 3 * k) * 3, 1, ['Prune']), [map, used] = S.compactMesh(q), buf = R.listBuffers()[0];
      for (const s of p.listSemantics()) { const c = a(s), w = c.getElementSize(), src = c.getArray(), dst = new src.constructor(used * w); for (let i = 0; i < m; i++) if (map[i] !== 0xffffffff) for (let j = 0; j < w; j++) dst[map[i] * w + j] = src[i * w + j]; p.setAttribute(s, d.createAccessor().setType(c.getType()).setNormalized(c.getNormalized()).setArray(dst).setBuffer(buf)); }
      p.setIndices(d.createAccessor().setType('SCALAR').setArray(Uint16Array.from(q)).setBuffer(buf));
    }
    sum = P.reduce((a, p) => a + tri(p), 0);
  }
  size[n.getName()] = sum;
}
await d.transform(prune({ keepAttributes: true, keepLeaves: true }), unpartition()); await io.write(OUT, d);
const near = Object.entries(size).filter(([k]) => !/_lod1/.test(k)), far = Object.entries(size).filter(([k]) => /_lod1/.test(k)), add = l => l.reduce((a, q) => a + q[1], 0);
console.log(near.length, 'figures, near', add(near), 'triangles, far', add(far), 'most', Math.max(...far.map(q => q[1]))); console.log(near.map(([k, v]) => `${k} ${v}/${size[k + '_lod1']}`).join('  '));
