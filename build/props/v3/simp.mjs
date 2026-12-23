// node simp.mjs in.bin out.bin nVert nTri target [error]: meshoptimizer simplification, keeps original vertices
import fs from 'node:fs'; import { MeshoptSimplifier as S } from 'meshoptimizer';
await S.ready; const [,, a, b, nv, nt, target, err = '1'] = process.argv, buf = fs.readFileSync(a), V = +nv, T = +nt;
const P = new Float32Array(buf.buffer, buf.byteOffset, V * 3), N = new Float32Array(buf.buffer, buf.byteOffset + V * 12, V * 3), I = new Uint32Array(buf.buffer, buf.byteOffset + V * 24, T * 3);
const [r, e] = S.simplifyWithAttributes ? S.simplifyWithAttributes(new Uint32Array(I), new Float32Array(P), 3, new Float32Array(N), 3, [.25, .25, .25], null, +target * 3, +err, ['LockBorder'].slice(1)) : S.simplify(new Uint32Array(I), new Float32Array(P), 3, +target * 3, +err);
fs.writeFileSync(b, Buffer.from(r.buffer, r.byteOffset, r.byteLength)); console.log(r.length / 3, e);
