// Mesh simplification with meshoptimizer. argv: job.json (list of { pos, attr, na, w, idx, target, error, flags, lock, out }), raw little-endian files.
import fs from 'fs';
import { MeshoptSimplifier as S } from 'meshoptimizer';
await S.ready; S.useExperimentalFeatures = true;
const rd = (p, T) => { const b = fs.readFileSync(p); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)); };
for (const j of JSON.parse(fs.readFileSync(process.argv[2]))) {
  const P = rd(j.pos, Float32Array), I = rd(j.idx, Uint32Array), A = j.attr ? rd(j.attr, Float32Array) : new Float32Array(P.length / 3), na = j.attr ? j.na : 1, L = j.lock ? rd(j.lock, Uint8Array) : null;
  const [out, err] = S.simplifyWithAttributes(I, P, 3, A, na, j.attr ? j.w : [0], L, Math.min(j.target * 3, I.length), j.error ?? 1, j.flags ?? []);
  fs.writeFileSync(j.out, Buffer.from(out.buffer, out.byteOffset, out.byteLength)); console.log(I.length / 3, '->', out.length / 3, 'error', err.toFixed(5));
}
