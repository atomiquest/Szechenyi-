// models.mjs JOB.json : lighter copies of the packed models, for phones. JOB: [{ src, dst, rules, walk?, bits }], see pack.py.
//   rules: [[regular expression of the node's name, { drop } or { err: metres, keep: smallest share of the triangles, far: metres per metre }], ...], the first that fits counts
//   thin: [[largest size in metres, share that stays], ...]: loose pieces (twigs, leaves, needles) up to that size are thinned out; grow: how much larger the remaining ones become
//   walk:  outlines of the ground (and the pools) that one can stand on; then every connected piece of a building may stray by `far` times its distance from there
import { NodeIO, PropertyType } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import { prune, dedup, meshopt } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier as S } from 'meshoptimizer'; import fs from 'node:fs';
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, S.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const inside = (P, x, z) => { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) if ((P[i][1] > z) !== (P[j][1] > z) && x < (P[j][0] - P[i][0]) * (z - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) c = !c; return c; };
const reach = (P, x, z) => { if (inside(P, x, z)) return 0; let b = 1e9; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const ax = P[j][0], az = P[j][1], ex = P[i][0] - ax, ez = P[i][1] - az, t = Math.min(1, Math.max(0, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1))); b = Math.min(b, Math.hypot(x - ax - ex * t, z - az - ez * t)); } return b; };

