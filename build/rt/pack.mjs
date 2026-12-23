// Step 3 of the ray tracing scene: puts triangles and vertices into tree order, codes and packs them.
// usage: node pack.mjs DIR OUT.json   (DIR holds soup.bin, soup.json and tree.bin; writes DIR/tex.bin for the test bench trace.c as well)
import fs from 'node:fs'; import zlib from 'node:zlib';
const R = new URL('../../', import.meta.url).pathname, [DIR, OUT] = process.argv.slice(2);
const { MeshoptEncoder: E } = await import(R + 'node_modules/meshoptimizer/index.js'); await E.ready;
const { MeshoptDecoder: Dec } = await import(R + 'node_modules/three/examples/jsm/libs/meshopt_decoder.module.js'); await Dec.ready;   // the decoder the page uses
const { GRID, unpackScene } = await import(R + 'site/js/rt/unpack.js');
const s = fs.readFileSync(DIR + 'soup.bin'), t = fs.readFileSync(DIR + 'tree.bin'), J = JSON.parse(fs.readFileSync(DIR + 'soup.json'));
const [nv, n0] = new Uint32Array(s.buffer, s.byteOffset, 2), V = new Uint16Array(s.buffer.slice(s.byteOffset + 8, s.byteOffset + 8 + nv * 16)), I = new Uint32Array(s.buffer.slice(s.byteOffset + 8 + nv * 16, s.byteOffset + 8 + nv * 16 + n0 * 12)), M = s.subarray(8 + nv * 16 + n0 * 12);
const [on, od, inner, stack] = new Uint32Array(t.buffer.slice(t.byteOffset, t.byteOffset + 16)), tree = t.subarray(16, 16 + on), ord = new Uint32Array(t.buffer.slice(t.byteOffset + 16 + on, t.byteOffset + 16 + on + od * 4));
const nt = od;                                                                               // fewer than n0: what no ray can reach is gone
const seen = new Int32Array(nv).fill(-1), V2 = new Uint16Array(nv * 8), I2 = new Uint32Array(nt * 3), M2 = new Uint8Array(nt); let m = 0;
for (let i = 0; i < nt; i++) { const a = ord[i]; M2[i] = M[a]; for (let k = 0; k < 3; k++) { const q = I[a * 3 + k]; if (seen[q] < 0) { V2.set(V.subarray(q * 8, q * 8 + 8), m * 8); seen[q] = m++; } I2[i * 3 + k] = seen[q]; } }
// version 0 of the codec: the decoder that comes with three.js r180 knows no other
const cv = E.encodeVertexBufferLevel(new Uint8Array(V2.buffer, 0, m * 16), m, 16, 3, 0), ci = E.encodeIndexBuffer(new Uint8Array(I2.buffer), nt * 3, 4);
const head = new Uint32Array([0x32545242, m, nt, inner, cv.length, ci.length, stack, 0]), pad = b => Buffer.concat([b, Buffer.alloc((4 - b.length % 4) % 4)]);
const raw = Buffer.concat([Buffer.from(head.buffer), pad(tree), pad(Buffer.from(M2)), pad(Buffer.from(cv)), pad(Buffer.from(ci))]), gz = zlib.gzipSync(raw, { level: 9 });
// how many lightmap widths one metre of ground and wall takes: the page derives the texture level from it
const texels = ['ground:', 'walls:'].map(k => { let a = 0, b = 0; for (let i = 0; i < nt; i++) { if (!J.materials[M2[i]].startsWith(k)) continue; const p = [0, 1, 2].map(j => I2[i * 3 + j] * 8), e = j => [0, 1, 2].map(c => (V2[p[j] + c] - V2[p[0] + c]) * GRID.unit), q = j => [6, 7].map(c => (V2[p[j] + c] - V2[p[0] + c]) / 65535), x = e(1), y = e(2), u = q(1), v = q(2);
  a += Math.hypot(x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]); b += Math.abs(u[0] * v[1] - u[1] * v[0]); } return +(Math.sqrt(b / a) || 0.01).toFixed(5); });
const z = b => (zlib.gzipSync(b, { level: 9 }).length / 1e6).toFixed(2); console.log('MB after gzip: tree', z(tree), 'materials', z(M2), 'vertices', z(Buffer.from(cv)), 'corners', z(Buffer.from(ci)));
fs.writeFileSync(OUT, JSON.stringify({ format: 'ray tracing scene 2 (see js/rt/unpack.js)', encoding: 'gzip+base64', triangles: nt, vertices: m, grid: GRID, texels, names: J.materials, data: gz.toString('base64') }));
// read it back the way the page does
const t0 = performance.now(), u = unpackScene(new Uint8Array(zlib.gunzipSync(gz)), Dec, J.materials);
console.log('unpacked in', (performance.now() - t0).toFixed(0), 'ms;', u.width, 'x', u.height, 'texels,', (u.data.byteLength / 1e6).toFixed(1), 'MB on the graphics card; stack', u.stack, u.depth, 'file', (fs.statSync(OUT).size / 1e6).toFixed(2), 'MB');
if (u.stack !== u.depth) throw new Error('stack depth differs');
fs.writeFileSync(DIR + 'tex.bin', Buffer.concat([Buffer.from(new Uint32Array([u.width, u.height, u.triangles, u.corners, u.vertices, nt, u.count.nodes, stack]).buffer), Buffer.from(u.data.buffer)]));