for (const job of JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))) {
  const d = await io.readBinary(new Uint8Array(Buffer.from(JSON.parse(fs.readFileSync(job.src, 'utf8')).data, 'base64'))), root = d.getRoot(), say = []; let t0 = 0, t1 = 0, v0 = 0, v1 = 0;
  for (const node of [...root.listScenes()[0].listChildren()]) {
    const name = node.getName(), rule = job.rules.find(([r]) => new RegExp(r).test(name))?.[1] || { err: 0.005 }; let a = 0, b = 0;
    if (rule.drop) { node.traverse(q => q.getMesh()?.listPrimitives().forEach(p => { t0 += p.getIndices().getCount() / 3; v0 += p.getAttribute('POSITION').getCount(); })); node.dispose(); continue; }
    const todo = []; node.traverse(q => q.getMesh()?.listPrimitives().forEach(p => todo.push([q, p])));
    for (const [q, p] of todo) {
      const M = q.getWorldMatrix(), A = p.getAttribute('POSITION'), n = A.getCount(), ix = Uint32Array.from(p.getIndices().getArray()), P = new Float32Array(n * 3), e = [0, 0, 0, 0], mat = p.getMaterial()?.getName() || '';
      for (let i = 0; i < n; i++) { A.getElement(i, e); for (let k = 0; k < 3; k++) P[i * 3 + k] = M[k] * e[0] + M[4 + k] * e[1] + M[8 + k] * e[2] + M[12 + k]; }
      let keepIx = ix;
      if (rule.thin) {
        const weld = S.generatePositionRemap(P, 3), up = Uint32Array.from({ length: n }, (_, i) => i), find = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; }, box = new Map();
        for (let i = 0; i < n; i++) up[find(i)] = find(weld[i]); for (let t = 0; t < ix.length; t += 3) { const r = find(ix[t]); up[find(ix[t + 1])] = r; up[find(ix[t + 2])] = r; }
        for (let i = 0; i < n; i++) { const r = find(i); let o = box.get(r); if (!o) box.set(r, o = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]); for (let k = 0; k < 3; k++) { o[k] = Math.min(o[k], P[i * 3 + k]); o[k + 3] = Math.max(o[k + 3], P[i * 3 + k]); } }
        let q = 12345; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647, gone = new Set(), grown = new Map(); for (const [r, o] of box) { const size = Math.hypot(o[3] - o[0], o[4] - o[1], o[5] - o[2]), t = rule.thin.find(t => size < t[0]); if (!t) continue; if (rnd() > t[1]) gone.add(r); else if (rule.grow) grown.set(r, o); }
        keepIx = []; for (let t = 0; t < ix.length; t += 3) if (!gone.has(find(ix[t]))) keepIx.push(ix[t], ix[t + 1], ix[t + 2]); keepIx = Uint32Array.from(keepIx);
        if (rule.grow && grown.size) { const arr = A.getArray().slice(), mid = new Map(), one = A.getElementSize(); for (let i = 0; i < n; i++) { const r = find(i); if (!grown.has(r)) continue; let m = mid.get(r); if (!m) mid.set(r, m = [0, 0, 0, 0]); for (let k = 0; k < 3; k++) m[k] += arr[i * one + k]; m[3]++; }
          const top = arr instanceof Float32Array ? 1e9 : 32767, src = arr.slice(); for (let i = 0; i < n; i++) { const m = mid.get(find(i)); if (!m) continue; for (let k = 0; k < 3; k++) { const c = m[k] / m[3]; arr[i * one + k] = Math.max(-top, Math.min(top, c + (src[i * one + k] - c) * rule.grow)); } } A.setArray(arr); }
      }
      const N = p.getAttribute('NORMAL'), U1 = p.getAttribute('TEXCOORD_1'), U0 = p.getAttribute('TEXCOORD_0'), C = p.getAttribute('COLOR_0'), uv = p.getExtras().uv0 || [0, 0, 1, 1], people = job.people, at = [], w = [];
      if (N) { at.push(i => { N.getElement(i, e); return [e[0], e[1], e[2]]; }); w.push(...Array(3).fill(rule.normal ?? 0.02)); }
      if (U0) { at.push(i => { U0.getElement(i, e); return [e[0] * uv[2], e[1] * uv[3]]; }); w.push(...Array(2).fill(people ? 0.4 : rule.uv ?? 0.15)); }
      if (U1 && !people) { at.push(i => { U1.getElement(i, e); return [e[0], e[1]]; }); w.push(40, 40); }
      if (C) { at.push(i => { C.getElement(i, e); return [e[0]]; }); w.push(people ? 0 : 0.01); }
      const na = w.length, F = new Float32Array(n * na); for (let i = 0; i < n; i++) { let o = i * na; for (const f of at) for (const v of f(i)) F[o++] = v; }
      // classes of permitted error: the whole primitive, or piece by piece by the distance from where one can stand
      let sets = [[rule.err, keepIx]];
      if (job.walk && rule.far) {
        const weld = S.generatePositionRemap(P, 3), up = Uint32Array.from({ length: n }, (_, i) => i), find = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
        for (let i = 0; i < n; i++) up[find(i)] = find(weld[i]); for (let t = 0; t < ix.length; t += 3) { const r = find(ix[t]); up[find(ix[t + 1])] = r; up[find(ix[t + 2])] = r; }
        const near = new Map(), seen = new Map(); for (let i = 0; i < n; i++) { const r = find(i), x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2], key = Math.round(x * 2) * 4096 + Math.round(z * 2); let h = seen.get(key); if (h === undefined) seen.set(key, h = Math.min(...job.walk.map(W => reach(W, x, z)))); const D = Math.hypot(h, Math.max(0, y - 2.0, -0.2 - y)); if (!(near.get(r) < D)) near.set(r, D); }
        const E = [rule.err, 0.01, 0.016, 0.025, 0.04, 0.06].filter((v, i) => !i || v > rule.err), cls = E.map(() => []);
        for (let t = 0; t < ix.length; t += 3) { const want = Math.max(rule.err, near.get(find(ix[t])) * rule.far); let k = 0; while (k + 1 < E.length && E[k + 1] <= want) k++; cls[k].push(ix[t], ix[t + 1], ix[t + 2]); }
        sets = E.map((v, i) => [v, Uint32Array.from(cls[i])]).filter(q => q[1].length);
      }
      let out = []; for (const [err, set] of sets) { const [r] = S.simplifyWithAttributes(set, P, 3, F, na, w, null, Math.max(3, Math.floor(set.length / 3 * (rule.keep ?? 0)) * 3), err, ['ErrorAbsolute', 'Permissive', 'Prune', ...(sets.length > 1 ? ['Sparse'] : [])]); for (const v of r) out.push(v); }
      a += ix.length / 3; b += out.length / 3; v0 += n; if (!out.length) { p.dispose(); continue; }
      const [map, used] = S.compactMesh(out = Uint32Array.from(out)), buf = root.listBuffers()[0]; v1 += used;
      for (const s of p.listSemantics()) { const acc = p.getAttribute(s), k = acc.getElementSize(), src = acc.getArray(), dst = new src.constructor(used * k); for (let i = 0; i < n; i++) if (map[i] !== 0xffffffff) for (let j = 0; j < k; j++) dst[map[i] * k + j] = src[i * k + j]; p.setAttribute(s, d.createAccessor().setType(acc.getType()).setNormalized(acc.getNormalized()).setArray(dst).setBuffer(buf)); }
      p.setIndices(d.createAccessor().setType('SCALAR').setArray(used < 65535 ? Uint16Array.from(out) : out).setBuffer(buf));
    }
    t0 += a; t1 += b; say.push([a, `${name} ${a}->${b}`]);
  }
  for (const m of root.listMeshes()) if (!m.listPrimitives().length) { for (const q of root.listNodes()) if (q.getMesh() === m) q.setMesh(null); m.dispose(); }
  await d.transform(prune({ keepAttributes: true, keepLeaves: true }), dedup({ propertyTypes: [PropertyType.ACCESSOR] }));
  for (const x of root.listExtensionsUsed()) if (x.extensionName === 'EXT_meshopt_compression') x.dispose();
  const [bp, bn, bt, bc] = job.bits; await d.transform(meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: bp, quantizeNormal: bn, quantizeTexcoord: bt, quantizeColor: bc ?? 8 }));
  const bin = await io.writeBinary(d), j = JSON.stringify({ format: 'glb', encoding: 'base64', data: Buffer.from(bin).toString('base64') }); fs.writeFileSync(job.dst + '.tmp', j); fs.renameSync(job.dst + '.tmp', job.dst);
  console.log(job.dst.split('/').pop(), `${Math.round(t0)} -> ${Math.round(t1)} triangles, ${v0} -> ${v1} points, ${(j.length / 1e6).toFixed(2)} MB`); if (job.talk) console.log('  ', say.sort((x, y) => y[0] - x[0]).slice(0, 60).map(q => q[1]).join('  '));
}
